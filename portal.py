import os, secrets, sqlite3, shutil, threading, json, time
from flask import Flask, request, send_file, jsonify, abort
from build import BASE, ROOT, SOURCES, UPLOAD, build, check, pd
from pathlib import Path
from contextlib import closing

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
lock = threading.Lock()
db = ROOT / "monitor.db"


def veraltet():
    """Fehlt die Datenbank oder stammt sie aus einer Fassung ohne Ladehubs und PHEV?"""
    if not db.exists():
        return True
    with closing(sqlite3.connect(db)) as con:
        spalten = {
            z[1]
            for t in ("monitor", "standorte")
            for z in con.execute(f"pragma table_info({t})")
        }
    return not {"hub_ab", "phev", "klasse", "fehlende_lp"} <= spalten


if veraltet():
    # Freigegebene Importe liegen in current und bleiben dabei erhalten.
    build(ROOT / "current" if (ROOT / "current").exists() else BASE, ROOT)


def connect():
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


@app.get("/")
def home():
    return send_file(Path("index.html"))


@app.get("/api")
def api():
    with closing(connect()) as con:
        con.row_factory = sqlite3.Row

        def get(sql):
            return [dict(r) for r in con.execute(sql)]

        from places import places
        sites = get(
                "select ortsbezirk_id,start,laengengrad,breitengrad,strasse,hausnummer,betreiber,ladepunkte,ladepunkte_ac,ladepunkte_dc,wohn,bahn,zentrum,buero,markt,parkraum,hub_ab,nennleistung_kw from standorte"
        )
        return jsonify(rows=get("select * from monitor order by jahr,bezirk"),
            sites=sites, places=places(sites),
            files=[SOURCES[k].name for k in UPLOAD],
            link=os.getenv(
                "SUPERSET_URL", "http://localhost:8088/superset/dashboard/wiesbaden/"
            ),
        )


@app.get("/csv/<name>")
def csv(name):
    if name in ["monitor", "korrelationen", "standorte"]:
        return send_file((ROOT / (name + ".csv")).resolve(), as_attachment=True)
    if name in [p.name for p in SOURCES.values()]:
        p = ROOT / "current" / name
        return send_file(
            (p if p.exists() else BASE / name).resolve(), as_attachment=True
        )
    abort(404)


@app.post("/import")
def upload():
    password = os.environ.get("IMPORT_PASSWORD", "")
    if not password or not secrets.compare_digest(
        request.headers.get("X-Import-Key", "").encode(), password.encode()
    ):
        abort(403)
    with lock:
        try:
            token = request.form.get("token", "")
            stage = ROOT / "preview"
            if token:
                check(
                    (stage / "token").exists()
                    and secrets.compare_digest(token, (stage / "token").read_text()),
                    "Vorschau abgelaufen. Bitte erneut prüfen.",
                )
                check(
                    time.time() - (stage / "token").stat().st_mtime < 1800,
                    "Vorschau ist älter als 30 Minuten.",
                )
                archive = ROOT / "history" / str(time.time_ns())
                archive.mkdir(parents=True)
                if (ROOT / "current").exists():
                    shutil.copytree(ROOT / "current", archive / "current")
                shutil.copy2(db, archive / db.name)
                shutil.copytree(stage / "data", ROOT / "current", dirs_exist_ok=True)
                for f in [
                    "monitor.csv",
                    "standorte.csv",
                    "korrelationen.csv",
                    "monitor.db",
                ]:
                    os.replace(stage / f, ROOT / f)
                shutil.rmtree(stage)
                return jsonify(message="Aktualisiert")
            files = request.files.getlist("csv")
            check(
                files and len(files) == len({f.filename for f in files}),
                "Dateien fehlen oder sind doppelt.",
            )
            if stage.exists():
                shutil.rmtree(stage)
            folder = stage / "data"
            shutil.copytree(
                ROOT / "current" if (ROOT / "current").exists() else BASE, folder
            )
            for f in files:
                check(
                    f.filename in [SOURCES[k].name for k in UPLOAD],
                    "Dateiname muss der Vorlage entsprechen.",
                )
                f.save(folder / f.filename)
            new = build(folder, stage)
            with closing(connect()) as con:
                old = pd.read_sql("SELECT * FROM monitor", con)
                changes = []
                for key in UPLOAD:
                    fields = {
                        "ladeinfrastruktur": ["ladeeinrichtung_id"],
                        "bevoelkerung": ["ortsbezirk_id", "jahr"],
                        "wohnungs": ["ortsbezirk_id", "jahr"],
                    }.get(key, ["datum", "ortsbezirk_id", "antriebsart"])
                    import build as pipeline

                    before = pd.read_sql("SELECT * FROM " + key, con)
                    after = pipeline.read(key, folder / SOURCES[key].name)
                    left = before.set_index(fields)
                    right = after.set_index(fields)
                    check(
                        set(before.set_index(fields).index)
                        <= set(after.set_index(fields).index),
                        key + ": Historische Schlüssel fehlen. Vollbestand hochladen.",
                    )
                    # SQLite stores booleans as integers. Compare values, treating empty pairs as equal.
                    common = right.reindex(left.index)
                    same = left.eq(common) | (left.isna() & common.isna())
                    changes.append(
                        f"{key}: {len(right) - len(left)} neu, {(~same.all(axis=1)).sum()} geändert"
                    )

            def summary(t):
                return (
                    t.groupby("jahr")[["bev", "phev", "ladepunkte", "wohnnah", "gefiltert"]]
                    .sum()
                    .astype(int)
                    .to_string()
                )

            token = secrets.token_hex(24)
            (stage / "token").write_text(token)
            return jsonify(
                token=token,
                message="\n".join(changes)
                + "\n\nBisher\n"
                + summary(old)
                + "\n\nNach Freigabe\n"
                + summary(new),
            )
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            return jsonify(message=str(e)[:400]), 400
