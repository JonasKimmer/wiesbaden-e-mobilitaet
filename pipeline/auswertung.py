"""Auswertungen für das Dashboard, die über reine Kennzahlen hinausgehen.

* ``berechne_abschnitte``: die erklärenden Sätze je Dashboard-Abschnitt, aus den Daten erzeugt.
  So stimmen die Texte auch nach der jährlichen Aktualisierung und folgen dem Stichtag-Filter.
* ``berechne_ausblick``: Fortschreibung bis 2030 in zwei Szenarien (keine Prognose).
* ``berechne_sensitivitaet``: Wie stark hängen die Ergebnisse an unseren Definitionen?
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from config import AFIR_KW_JE_BEV, AFIR_KW_JE_PHEV, HUB_MIN_LADEPUNKTE

RICHTWERT = 10
AFIR_GILT_AB = pd.Timestamp("2024-04-13")
AUSBLICK_JAHR = 2030


# --------------------------------------------------------------------------- #
# Formatierung
# --------------------------------------------------------------------------- #
def zahl(x: float, nachkomma: int = 0) -> str:
    """Deutsche Schreibweise: 12.083 bzw. 9,5. Ganze Zahlen ohne ',0'."""
    if x is None or pd.isna(x):
        return "–"
    s = f"{x:,.{nachkomma}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")
    return s.removesuffix(",0") if nachkomma == 1 else s


def aufzaehlung(namen: list[str], max_namen: int = 5) -> str:
    """['A', 'B', 'C'] -> 'A, B und C'; lange Listen werden gekürzt ('A, B, C und 4 weitere')."""
    namen = [n.replace(", ", "/") for n in namen]  # "Westend, Bleichstraße" -> "Westend/Bleichstraße"
    if len(namen) > max_namen:
        rest = len(namen) - (max_namen - 1)
        namen = namen[: max_namen - 1] + [f"{rest} weitere"]
    if not namen:
        return ""
    if len(namen) == 1:
        return namen[0]
    return ", ".join(namen[:-1]) + " und " + namen[-1]


def spearman(a: pd.Series, b: pd.Series) -> float:
    sub = pd.concat([a, b], axis=1).dropna()
    if len(sub) < 5:
        return np.nan
    return float(sub.iloc[:, 0].rank().corr(sub.iloc[:, 1].rank()))


def staerke(rho: float) -> str:
    r = abs(rho)
    return "starker" if r >= 0.5 else "mittlerer" if r >= 0.3 else "schwacher"


# --------------------------------------------------------------------------- #
# Abschnittstexte
# --------------------------------------------------------------------------- #
def berechne_abschnitte(k: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile je Stichtag mit Kennzahl, Beschriftung und Text für jeden Abschnitt."""
    erster = g.sort_values("datum").iloc[0]
    zeilen = []
    for _, st in g.sort_values("datum").iterrows():
        d = k[(k.stichtag == st.stichtag) & (k.ortsbezirk_id != "99")].copy()
        z: dict = {"stichtag": st.stichtag, "datum": st.datum}

        # B · Wo fehlen Ladepunkte?
        ohne = d[d.status == "keine"].sort_values("e_fahrzeuge", ascending=False)
        mit = d[d.status != "keine"].sort_values("e_fz_je_ladepunkt_ohne_hub", ascending=False)
        schlecht = [f"{r.ortsbezirk_name} ({zahl(r.e_fz_je_ladepunkt_ohne_hub, 1)})" for r in mit.head(3).itertuples()]
        gut = mit.tail(3).iloc[::-1]
        z["b_zahl"] = f"{int(st.ortsbezirke_nachholbedarf)} von 26"
        z["b_label"] = "Ortsbezirken haben Nachholbedarf"
        teile = []
        if len(ohne):
            teile.append(f"Ohne einen einzigen öffentlichen Ladepunkt: {aufzaehlung(ohne.ortsbezirk_name.tolist())}.")
        teile.append(f"Am knappsten ist es in {aufzaehlung(schlecht)}.")
        teile.append(f"Am besten versorgt sind {aufzaehlung(gut.ortsbezirk_name.tolist())} "
                     f"mit höchstens {zahl(gut.e_fz_je_ladepunkt_ohne_hub.max(), 1)} E-Fahrzeugen je Ladepunkt.")
        z["b_text"] = " ".join(teile)

        # AFIR · Reicht die Leistung?
        z["afir_zahl"] = f"{zahl(st.anteil_dc_leistung_pct)} %"
        z["afir_label"] = (f"der Ladeleistung liefern Schnelllader, mit nur {zahl(st.anteil_dc_ladepunkte_pct)} % "
                           "der Ladepunkte")
        teile = [f"Stadtweit ist die AFIR-Vorgabe zu {zahl(st.afir_erfuellung_pct)} % erfüllt"
                 + (" (sie gilt erst seit April 2024)." if st.datum < AFIR_GILT_AB else ".")]
        kontrast = d[(d.status.isin(["nachholbedarf", "keine"])) & (d.afir_erfuellung_ohne_hub_pct >= 100)]
        if len(kontrast):
            teile.append(f"Deshalb erfüllen {aufzaehlung(kontrast.ortsbezirk_name.tolist())} die Vorgabe, "
                         "obwohl dort über 20 E-Fahrzeuge auf einen Ladepunkt kommen: wenige, aber starke Ladepunkte.")
        beide = d[(d.status.isin(["nachholbedarf", "keine"])) & (d.afir_erfuellung_ohne_hub_pct < 50)]
        if len(beide):
            teile.append(f"Bei beiden Maßen hinten liegen {aufzaehlung(beide.ortsbezirk_name.tolist())}.")
        z["afir_text"] = " ".join(teile)

        # C · Woran liegt das?
        rho_efh = spearman(d.e_fz_je_ladepunkt_ohne_hub, d.anteil_ein_zweifamilienhaus_pct)
        rho_dichte = spearman(d.e_fz_je_ladepunkt_ohne_hub, d.einwohner_je_km2)
        n = int(d.e_fz_je_ladepunkt_ohne_hub.notna().sum())
        z["c_zahl"] = f"ρ = {zahl(rho_efh, 2)}"
        z["c_label"] = "Rangkorrelation: Anteil Ein-/Zweifamilienhäuser und E-Fahrzeuge je Ladepunkt"
        richtung = "mehr" if rho_efh > 0 else "weniger"
        z["c_text"] = (f"Je mehr Ein- und Zweifamilienhäuser ein Ortsbezirk hat, desto {richtung} E-Fahrzeuge kommen auf "
                       f"einen öffentlichen Ladepunkt ({staerke(rho_efh)} Zusammenhang). Je dichter besiedelt, desto "
                       f"{'besser' if rho_dichte < 0 else 'schlechter'} die Versorgung (ρ = {zahl(rho_dichte, 2)}). "
                       "Naheliegend ist, dass in Einfamilienhaus-Gebieten mehr an der eigenen Wallbox geladen wird. "
                       f"Berechnet über {n} Ortsbezirke mit Ladepunkt: ein Zusammenhang, kein Beweis für eine Ursache.")

        # D · Entwicklung
        f_efz = st.e_fahrzeuge / erster.e_fahrzeuge
        f_lp = st.ladepunkte / erster.ladepunkte
        f_kw = st.ladeleistung_kw / erster.ladeleistung_kw
        if st.datum == erster.datum:
            z["d_zahl"], z["d_label"] = zahl(st.e_fahrzeuge), "E-Fahrzeuge zum Start der Zeitreihe"
            z["d_text"] = "Das ist der erste Stichtag. Wähle oben einen späteren, um die Entwicklung zu sehen."
        else:
            z["d_zahl"] = f"×{zahl(f_efz, 1)}"
            z["d_label"] = f"so viele E-Fahrzeuge wie am {erster.datum:%d.%m.%Y}"
            z["d_text"] = (f"Im selben Zeitraum wuchs die Zahl öffentlicher Ladepunkte auf das {zahl(f_lp, 1)}-Fache, "
                           f"die Ladeleistung auf das {zahl(f_kw, 1)}-Fache. Der E-Anteil am Kfz-Bestand liegt jetzt bei "
                           f"{zahl(st.e_anteil_pct, 1)} %.")
        zeilen.append(z)
    return pd.DataFrame(zeilen)


