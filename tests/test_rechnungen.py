"""Tests der Kernrechnungen mit kleinen, von Hand nachrechenbaren Beispieldaten."""

import pandas as pd
import pytest

from auswertung import aufzaehlung, jahreswachstum, spearman, zahl
from build import _versorgungsklasse, ladepunkte_zeitreihe
from config import AFIR_KW_JE_BEV, AFIR_KW_JE_PHEV


def ladepunkte(*zeilen):
    """zeilen: (ortsbezirk_id, inbetriebnahme, ladepunkte, kW, am_hub_ort, schnell)

    am_hub_ort=True legt die Einrichtung an einen gemeinsamen Ort (gleiche Koordinate und Adresse).
    Ob der Ort als Ladehub zählt, entscheidet die Datenstrecke je Stichtag (>= 50 Ladepunkte)."""
    df = pd.DataFrame(zeilen, columns=["ortsbezirk_id", "inbetriebnahmedatum", "ladepunkte", "nennleistung_kw",
                                       "am_hub_ort", "schnellladen"])
    df["inbetriebnahmedatum"] = pd.to_datetime(df["inbetriebnahmedatum"])
    df["breitengrad"] = [50.0 if h else 50.0 + 0.001 * (i + 1) for i, h in enumerate(df["am_hub_ort"])]
    df["laengengrad"] = 8.2
    df["adresse"] = ["Hubstraße 1" if h else f"Straße {i}" for i, h in enumerate(df["am_hub_ort"])]
    df["ladeeinrichtung_id"] = range(len(df))
    df["ladepunkte_dc"] = df["ladepunkte"].where(df["schnellladen"], 0)
    return df


def test_zeitreihe_zaehlt_nur_bis_zum_stichtag_in_betrieb_genommene():
    lp = ladepunkte(("01", "2022-03-01", 2, 22, False, False),
                    ("01", "2023-08-01", 1, 150, False, True))
    z = ladepunkte_zeitreihe(lp, [pd.Timestamp("2022-12-31"), pd.Timestamp("2023-12-31")])
    assert z.loc[z.datum == "2022-12-31", "ladepunkte"].item() == 2
    assert z.loc[z.datum == "2023-12-31", "ladepunkte"].item() == 3
    assert z.loc[z.datum == "2023-12-31", "ladeleistung_dc_kw"].item() == 150


def test_ladehub_wird_bei_ohne_hub_herausgerechnet():
    lp = ladepunkte(("05", "2022-01-01", 400, 4400, True, False),
                    ("05", "2022-01-01", 4, 88, False, False))
    z = ladepunkte_zeitreihe(lp, [pd.Timestamp("2022-12-31")]).iloc[0]
    assert z.ladepunkte == 404
    assert z.ladepunkte_ohne_hub == 4
    assert z.ladeleistung_kw_ohne_hub == 88


def test_ladehub_zaehlt_erst_ab_50_ladepunkten_zum_stichtag():
    # Ein Ort wächst 2023 von 30 auf 60 Ladepunkte: 2022 ist er noch kein Hub, 2023 schon
    lp = ladepunkte(("05", "2022-01-01", 30, 330, True, False),
                    ("05", "2023-06-01", 30, 330, True, False))
    z = ladepunkte_zeitreihe(lp, [pd.Timestamp("2022-12-31"), pd.Timestamp("2023-12-31")]).set_index("datum")
    assert z.loc["2022-12-31", "ladepunkte_ohne_hub"] == 30
    assert pd.isna(z.loc["2023-12-31", "ladepunkte_ohne_hub"]) or z.loc["2023-12-31", "ladepunkte_ohne_hub"] == 0


@pytest.mark.parametrize("efz, lp_oh, ratio, erwartet", [
    (100, 10, 10.0, "1 · gut (≤ 10)"),          # genau auf dem Richtwert zählt noch als gut
    (150, 10, 15.0, "2 · angespannt (10–20)"),
    (210, 10, 21.0, "3 · Nachholbedarf (> 20)"),
    (50, 0, None, "4 · keine öffentl. Ladepunkte"),
    (0, 0, None, "keine E-Fahrzeuge"),
])
def test_versorgungsklassen_grenzen(efz, lp_oh, ratio, erwartet):
    row = {"e_fahrzeuge": efz, "ladepunkte_ohne_hub": lp_oh, "e_fz_je_ladepunkt_ohne_hub": ratio}
    assert _versorgungsklasse(row) == erwartet


def test_afir_vorgabe_entspricht_verordnung():
    # VO (EU) 2023/1804 Art. 3 Abs. 1: 1,3 kW je BEV, 0,8 kW je PHEV
    assert (AFIR_KW_JE_BEV, AFIR_KW_JE_PHEV) == (1.3, 0.8)


def test_jahreswachstum():
    assert jahreswachstum(100, 121, 2) == pytest.approx(0.10)
    assert jahreswachstum(0, 50, 2) == 0.0


def test_spearman_misst_rangfolge_nicht_abstand():
    a = pd.Series([1, 2, 3, 4, 5])
    assert spearman(a, a ** 3) == pytest.approx(1.0)
    assert spearman(a, -a) == pytest.approx(-1.0)


def test_deutsche_formatierung():
    assert zahl(12083) == "12.083"
    assert zahl(9.5, 1) == "9,5"
    assert zahl(7.0, 1) == "7"
    assert zahl(-0.66, 2) == "−0,66"
    assert aufzaehlung(["A"]) == "A"
    assert aufzaehlung(["A", "B", "C"]) == "A, B und C"
    assert aufzaehlung(list("ABCDEFG")) == "A, B, C, D und 3 weitere"
