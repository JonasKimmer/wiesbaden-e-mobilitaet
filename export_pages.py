"""Export public dashboard data from the local portal for GitHub Pages."""
import csv
import json
import os
import re
import shutil
from pathlib import Path
from urllib.request import urlopen

out = Path("docs")
out.mkdir(exist_ok=True)
(out / ".nojekyll").touch()
with urlopen(f"http://127.0.0.1:{os.getenv('PORTAL_PORT', '3000')}/api", timeout=15) as response:
    source = json.load(response)
data = {key: source[key] for key in ("rows", "sites", "places")}
# Einige Betreiber sind Privatpersonen, deshalb kommt das Feld nicht in den Export.
for site in data["sites"]:
    site.pop("betreiber", None)
data.update(files=[], link="https://github.com/oussamamab1/Elektromobilit-t-in-Wiesbaden")
(out / "data.json").write_text(json.dumps(data, ensure_ascii=False))
html = re.sub(r"<button>CSV-Import</button\s*>", "", Path("index.html").read_text())
(out / "index.html").write_text(html.replace(' data-api="/api"', "").replace("/static/", "static/").replace(">Superset<", ">GitHub<"))
shutil.copytree(
    "static",
    out / "static",
    dirs_exist_ok=True,
    ignore=shutil.ignore_patterns("legacy.html"),
)
script = out / "static/app.js"
js = script.read_text().replace('"/api"', '"data.json"').replace('"/static/', '"static/')
for name in ("monitor", "standorte", "korrelationen"):
    with open(f"runtime/{name}.csv", newline="") as src, open(out / f"{name}.csv", "w", newline="") as ziel:
        zeilen = csv.DictReader(src)
        felder = [f for f in zeilen.fieldnames if f != "betreiber"]
        w = csv.DictWriter(ziel, felder, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(zeilen)
    js = js.replace(f'href="/csv/{name}"', f'href="{name}.csv" download')
script.write_text(js)