# --------------------------------------------------------------------------- #
# Ausblick 2030
# --------------------------------------------------------------------------- #
def jahreswachstum(start: float, ende: float, jahre: float) -> float:
    """Durchschnittliches jährliches Wachstum (z. B. 0,33 für +33 % pro Jahr)."""
    if start <= 0 or jahre <= 0:
        return 0.0
    return (ende / start) ** (1 / jahre) - 1


def berechne_ausblick(k: pd.DataFrame, g: pd.DataFrame, ziel_jahr: int = AUSBLICK_JAHR) -> pd.DataFrame:
    """Fortschreibung des E-Bestands bis ziel_jahr in zwei Szenarien und daraus die AFIR-Lücke je Ortsbezirk.

    Grundlage ist das Wachstum der Gesamtstadt zwischen den letzten beiden Jahresenden im Abstand von zwei
    Jahren, getrennt nach BEV und PHEV. Szenario 'Trend' schreibt es fort, Szenario 'halbes Tempo' halbiert es.
    Je Ortsbezirk wird dasselbe Wachstum angesetzt (kleinräumige Raten wären bei kleinen Zahlen zu unruhig).
    Die heutige Ladeleistung (ohne Ladehubs) bleibt unverändert: Die Lücke zeigt, was bis dahin dazukommen muss.
    """
    jahresenden = g[g.datum.dt.month == 12].sort_values("datum")
    # zwei Jahre Abstand, bei kürzerer Reihe das erste verfügbare Jahresende
    jetzt, vorher = jahresenden.iloc[-1], jahresenden.iloc[max(0, len(jahresenden) - 3)]
    spanne = (jetzt.datum - vorher.datum).days / 365.25
    w_bev = jahreswachstum(vorher.bev, jetzt.bev, spanne)
    w_phev = jahreswachstum(vorher.phev, jetzt.phev, spanne)
    jahre = ziel_jahr - jetzt.datum.year

    d = k[(k.stichtag == jetzt.stichtag) & (k.ortsbezirk_id != "99")].copy()
    out = d[["ortsbezirk_id", "ortsbezirk_name", "bev", "phev", "ladeleistung_kw_ohne_hub", "ladepunkte_ohne_hub"]].copy()
    for name, faktor in (("trend", 1.0), ("halb", 0.5)):
        bev = out.bev * (1 + faktor * w_bev) ** jahre
        phev = out.phev * (1 + faktor * w_phev) ** jahre
        soll = AFIR_KW_JE_BEV * bev + AFIR_KW_JE_PHEV * phev
        out[f"e_fz_{name}"] = (bev + phev).round(0)
        out[f"afir_soll_kw_{name}"] = soll.round(0)
        out[f"luecke_kw_{name}"] = np.maximum(0, soll - out.ladeleistung_kw_ohne_hub).round(0)
    max_luecke = out.luecke_kw_trend.max() or 1
    out["balken_trend_pct"] = (100 * out.luecke_kw_trend / max_luecke).round(1)
    out["balken_halb_pct"] = (100 * out.luecke_kw_halb / max_luecke).round(1)
    out["luecke_trend_text"] = out.luecke_kw_trend.map(lambda x: "gedeckt" if x == 0 else f"{zahl(x)} kW")
    out["luecke_halb_text"] = out.luecke_kw_halb.map(lambda x: "gedeckt" if x == 0 else f"{zahl(x)} kW")

    # Kopfwerte der Gesamtstadt (in jeder Zeile, damit die Vorlage sie ohne Rechnen lesen kann)
    soll_trend_stadt = AFIR_KW_JE_BEV * jetzt.bev * (1 + w_bev) ** jahre + AFIR_KW_JE_PHEV * jetzt.phev * (1 + w_phev) ** jahre
    out["basis_text"] = f"{vorher.datum:%m/%Y} bis {jetzt.datum:%m/%Y}"
    out["wachstum_bev_text"] = f"{'+' if w_bev >= 0 else '−'}{zahl(abs(100 * w_bev))} %"
    out["wachstum_phev_text"] = f"{'+' if w_phev >= 0 else '−'}{zahl(abs(100 * w_phev))} %"
    out["ziel_jahr"] = ziel_jahr
    out["e_fz_trend_stadt"] = zahl(out.e_fz_trend.sum())
    out["e_fz_halb_stadt"] = zahl(out.e_fz_halb.sum())
    out["stadt_soll_trend_text"] = zahl(soll_trend_stadt)
    out["stadt_ist_text"] = zahl(jetzt.ladeleistung_kw_ohne_hub)  # gleiche Basis wie die Lücken: ohne Ladehubs
    out["n_luecke_trend"] = int((out.luecke_kw_trend > 0).sum())
    out["n_luecke_halb"] = int((out.luecke_kw_halb > 0).sum())
    return out.sort_values("luecke_kw_trend", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Sensitivität
# --------------------------------------------------------------------------- #
def _kennzahlen_variante(d: pd.DataFrame, alle: pd.DataFrame, lp_aktiv: pd.DataFrame, e_spalten: list[str],
                         hub_ab: float) -> dict:
    """Kernergebnisse für eine Definition von E-Fahrzeug und Ladehub (ein Stichtag)."""
    efz = d[e_spalten].sum(axis=1)
    # Standortgröße zum Stichtag (nicht heutiger Bestand), wie in der Datenstrecke
    ort_lp = lp_aktiv.groupby(["breitengrad", "laengengrad", "adresse"])["ladepunkte"].transform("sum")
    lp_aktiv = lp_aktiv.assign(standort_ladepunkte=ort_lp)
    lp_oh = lp_aktiv[lp_aktiv.standort_ladepunkte < hub_ab].groupby("ortsbezirk_id")["ladepunkte"].sum()
    lp_oh = d.ortsbezirk_id.map(lp_oh).fillna(0)
    ratio = efz / lp_oh.replace(0, np.nan)
    schlecht = (ratio > 20) | (lp_oh == 0)
    efz_stadt = alle[e_spalten].sum(axis=1).sum()
    soll = AFIR_KW_JE_BEV * alle.bev.sum() + (AFIR_KW_JE_PHEV * alle.phev.sum() if "phev" in e_spalten else 0)
    top5 = ratio.fillna(np.inf).sort_values(ascending=False).head(5).index
    return {
        "e_fz_je_lp_stadt": round(efz_stadt / lp_aktiv.ladepunkte.sum(), 1),
        "e_fz_je_lp_ohne_hub_stadt": round(efz_stadt / lp_aktiv[lp_aktiv.standort_ladepunkte < hub_ab].ladepunkte.sum(), 1),
        "n_nachholbedarf": int(schlecht.sum()),
        # wie die Kennzahl daneben ohne Ladehubs, damit die Hub-Grenze in beiden Spalten wirkt
        "afir_pct_stadt": round(100 * lp_aktiv[lp_aktiv.standort_ladepunkte < hub_ab].nennleistung_kw.sum() / soll),
        "top5": set(d.loc[top5, "ortsbezirk_name"]),
    }


def berechne_sensitivitaet(k: pd.DataFrame, lp: pd.DataFrame) -> pd.DataFrame:
    """Kernergebnisse des letzten Stichtags unter abweichenden Definitionen."""
    letzt = k.datum.max()
    alle = k[k.datum == letzt]  # Summen der Gesamtstadt inkl. ID 99, wie im Kopfbereich
    d = alle[alle.ortsbezirk_id != "99"].reset_index(drop=True)
    lp_aktiv = lp[lp.inbetriebnahmedatum <= letzt]
    varianten = [
        ("Unsere Definition", "BEV + PHEV", ["bev", "phev"], HUB_MIN_LADEPUNKTE),
        ("Nur reine Elektroautos", "nur BEV", ["bev"], HUB_MIN_LADEPUNKTE),
        ("Ladehub erst ab 100 Ladepunkten", "BEV + PHEV", ["bev", "phev"], 100),
        ("Ladehub schon ab 20 Ladepunkten", "BEV + PHEV", ["bev", "phev"], 20),
        ("Kein Ladehub herausgerechnet", "BEV + PHEV", ["bev", "phev"], np.inf),
    ]
    basis = None
    zeilen = []
    for name, efz_def, spalten, hub in varianten:
        r = _kennzahlen_variante(d, alle, lp_aktiv, spalten, hub)
        basis = basis or r
        gleich = len(r["top5"] & basis["top5"])
        zeilen.append({
            "variante": name,
            "e_fahrzeug": efz_def,
            "ladehub": "keiner" if hub == np.inf else f"ab {hub} LP",
            "e_fz_je_lp_ohne_hub": zahl(r["e_fz_je_lp_ohne_hub_stadt"], 1),
            "n_nachholbedarf": f"{r['n_nachholbedarf']} von 26",
            "afir": f"{zahl(r['afir_pct_stadt'])} %",
            "top5_gleich": f"{gleich} von 5",
            "ist_basis": name == "Unsere Definition",
        })
    out = pd.DataFrame(zeilen)
    out["lesart"] = sensitivitaet_lesart(out)
    return out


def verlauf_html(g: pd.DataFrame) -> pd.Series:
    """Mini-Säulen für den Kopfbereich: E-Fahrzeuge je Ladepunkt an allen Stichtagen bis zum jeweiligen.

    Als fertiges HTML, weil die Handlebars-Vorlage in Superset nicht rechnen kann. Der aktuelle Stichtag ist dunkel.
    """
    g = g.sort_values("datum")
    maxwert = g.e_fz_je_ladepunkt.max()
    werte = []
    for i in range(len(g)):
        saeulen = []
        for j in range(len(g)):
            v, dt = g.e_fz_je_ladepunkt.iloc[j], g.datum.iloc[j]
            klasse = "c" if j == i else ("p" if j < i else "f")
            hoehe = round(100 * v / maxwert) if j <= i else 0
            saeulen.append(f'<span class="{klasse}" style="height: {hoehe}%" title="{dt:%m/%Y}: {zahl(v, 1)}"></span>')
        werte.append("".join(saeulen))
    return pd.Series(werte, index=g.index)


def korrelationsmatrix(zus: pd.DataFrame) -> pd.DataFrame:
    """Rangkorrelationen als Matrix (Zeile = Strukturmerkmal, Spalte = Kennzahl) mit deutscher Schreibweise.

    Die Klasse je Zelle (pos/neg + Stärke 1–3) steuert die Hintergrundfarbe im Dashboard.
    """
    spalten = {"E-Fahrzeuge je Ladepunkt (ohne Hubs)": "versorgung", "Ladepunkte je 10.000 Einwohner": "lp_ew",
               "E-Fahrzeuge je 1.000 Einwohner": "efz_ew"}
    zeilen = []
    for merkmal, teil in zus.groupby("merkmal", sort=False):
        z = {"merkmal": merkmal, "stichtag": f"{pd.Timestamp(teil.stichtag.iloc[0]):%d.%m.%Y}", "n": int(teil.n_ortsbezirke.max())}
        for _, r in teil.iterrows():
            key = spalten[r.kennzahl]
            rho = r.spearman_rho
            stufe = 3 if abs(rho) >= 0.5 else 2 if abs(rho) >= 0.3 else 1
            z[f"{key}_text"] = zahl(rho, 2)
            z[f"{key}_klasse"] = f"{'pos' if rho > 0 else 'neg'}{stufe}"
        zeilen.append(z)
    return pd.DataFrame(zeilen)


def sensitivitaet_lesart(s: pd.DataFrame) -> str:
    """Ein Satz zur Sensitivität, aus den Ergebnissen abgeleitet."""
    basis = s[s.ist_basis].iloc[0]
    nur_bev = s[s.variante == "Nur reine Elektroautos"].iloc[0]
    hub = s[s.variante.str.startswith("Ladehub")]
    n_basis, n_bev = int(basis.n_nachholbedarf.split()[0]), int(nur_bev.n_nachholbedarf.split()[0])
    top_bev = int(nur_bev.top5_gleich.split()[0])
    teile = []
    if n_bev < n_basis:
        teile.append(f"Wer nur reine Elektroautos zählt, sieht {n_bev} statt {n_basis} Ortsbezirke mit Nachholbedarf.")
    else:
        teile.append(f"Auch wer nur reine Elektroautos zählt, sieht {n_bev} Ortsbezirke mit Nachholbedarf.")
    teile.append(f"Von den fünf am schlechtesten versorgten bleiben dabei {top_bev} gleich.")
    if (hub.n_nachholbedarf == basis.n_nachholbedarf).all() and (hub.top5_gleich == "5 von 5").all():
        werte = sorted(hub.e_fz_je_lp_ohne_hub.tolist() + [basis.e_fz_je_lp_ohne_hub], key=lambda x: float(x.replace(",", ".")))
        teile.append(f"Die Grenze für Ladehubs (20 oder 100 statt 50 Ladepunkte) verschiebt die Kennzahl der Gesamtstadt "
                     f"zwischen {werte[0]} und {werte[-1]}. Die Zahl der Ortsbezirke mit Nachholbedarf ({n_basis}) und "
                     f"die fünf am schlechtesten versorgten bleiben gleich.")
    else:
        teile.append("Die Grenze für Ladehubs verschiebt die Rangfolge, das Ergebnis hängt also an dieser Festlegung.")
    return " ".join(teile)
