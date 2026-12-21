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
    aktiv = lp[lp.inbetriebnahmedatum <= "2025-12-31"]
    assert stadt.loc["2025-12-31", "ladepunkte"] == aktiv.ladepunkte.sum()
    assert stadt.loc["2025-12-31", "ladeleistung_kw"] == round(aktiv.nennleistung_kw.sum())


def test_kernkennzahl_und_afir_gesamtstadt(stadt):
    s = stadt.loc["2025-12-31"]
    assert s.e_fz_je_ladepunkt == pytest.approx(s.e_fahrzeuge / s.ladepunkte, abs=0.05)
    assert s.afir_erfuellung_pct == pytest.approx(100 * s.ladeleistung_kw / (1.3 * s.bev + 0.8 * s.phev), abs=0.5)


def test_summe_der_ortsbezirke_ergibt_gesamtstadt(ob, stadt):
    for col in ["e_fahrzeuge", "ladepunkte", "ladepunkte_ohne_hub"]:
        summe = ob.groupby("stichtag")[col].sum()
        assert (summe == stadt[col]).all(), col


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
    assert a.loc["2025-12-31", "b_zahl"] == f"{stadt.loc['2025-12-31', 'ortsbezirke_nachholbedarf']} von 26"


def test_ausblick_trend_liegt_ueber_halbem_tempo():
    o = pd.read_csv(OUT / "ausblick_2030.csv")
    assert (o.e_fz_trend >= o.e_fz_halb).all()
    assert (o.luecke_kw_trend >= o.luecke_kw_halb).all()
    assert (o.luecke_kw_trend >= 0).all()
