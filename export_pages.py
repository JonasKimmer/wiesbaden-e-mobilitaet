"""Export public dashboard data from the local portal for GitHub Pages."""
import json
import re
import shutil
from pathlib import Path
from urllib.request import urlopen

out = Path("docs")
out.mkdir(exist_ok=True)
(out / ".nojekyll").touch()
with urlopen("http://127.0.0.1:3000/api", timeout=15) as response:
    source = json.load(response)
data = {key: source[key] for key in ("rows", "sites", "places")}
data.update(files=[], link="https://github.com/oussamamab1/Elektromobilit-t-in-Wiesbaden")
(out / "data.json").write_text(json.dumps(data, ensure_ascii=False))
html = re.sub(r"<button>CSV-Import</button\s*>", "", Path("index.html").read_text())
(out / "index.html").write_text(html.replace(' data-api="/api"', "").replace("/static/", "static/").replace(">Superset<", ">GitHub<"))
shutil.copytree("static", out / "static", dirs_exist_ok=True)
script = out / "static/app.js"
js = script.read_text().replace('"/api"', '"data.json"').replace('"/static/', '"static/')
for name in ("monitor", "standorte", "korrelationen"):
    shutil.copyfile(f"runtime/{name}.csv", out / f"{name}.csv")
    js = js.replace(f'href="/csv/{name}"', f'href="{name}.csv" download')
script.write_text(js)
