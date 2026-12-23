"""Tests für Berechnung, Schnittstelle und CSV-Import: python test_pipeline.py"""

import io, os, shutil, tempfile, unittest
from pathlib import Path

import pandas as pd

import build as pipeline
from build import BASE, SOURCES

TMP = Path(tempfile.mkdtemp())
pipeline.ROOT = TMP / "portal"
os.environ["IMPORT_PASSWORD"] = "testing"


def tables(src=BASE):
    return pipeline.calculate({k: pipeline.read(k, src / p.name) for k, p in SOURCES.items()})


class Berechnung(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tables()
        cls.m = cls.t["monitor"]
        cls.y25 = cls.m[cls.m.jahr == 2025].set_index("bezirk")

    def test_jeder_bezirk_in_jedem_jahr_genau_einmal(self):
        self.assertTrue((self.m.groupby("jahr").size() == 26).all())
        self.assertFalse(self.m.duplicated(["ortsbezirk_id", "jahr"]).any())

    def test_summen_2025(self):
        s = self.y25
        self.assertEqual((s.bev.sum(), s.phev.sum(), s.efz.sum()), (7338, 4731, 12069))
        self.assertEqual((s.ladepunkte.sum(), s.ladepunkte_ohne_hub.sum()), (1266, 784))
        self.assertEqual(
            [s[c].sum() for c in ("wohnnah", "ohne_bahn", "ohne_zentrum", "gefiltert", "gefiltert_ohne_hub")],
            [1153, 1097, 1095, 1073, 591],
        )
        self.assertAlmostEqual(s.efz.sum() / s.gefiltert_ohne_hub.sum(), 20.42, 2)
        self.assertEqual((s.efz > 20 * s.gefiltert_ohne_hub).sum(), 15)

    def test_ladehubs_sind_genau_die_adressen_ab_50_punkten(self):
        s = self.t["standorte"]
        gross = s.groupby(["strasse", "hausnummer"]).ladepunkte.sum()
        hubs = s[s.hub_ab.notna()].groupby(["strasse", "hausnummer"]).ladepunkte.sum()
        self.assertEqual(gross[gross >= 50].to_dict(), hubs.to_dict())
        self.assertEqual(sorted(hubs), [60, 422])

    def test_ladehub_zaehlt_erst_ab_dem_jahr_seiner_eroeffnung(self):
        nordost = self.m[self.m.bezirk == "Nordost"].set_index("jahr").ladepunkte_hub
        self.assertEqual((nordost[2024], nordost[2025]), (0, 60))

    def test_parkhaus_liegt_in_wohnortnaehe(self):
        s = self.t["standorte"]
        park = s[s.sammelkoordinate]
        self.assertEqual(park.ladepunkte.sum(), 422)
        self.assertTrue(park.wohn.all() and not park.bahn.any() and not park.zentrum.any())

    def test_klassen_folgen_den_grenzen(self):
        for r in self.m.itertuples():
            q = r.quote_efz_ohne_hub
            soll = "gut" if q <= 10 else "angespannt" if q <= 20 else "Nachholbedarf"
            self.assertEqual(r.klasse, soll, (r.bezirk, r.jahr))
        self.assertEqual(
            self.y25.klasse.value_counts().to_dict(),
            {"Nachholbedarf": 12, "angespannt": 8, "gut": 6},
        )

    def test_afir_von_hand_nachgerechnet(self):
        r = self.y25.loc["Mitte"]
        self.assertAlmostEqual(r.afir_soll_kw, 1.3 * r.bev + 0.8 * r.phev)
        self.assertAlmostEqual(r.afir_ohne_hub_pct, 100 * r.leistung_kw_ohne_hub / r.afir_soll_kw)

    def test_neuer_jahrgang_ohne_codeaenderung(self):
        """2026 als Kopie von 2025 einspielen: 26 Zeilen mehr, die alten Jahre bleiben gleich."""
        src = TMP / "jahr2026"
        shutil.copytree(BASE, src)
        datei = src / SOURCES["kfz_bestand"].name
        a = pd.read_csv(datei, dtype=str)
        neu = a[a.datum == "2025-12-31"].assign(datum="2026-12-31")
        pd.concat([a, neu]).to_csv(datei, index=False)
        m = tables(src)["monitor"]
        self.assertEqual(sorted(m.jahr.unique())[-1], 2026)
        self.assertEqual(len(m), len(self.m) + 26)
        alt = m[m.jahr < 2026].reset_index(drop=True)
        vorher = self.m.sort_values(["jahr", "ortsbezirk_id"]).reset_index(drop=True)
        alt = alt.sort_values(["jahr", "ortsbezirk_id"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(alt, vorher, check_dtype=False)

    def test_fehlerhafte_daten_werden_abgelehnt(self):
        raw = {k: pipeline.read(k, BASE / p.name) for k, p in SOURCES.items()}
        raw["ladeinfrastruktur"].loc[0, "ladepunkte_ac"] += 1
        with self.assertRaises(ValueError):
            pipeline.calculate(raw)

    def test_fehlende_phev_und_unendliche_leistung_werden_abgelehnt(self):
        raw = {k: pipeline.read(k, BASE / p.name) for k, p in SOURCES.items()}
        a = raw["kfz_bestand"]
        ohne = a[~((a.antriebsart == "PHEV") & (a.datum == "2025-12-31"))]
        with self.assertRaisesRegex(ValueError, "PHEV"):
            pipeline.calculate({**raw, "kfz_bestand": ohne.copy()})
        l = raw["ladeinfrastruktur"].copy()
        l["nennleistung_kw"] = float("inf")
        with self.assertRaisesRegex(ValueError, "Nennleistung"):
            pipeline.calculate({**raw, "ladeinfrastruktur": l})


class Portal(unittest.TestCase):
    def test_alte_datenbank_wird_erkannt(self):
        import sqlite3
        import portal

        original = portal.db
        self.assertFalse(portal.veraltet())
        portal.db = TMP / "alt.db"
        try:
            with sqlite3.connect(portal.db) as con:
                con.execute("create table monitor(jahr, bev)")
                con.execute("create table standorte(start)")
            self.assertTrue(portal.veraltet())
        finally:
            portal.db = original

    def test_api_und_import(self):
        import portal

        client = portal.app.test_client()
        data = client.get("/api").get_json()
        jahre = {r["jahr"] for r in data["rows"]}
        self.assertEqual(len(data["rows"]), 26 * len(jahre))
        punkte = sum(
            s["ladepunkte"]
            for s in data["sites"]
            if s["start"] <= 2025 and s["ortsbezirk_id"] != "99"
        )
        self.assertEqual(punkte, 1266)
        self.assertEqual(client.post("/import").status_code, 403)
        header = {"X-Import-Key": "testing"}
        file = BASE / "bevoelkerung.csv"

        def stage(content):
            return client.post(
                "/import",
                headers=header,
                data={"csv": (io.BytesIO(content), file.name)},
            )

        self.assertEqual(stage(b"invalid").status_code, 400)
        self.assertEqual(
            stage(file.read_bytes() + file.read_bytes().splitlines()[1]).status_code,
            400,
        )
        preview = stage(file.read_bytes().replace(b"22949", b"22950"))
        self.assertEqual(preview.status_code, 200)
        self.assertIn("bevoelkerung: 0 neu, 1 geändert", preview.get_json()["message"])

        def read():
            with portal.connect() as db:
                return db.execute(
                    "select einwohner from monitor where jahr=2024 and bezirk='Mitte'"
                ).fetchone()[0]

        self.assertEqual(read(), 22949)
        self.assertEqual(
            client.post(
                "/import", headers=header, data={"token": preview.get_json()["token"]}
            ).status_code,
            200,
        )
        self.assertEqual(read(), 22950)


if __name__ == "__main__":
    try:
        unittest.main(exit=False)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
