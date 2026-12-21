"""Datenstrecke E-Mobilität Wiesbaden: Rohdaten -> Kennzahlen -> Datenbank für Superset.

Ablauf
  1. Rohdaten aus data/raw einlesen (Kfz, Ladepunkte, Wohnungen, Geometrien)
     und data/raw/opendata (Bevölkerung, Alter; siehe fetch_opendata.py)
  2. Bereinigen und vereinheitlichen (Ortsbezirk-IDs, Datumsformate, Schreibweisen)
  3. Ladepunkt-Zeitreihe aus dem Inbetriebnahmedatum rekonstruieren
  4. Kennzahlen je Ortsbezirk und Stichtag berechnen, u. a. die Kernkennzahl
     "E-Fahrzeuge je öffentlichem Ladepunkt"
  5. Plausibilitätsprüfungen -> data/processed/pruefbericht.md
  6. Ergebnisse als CSV (data/processed) und in die Postgres-Datenbank schreiben

Aufruf:  python pipeline/build.py            (CSV + Datenbank)
         python pipeline/build.py --no-db    (nur CSV, z. B. ohne laufendes Docker)
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from auswertung import (berechne_abschnitte, berechne_ausblick, berechne_sensitivitaet, korrelationsmatrix,
                        verlauf_html)

from config import (
    AFIR_KW_JE_BEV,
    AFIR_KW_JE_PHEV,
    DATABASE_URL,
    DB_SCHEMA,
    E_ANTRIEBE,
    HUB_MIN_LADEPUNKTE,
    PROCESSED_DIR,
    RAW_DIR,
)

OPENDATA_DIR = RAW_DIR / "opendata"

# Richtwert der EU-Richtlinie 2014/94/EU (Erwägungsgrund 23): im Mittel mindestens
# ein öffentlicher Ladepunkt je 10 Elektrofahrzeuge. Dient nur als Orientierung.
RICHTWERT_E_FZ_JE_LP = 10

pruefungen: list[tuple[str, str, str]] = []  # (Prüfung, Ergebnis, Hinweis)


def pruefe(name: str, ok: bool, hinweis: str = "") -> None:
    pruefungen.append((name, "✅ ok" if ok else "⚠️ auffällig", hinweis))


# --------------------------------------------------------------------------- #
# 1. Ortsbezirke (Geometrien, Fläche, Mittelpunkt)
# --------------------------------------------------------------------------- #
def _ring_area(ring: list) -> float:
    """Flächeninhalt eines Rings nach der Gaußschen Trapezformel (Shoelace)."""
    x = np.array([p[0] for p in ring])
    y = np.array([p[1] for p in ring])
    return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def _polygons(geom: dict) -> list:
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def lade_ortsbezirke() -> pd.DataFrame:
    wgs = json.loads((RAW_DIR / "ortsbezirke_wiesbaden.geojson").read_text(encoding="utf-8"))
    utm = json.loads((RAW_DIR / "ortsbezirke_wiesbaden_utm32n.geojson").read_text(encoding="utf-8"))
    # Fläche aus der metrischen UTM-Projektion (WGS84-Grad wären keine Flächeneinheit)
    flaeche = {
        f["properties"]["ortsbezirk_id"]: sum(
            _ring_area(poly[0]) - sum(_ring_area(h) for h in poly[1:]) for poly in _polygons(f["geometry"])
        ) / 1e6
        for f in utm["features"]
    }
    rows = []
    for f in wgs["features"]:
        p = f["properties"]
        polys = _polygons(f["geometry"])
        aussenring = max((poly[0] for poly in polys), key=len)
        rows.append(
            {
                "ortsbezirk_id": p["ortsbezirk_id"],
                "ortsbezirk_name": p["ortsbezirk_name"],
                "flaeche_km2": round(flaeche[p["ortsbezirk_id"]], 3),
                # Für Superset deck.gl Polygon (Encoding "JSON"): Liste von [lon, lat]
                "polygon_json": json.dumps([[round(x, 6), round(y, 6)] for x, y, *_ in aussenring]),
                "geojson": json.dumps(f["geometry"]),
                "mittelpunkt_lon": round(float(np.mean([c[0] for c in aussenring])), 6),
                "mittelpunkt_lat": round(float(np.mean([c[1] for c in aussenring])), 6),
            }
        )
    ob = pd.DataFrame(rows).sort_values("ortsbezirk_id").reset_index(drop=True)
    pruefe("26 Ortsbezirke in den Geometrien", len(ob) == 26, f"{len(ob)} gefunden")
    pruefe(
        "Gesamtfläche plausibel (Wiesbaden ≈ 204 km²)",
        195 < ob.flaeche_km2.sum() < 215,
        f"{ob.flaeche_km2.sum():.1f} km²",
    )
    return ob


def _norm(name: str) -> str:
    return re.sub(r"[^a-zäöüß]", "", str(name).lower())


# --------------------------------------------------------------------------- #
# 2. Kfz-Bestand und Neuzulassungen
# --------------------------------------------------------------------------- #
def lade_kfz(datei: str) -> pd.DataFrame:
    df = pd.read_csv(RAW_DIR / datei, dtype={"ortsbezirk_id": str})
    df["datum"] = pd.to_datetime(df["datum"])
    df["ortsbezirk_id"] = df["ortsbezirk_id"].str.zfill(2)
    df["fahrzeuge"] = df["fahrzeuge"].fillna(0).astype(int)
    return df


# --------------------------------------------------------------------------- #
# 3. Ladeinfrastruktur
# --------------------------------------------------------------------------- #
def lade_ladepunkte() -> pd.DataFrame:
    lp = pd.read_csv(
        RAW_DIR / "ladeinfrastruktur_ladepunkte.csv",
        sep=";",
        encoding="utf-8-sig",
        dtype={"ortsbezirk_id": str, "postleitzahl": str, "hausnummer": str},
    )
    lp["ortsbezirk_id"] = lp["ortsbezirk_id"].str.zfill(2)
    lp["inbetriebnahmedatum"] = pd.to_datetime(lp["inbetriebnahmedatum"], errors="coerce")
    lp["sammelkoordinate"] = lp["sammelkoordinate"].astype(str).str.lower().eq("true")
    lp["parkraum"] = lp["parkraum"].str.strip().str.capitalize()  # "keine"/"Keine Beschränkung"
    lp["standort"] = lp["standortbezeichnung"].fillna(lp["strasse"] + " " + lp["hausnummer"].fillna(""))
    # Ladepunkte, die am selben Ort stehen, zu einem Standort zusammenfassen. Gruppiert wird über
    # Koordinate und Adresse, nicht über die Standortbezeichnung: In manchen Garagen trägt jede
    # Wallbox einen eigenen Namen (z. B. Tiefgarage Kurhaus, "… Wallbox 1" bis "… Wallbox 60").
    lp["adresse"] = lp["strasse"].fillna("") + " " + lp["hausnummer"].fillna("")
    standort_lp = lp.groupby(["breitengrad", "laengengrad", "adresse"])["ladepunkte"].transform("sum")
    lp["standort_ladepunkte"] = standort_lp
    lp["ist_ladehub"] = standort_lp >= HUB_MIN_LADEPUNKTE
    lp["schnellladen"] = lp["art_der_ladeeinrichtung"].eq("Schnellladeeinrichtung")

    pruefe(
        "Ladeeinrichtungen mit gültigem Inbetriebnahmedatum",
        lp["inbetriebnahmedatum"].notna().all(),
        f"{lp['inbetriebnahmedatum'].isna().sum()} ohne Datum",
    )
    pruefe(
        "Ladepunkte = AC + DC",
        (lp["ladepunkte"] == lp["ladepunkte_ac"] + lp["ladepunkte_dc"]).all(),
        f"{(lp['ladepunkte'] != lp['ladepunkte_ac'] + lp['ladepunkte_dc']).sum()} Abweichungen",
    )
    hubs = lp[lp.ist_ladehub].groupby(["adresse", "ortsbezirk_name"])["ladepunkte"].sum()
    pruefe(
        f"Ladehubs (≥ {HUB_MIN_LADEPUNKTE} Ladepunkte an einem Standort)",
        False if len(hubs) else True,
        "; ".join(f"{s} ({o}): {n} LP" for (s, o), n in hubs.items())
        + " – werden in der Kennzahl 'ohne Hubs' herausgerechnet",
    )
    n_sammel = int(lp.sammelkoordinate.sum())
    pruefe(
        "Ladeeinrichtungen mit Sammelkoordinate",
        n_sammel == 0,
        f"{n_sammel} Einrichtungen teilen sich eine Koordinate (Standort korrekt, Einzelposition unbekannt)",
    )
    pruefe(
        "Status aller Ladeeinrichtungen",
        lp["status"].eq("In Betrieb").all(),
        "Datensatz enthält nur aktuell betriebene Ladepunkte; stillgelegte fehlen "
        "→ Zeitreihe vor heute ist eine Untergrenze",
    )
    return lp


def ladepunkte_zeitreihe(lp: pd.DataFrame, stichtage: list[pd.Timestamp]) -> pd.DataFrame:
    """Bestand an Ladepunkten je Ortsbezirk zu jedem Stichtag (Inbetriebnahme <= Stichtag)."""
    teile = []
    for st in stichtage:
        aktiv = lp[lp["inbetriebnahmedatum"] <= st]
        # Ladehub je Stichtag: ein Ort zählt erst als Hub, wenn er zu diesem Stichtag >= 50 Ladepunkte hat
        hub = aktiv.groupby(["breitengrad", "laengengrad", "adresse"])["ladepunkte"].transform("sum") >= HUB_MIN_LADEPUNKTE
        g = aktiv.groupby("ortsbezirk_id").agg(
            ladeeinrichtungen=("ladeeinrichtung_id", "count"),
            ladepunkte=("ladepunkte", "sum"),
            ladepunkte_dc=("ladepunkte_dc", "sum"),
            ladeleistung_kw=("nennleistung_kw", "sum"),
        )
        g["ladepunkte_ohne_hub"] = aktiv[~hub].groupby("ortsbezirk_id")["ladepunkte"].sum()
        g["ladeleistung_kw_ohne_hub"] = aktiv[~hub].groupby("ortsbezirk_id")["nennleistung_kw"].sum()
        # Schnellladen einheitlich über die Art der Ladeeinrichtung (für Ladepunkte und Leistung)
        g["ladepunkte_schnell"] = aktiv[aktiv.schnellladen].groupby("ortsbezirk_id")["ladepunkte"].sum()
        g["ladeleistung_dc_kw"] = aktiv[aktiv.schnellladen].groupby("ortsbezirk_id")["nennleistung_kw"].sum()
        g["datum"] = st
        teile.append(g.reset_index())
    return pd.concat(teile, ignore_index=True)


# --------------------------------------------------------------------------- #
# 4. Strukturdaten (Bevölkerung, Alter, Wohnen)
# --------------------------------------------------------------------------- #
def lade_bevoelkerung(name_zu_id: dict[str, str]) -> pd.DataFrame:
    """Liest alle Dezember-Kurzinfos; bis 2024 nur mit Namen, ab 2025 mit ID."""
    teile = []
    for f in sorted(OPENDATA_DIR.glob("bevoelkerung_*-12.csv")):
        jahr = int(re.search(r"(\d{4})-12", f.name).group(1))
        df = pd.read_csv(f, sep=";", encoding="utf-8-sig", dtype=str)
        df.columns = [c.strip().lower() for c in df.columns]
        if "ortsbezirk_id" in df.columns:
            df = df.rename(columns={"bevoelkerung": "einwohner"})
            df["ortsbezirk_id"] = df["ortsbezirk_id"].str.zfill(2)
        else:
            df = df.rename(columns={"insgesamt": "einwohner", "frauen_abs": "frauen", "ausländer_abs": "auslaender_innen"})
            df["ortsbezirk_id"] = df["ortsbezirk"].map(lambda n: name_zu_id.get(_norm(n)))
            df = df[df["ortsbezirk_id"].notna()]  # entfernt "STADT WIESBADEN" und "dar. AKK"
        df["jahr"] = jahr
        teile.append(df[["jahr", "ortsbezirk_id", "einwohner", "frauen", "auslaender_innen"]])
    bev = pd.concat(teile, ignore_index=True)
    for c in ["einwohner", "frauen", "auslaender_innen"]:
        bev[c] = pd.to_numeric(bev[c]).astype(int)
    n_je_jahr = bev.groupby("jahr").size()
    pruefe(
        "Bevölkerung: 26 Ortsbezirke je Jahr zugeordnet",
        (n_je_jahr == 26).all(),
        ", ".join(f"{j}: {n}" for j, n in n_je_jahr.items()),
    )
    return bev


def lade_durchschnittsalter() -> pd.DataFrame:
    teile = []
    for f in sorted(OPENDATA_DIR.glob("durchschnittsalter_*-12.csv")):
        df = pd.read_csv(f, sep=";", encoding="utf-8-sig", dtype=str, decimal=",")
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
        teile.append(
            pd.DataFrame(
                {
                    "jahr": int(re.search(r"(\d{4})-12", f.name).group(1)),
                    "ortsbezirk_id": df["ortsbezirk_id"].str.zfill(2),
                    "durchschnittsalter": pd.to_numeric(df["durchschnittsalter"].str.replace(",", ".")).round(1),
                }
            )
        )
    if not teile:  # Jahrgang fehlt auf der Plattform: ohne Alter weiterrechnen, der Prüfbericht meldet es
        return pd.DataFrame({"jahr": pd.Series(dtype=int), "ortsbezirk_id": pd.Series(dtype=str),
                             "durchschnittsalter": pd.Series(dtype=float)})
    return pd.concat(teile, ignore_index=True)


def lade_altersgruppen() -> pd.DataFrame:
    """Gesamtstädtische Altersgruppen (Excel, Jahre als Spalten) -> langes Format."""
    raw = pd.read_excel(OPENDATA_DIR / "altersgruppen_gesamtstadt.xlsx", header=None)
    kopf = raw.iloc[0, 1:].astype(str).str.extract(r"(\d{4})")[0].astype(int).tolist()
    daten = raw.iloc[1:].dropna(subset=[0])
    daten = daten[daten[0].astype(str).str.contains("Jährige|Ältere", regex=True)]
    lang = daten.melt(id_vars=0, value_vars=list(range(1, len(kopf) + 1)), var_name="spalte", value_name="personen")
    lang["jahr"] = lang["spalte"].map(lambda i: kopf[i - 1])
    lang["altersgruppe"] = lang[0].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    lang["personen"] = pd.to_numeric(lang["personen"], errors="coerce")
    # Fünf überschneidungsfreie, geordnete Bänder (0–5 und 6–9 zusammengefasst).
    # Führende Null, damit die Altersbänder auch alphabetisch richtig sortiert sind.
    baender = {"0- bis 5-Jährige": "00–09 J.", "6- bis 9-Jährige": "00–09 J.", "10- bis 17-Jährige": "10–17 J.",
               "18- bis 64-Jährige": "18–64 J.", "65- bis 79-Jährige": "65–79 J.", "80-Jährige und Ältere": "80+ J."}
    lang["band"] = lang["altersgruppe"].map(baender)
    lang = lang.dropna(subset=["band", "personen"])
    out = lang.groupby(["jahr", "band"], as_index=False)["personen"].sum().rename(columns={"band": "altersgruppe"})
    out["ueberschneidungsfrei"] = True
    return out[["jahr", "altersgruppe", "personen", "ueberschneidungsfrei"]]


def lade_wohnungen() -> pd.DataFrame:
    # neueste Lieferung des Amts nehmen (der Dateiname endet auf das letzte Jahr, z. B. _2011_bis_2024.csv)
    datei = sorted(RAW_DIR.glob("wohnungs_gebaeudestruktur_ortsbezirke_*.csv"))[-1]
    w = pd.read_csv(datei, sep=";", dtype={"ortsbezirk_id": str})
    w["ortsbezirk_id"] = w["ortsbezirk_id"].str.zfill(2)
    w = w[w["ortsbezirk_id"] != "00"]  # "00" = Gesamtstadt, sonst doppelte Summen
    w = w.rename(columns={"1_2_wohnungen_im_gebaeude": "gebaeude_1_2_whg", "3_plus_wohnungen_im_gebaeude": "gebaeude_3plus_whg"})
    return w


# --------------------------------------------------------------------------- #
# 5. Kennzahlen
# --------------------------------------------------------------------------- #
def _letzter_stand(df: pd.DataFrame, jahr: int, wert_spalten: list[str]) -> pd.DataFrame:
    """Neuester verfügbarer Stand je Ortsbezirk mit Jahr <= jahr (z. B. Wohnungen 2024 für 2025)."""
    sub = df[df["jahr"] <= jahr]
    if sub.empty:
        return pd.DataFrame(columns=["ortsbezirk_id", *wert_spalten, "stand_jahr"])
    sub = sub.sort_values("jahr").groupby("ortsbezirk_id").tail(1)
    return sub[["ortsbezirk_id", *wert_spalten, "jahr"]].rename(columns={"jahr": "stand_jahr"})


def _versorgungsklasse(row) -> str:
    if row["e_fahrzeuge"] == 0:
        return "keine E-Fahrzeuge"
    if row["ladepunkte_ohne_hub"] == 0:
        return "4 · keine öffentl. Ladepunkte"
    v = row["e_fz_je_ladepunkt_ohne_hub"]
    if v <= RICHTWERT_E_FZ_JE_LP:
        return "1 · gut (≤ 10)"
    if v <= 20:
        return "2 · angespannt (10–20)"
    return "3 · Nachholbedarf (> 20)"


def berechne_kennzahlen(ob, bestand, lp_zeit, bev, alter, wohn) -> pd.DataFrame:
    piv = bestand.pivot_table(index=["datum", "ortsbezirk_id"], columns="antriebsart", values="fahrzeuge", aggfunc="sum", fill_value=0)
    piv.columns = [c.lower() for c in piv.columns]
    k = piv.reset_index()
    k["kfz_gesamt"] = piv.sum(axis=1).values
    k["e_fahrzeuge"] = k[[a.lower() for a in E_ANTRIEBE]].sum(axis=1)

    k = k.merge(lp_zeit, on=["datum", "ortsbezirk_id"], how="left")
    for c in ["ladeeinrichtungen", "ladepunkte", "ladepunkte_dc", "ladepunkte_schnell", "ladepunkte_ohne_hub", "ladeleistung_kw",
              "ladeleistung_kw_ohne_hub", "ladeleistung_dc_kw"]:
        k[c] = k[c].fillna(0)
    k["jahr"] = k["datum"].dt.year
    k["stichtag"] = k["datum"].dt.strftime("%Y-%m-%d")  # Text, für den Dashboard-Filter
    k["jahresende"] = k["datum"].dt.month.eq(12)

    # Strukturdaten: jeweils letzter Stand, der zum Stichtag schon vorlag. Für 31.12. ist das der Dezember
    # desselben Jahres, für 30.06. der Dezember des Vorjahres.
    k["struktur_jahr"] = k["jahr"] - (~k["jahresende"]).astype(int)
    struktur = []
    for jahr in sorted(k["struktur_jahr"].unique()):
        s = _letzter_stand(bev, jahr, ["einwohner"]).rename(columns={"stand_jahr": "einwohner_stand"})
        s = s.merge(_letzter_stand(alter, jahr, ["durchschnittsalter"]).rename(columns={"stand_jahr": "alter_stand"}), on="ortsbezirk_id", how="outer")
        s = s.merge(
            _letzter_stand(wohn, jahr, ["wohnungen", "wohngebaeude", "gebaeude_1_2_whg"]).rename(columns={"stand_jahr": "wohnen_stand"}),
            on="ortsbezirk_id",
            how="outer",
        )
        s["struktur_jahr"] = jahr
        struktur.append(s)
    k = k.merge(pd.concat(struktur), on=["struktur_jahr", "ortsbezirk_id"], how="left")
    k = k.merge(ob[["ortsbezirk_id", "ortsbezirk_name", "flaeche_km2", "polygon_json", "mittelpunkt_lat", "mittelpunkt_lon"]], on="ortsbezirk_id", how="left")
    k["ortsbezirk_name"] = k["ortsbezirk_name"].fillna("Ohne Zuordnung")
    k["ortsbezirk"] = k["ortsbezirk_id"] + " " + k["ortsbezirk_name"]
    k["ebene"] = "Ortsbezirk"  # konstante Reihe: Streudiagramme in einer Farbe statt 26 Farben

    lp_ = k["ladepunkte"].replace(0, np.nan)
    lp_oh = k["ladepunkte_ohne_hub"].replace(0, np.nan)
    ew = k["einwohner"].replace(0, np.nan)
    k["e_fz_je_ladepunkt"] = (k["e_fahrzeuge"] / lp_).round(1)
    k["e_fz_je_ladepunkt_ohne_hub"] = (k["e_fahrzeuge"] / lp_oh).round(1)
    k["bev_je_ladepunkt"] = (k["bev"] / lp_).round(1)
    k["e_anteil_pct"] = (100 * k["e_fahrzeuge"] / k["kfz_gesamt"].replace(0, np.nan)).round(2)
    k["bev_anteil_pct"] = (100 * k["bev"] / k["kfz_gesamt"].replace(0, np.nan)).round(2)
    k["e_fz_je_1000_ew"] = (1000 * k["e_fahrzeuge"] / ew).round(1)
    k["kfz_je_1000_ew"] = (1000 * k["kfz_gesamt"] / ew).round(1)
    k["ladepunkte_je_10000_ew"] = (10000 * k["ladepunkte_ohne_hub"] / ew).round(1)  # ohne Hubs, wie die Kernkennzahl
    k["ladepunkte_je_km2"] = (k["ladepunkte"] / k["flaeche_km2"]).round(2)
    k["einwohner_je_km2"] = (k["einwohner"] / k["flaeche_km2"]).round(0)
    k["anteil_ein_zweifamilienhaus_pct"] = (100 * k["gebaeude_1_2_whg"] / k["wohngebaeude"].replace(0, np.nan)).round(1)
    k["anteil_dc_pct"] = (100 * k["ladepunkte_dc"] / lp_).round(1)
    k["versorgungsklasse"] = k.apply(_versorgungsklasse, axis=1)
    # Für die gestaltete Statusliste im Dashboard (Handlebars kann nicht rechnen):
    # "keine" = keine öffentlichen Ladepunkte; Ortsbezirke ohne E-Fahrzeuge bekommen einen eigenen Status
    k["status"] = k["versorgungsklasse"].str.extract(r"^\d · (\w+)")[0].str.lower().fillna("ohne_efz")
    maxwert = k[k.ortsbezirk_id != "99"].groupby("datum")["e_fz_je_ladepunkt_ohne_hub"].transform("max")
    k["balken_pct"] = (100 * k["e_fz_je_ladepunkt_ohne_hub"] / maxwert).round(1)
    ohne_lp = k["status"] == "keine"
    k.loc[ohne_lp, "balken_pct"] = 100.0
    # Sortierschlüssel: Ortsbezirke ganz ohne öffentlichen Ladepunkt sind der schlechteste Fall -> ganz oben
    k["rang_wert"] = k["e_fz_je_ladepunkt_ohne_hub"].where(~ohne_lp, 1e6)
    k["wert_text"] = k["e_fz_je_ladepunkt_ohne_hub"].map(
        lambda x: "" if pd.isna(x) else f"{x:.1f}".replace(".", ",").removesuffix(",0")).where(~ohne_lp, "keiner")
    # AFIR: geforderte öffentliche Ladeleistung (1,3 kW je BEV + 0,8 kW je PHEV) und Erfüllungsgrad.
    # Je Ortsbezirk ohne Ladehubs (wie die Kernkennzahl), für die Gesamtstadt mit allen Ladepunkten.
    k["afir_soll_kw"] = (AFIR_KW_JE_BEV * k["bev"] + AFIR_KW_JE_PHEV * k["phev"]).round(1)
    soll = k["afir_soll_kw"].replace(0, np.nan)
    k["afir_erfuellung_pct"] = (100 * k["ladeleistung_kw"] / soll).round(0)
    k["afir_erfuellung_ohne_hub_pct"] = (100 * k["ladeleistung_kw_ohne_hub"] / soll).round(0)
    k["kw_je_e_fz_ohne_hub"] = (k["ladeleistung_kw_ohne_hub"] / k["e_fahrzeuge"].replace(0, np.nan)).round(2)
    k["afir_status"] = pd.cut(k["afir_erfuellung_ohne_hub_pct"], [-1, 49.999, 99.999, np.inf],
                              labels=["nachholbedarf", "angespannt", "gut"]).astype(str).replace("nan", "keine")
    k["afir_balken_pct"] = (100 * k["afir_erfuellung_ohne_hub_pct"].clip(upper=300) / 300).round(1)
    k["afir_text"] = k["afir_erfuellung_ohne_hub_pct"].map(lambda x: "–" if pd.isna(x) else f"{x:.0f} %")
    # Ladepunkte, die fehlen, um den Richtwert (10 E-Fz je LP) zu erreichen. Wie Klassen und Karte ohne
    # Ladehubs gerechnet: ein Hub versorgt die ganze Stadt und soll keine Lücke seines Ortsbezirks verdecken.
    k["ladepunkte_bedarf_richtwert"] = np.maximum(
        0, np.ceil(k["e_fahrzeuge"] / RICHTWERT_E_FZ_JE_LP) - k["ladepunkte_ohne_hub"]).astype(int)

    # Veränderung zum Vorjahresstichtag (gleicher Monat)
    k = k.sort_values(["ortsbezirk_id", "datum"])
    vorjahr = k[["datum", "ortsbezirk_id", "e_fahrzeuge", "ladepunkte"]].copy()
    vorjahr["datum"] = vorjahr["datum"] + pd.DateOffset(years=1)
    vorjahr["datum"] = vorjahr["datum"] + pd.offsets.MonthEnd(0)
    k = k.merge(vorjahr.rename(columns={"e_fahrzeuge": "e_fz_vj", "ladepunkte": "lp_vj"}), on=["datum", "ortsbezirk_id"], how="left")
    k["e_fz_wachstum_vj_pct"] = (100 * (k["e_fahrzeuge"] / k["e_fz_vj"].replace(0, np.nan) - 1)).round(1)
    k["lp_wachstum_vj_pct"] = (100 * (k["ladepunkte"] / k["lp_vj"].replace(0, np.nan) - 1)).round(1)
    k = k.drop(columns=["e_fz_vj", "lp_vj"])

    int_cols = ["ladeeinrichtungen", "ladepunkte", "ladepunkte_dc", "ladepunkte_ohne_hub", "kfz_gesamt", "e_fahrzeuge"]
    k[int_cols] = k[int_cols].astype(int)
    return k.sort_values(["datum", "ortsbezirk_id"]).reset_index(drop=True)


def berechne_gesamtstadt(k: pd.DataFrame) -> pd.DataFrame:
    """Summen der Gesamtstadt je Stichtag inkl. Veränderung zum Vorjahr (für den Kopfbereich)."""
    g = k.groupby(["datum", "stichtag"], as_index=False)[
        ["e_fahrzeuge", "bev", "phev", "ladepunkte", "ladepunkte_ohne_hub", "ladepunkte_dc", "kfz_gesamt",
         "ladepunkte_schnell", "ladeleistung_kw", "ladeleistung_kw_ohne_hub", "ladeleistung_dc_kw", "afir_soll_kw"]].sum()
    g["ladeleistung_ac_kw"] = g.ladeleistung_kw - g.ladeleistung_dc_kw
    g["afir_erfuellung_pct"] = (100 * g.ladeleistung_kw / g.afir_soll_kw).round(0)
    g["afir_erfuellung_ohne_hub_pct"] = (100 * g.ladeleistung_kw_ohne_hub / g.afir_soll_kw).round(0)
    g["kw_je_e_fz"] = (g.ladeleistung_kw / g.e_fahrzeuge).round(2)
    g["anteil_dc_leistung_pct"] = (100 * g.ladeleistung_dc_kw / g.ladeleistung_kw).round(0)
    g["anteil_dc_ladepunkte_pct"] = (100 * g.ladepunkte_schnell / g.ladepunkte).round(0)  # gleiche Abgrenzung wie die Leistung
    for c in ["ladeleistung_kw", "afir_soll_kw", "ladeleistung_dc_kw", "ladeleistung_ac_kw", "ladeleistung_kw_ohne_hub"]:
        g[c] = g[c].round(0).astype(int)
    g["e_fz_je_ladepunkt"] = (g.e_fahrzeuge / g.ladepunkte).round(1)
    g["e_fz_je_ladepunkt_ohne_hub"] = (g.e_fahrzeuge / g.ladepunkte_ohne_hub).round(1)
    g["e_anteil_pct"] = (100 * g.e_fahrzeuge / g.kfz_gesamt).round(1)
    vj = g[["datum", "e_fahrzeuge", "ladepunkte", "e_fz_je_ladepunkt"]].copy()
    vj["datum"] = vj["datum"] + pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
    g = g.merge(vj, on="datum", how="left", suffixes=("", "_vj"))
    for c in ["e_fahrzeuge", "ladepunkte", "e_fz_je_ladepunkt"]:
        g[f"{c}_veraenderung_pct"] = (100 * (g[c] / g[f"{c}_vj"] - 1)).round(1)
    g = g.drop(columns=["e_fahrzeuge_vj", "ladepunkte_vj", "e_fz_je_ladepunkt_vj"])
    # Fertig formatierte Texte mit Vorzeichen (z. B. "+26,7 %") für den Kopfbereich
    for c in ["e_fahrzeuge", "ladepunkte", "e_fz_je_ladepunkt"]:
        v = g[f"{c}_veraenderung_pct"]
        g[f"{c}_veraenderung_txt"] = v.map(lambda x: "" if pd.isna(x) else f"{x:+.1f} %".replace(".", ",").replace("-", "−"))
    g["stichtag_text"] = g["datum"].dt.strftime("%d.%m.%Y")
    g["ortsbezirke_nachholbedarf"] = g["stichtag"].map(
        k[(k.ortsbezirk_id != "99") & k.status.isin(["nachholbedarf", "keine"])].groupby("stichtag").size()).fillna(0).astype(int)
    g["ladepunkte_fehlen"] = g["stichtag"].map(
        k[k.ortsbezirk_id != "99"].groupby("stichtag")["ladepunkte_bedarf_richtwert"].sum()).fillna(0).astype(int)
    return g


def berechne_zusammenhaenge(k: pd.DataFrame) -> pd.DataFrame:
    """Kür: Korrelation von Strukturmerkmalen mit der Versorgung (letzter Jahresstichtag)."""
    letzt = k[k["jahresende"]]["datum"].max()
    d = k[(k["datum"] == letzt) & (k["ortsbezirk_id"] != "99")]
    ziele = {
        "e_fz_je_ladepunkt_ohne_hub": "E-Fahrzeuge je Ladepunkt (ohne Hubs)",
        "ladepunkte_je_10000_ew": "Ladepunkte je 10.000 Einwohner",
        "e_fz_je_1000_ew": "E-Fahrzeuge je 1.000 Einwohner",
    }
    merkmale = {
        "anteil_ein_zweifamilienhaus_pct": "Anteil Ein-/Zweifamilienhäuser (%)",
        "einwohner_je_km2": "Einwohnerdichte (EW/km²)",
        "durchschnittsalter": "Durchschnittsalter",
        "kfz_je_1000_ew": "Kfz je 1.000 Einwohner",
    }
    rows = []
    for zc, zn in ziele.items():
        for mc, mn in merkmale.items():
            sub = d[[zc, mc]].dropna()
            if len(sub) < 5:
                continue
            r_s = sub[zc].rank().corr(sub[mc].rank())  # Spearman ohne SciPy
            rows.append(
                {
                    "stichtag": letzt.date(),
                    "kennzahl": zn,
                    "merkmal": mn,
                    "pearson_r": round(sub[zc].corr(sub[mc]), 2),
                    "spearman_rho": round(r_s, 2),
                    "n_ortsbezirke": len(sub),
                    "staerke": "stark" if abs(r_s) >= 0.5 else "mittel" if abs(r_s) >= 0.3 else "schwach",
                    "richtung": "positiv" if r_s > 0 else "negativ",
                }
            )
    return pd.DataFrame(rows)


def plausibilitaet(bestand: pd.DataFrame, k: pd.DataFrame) -> None:
    ges = bestand[bestand.antriebsart == "BEV"].groupby("datum")["fahrzeuge"].sum()
    rueck = [(d.date(), int(v)) for d, v, prev in zip(ges.index[1:], ges.values[1:], ges.values[:-1]) if v < prev]
    details = []
    for d, v in rueck:
        b = bestand[bestand.antriebsart == "BEV"].pivot_table(index="ortsbezirk_id", columns="datum", values="fahrzeuge")
        vor = b.columns[b.columns.get_loc(pd.Timestamp(d)) - 1]
        diff = (b[pd.Timestamp(d)] - b[vor]).sort_values()
        details.append(f"{d}: {v} (größter Rückgang Ortsbezirk {diff.index[0]}: {int(diff.iloc[0])})")
    pruefe(
        "BEV-Bestand steigt monoton",
        not rueck,
        "Rückgang zu " + "; ".join(details)
        + " – vermutl. Ab-/Ummeldung von Leasing-/Mietflotten (Hinweis des Amts)" if rueck else "",
    )
    ob99 = k[k.ortsbezirk_id == "99"]
    pruefe(
        "Datensätze ohne Ortsbezirk-Zuordnung (ID 99)",
        ob99.empty,
        f"in Summen enthalten, auf Karten nicht darstellbar (max. {ob99.e_fahrzeuge.max() if len(ob99) else 0} E-Fz)",
    )
    pruefe(
        "Bevölkerung zu jedem Stichtag aktuell (Dezember des Stichtagsjahrs bzw. Vorjahrs)",
        (k[k.ortsbezirk_id != "99"]["einwohner_stand"] == k[k.ortsbezirk_id != "99"]["struktur_jahr"]).all(),
        "fehlender Jahrgang: Titel auf der Open-Data-Plattform prüfen (fetch_opendata.py), sonst wird ein älterer Stand genutzt",
    )
    alter_stand = k["alter_stand"].dropna().unique()
    pruefe(
        "Durchschnittsalter nur für einzelne Jahre",
        len(alter_stand) > 1,
        f"Stand(e): {', '.join(str(int(a)) for a in sorted(alter_stand))}; frühere Jahre ohne Wert",
    )
    pruefe(
        "Wohngebäudedaten reichen bis zum letzten Stichtag",
        k["wohnen_stand"].max() >= k["jahr"].max(),
        f"letzter Stand {int(k['wohnen_stand'].max())}, für spätere Stichtage fortgeschrieben",
    )


def schreibe_pruefbericht(k: pd.DataFrame) -> None:
    letzt = k[k.jahresende]["datum"].max()
    d = k[k.datum == letzt]
    zeilen = [
        "# Prüfbericht der Datenstrecke",
        "",
        "Automatisch erzeugt von `pipeline/build.py`. Nicht von Hand bearbeiten.",
        "",
        f"Letzter Stichtag: **{letzt:%d.%m.%Y}** · E-Fahrzeuge (BEV+PHEV): **{d.e_fahrzeuge.sum():,}** · "
        f"öffentliche Ladepunkte: **{d.ladepunkte.sum():,}** · "
        f"E-Fahrzeuge je Ladepunkt: **{d.e_fahrzeuge.sum() / d.ladepunkte.sum():.1f}** "
        f"(ohne Hubs: {d.e_fahrzeuge.sum() / d.ladepunkte_ohne_hub.sum():.1f})".replace(",", "."),
        "",
        "| Prüfung | Ergebnis | Hinweis |",
        "|---|---|---|",
        *[f"| {a} | {b} | {c} |" for a, b, c in pruefungen],
        "",
    ]
    (PROCESSED_DIR / "pruefbericht.md").write_text("\n".join(zeilen), encoding="utf-8")


# --------------------------------------------------------------------------- #
# 6. Export
# --------------------------------------------------------------------------- #
def schreibe_db(tabellen: dict[str, pd.DataFrame]) -> None:
    from sqlalchemy import create_engine, text

    engine = create_engine(DATABASE_URL)
    with engine.begin() as con:
        con.execute(text(f"CREATE SCHEMA IF NOT EXISTS {DB_SCHEMA}"))
        for name in tabellen:
            # CASCADE, damit abhängige Views beim Neuladen nicht blockieren
            con.execute(text(f"DROP TABLE IF EXISTS {DB_SCHEMA}.{name} CASCADE"))
        for name, df in tabellen.items():
            df.to_sql(name, con, schema=DB_SCHEMA, index=False)
    print(f"  ✓ {len(tabellen)} Tabellen nach {DATABASE_URL.split('@')[-1]} (Schema {DB_SCHEMA}) geschrieben")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-db", action="store_true", help="nur CSV schreiben, keine Datenbank")
    args = ap.parse_args()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("1/5 Ortsbezirke …")
    ob = lade_ortsbezirke()
    name_zu_id = {_norm(n): i for i, n in zip(ob.ortsbezirk_id, ob.ortsbezirk_name)}

    print("2/5 Kfz und Ladepunkte …")
    bestand = lade_kfz("kfz_bestand_antriebsart.csv")
    neuzul = lade_kfz("kfz_neuzulassungen_antriebsart.csv")
    lp = lade_ladepunkte()
    stichtage = sorted(bestand["datum"].unique())
    lp_zeit = ladepunkte_zeitreihe(lp, stichtage)

    print("3/5 Strukturdaten …")
    bev = lade_bevoelkerung(name_zu_id)
    alter = lade_durchschnittsalter()
    alters = lade_altersgruppen()
    wohn = lade_wohnungen()

    print("4/5 Kennzahlen …")
    k = berechne_kennzahlen(ob, bestand, lp_zeit, bev, alter, wohn)
    zus = berechne_zusammenhaenge(k)
    plausibilitaet(bestand, k)
    g = berechne_gesamtstadt(k)
    g["verlauf_html"] = verlauf_html(g)

    namen = dict(zip(ob.ortsbezirk_id, ob.ortsbezirk_name)) | {"99": "Ohne Zuordnung"}
    for df in (bestand, neuzul, wohn):
        df["ortsbezirk_name"] = df["ortsbezirk_id"].map(namen)
        df["ortsbezirk"] = df["ortsbezirk_id"] + " " + df["ortsbezirk_name"]
    for df in (bestand, neuzul):
        df["ist_e_fahrzeug"] = df["antriebsart"].isin(E_ANTRIEBE)
        df["jahr"] = df["datum"].dt.year
    lp_out = lp.rename(columns={"breitengrad": "lat", "laengengrad": "lon"})
    lp_out["inbetriebnahme_jahr"] = lp_out["inbetriebnahmedatum"].dt.year
    lp_out["ortsbezirk"] = lp_out["ortsbezirk_id"] + " " + lp_out["ortsbezirk_name"]

    tabellen = {
        "kennzahlen_ortsbezirk": k,
        "kennzahlen_gesamtstadt": g,
        "abschnitte": berechne_abschnitte(k, g),
        "ausblick_2030": berechne_ausblick(k, g),
        "sensitivitaet": berechne_sensitivitaet(k, lp),
        "kfz_bestand": bestand,
        "kfz_neuzulassungen": neuzul,
        "ladeeinrichtungen": lp_out,
        "ortsbezirke": ob,
        "wohnungen": wohn,
        "bevoelkerung_ortsbezirk": bev.assign(ortsbezirk_name=bev.ortsbezirk_id.map(namen)),
        "altersgruppen_gesamtstadt": alters,
        "zusammenhaenge": zus,
        "korrelationsmatrix": korrelationsmatrix(zus),
    }

    print("5/5 Export …")
    for name, df in tabellen.items():
        out = df.drop(columns=[c for c in ("polygon_json", "geojson") if c in df.columns and name != "ortsbezirke"])
        out.to_csv(PROCESSED_DIR / f"{name}.csv", index=False)
    print(f"  ✓ {len(tabellen)} CSV-Dateien in {PROCESSED_DIR}")
    schreibe_pruefbericht(k)
    print("  ✓ pruefbericht.md")
    if not args.no_db:
        schreibe_db(tabellen)

    for a, b, c in pruefungen:
        print(f"   {b}  {a}  {c}")


if __name__ == "__main__":
    main()
