"""Gegenproben: die Ergebnisse der Datenstrecke unabhängig direkt aus den Rohdaten nachrechnen.

Setzt einen Lauf von pipeline/build.py voraus (data/processed/ muss existieren).
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"

if not (OUT / "kennzahlen_ortsbezirk.csv").exists():
    pytest.skip("erst pipeline/build.py ausführen", allow_module_level=True)


@pytest.fixture(scope="module")
def roh():
    kfz = pd.read_csv(RAW / "kfz_bestand_antriebsart.csv", dtype={"ortsbezirk_id": str})
    lp = pd.read_csv(RAW / "ladeinfrastruktur_ladepunkte.csv", sep=";", encoding="utf-8-sig")
    lp["inbetriebnahmedatum"] = pd.to_datetime(lp["inbetriebnahmedatum"])
    return kfz, lp


@pytest.fixture(scope="module")
def stadt():
    g = pd.read_csv(OUT / "kennzahlen_gesamtstadt.csv")
    return g.set_index("stichtag")


@pytest.fixture(scope="module")
def ob():
    return pd.read_csv(OUT / "kennzahlen_ortsbezirk.csv", dtype={"ortsbezirk_id": str})


def test_e_fahrzeuge_gesamtstadt_wie_in_rohdaten(roh, stadt):
    kfz, _ = roh
    letzt = kfz[kfz.datum == kfz.datum.max()]
    efz = letzt[letzt.antriebsart.isin(["BEV", "PHEV"])].fahrzeuge.sum()
    assert stadt.loc[kfz.datum.max(), "e_fahrzeuge"] == efz


def test_ladepunkte_und_leistung_wie_in_rohdaten(roh, stadt):
    _, lp = roh
    for st in stadt.index:  # jeder Stichtag, auch künftige Jahrgänge
        aktiv = lp[lp.inbetriebnahmedatum <= st]
        assert stadt.loc[st, "ladepunkte"] == aktiv.ladepunkte.sum(), st
        assert stadt.loc[st, "ladeleistung_kw"] == round(aktiv.nennleistung_kw.sum()), st


def test_kernkennzahl_und_afir_aus_rohdaten(roh, stadt):
    """Kennzahl und AFIR-Erfüllung der Gesamtstadt direkt aus den Rohdaten nachrechnen."""
    kfz, lp = roh
    st = stadt.index.max()
    bestand = kfz[kfz.datum == st].groupby("antriebsart").fahrzeuge.sum()
    aktiv = lp[lp.inbetriebnahmedatum <= st]
    efz = bestand.get("BEV", 0) + bestand.get("PHEV", 0)
    s = stadt.loc[st]
    assert s.e_fz_je_ladepunkt == pytest.approx(efz / aktiv.ladepunkte.sum(), abs=0.05)
    soll = 1.3 * bestand.get("BEV", 0) + 0.8 * bestand.get("PHEV", 0)
    assert s.afir_erfuellung_pct == pytest.approx(100 * aktiv.nennleistung_kw.sum() / soll, abs=0.5)


def test_ladepunkte_ohne_hub_je_ortsbezirk_aus_rohdaten(roh, ob):
    """Unabhängige Nachrechnung: Orte (Koordinate) mit >= 50 Ladepunkten zum jeweiligen Stichtag herausnehmen."""
    _, lp = roh
    for st in sorted(ob.stichtag.unique()):
        aktiv = lp[lp.inbetriebnahmedatum <= st]
        ort = aktiv.groupby(["breitengrad", "laengengrad"]).ladepunkte.transform("sum")
        erwartet = aktiv[ort < 50].groupby(aktiv.ortsbezirk_id.astype(str).str.zfill(2)).ladepunkte.sum()
        ist = ob[ob.stichtag == st].set_index("ortsbezirk_id").ladepunkte_ohne_hub
        assert (ist == erwartet.reindex(ist.index).fillna(0)).all(), st


def test_26_ortsbezirke_plus_ohne_zuordnung_je_stichtag(ob):
    n = ob.groupby("stichtag").ortsbezirk_id.nunique()
    assert (n == 27).all()
    assert set(ob[ob.ortsbezirk_id == "99"].ortsbezirk_name) == {"Ohne Zuordnung"}


def test_ladepunkte_bestand_waechst_nie(stadt):
    # Inbetriebnahmedatum kann nur dazukommen; stillgelegte Ladepunkte fehlen im Datensatz
    assert stadt.sort_index().ladepunkte.is_monotonic_increasing


def test_ortsbezirk_ohne_ladepunkt_hat_keine_kennzahl(ob):
    ohne = ob[ob.ladepunkte_ohne_hub == 0]
    assert ohne.e_fz_je_ladepunkt_ohne_hub.isna().all()
    assert (ohne[ohne.e_fahrzeuge > 0].status == "keine").all()


def test_abschnittstexte_fuer_jeden_stichtag(stadt):
    a = pd.read_csv(OUT / "abschnitte.csv").set_index("stichtag")
    assert set(a.index) == set(stadt.index)
    assert not a[["b_text", "afir_text", "c_text", "d_text"]].isna().any().any()
    st = stadt.index.max()
    assert a.loc[st, "b_zahl"] == f"{stadt.loc[st, 'ortsbezirke_nachholbedarf']} von 26"


def test_nachholbedarf_zaehlt_nur_die_26_ortsbezirke(ob, stadt):
    """ID 99 (ohne Zuordnung) ist kein Ortsbezirk und darf nicht als Nachholbedarf zählen."""
    echt = ob[ob.ortsbezirk_id != "99"]
    erwartet = echt[echt.status.isin(["nachholbedarf", "keine"])].groupby("stichtag").size()
    assert (stadt.ortsbezirke_nachholbedarf == erwartet.reindex(stadt.index).fillna(0)).all()
    assert (stadt.ortsbezirke_nachholbedarf <= 26).all()


def test_bevoelkerung_ist_zum_stichtag_aktuell(ob):
    """31.12. nutzt den Dezember desselben Jahres, 30.06. den Dezember des Vorjahres – kein älterer Stand."""
    echt = ob[ob.ortsbezirk_id != "99"]
    jahr = echt.stichtag.str[:4].astype(int)
    erwartet = jahr.where(echt.stichtag.str[5:7] == "12", jahr - 1)
    assert (echt.einwohner_stand == erwartet).all()


def test_ausblick_trend_liegt_ueber_halbem_tempo():
    o = pd.read_csv(OUT / "ausblick_2030.csv")
    assert (o.e_fz_trend >= o.e_fz_halb).all()
    assert (o.luecke_kw_trend >= o.luecke_kw_halb).all()
    assert (o.luecke_kw_trend >= 0).all()


def test_jeder_ort_mit_mindestens_50_ladepunkten_ist_ladehub(roh):
    """Unabhängig von der Standortbezeichnung: jeder Ort (Koordinate) mit >= 50 Ladepunkten muss als
    Ladehub markiert sein. Regressionstest für die Tiefgarage Kurhaus, deren Wallboxen einzeln benannt sind."""
    _, lp = roh
    je_ort = lp.groupby(["breitengrad", "laengengrad"])["ladepunkte"].sum()
    grosse_orte = set(je_ort[je_ort >= 50].index)
    aus = pd.read_csv(OUT / "ladeeinrichtungen.csv")
    hub_orte = set(map(tuple, aus[aus.ist_ladehub][["lat", "lon"]].drop_duplicates().values))
    assert grosse_orte == hub_orte


def test_fehlende_ladepunkte_ohne_ladehubs():
    """Der Bedarf bis zum Richtwert wird wie die Versorgungsklassen ohne Ladehubs gerechnet."""
    import numpy as np
    k = pd.read_csv(OUT / "kennzahlen_ortsbezirk.csv")
    erwartet = np.maximum(0, np.ceil(k.e_fahrzeuge / 10) - k.ladepunkte_ohne_hub).astype(int)
    assert (k.ladepunkte_bedarf_richtwert == erwartet).all()
