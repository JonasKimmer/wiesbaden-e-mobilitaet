import os, tempfile, unittest, io
from pathlib import Path
from build import BASE


class Integration(unittest.TestCase):
    def test_stack(self):
        if __name__ != "__main__":
            self.skipTest("Run python test_pipeline.py for isolated database")
        import portal

        client = portal.app.test_client()
        data = client.get("/api").get_json()["rows"]
        self.assertEqual(len(data), 130)
        self.assertEqual(
            [
                sum(r[k] for r in data if r["jahr"] == 2025)
                for k in (
                    "bev",
                    "ladepunkte",
                    "wohnnah",
                    "ohne_bahn",
                    "ohne_zentrum",
                    "gefiltert",
                )
            ],
            [7338, 1266, 731, 675, 673, 651],
        )
        self.assertEqual(sum(r["einwohner"] is not None for r in data), 26)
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
    with tempfile.TemporaryDirectory() as tmp:
        import build

        build.ROOT = Path(tmp)
        os.environ["IMPORT_PASSWORD"] = "testing"
        unittest.main()
