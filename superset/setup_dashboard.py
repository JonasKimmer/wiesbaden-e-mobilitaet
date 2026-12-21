"""Legt das E-Mobilitäts-Dashboard in Superset per REST-API an (reproduzierbar, idempotent).

Erzeugt: Datenbankverbindung, Datensätze mit deutschen Spaltennamen und Kennzahlen
(Metriken), alle Diagramme und das Dashboard samt Filtern. Bereits vorhandene
Diagramme/Dashboard gleichen Namens werden vorher gelöscht und neu angelegt.

Voraussetzung: `docker compose up -d` läuft und `python pipeline/build.py` wurde ausgeführt.
Aufruf:        python superset/setup_dashboard.py
"""

from __future__ import annotations

import json
import os
import sys
import time

import csv
from pathlib import Path

import requests

URL = os.environ.get("SUPERSET_URL", "http://localhost:8088")
USER = os.environ.get("SUPERSET_ADMIN_USER", "admin")
PASSWORD = os.environ.get("SUPERSET_ADMIN_PASSWORD", "admin")
# Aus Sicht des Superset-Containers heißt der Datenbank-Host "db"
DB_URI = os.environ.get("EMOB_SUPERSET_DB_URI", "postgresql+psycopg2://emob:emob@db:5432/emob")
DB_NAME = "E-Mobilität Wiesbaden"
SCHEMA = "emob"
DASH_SLUG = "e-mobilitaet-wiesbaden"
OSM = "tile://https://tile.openstreetmap.org/{z}/{x}/{y}.png"
WIESBADEN_VIEW = {"longitude": 8.27, "latitude": 50.06, "zoom": 10.4, "bearing": 0, "pitch": 0}


# --------------------------------------------------------------------------- #
# API-Hilfen
# --------------------------------------------------------------------------- #
class Superset:
    def __init__(self) -> None:
        self.s = requests.Session()
        r = self.s.post(f"{URL}/api/v1/security/login", json={"username": USER, "password": PASSWORD, "provider": "db", "refresh": True})
        r.raise_for_status()
        self.s.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        csrf = self.s.get(f"{URL}/api/v1/security/csrf_token/").json()["result"]
        self.s.headers.update({"X-CSRFToken": csrf, "Referer": URL})

    def call(self, method: str, path: str, **kw) -> dict:
        # Superset begrenzt die API auf 50 Anfragen/Sekunde -> drosseln und bei 429 erneut versuchen
        for versuch in range(5):
            time.sleep(0.05)
            r = self.s.request(method, f"{URL}/api/v1/{path}", **kw)
            if r.status_code != 429:
                break
            time.sleep(1 + versuch)
        if not r.ok:
            sys.exit(f"Fehler {r.status_code} bei {method} {path}: {r.text[:800]}")
        return r.json() if r.text else {}

    def find(self, resource: str, col: str, value) -> list[dict]:
        q = json.dumps({"filters": [{"col": col, "opr": "eq", "value": value}], "page_size": 100})
        return self.call("GET", f"{resource}/", params={"q": q})["result"]


PROCESSED = Path(__file__).resolve().parents[1] / "data" / "processed"


def _datenstand() -> dict:
    """Jahreszahlen für Quellenzeilen aus den Daten lesen, damit sie nach einer Aktualisierung stimmen."""
    def spalte(datei, name):
        with open(PROCESSED / datei, encoding="utf-8") as f:
            return [r[name] for r in csv.DictReader(f) if r.get(name)]
    kfz = spalte("kfz_bestand.csv", "jahr")
    neu = spalte("kfz_neuzulassungen.csv", "jahr")
    with open(PROCESSED / "kennzahlen_ortsbezirk.csv", encoding="utf-8") as f:
        k = list(csv.DictReader(f))
    letzt = max(r["stichtag"] for r in k)
    alter = sorted({int(float(r["alter_stand"])) for r in k if r["alter_stand"]})
    id99 = sum(int(r["e_fahrzeuge"]) for r in k if r["stichtag"] == letzt and r["ortsbezirk_id"] == "99")
    return {
        "kfz": f"{min(kfz)}–{max(kfz)}", "neu": f"{min(neu)}–{max(neu)}",
        "wohnen": max(spalte("wohnungen.csv", "jahr")),
        "alter": ", ".join(f"12/{a}" for a in alter) or "–", "id99": id99,
    }


STAND = _datenstand()


def sql_metric(expr: str, label: str) -> dict:
    return {"expressionType": "SQL", "sqlExpression": expr, "label": label, "optionName": f"m_{abs(hash(label))}"}


def flt(col: str, op: str, val) -> dict:
    return {"expressionType": "SIMPLE", "subject": col, "operator": op, "comparator": val, "clause": "WHERE"}


OHNE_99 = flt("ortsbezirk_id", "!=", "99")

# --------------------------------------------------------------------------- #
# Datensätze: deutsche Spaltennamen und gespeicherte Kennzahlen
# --------------------------------------------------------------------------- #
LABELS = {
    "ortsbezirk": "Ortsbezirk", "ortsbezirk_name": "Ortsbezirk (Name)", "ortsbezirk_id": "Ortsbezirk-Nr.",
    "datum": "Stichtag (Datum)", "stichtag": "Stichtag", "jahr": "Jahr",
    "bev": "BEV (rein elektrisch)", "phev": "PHEV (Plug-in-Hybrid)", "hev": "HEV (Hybrid ohne Stecker)",
    "verbrenner": "Verbrenner", "gas": "Gas", "sonstige": "Sonstige",
    "kfz_gesamt": "Kfz gesamt", "e_fahrzeuge": "E-Fahrzeuge (BEV+PHEV)",
    "ladeeinrichtungen": "Ladeeinrichtungen", "ladepunkte": "Öffentliche Ladepunkte",
    "ladepunkte_dc": "davon Schnellladepunkte (DC)", "ladepunkte_ohne_hub": "Ladepunkte ohne Ladehubs",
    "ladeleistung_kw": "Ladeleistung (kW)", "ladeleistung_kw_ohne_hub": "Ladeleistung ohne Ladehubs (kW)",
    "ladeleistung_dc_kw": "davon Schnellladen (kW)", "afir_soll_kw": "AFIR-Vorgabe (kW)",
    "afir_erfuellung_pct": "AFIR-Erfüllung (%)", "afir_erfuellung_ohne_hub_pct": "AFIR-Erfüllung ohne Hubs (%)",
    "kw_je_e_fz_ohne_hub": "kW je E-Fahrzeug (ohne Hubs)", "einwohner": "Einwohner", "durchschnittsalter": "Durchschnittsalter",
    "wohngebaeude": "Wohngebäude", "wohnungen": "Wohnungen", "gebaeude_1_2_whg": "Gebäude mit 1–2 Wohnungen",
    "flaeche_km2": "Fläche (km²)", "e_fz_je_ladepunkt": "E-Fahrzeuge je Ladepunkt",
    "e_fz_je_ladepunkt_ohne_hub": "E-Fahrzeuge je Ladepunkt (ohne Hubs)", "bev_je_ladepunkt": "BEV je Ladepunkt",
    "e_anteil_pct": "E-Anteil am Kfz-Bestand (%)", "bev_anteil_pct": "BEV-Anteil (%)",
    "e_fz_je_1000_ew": "E-Fahrzeuge je 1.000 EW", "kfz_je_1000_ew": "Kfz je 1.000 EW",
    "ladepunkte_je_10000_ew": "Ladepunkte je 10.000 EW", "ladepunkte_je_km2": "Ladepunkte je km²",
    "einwohner_je_km2": "Einwohner je km²", "anteil_ein_zweifamilienhaus_pct": "Anteil Ein-/Zweifamilienhäuser (%)",
    "anteil_dc_pct": "Anteil Schnellladen (%)", "versorgungsklasse": "Versorgungsklasse",
    "ladepunkte_bedarf_richtwert": "Fehlende LP bis Richtwert 10",
    "e_fz_wachstum_vj_pct": "E-Fz Wachstum ggü. Vorjahr (%)", "lp_wachstum_vj_pct": "Ladepunkte Wachstum ggü. Vorjahr (%)",
    "antriebsart": "Antriebsart", "fahrzeuge": "Fahrzeuge", "ist_e_fahrzeug": "E-Fahrzeug?",
    "betreiber": "Betreiber", "standort": "Standort", "nennleistung_kw": "Nennleistung (kW)",
    "art_der_ladeeinrichtung": "Art der Ladeeinrichtung", "inbetriebnahmedatum": "Inbetriebnahme",
    "inbetriebnahme_jahr": "Inbetriebnahmejahr", "ist_ladehub": "Ladehub?", "parkraum": "Zugang",
    "altersgruppe": "Altersgruppe", "personen": "Personen",
    "kennzahl": "Kennzahl", "merkmal": "Strukturmerkmal", "pearson_r": "Pearson r",
    "spearman_rho": "Spearman ρ", "n_ortsbezirke": "Anzahl Ortsbezirke", "staerke": "Stärke", "richtung": "Richtung",
}

METRICS = {
    "kennzahlen_ortsbezirk": [
        ("e_fahrzeuge", "SUM(e_fahrzeuge)", "E-Fahrzeuge (BEV+PHEV)", ",d"),
        ("bev", "SUM(bev)", "BEV", ",d"),
        ("phev", "SUM(phev)", "PHEV", ",d"),
        ("ladepunkte", "SUM(ladepunkte)", "Öffentliche Ladepunkte", ",d"),
        ("ladepunkte_dc", "SUM(ladepunkte_dc)", "Schnellladepunkte (DC)", ",d"),
        ("e_fz_je_lp", "SUM(e_fahrzeuge)*1.0/NULLIF(SUM(ladepunkte),0)", "E-Fahrzeuge je Ladepunkt", ",.1f"),
        ("e_fz_je_lp_ohne_hub", "SUM(e_fahrzeuge)*1.0/NULLIF(SUM(ladepunkte_ohne_hub),0)", "E-Fahrzeuge je Ladepunkt (ohne Hubs)", ",.1f"),
        ("e_anteil", "SUM(e_fahrzeuge)*1.0/NULLIF(SUM(kfz_gesamt),0)", "E-Anteil am Kfz-Bestand", ".1%"),
        ("lp_je_10000_ew", "SUM(ladepunkte)*10000.0/NULLIF(SUM(einwohner),0)", "Ladepunkte je 10.000 EW", ",.1f"),
        ("lp_bedarf", "SUM(ladepunkte_bedarf_richtwert)", "Fehlende Ladepunkte bis Richtwert", ",d"),
        ("richtwert", "MAX(10)", "Richtwert EU (10 E-Fz je LP)", ",d"),
    ],
    "kfz_neuzulassungen": [
        ("e_anteil_neu", "SUM(CASE WHEN ist_e_fahrzeug THEN fahrzeuge ELSE 0 END)*1.0/NULLIF(SUM(fahrzeuge),0)", "E-Anteil an Neuzulassungen", ".1%"),
        ("bev_anteil_neu", "SUM(CASE WHEN antriebsart='BEV' THEN fahrzeuge ELSE 0 END)*1.0/NULLIF(SUM(fahrzeuge),0)", "BEV-Anteil an Neuzulassungen", ".1%"),
    ],
    "ladeeinrichtungen": [
        ("ladepunkte", "SUM(ladepunkte)", "Ladepunkte", ",d"),
    ],
}

TABLES = ["kennzahlen_gesamtstadt", "kennzahlen_ortsbezirk", "kfz_bestand", "kfz_neuzulassungen", "ladeeinrichtungen", "zusammenhaenge", "korrelationsmatrix",
          "abschnitte", "ausblick_2030", "sensitivitaet"]


def setup_datasets(api: Superset) -> dict[str, int]:
    dbs = api.find("database", "database_name", DB_NAME)
    if dbs:
        db_id = dbs[0]["id"]
    else:
        db_id = api.call("POST", "database/", json={"database_name": DB_NAME, "sqlalchemy_uri": DB_URI, "expose_in_sqllab": True})["id"]
    print(f"  Datenbank {DB_NAME!r} (id {db_id})")

    # Versehentlich angelegte Datensätze aus Systemtabellen (public, information_schema …) entfernen.
    # Eigene Datensätze im Schema emob bleiben unberührt.
    for d in api.call("GET", "dataset/", params={"q": json.dumps({"page_size": 100, "columns": ["id", "schema", "table_name", "database.id"]})})["result"]:
        if d["database"]["id"] == db_id and d["schema"] != SCHEMA:
            for old in api.find("chart", "datasource_id", d["id"]):
                api.call("DELETE", f"chart/{old['id']}")
            api.call("DELETE", f"dataset/{d['id']}")
            print(f"  entfernt: Datensatz {d['schema']}.{d['table_name']}")

    ids = {}
    for table in TABLES:
        existing = [d for d in api.find("dataset", "table_name", table) if d.get("schema") == SCHEMA]
        if existing:
            ds_id = existing[0]["id"]
            api.call("PUT", f"dataset/{ds_id}/refresh")  # neue Spalten aus der DB übernehmen
        else:
            ds_id = api.call("POST", "dataset/", json={"database": db_id, "schema": SCHEMA, "table_name": table})["id"]
        ds = api.call("GET", f"dataset/{ds_id}")["result"]
        columns = [
            {
                "id": c["id"], "column_name": c["column_name"], "verbose_name": LABELS.get(c["column_name"]),
                "is_dttm": c["column_name"] in ("datum", "inbetriebnahmedatum"),
                "filterable": True, "groupby": True,
            }
            for c in ds["columns"]
        ]
        old = {m["metric_name"]: m["id"] for m in ds["metrics"]}
        metrics = [{"id": old["count"], "metric_name": "count", "expression": "COUNT(*)", "verbose_name": "Anzahl Zeilen"}] if "count" in old else []
        for name, expr, label, fmt in METRICS.get(table, []):
            m = {"metric_name": name, "expression": expr, "verbose_name": label, "d3format": fmt}
            if name in old:
                m["id"] = old[name]
            metrics.append(m)
        body = {"columns": columns, "metrics": metrics}
        if table == "kennzahlen_ortsbezirk":
            body["main_dttm_col"] = "datum"
        api.call("PUT", f"dataset/{ds_id}", params={"override_columns": "false"}, json=body)
        ids[table] = ds_id
        print(f"  Datensatz {table} (id {ds_id})")
    return ids


# --------------------------------------------------------------------------- #
# Diagramme
# Gestaltungsregeln (Data-Viz-Leitfaden): Farbe nach Aufgabe, feste Reihenfolge,
# eine Achse, dünne Linien, Werte nur selektiv beschriftet, Richtwert als
# Referenzlinie statt als Datenreihe, sequenzielle Karte in einer Farbe.
# --------------------------------------------------------------------------- #
SCHEME = "emob"            # kategorial: blau, orange, aqua …
SEQ = "emob_blau"          # sequenziell: hell -> dunkel
BLAU, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
STATUS_OK, STATUS_WARN, STATUS_KRIT = "colorSuccess", "colorWarning", "colorError"

# Farbe folgt der Entität, nie dem Rang: feste Zuordnung für das ganze Dashboard
LABEL_COLORS = {
    "BEV": BLAU, "PHEV": ORANGE,
    "alle Ladepunkte": BLAU, "ohne Ladehub": ORANGE,
    "Öffentliche Ladepunkte": BLAU, "Schnellladepunkte (DC)": ORANGE,
    "E-Anteil an Neuzulassungen": BLAU, "BEV-Anteil an Neuzulassungen": ORANGE,
    "Ortsbezirk": BLAU, "Normalladeeinrichtung": BLAU, "Schnellladeeinrichtung": ORANGE,
    "installierte Ladeleistung": BLAU, "davon Schnellladen (DC)": ORANGE, "AFIR-Vorgabe": "#666666",
}

RICHTWERT_LINIE = {
    "name": "EU-Richtwert: 10 E-Fahrzeuge je Ladepunkt", "annotationType": "FORMULA", "sourceType": "",
    "value": "10", "overrides": {}, "show": True, "showLabel": True, "titleColumn": "", "descriptionColumns": [],
    "timeColumn": "", "intervalEndColumn": "", "color": "#666666", "opacity": "", "style": "dashed",
    "width": 1, "showMarkers": False, "hideLine": False,
}


# --------------------------------------------------------------------------- #
# Eigene Bausteine (Handlebars): gestaltetes HTML mit Live-Zahlen aus der Datenbank
# Typografie: Überschriften in einer Serifenschrift (Zeitungsanmutung), Daten in einer Groteskschrift.
# Es werden nur Systemschriften verwendet, damit nichts aus dem Internet nachgeladen wird.
# --------------------------------------------------------------------------- #
SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
SERIF = SANS  # früher Serifenschrift, auf Wunsch des Teams überall Groteskschrift
INK, MUTED, FAINT, RULE, ACCENT, ROT = "#16181d", "#5b616e", "#8a909c", "#e4e6ea", "#1757ac", "#b42318"

HERO_HTML = """{{#each data}}
<div class="hero">
  <div class="masthead"><span>E-Mobilität in Wiesbaden</span><span>Stand {{stichtag_text}}</span></div>
  <div class="lead">
    <div class="figure">
      <span class="big">{{formatNumber e_fz_je_ladepunkt "de-DE"}}</span>
      <div class="spark">{{{verlauf_html}}}</div>
      <div class="spark-l"><span>12/2021</span><span>{{stichtag_text}}</span></div>
    </div>
    <div class="claim">
      <h1>E-Fahrzeuge teilen sich in Wiesbaden einen öffentlichen Ladepunkt.</h1>
      <p>Die EU hat 2014 höchstens zehn empfohlen. Rechnet man große Ladehubs wie das Parkhaus Elsässer Platz heraus, sind es
        <b>{{formatNumber e_fz_je_ladepunkt_ohne_hub "de-DE"}}</b>, und in {{ortsbezirke_nachholbedarf}} der 26 Ortsbezirke
        ist es deutlich enger.</p>
    </div>
  </div>
  <div class="facts">
    <div class="fact"><span class="v">{{formatNumber e_fahrzeuge "de-DE"}}</span>
      <span class="l">E-Fahrzeuge (BEV + PHEV)</span><span class="d">{{e_fahrzeuge_veraenderung_txt}} zum Vorjahr</span></div>
    <div class="fact"><span class="v">{{formatNumber ladepunkte "de-DE"}}</span>
      <span class="l">öffentliche Ladepunkte</span><span class="d">{{ladepunkte_veraenderung_txt}} zum Vorjahr</span></div>
    <div class="fact"><span class="v">{{formatNumber e_anteil_pct "de-DE"}} %</span>
      <span class="l">E-Anteil am Kfz-Bestand</span><span class="d">von {{formatNumber kfz_gesamt "de-DE"}} Kfz</span></div>
    <div class="fact"><span class="v">{{formatNumber afir_erfuellung_pct "de-DE"}} %</span>
      <span class="l">der AFIR-Ladeleistung</span><span class="d">{{formatNumber ladeleistung_kw "de-DE"}} statt {{formatNumber afir_soll_kw "de-DE"}} kW</span></div>
    <div class="fact warn"><span class="v">{{ortsbezirke_nachholbedarf}}<small> von 26</small></span>
      <span class="l">Ortsbezirke mit Nachholbedarf</span><span class="d">{{formatNumber ladepunkte_fehlen "de-DE"}} Ladepunkte fehlen zum Richtwert</span></div>
  </div>
</div>
{{/each}}"""

HERO_CSS = f"""
.hero {{ font-family: {SANS}; color: {INK}; padding: 0 4px; }}
.hero .masthead {{ display: flex; justify-content: space-between; font-size: 12px; letter-spacing: .08em; text-transform: uppercase;
  color: {MUTED}; border-bottom: 3px double {INK}; padding-bottom: 6px; margin-bottom: 14px; }}
.hero .lead {{ display: grid; grid-template-columns: minmax(220px, auto) 1fr; gap: 40px; align-items: end; margin-bottom: 20px; }}
.hero .big {{ display: block; font-family: {SERIF}; font-size: clamp(76px, 8vw, 112px); line-height: .85; font-weight: 750;
  letter-spacing: -0.04em; color: {ACCENT}; font-variant-numeric: lining-nums; }}
.hero .spark {{ display: flex; align-items: flex-end; gap: 3px; height: 34px; margin-top: 18px; }}
.hero .spark span {{ flex: 1; background: #c9d6ea; border-radius: 1px 1px 0 0; min-height: 1px; }}
.hero .spark .c {{ background: {ACCENT}; }}
.hero .spark .f {{ background: {RULE}; height: 2px !important; }}
.hero .spark-l {{ display: flex; justify-content: space-between; font-size: 11px; color: {FAINT}; margin-top: 4px; }}
.hero h1 {{ font-family: {SERIF}; font-size: clamp(24px, 2.3vw, 32px); line-height: 1.15; font-weight: 700; letter-spacing: -0.02em;
  margin: 0 0 14px; max-width: 22ch; color: {INK}; }}
.hero .claim p {{ font-size: 16px; line-height: 1.55; color: {MUTED}; max-width: 56ch; margin: 0; }}
.hero .claim b {{ color: {INK}; font-weight: 650; }}
.hero .facts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); border-top: 1px solid {INK}; }}
.hero .fact {{ padding: 14px 16px 10px 0; display: flex; flex-direction: column; gap: 3px; }}
.hero .fact + .fact {{ padding-left: 16px; border-left: 1px solid {RULE}; }}
.hero .v {{ font-family: {SERIF}; font-size: 26px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.1; }}
.hero .v small {{ font-family: {SANS}; font-size: 14px; font-weight: 500; color: {MUTED}; }}
.hero .l {{ font-size: 13px; }}
.hero .d {{ font-size: 12px; color: {MUTED}; }}
.hero .warn .v {{ color: {ROT}; }}
.hero .toc {{ display: flex; flex-wrap: wrap; gap: 6px 22px; border-top: 1px solid {RULE}; margin-top: 8px; padding-top: 10px;
  font-size: 12px; color: {MUTED}; }}
.hero .toc b {{ font-family: {SERIF}; color: {ACCENT}; font-weight: 600; margin-right: 3px; }}
"""

# Abschnittskopf: Nummer, Frage, eine Kennzahl und ein Satz – alles aus der Tabelle „abschnitte“,
# damit die Texte nach der jährlichen Aktualisierung und beim Wechsel des Stichtags stimmen.
def abschnitt_html(nr: str, frage: str, prefix: str, hinweis: str, quelle: str) -> str:
    return f"""{{{{#each data}}}}
<div class="sec">
  <div class="no">{nr}</div>
  <div class="main">
    <h2>{frage}</h2>
    <div class="row">
      <div class="fig"><span class="z">{{{{{prefix}_zahl}}}}</span><span class="zl">{{{{{prefix}_label}}}}</span></div>
      <p class="txt">{{{{{prefix}_text}}}}</p>
    </div>
    {f'<p class="hint">{hinweis}</p>' if hinweis else ''}
    <p class="src">{quelle}</p>
  </div>
</div>
{{{{/each}}}}"""


SEC_CSS = f"""
.sec {{ font-family: {SANS}; color: {INK}; padding-top: 2px; }}
.sec .no {{ font-size: 12px; font-weight: 700; letter-spacing: .08em; color: {ACCENT}; margin-bottom: 4px; }}
.sec h2 {{ font-size: 22px; line-height: 1.2; font-weight: 700; letter-spacing: -0.02em; margin: 0 0 12px; }}
.sec .row {{ display: flex; flex-wrap: wrap; gap: 12px 28px; align-items: flex-start; }}
.sec .fig {{ flex: 0 0 auto; min-width: 160px; }}
.sec .txt {{ flex: 1 1 280px; }}
.sec .z {{ display: block; font-size: 36px; line-height: 1; font-weight: 750; letter-spacing: -0.03em; color: {INK}; }}
.sec .zl {{ display: block; font-size: 13px; line-height: 1.35; color: {MUTED}; margin-top: 6px; }}
.sec .txt {{ font-size: 14px; line-height: 1.5; margin: 0; max-width: 72ch; }}
.sec .hint {{ font-size: 13px; line-height: 1.5; color: {MUTED}; margin: 12px 0 0; max-width: 100ch; }}
.sec .src {{ font-size: 11.5px; color: {FAINT}; margin: 8px 0 0; max-width: 120ch; }}
"""

LISTE_HTML = """<div class="rank">
{{#each data}}
  <div class="r s-{{status}}">
    <span class="n">{{ortsbezirk_name}}</span>
    <span class="t"><span class="b" style="width: {{balken_pct}}%"></span></span>
    <span class="v">{{wert_text}}</span>
  </div>
{{/each}}
</div>
<p class="key"><span class="k s-keine"></span>keiner <span class="k s-nachholbedarf"></span>über 20
  <span class="k s-angespannt"></span>10–20 <span class="k s-gut"></span>bis 10</p>"""

LISTE_CSS = f"""
.rank {{ margin: 0; padding: 0; font-family: {SANS}; }}
.rank .r {{ display: grid; grid-template-columns: minmax(96px, 150px) 1fr 60px; align-items: center; gap: 10px; height: 19.5px;
           border-bottom: 1px solid #f1f2f4; font-size: 13px; }}
.rank .n {{ color: {INK}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.rank .t {{ height: 9px; background: #f4f5f7; border-radius: 0 3px 3px 0; }}
.rank .b {{ display: block; height: 100%; border-radius: 0 3px 3px 0; }}
.rank .v {{ text-align: right; font-variant-numeric: tabular-nums; color: {INK}; font-weight: 600; }}
.s-gut .b, .k.s-gut {{ background: #0aac23; }}
.s-angespannt .b, .k.s-angespannt {{ background: #fbb315; }}
.s-nachholbedarf .b, .k.s-nachholbedarf {{ background: #dc3c3d; }}
.s-keine .b, .k.s-keine {{ background: repeating-linear-gradient(135deg, #dc3c3d 0 3px, #ffffff 3px 5px); box-shadow: inset 0 0 0 1px #dc3c3d; }}
.s-keine .v {{ color: {ROT}; }}
.key {{ font-size: 12px; color: {MUTED}; margin: 8px 0 0; font-family: {SANS}; line-height: 1.8; }}
.key .k {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin: 0 5px 0 14px; vertical-align: -1px; }}
.key .k:first-child {{ margin-left: 0; }}
"""

AFIR_HTML = """<div class="rank afir">
{{#each data}}
  <div class="r s-{{afir_status}}">
    <span class="n">{{ortsbezirk_name}}</span>
    <span class="t"><span class="b" style="width: {{afir_balken_pct}}%"></span><span class="m"></span></span>
    <span class="v">{{afir_text}}</span>
  </div>
{{/each}}
</div>
<p class="key"><span class="k s-nachholbedarf"></span>unter 50 % <span class="k s-angespannt"></span>50–100 %
  <span class="k s-gut"></span>erfüllt · Strich = 100 %</p>"""

AFIR_CSS = f"""
.afir .t {{ position: relative; }}
.afir .m {{ position: absolute; left: 33.33%; top: -4px; bottom: -4px; width: 1px; background: {INK}; }}
"""

# Ausblick 2030: Kopf und Liste in einem Baustein. Zwei Szenarien je Ortsbezirk, gleiche Farbe in zwei Stufen
# (sequenziell: dunkel = Trend, hell = halbes Tempo), kein Statusrot, weil es eine Fortschreibung ist, kein Befund.
AUSBLICK_HTML = """{{#with data.[0]}}
<div class="sec">
  <div class="no">05</div>
  <div class="main">
    <h2>Was muss bis {{ziel_jahr}} dazukommen?</h2>
    <div class="row">
      <div class="fig"><span class="z">{{n_luecke_trend}}<small> von 26</small></span>
        <span class="zl">Ortsbezirke bräuchten bis {{ziel_jahr}} mehr öffentliche Ladeleistung, wenn der Trend anhält</span></div>
      <p class="txt">Wächst der E-Bestand weiter wie von {{basis_text}} (BEV {{wachstum_bev_text}}, PHEV {{wachstum_phev_text}} pro Jahr),
        fahren {{ziel_jahr}} rund {{e_fz_trend_stadt}} E-Fahrzeuge durch Wiesbaden. Die AFIR-Vorgabe läge dann bei {{stadt_soll_trend_text}} kW;
        heute sind ohne Ladehubs {{stadt_ist_text}} kW installiert. Bei halbem Tempo ({{e_fz_halb_stadt}} E-Fahrzeuge) fehlt in {{n_luecke_halb}} Ortsbezirken Leistung.</p>
    </div>
    <p class="src">Einfache Fortschreibung, keine Prognose: gleiches Wachstum für alle Ortsbezirke, heutige Ladeleistung ohne Ladehub
      als Ausgangspunkt, kein Abgang alter Fahrzeuge. Grundlage: Kfz-Bestand {{basis_text}}, Amt für Statistik und Stadtforschung.</p>
  </div>
</div>
{{/with}}
<div class="gap">
  <div class="legend"><span class="k trend"></span>Trend hält an <span class="k halb"></span>halbes Tempo
    <span class="right">fehlende Leistung bis {{data.[0].ziel_jahr}}</span></div>
{{#each data}}
  <div class="g">
    <span class="n">{{ortsbezirk_name}}</span>
    <span class="t"><span class="b trend" style="width: {{balken_trend_pct}}%"></span><span class="b halb" style="width: {{balken_halb_pct}}%"></span></span>
    <span class="v">{{luecke_trend_text}}</span><span class="v2">{{luecke_halb_text}}</span>
  </div>
{{/each}}
</div>"""

AUSBLICK_CSS = SEC_CSS + f"""
.sec .z small {{ font-size: 16px; color: {MUTED}; font-weight: 500; }}
.gap {{ font-family: {SANS}; margin: 22px 0 0 0; column-count: 2; column-gap: 48px; column-rule: 1px solid {RULE}; }}
.gap .legend {{ column-span: all; font-size: 12px; color: {MUTED}; padding-bottom: 8px; margin-bottom: 4px; border-bottom: 1px solid {INK};
  display: flex; align-items: center; }}
.gap .legend .right {{ margin-left: auto; }}
.gap .k {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin: 0 5px 0 14px; }}
.gap .k.trend {{ margin-left: 0; }}
.gap .g {{ display: grid; grid-template-columns: 140px 1fr 70px 70px; gap: 10px; align-items: center; height: 20px; font-size: 13px;
  border-bottom: 1px solid #f1f2f4; break-inside: avoid; }}
.gap .n {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.gap .t {{ position: relative; height: 9px; background: #f4f5f7; border-radius: 0 3px 3px 0; }}
.gap .b {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 0 3px 3px 0; }}
.trend {{ background: {ACCENT}; }}
.halb {{ background: #84b9f3; }}
.gap .v {{ text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }}
.gap .v2 {{ text-align: right; color: {MUTED}; font-variant-numeric: tabular-nums; }}
"""

SENS_HTML = """<div class="sec">
  <div class="no">06</div>
  <div class="main">
    <h2>Wie robust sind die Ergebnisse?</h2>
    <p class="txt">Zwei Festlegungen prägen jede Zahl in diesem Dashboard: Wir zählen Plug-in-Hybride als E-Fahrzeuge, und ein Standort
      mit mindestens 50 Ladepunkten gilt als Ladehub. Die Tabelle rechnet den letzten Stichtag mit anderen Festlegungen nach.
      Die letzte Spalte zeigt, wie viele der fünf am schlechtesten versorgten Ortsbezirke gleich bleiben.</p>
  </div>
</div>
<table class="sens">
  <thead><tr><th>Festlegung</th><th>E-Fahrzeug</th><th>Ladehub</th><th class="r">E-Fz je Ladepunkt<br>ohne Hub</th>
    <th class="r">Ortsbezirke mit<br>Nachholbedarf</th><th class="r">AFIR-Erfüllung<br>ohne Hubs</th><th class="r">gleiche<br>Top 5</th></tr></thead>
  <tbody>
{{#each data}}
    <tr class="base-{{ist_basis}}"><td>{{variante}}</td><td>{{e_fahrzeug}}</td><td>{{ladehub}}</td><td class="r">{{e_fz_je_lp_ohne_hub}}</td>
      <td class="r">{{n_nachholbedarf}}</td><td class="r">{{afir}}</td><td class="r">{{top5_gleich}}</td></tr>
{{/each}}
  </tbody>
</table>
<p class="foot"><b>Lesart:</b> {{data.[0].lesart}}</p>"""

SENS_CSS = SEC_CSS + f"""
.sens {{ width: 100%; margin: 20px 0 0 0; border-collapse: collapse; font-family: {SANS}; font-size: 13.5px; }}
.sens th {{ text-align: left; font-weight: 500; font-size: 12px; color: {MUTED}; border-bottom: 1px solid {INK}; padding: 0 10px 8px 0;
  vertical-align: bottom; line-height: 1.3; }}
.sens td {{ padding: 9px 10px 9px 0; border-bottom: 1px solid {RULE}; }}
.sens .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
.sens .base-true td {{ font-weight: 650; background: #f2f6fc; }}
.sens .base-true td:first-child {{ box-shadow: inset 3px 0 0 {ACCENT}; padding-left: 10px; }}
.sens tbody tr:not(.base-true) td:first-child {{ padding-left: 10px; }}
.foot {{ font-family: {SANS}; font-size: 13px; color: {MUTED}; margin: 12px 0 0 0; max-width: 100ch; line-height: 1.5; }}
"""


def kompakt(html: str) -> str:
    """Superset liest die Handlebars-Ausgabe als Markdown: Einrückung nach Leerzeilen würde zu Codeblöcken."""
    return "\n".join(z.strip() for z in html.splitlines() if z.strip())


KORR_HTML = """<div class="korr">
<table>
<thead><tr><th></th><th>E-Fz je Ladepunkt</th><th>Ladepunkte je 10.000 EW</th><th>E-Fz je 1.000 EW</th></tr></thead>
<tbody>
{{#each data}}
<tr><td class="m">{{merkmal}}</td><td class="c {{versorgung_klasse}}">{{versorgung_text}}</td>
<td class="c {{lp_ew_klasse}}">{{lp_ew_text}}</td><td class="c {{efz_ew_klasse}}">{{efz_ew_text}}</td></tr>
{{/each}}
</tbody>
</table>
<p class="key"><span class="k neg3"></span><span class="k neg2"></span><span class="k neg1"></span> gegenläufig
<span class="sep"></span><span class="k pos1"></span><span class="k pos2"></span><span class="k pos3"></span> gleichläufig
<br>Spearman-ρ über {{data.[0].n}} Ortsbezirke, {{data.[0].stichtag}} · ab |ρ| 0,5 stark, ab 0,3 mittel</p>
</div>"""

KORR_CSS = f"""
.korr {{ font-family: {SANS}; color: {INK}; }}
.korr table {{ width: 100%; border-collapse: separate; border-spacing: 3px; font-size: 13.5px; }}
.korr th {{ font-weight: 500; font-size: 12px; color: {MUTED}; text-align: center; padding: 0 6px 8px; line-height: 1.3; vertical-align: bottom; }}
.korr th span {{ color: {FAINT}; }}
.korr td.m {{ padding: 0 14px 0 0; white-space: nowrap; }}
.korr td.c {{ text-align: center; height: 30px; font-variant-numeric: tabular-nums; font-weight: 600; border-radius: 3px; }}
.korr .key {{ font-size: 12px; color: {MUTED}; margin: 10px 0 0; }}
.korr .k {{ display: inline-block; width: 14px; height: 10px; vertical-align: -1px; }}
.korr .sep {{ display: inline-block; width: 18px; }}
.neg3 {{ background: #84b9f3; }} .neg2 {{ background: #c4dcf8; }} .neg1 {{ background: #eef4fc; }}
.pos3 {{ background: #f9b48d; }} .pos2 {{ background: #fcd8c2; }} .pos1 {{ background: #fef1e9; }}
"""


def chart_defs(ds: dict[str, int]) -> list[dict]:
    K, NZ, LE = ds["kennzahlen_ortsbezirk"], ds["kfz_neuzulassungen"], ds["ladeeinrichtungen"]
    zeit = {"x_axis": "datum", "time_grain_sqla": "P1D", "x_axis_time_format": "%m/%y", "rich_tooltip": True,
            "tooltipTimeFormat": "%d.%m.%Y", "show_legend": True, "legendOrientation": "top", "legendType": "plain",
            "row_limit": 10000, "truncateXAxis": True, "color_scheme": SCHEME, "y_axis_title_margin": 0,
            "zoomable": False, "markerEnabled": True, "markerSize": 8, "opacity": 1}

    AB = ds["abschnitte"]

    def kopf(key, nr, frage, prefix, hinweis, quelle):
        cols = [f"{prefix}_zahl", f"{prefix}_label", f"{prefix}_text"]
        return dict(key=key, name=frage, ds=AB, viz="handlebars", scope="stichtag", params={
            "query_mode": "raw", "all_columns": cols, "order_by_cols": [json.dumps(["datum", False])], "row_limit": 1,
            "adhoc_filters": [], "handlebarsTemplate": kompakt(abschnitt_html(nr, frage, prefix, hinweis, quelle)), "styleTemplate": SEC_CSS})

    return [
        # ---- Abschnittsköpfe (Texte aus der Tabelle „abschnitte“) --------------
        kopf("kopf_b", "01", "Wo fehlen öffentliche Ladepunkte?", "b",
             "Bis 10 E-Fahrzeuge je Ladepunkt gilt als gut, 10 bis 20 als angespannt, darüber als Nachholbedarf (Richtwert der EU von 2014). "
             "Ortsbezirke ohne öffentlichen Ladepunkt bleiben auf der Karte ungefärbt und stehen in der Liste oben. "
             "Ein Klick auf einen Ortsbezirk filtert die übrigen Diagramme.",
             "Quelle: Kfz-Bestand und Ladeinfrastruktur, Amt für Statistik und Stadtforschung Wiesbaden · gezählt ohne Ladehubs (Standorte ab 50 Ladepunkten)"),
        kopf("kopf_afir", "02", "Reicht die Ladeleistung?", "afir",
             "Seit April 2024 zählt die EU Leistung statt Ladepunkten: Je zugelassenem Elektroauto müssen 1,3 kW, je Plug-in-Hybrid 0,8 kW "
             "öffentlich installiert sein (AFIR).",
             "Vorgabe: Verordnung (EU) 2023/1804, Art. 3. Sie gilt für Staaten, die Übertragung auf Ortsbezirke ist unsere Lesart · "
             "Leistung = Nennleistung der Ladeeinrichtungen"),
        kopf("kopf_c", "03", "Woran liegt das?", "c", "",
             f"Quellen: Wohngebäude (Stand {STAND['wohnen']}) und Flächen, Amt für Statistik und Stadtforschung · Einwohner und Durchschnittsalter, "
             "Open-Data-Plattform Wiesbaden (CC BY 4.0)"),
        kopf("kopf_d", "04", "Wie entwickeln sich Bestand und Ladenetz?", "d", "",
             "Ladepunkte früherer Stichtage aus dem Inbetriebnahmedatum zurückgerechnet: eine Untergrenze, stillgelegte Ladepunkte fehlen · "
             f"Neuzulassungen {STAND['neu']}"),
        dict(key="ausblick", name="Ausblick 2030", ds=ds["ausblick_2030"], viz="handlebars", scope="keiner", params={
            "query_mode": "raw", "row_limit": 100, "adhoc_filters": [],
            "all_columns": ["ortsbezirk_name", "balken_trend_pct", "balken_halb_pct", "luecke_trend_text", "luecke_halb_text",
                            "ziel_jahr", "n_luecke_trend", "n_luecke_halb", "basis_text", "wachstum_bev_text", "wachstum_phev_text",
                            "e_fz_trend_stadt", "e_fz_halb_stadt", "stadt_soll_trend_text", "stadt_ist_text"],
            "order_by_cols": [json.dumps(["luecke_kw_trend", False])],
            "handlebarsTemplate": kompakt(AUSBLICK_HTML), "styleTemplate": AUSBLICK_CSS}),
        dict(key="sens", name="Wie robust sind die Ergebnisse?", ds=ds["sensitivitaet"], viz="handlebars", scope="keiner", params={
            "query_mode": "raw", "row_limit": 20, "adhoc_filters": [],
            "all_columns": ["variante", "e_fahrzeug", "ladehub", "e_fz_je_lp_ohne_hub", "n_nachholbedarf", "afir", "top5_gleich", "ist_basis", "lesart"],
            "order_by_cols": [], "handlebarsTemplate": kompakt(SENS_HTML), "styleTemplate": SENS_CSS}),

        # ---- Überblick ---------------------------------------------------------
        dict(key="hero", name="Wie gut ist Wiesbaden versorgt?", ds=ds["kennzahlen_gesamtstadt"], viz="handlebars", scope="stichtag", params={
            "query_mode": "raw", "all_columns": ["stichtag_text", "e_fz_je_ladepunkt", "e_fz_je_ladepunkt_ohne_hub", "e_fahrzeuge",
                "e_fahrzeuge_veraenderung_txt", "ladepunkte", "ladepunkte_veraenderung_txt", "e_anteil_pct", "kfz_gesamt",
                "ortsbezirke_nachholbedarf", "ladepunkte_fehlen",
                "afir_erfuellung_pct", "ladeleistung_kw", "afir_soll_kw", "verlauf_html"],
            "order_by_cols": [json.dumps(["datum", False])], "row_limit": 1, "adhoc_filters": [],
            "handlebarsTemplate": kompakt(HERO_HTML), "styleTemplate": HERO_CSS}),
        dict(key="ts_ratio", name="E-Fahrzeuge je Ladepunkt seit 2021", ds=K, viz="echarts_timeseries_line", scope="zeit", params=zeit | {
            "metrics": [sql_metric("SUM(e_fahrzeuge)*1.0/NULLIF(SUM(ladepunkte),0)", "alle Ladepunkte"),
                        sql_metric("SUM(e_fahrzeuge)*1.0/NULLIF(SUM(ladepunkte_ohne_hub),0)", "ohne Ladehub")],
            "y_axis_format": ",.0f",
            "annotation_layers": [RICHTWERT_LINIE]}),
        dict(key="ts_bestand", name="E-Fahrzeuge nach Antrieb", ds=K, viz="echarts_timeseries_bar", scope="zeit", params=zeit | {
            # Kategorische x-Achse: ein Balken je Stichtag, beschriftet mit dem Stichtag (sonst setzt Superset 6.1
            # Monatsmarken wie "03/26" zwischen die Balken)
            "metrics": ["bev", "phev"], "stack": "Stack", "y_axis_format": ",d", "show_value": False,
            "x_axis": {"label": "Stichtag", "expressionType": "SQL", "sqlExpression": "to_char(datum, 'YYYY-MM')"},
            "xAxisForceCategorical": True, "x_axis_sort_asc": True}),
        dict(key="ts_kw", name="Ladeleistung und AFIR-Vorgabe (kW)", ds=K, viz="echarts_timeseries_line", scope="zeit", params=zeit | {
            "metrics": [sql_metric("SUM(ladeleistung_kw)", "installierte Ladeleistung"),
                        sql_metric("SUM(ladeleistung_dc_kw)", "davon Schnellladen (DC)"),
                        sql_metric("SUM(afir_soll_kw)", "AFIR-Vorgabe")],
            "y_axis_format": ",d", "area": False}),
        dict(key="ts_neu", name="E-Anteil an Neuzulassungen", ds=NZ, viz="echarts_timeseries_line", scope="andere", params=zeit | {
            # Jahreswerte: Jahreszahl als Kategorie, damit der Wert 2022 nicht bei der Marke "01/23" steht
            "metrics": ["e_anteil_neu", "bev_anteil_neu"], "y_axis_format": ".0%",
            "x_axis": {"label": "Jahr", "expressionType": "SQL", "sqlExpression": "to_char(datum, 'YYYY')"},
            "xAxisForceCategorical": True, "x_axis_sort_asc": True}),

        # ---- Ortsbezirke -------------------------------------------------------
        dict(key="map_ratio", name="E-Fahrzeuge je Ladepunkt (ohne Hubs)", ds=K, viz="deck_polygon", scope="stichtag", params={
            "line_column": "polygon_json", "line_type": "json",
            "metric": sql_metric("ROUND(SUM(e_fahrzeuge)*1.0/NULLIF(SUM(ladepunkte_ohne_hub),0), 1)", "E-Fahrzeuge je Ladepunkt"),
            "adhoc_filters": [OHNE_99], "row_limit": 100, "reverse_long_lat": False, "filled": True, "stroked": True,
            "extruded": False, "line_width": 1, "line_width_unit": "pixels", "opacity": 70,
            "linear_color_scheme": "emob_status", "num_buckets": 3, "break_points": ["0", "10", "20", "100"],
            "legend_position": "tr", "legend_format": ",.0f", "js_columns": ["ortsbezirk", "versorgungsklasse"],
            "mapbox_style": OSM, "viewport": WIESBADEN_VIEW, "autozoom": True,
            "fill_color_picker": {"r": 37, "g": 125, "b": 224, "a": 1}, "stroke_color_picker": {"r": 255, "g": 255, "b": 255, "a": 1},
            "multiplier": 1, "point_radius_fixed": {"type": "fix", "value": 1000}, "table_filter": False}),
        dict(key="liste", name="Rangfolge: E-Fahrzeuge je Ladepunkt, ohne Ladehub", ds=K, viz="handlebars", scope="stichtag", params={
            "query_mode": "raw", "all_columns": ["ortsbezirk_name", "status", "balken_pct", "wert_text"],
            "order_by_cols": [json.dumps(["rang_wert", False])], "row_limit": 100, "adhoc_filters": [OHNE_99],
            "handlebarsTemplate": kompakt(LISTE_HTML), "styleTemplate": LISTE_CSS}),
        dict(key="liste_afir", name="AFIR-Erfüllung je Ortsbezirk, ohne Ladehub", ds=K, viz="handlebars", scope="stichtag", params={
            "query_mode": "raw", "all_columns": ["ortsbezirk_name", "afir_status", "afir_balken_pct", "afir_text"],
            "order_by_cols": [json.dumps(["afir_erfuellung_ohne_hub_pct", True])], "row_limit": 100, "adhoc_filters": [OHNE_99],
            "handlebarsTemplate": kompakt(AFIR_HTML), "styleTemplate": LISTE_CSS + AFIR_CSS}),
        dict(key="tbl_ob", name="Kennzahlen je Ortsbezirk", ds=K, viz="table", scope="stichtag", params={
            "query_mode": "raw", "adhoc_filters": [OHNE_99], "row_limit": 100, "include_search": True, "server_pagination": False,
            # Versorgungsklasse steckt in der Farbe der ersten Kennzahl; weniger Spalten, damit die Tabelle neben die Karte passt
            "all_columns": ["ortsbezirk", "e_fz_je_ladepunkt_ohne_hub", "e_fahrzeuge", "ladepunkte",
                            "ladepunkte_bedarf_richtwert", "afir_erfuellung_ohne_hub_pct", "e_anteil_pct", "einwohner",
                            "anteil_ein_zweifamilienhaus_pct", "durchschnittsalter"],
            "order_by_cols": [json.dumps(["e_fz_je_ladepunkt_ohne_hub", False])],
            "conditional_formatting": [
                {"column": "e_fz_je_ladepunkt_ohne_hub", "colorScheme": STATUS_OK, "operator": "≤", "targetValue": 10},
                {"column": "e_fz_je_ladepunkt_ohne_hub", "colorScheme": STATUS_WARN, "operator": "between", "targetValueLeft": 10, "targetValueRight": 20},
                {"column": "e_fz_je_ladepunkt_ohne_hub", "colorScheme": STATUS_KRIT, "operator": ">", "targetValue": 20},
                {"column": "afir_erfuellung_ohne_hub_pct", "colorScheme": STATUS_KRIT, "operator": "<", "targetValue": 50},
                {"column": "afir_erfuellung_ohne_hub_pct", "colorScheme": STATUS_WARN, "operator": "between", "targetValueLeft": 50, "targetValueRight": 99.9},
                {"column": "afir_erfuellung_ohne_hub_pct", "colorScheme": STATUS_OK, "operator": "≥", "targetValue": 100},
            ],
            "column_config": {"e_fz_je_ladepunkt_ohne_hub": {"d3NumberFormat": ",.1f"}, "afir_erfuellung_ohne_hub_pct": {"d3NumberFormat": ",d"},
                              "einwohner": {"d3NumberFormat": ",d"}, "e_fahrzeuge": {"d3NumberFormat": ",d"},
                              **{c: {"d3NumberFormat": ",.1f"} for c in ["e_anteil_pct", "ladepunkte_je_10000_ew",
                                 "anteil_ein_zweifamilienhaus_pct", "durchschnittsalter"]}}}),
        dict(key="map_lp", name="Standorte der Ladeeinrichtungen", ds=LE, viz="deck_scatter", scope="andere", params={
            "spatial": {"type": "latlong", "latCol": "lat", "lonCol": "lon"}, "row_limit": 5000, "adhoc_filters": [],
            "point_radius_fixed": {"type": "fix", "value": 45}, "point_unit": "square_m", "min_radius": 3, "max_radius": 12,
            "multiplier": 1, "dimension": "art_der_ladeeinrichtung", "color_scheme": SCHEME,
            "color_picker": {"r": 37, "g": 125, "b": 224, "a": 1}, "js_columns": ["standort", "betreiber", "ladepunkte", "nennleistung_kw"],
            "mapbox_style": OSM, "viewport": WIESBADEN_VIEW | {"zoom": 11.3}, "autozoom": False, "legend_position": "tr"}),

        # ---- Struktur & Zusammenhänge -----------------------------------------
        dict(key="bubble_efh", name="Ein-/Zweifamilienhäuser und Versorgung", ds=K, viz="bubble_v2", scope="stichtag", params={
            "entity": "ortsbezirk", "series": "ebene", "adhoc_filters": [OHNE_99], "row_limit": 100,
            "x": sql_metric("MAX(anteil_ein_zweifamilienhaus_pct)", "Anteil Ein-/Zweifamilienhäuser (%)"),
            "y": sql_metric("MAX(e_fz_je_ladepunkt_ohne_hub)", "E-Fahrzeuge je Ladepunkt (ohne Hubs)"),
            "size": sql_metric("MAX(e_fahrzeuge)", "E-Fahrzeuge"), "max_bubble_size": "18",
            "x_axis_label": "Anteil Ein-/Zweifamilienhäuser an Wohngebäuden (%)", "y_axis_label": "E-Fahrzeuge je Ladepunkt",
            "xAxisFormat": ",.0f", "y_axis_format": ",.0f", "x_axis_title_margin": 30, "y_axis_title_margin": 50, "color_scheme": SCHEME, "show_legend": False, "opacity": 0.75}),
        dict(key="bubble_dichte", name="Einwohnerdichte und Ladepunkte", ds=K, viz="bubble_v2", scope="stichtag", params={
            "entity": "ortsbezirk", "series": "ebene", "adhoc_filters": [OHNE_99], "row_limit": 100,
            "x": sql_metric("MAX(einwohner_je_km2)", "Einwohner je km²"),
            "y": sql_metric("MAX(ladepunkte_je_10000_ew)", "Ladepunkte je 10.000 EW"),
            "size": sql_metric("MAX(einwohner)", "Einwohner"), "max_bubble_size": "18",
            "x_axis_label": "Einwohner je km² (log)", "y_axis_label": "Ladepunkte je 10.000 EW (log)",
            "xAxisFormat": ",.0f", "y_axis_format": ",.0f", "x_axis_title_margin": 30, "y_axis_title_margin": 50, "logXAxis": True, "logYAxis": True,
            "color_scheme": SCHEME, "show_legend": False, "opacity": 0.75}),
        dict(key="korr", name="Rangkorrelationen: Strukturmerkmale und Versorgung", ds=ds["korrelationsmatrix"], viz="handlebars",
             scope="keiner", params={
            "query_mode": "raw", "row_limit": 20, "adhoc_filters": [], "order_by_cols": [],
            "all_columns": ["merkmal", "stichtag", "n", "versorgung_text", "versorgung_klasse", "lp_ew_text", "lp_ew_klasse",
                            "efz_ew_text", "efz_ew_klasse"],
            "handlebarsTemplate": kompakt(KORR_HTML), "styleTemplate": KORR_CSS}),
    ]


# --------------------------------------------------------------------------- #
# Texte – kurz und sachlich
# --------------------------------------------------------------------------- #
MD_METHODIK = """## Methodik und Quellen

**Quellen.** Amt für Statistik und Stadtforschung Wiesbaden: Kfz-Bestand {kfz}, Neuzulassungen {neu}, Ladeinfrastruktur,
Wohngebäude, Ortsbezirksgrenzen. Open-Data-Plattform Wiesbaden (CC BY 4.0): Bevölkerung je Ortsbezirk, Durchschnittsalter.
Kartenhintergrund © OpenStreetMap-Mitwirkende.

**Definitionen.** E-Fahrzeuge = BEV + PHEV, Vollhybride ohne Stecker zählen nicht. Ladepunkte zum Stichtag sind alle heute betriebenen
Ladepunkte mit Inbetriebnahme bis zu diesem Tag. Ein Ladehub ist ein Standort mit mindestens 50 Ladepunkten.
AFIR-Vorgabe = 1,3 kW je BEV + 0,8 kW je PHEV öffentlich installierte Nennleistung.

**Grenzen.** Stillgelegte Ladepunkte fehlen im Datensatz, frühere Stände sind daher Untergrenzen. Leasing- und Mietflotten verzerren
den Bestand, etwa in Südost (−698 BEV im zweiten Halbjahr 2022). Private Wallboxen sind nicht erfasst. Das Durchschnittsalter liegt nur
für {alter} vor, Wohngebäude bis {wohnen}. Die AFIR-Vorgabe gilt national, je Ortsbezirk ist sie nur ein Vergleichsmaßstab. {id99} E-Fahrzeuge haben keinen Ortsbezirk (ID 99).

**Aktualisierung.** `./update.sh` im Repository. Der Einsatz von KI ist im README gekennzeichnet."""

# Abschnittsüberschriften stehen frei auf der Seite (keine Karte), Diagramme in ruhigen Karten
DASH_CSS = """
/* ---- Seite: weiß, ruhige Ränder ---- */
.dashboard, .dashboard-content, .grid-container, .dashboard-content > div { background: #ffffff !important; }
.grid-container { padding: 8px 12px 40px; }

/* ---- Superset-Statusleiste im Kopf ausblenden (Published, Besitzer, „vor x Sekunden“) ---- */
.title-panel > div:nth-child(2) { display: none !important; }

/* ---- Diagramme: keine Karten, nur eine Haarlinie und ein ruhiger Titel ---- */
.dashboard-component-chart-holder {
  background: transparent !important; border: none !important; box-shadow: none !important;
  border-top: 1px solid #e4e6ea !important; border-radius: 0 !important; padding: 12px 2px 0 !important;
}
.chart-slice .header-title, .chart-slice .header-title span { font-size: 13px !important; font-weight: 600 !important; color: #16181d !important; }
.chart-slice .header-controls { opacity: 0; transition: opacity .15s; }
.chart-slice:hover .header-controls { opacity: 1; }

/* ---- Eigene Bausteine (Kopf, Abschnitte, Ausblick, Robustheit): ohne Rahmen und ohne Titelzeile ---- */
.dashboard-component-chart-holder:has(.hero), .dashboard-component-chart-holder:has(.sec) { border-top: none !important; padding-top: 0 !important; }
.chart-slice:has(.hero) > div:has(.header-controls), .chart-slice:has(.sec) > div:has(.header-controls) { display: none !important; }
/* Superset zieht die Höhe der Titelzeile auch dann ab, wenn sie ausgeblendet ist: Inhalt auf volle Höhe ziehen */
.chart-slice:has(.hero), .chart-slice:has(.hero) .dashboard-chart, .chart-slice:has(.hero) .chart-container,
.chart-slice:has(.hero) .slice_container, .chart-slice:has(.hero) .slice_container > div,
.chart-slice:has(.hero) .handlebars, .chart-slice:has(.hero) .handlebars > div,
.chart-slice:has(.sec), .chart-slice:has(.sec) .dashboard-chart, .chart-slice:has(.sec) .chart-container,
.chart-slice:has(.sec) .slice_container, .chart-slice:has(.sec) .slice_container > div,
.chart-slice:has(.sec) .handlebars, .chart-slice:has(.sec) .handlebars > div { height: 100% !important; }

/* ---- Tabs: kräftige Reiter statt grauer Mini-Links ---- */
.dashboard-component-tabs .ant-tabs-nav { margin-bottom: 18px !important; }
.dashboard-component-tabs .ant-tabs-tab { font-size: 14px !important; padding: 12px 2px !important; }
.dashboard-component-tabs .ant-tabs-tab-active .ant-tabs-tab-btn { color: #16181d !important; font-weight: 700 !important; }
.dashboard-component-tabs .ant-tabs-ink-bar { background: #1757ac !important; height: 3px !important; }

/* ---- Methodik: kleiner, zweispaltig ---- */
.dashboard-markdown .dashboard-component-chart-holder { border-top: none !important; padding: 0 2px !important; }
.dashboard-markdown h2 { font-size: 22px; font-weight: 700; letter-spacing: -0.02em; margin: 14px 0 8px; color: #16181d; }
.dashboard-markdown p { font-size: 13px; line-height: 1.55; color: #5b616e; margin: 0 0 8px; }
.dashboard-markdown .markdown-container { column-count: 2; column-gap: 48px; }
.dashboard-markdown .markdown-container h2 { column-span: all; }
.dashboard-markdown code { font-size: 12px; }

/* ---- Schmale Bildschirme (Beamer 1024 px): Methodik einspaltig ---- */
@media (max-width: 1100px) { .dashboard-markdown .markdown-container { column-count: 1; } }
"""


class Layout:
    """Tabs, je Tab Zeilen; eine Zeile enthält Diagramme oder Spalten mit übereinander gestapelten Diagrammen.

    ROOT -> TABS -> TAB -> ROW -> (CHART | MARKDOWN | COLUMN -> CHART ...)
    """

    def __init__(self) -> None:
        self.pos: dict = {"DASHBOARD_VERSION_KEY": "v2",
                          "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["TABS-1"]},
                          "TABS-1": {"type": "TABS", "id": "TABS-1", "children": [], "parents": ["ROOT_ID"]}}
        self.n = 0
        self.tab_id = ""

    def _id(self, typ: str) -> str:
        self.n += 1
        return f"{typ}-{self.n}"

    def tab(self, titel: str) -> None:
        self.tab_id = self._id("TAB")
        self.pos["TABS-1"]["children"].append(self.tab_id)
        self.pos[self.tab_id] = {"type": "TAB", "id": self.tab_id, "children": [], "parents": ["ROOT_ID", "TABS-1"],
                                 "meta": {"text": titel, "defaultText": "Tab title", "placeholder": "Tab title"}}

    def _element(self, it: tuple, parents: list[str]) -> str:
        if it[0] == "col":
            _, w, inhalt = it
            cid = self._id("COLUMN")
            self.pos[cid] = {"type": "COLUMN", "id": cid, "children": [], "parents": parents,
                             "meta": {"width": w, "background": "BACKGROUND_TRANSPARENT"}}
            for sub in inhalt:
                self.pos[cid]["children"].append(self._element(sub[:3] + (w,) + sub[4:] if sub[0] == "chart" else sub, [*parents, cid]))
            return cid
        if it[0] == "chart":
            _, cid_, name, w, h = it
            eid = f"CHART-{cid_}"
            self.pos[eid] = {"type": "CHART", "id": eid, "children": [], "parents": parents,
                             "meta": {"chartId": cid_, "width": w, "height": h, "sliceName": name}}
            return eid
        _, text, w, h = it
        eid = self._id("MARKDOWN")
        self.pos[eid] = {"type": "MARKDOWN", "id": eid, "children": [], "parents": parents,
                         "meta": {"code": text, "width": w, "height": h}}
        return eid

    def row(self, items: list[tuple]) -> None:
        """items: ("chart", id, name, width, height), ("md", text, width, height) oder ("col", width, [charts])."""
        rid = self._id("ROW")
        parents = ["ROOT_ID", "TABS-1", self.tab_id]
        self.pos[self.tab_id]["children"].append(rid)
        self.pos[rid] = {"type": "ROW", "id": rid, "children": [], "parents": parents,
                         "meta": {"background": "BACKGROUND_TRANSPARENT"}}
        for it in items:
            self.pos[rid]["children"].append(self._element(it, [*parents, rid]))


def native_filters(ds: dict[str, int], charts: dict[str, dict]) -> list[dict]:
    alle = [c["id"] for c in charts.values()]
    stichtag_charts = [c["id"] for c in charts.values() if c["scope"] == "stichtag"]
    ob_charts = [c["id"] for c in charts.values() if c["ds"] in (ds["kennzahlen_ortsbezirk"], ds["kfz_neuzulassungen"], ds["ladeeinrichtungen"])]
    base = {"type": "NATIVE_FILTER", "cascadeParentIds": [], "description": "", "tabsInScope": [],
            "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}}}
    return [
        base | {"id": "NATIVE_FILTER-stichtag", "name": "Stichtag", "filterType": "filter_select",
                # requiredFirst: Diagramme warten, bis der neueste Stichtag gewählt ist
                "requiredFirst": True,
                "description": "Datenstand für Karten, Ranking und Tabellen (Zeitreihen zeigen immer alle Stichtage)",
                "targets": [{"datasetId": ds["kennzahlen_ortsbezirk"], "column": {"name": "stichtag"}}],
                "controlValues": {"multiSelect": False, "enableEmptyFilter": True, "defaultToFirstItem": True,
                                  "inverseSelection": False, "searchAllOptions": False, "sortAscending": False},
                "scope": {"rootPath": ["ROOT_ID"], "excluded": [i for i in alle if i not in stichtag_charts]},
                "chartsInScope": stichtag_charts},
        base | {"id": "NATIVE_FILTER-ortsbezirk", "name": "Ortsbezirk", "filterType": "filter_select",
                "description": "Ohne Auswahl: Gesamtstadt",
                "targets": [{"datasetId": ds["kennzahlen_ortsbezirk"], "column": {"name": "ortsbezirk"}}],
                "controlValues": {"multiSelect": True, "enableEmptyFilter": False, "defaultToFirstItem": False,
                                  "inverseSelection": False, "searchAllOptions": False, "sortAscending": True},
                "scope": {"rootPath": ["ROOT_ID"], "excluded": [i for i in alle if i not in ob_charts]},
                "chartsInScope": ob_charts},
    ]


def main() -> None:
    api = Superset()
    print("Datenbank und Datensätze …")
    ds = setup_datasets(api)

    print("Dashboard und Diagramme …")
    for d in api.find("dashboard", "slug", DASH_SLUG):
        api.call("DELETE", f"dashboard/{d['id']}")
    defs = chart_defs(ds)
    eigene = {c["name"] for c in defs}
    for ds_id in ds.values():
        for old in api.find("chart", "datasource_id", ds_id):
            # nur Diagramme dieses Skripts ersetzen, selbst gebaute Diagramme bleiben erhalten
            if old.get("slice_name") in eigene:
                api.call("DELETE", f"chart/{old['id']}")

    charts: dict[str, dict] = {}
    for c in defs:
        params = {"viz_type": c["viz"], "datasource": f"{c['ds']}__table"} | c["params"]
        res = api.call("POST", "chart/", json={"slice_name": c["name"], "viz_type": c["viz"], "datasource_id": c["ds"],
                                               "datasource_type": "table", "params": json.dumps(params)})
        charts[c["key"]] = {"id": res["id"], "name": c["name"], "scope": c["scope"], "ds": c["ds"]}
        print(f"  Diagramm {c['name']} (id {res['id']})")

    ch = lambda k, w, h: ("chart", charts[k]["id"], charts[k]["name"], w, h)  # noqa: E731
    L = Layout()
    md = lambda text, h: ("md", text, 12, h)  # noqa: E731
    col = lambda w, *inhalt: ("col", w, list(inhalt))  # noqa: E731
    # Jeder Tab passt ohne Scrollen auf einen Bildschirm (1440 × 900): Höhe je Tab zusammen höchstens 76 Einheiten à 8 px
    L.tab("Überblick")
    L.row([ch("hero", 12, 46)])
    L.row([ch("ts_ratio", 12, 30)])
    L.tab("01 Versorgung")
    L.row([ch("kopf_b", 3, 76), ch("map_ratio", 5, 76), ch("liste", 4, 76)])
    L.tab("02 Ladeleistung")
    L.row([col(6, ch("kopf_afir", 6, 40), ch("ts_kw", 6, 36)), ch("liste_afir", 6, 76)])
    L.tab("03 Ursachen")
    L.row([col(6, ch("kopf_c", 6, 37), ch("korr", 6, 39)), col(6, ch("bubble_efh", 6, 38), ch("bubble_dichte", 6, 38))])
    L.tab("04 Entwicklung")
    L.row([ch("kopf_d", 4, 44), ch("ts_bestand", 8, 44)])
    L.row([ch("ts_neu", 12, 32)])
    L.tab("05 Ausblick 2030")
    L.row([ch("ausblick", 12, 76)])
    L.tab("06 Robustheit")
    L.row([ch("sens", 12, 66)])
    L.tab("07 Details")
    L.row([ch("tbl_ob", 8, 76), ch("map_lp", 4, 76)])
    L.tab("Methodik")
    L.row([md(MD_METHODIK.format(**STAND), 60)])

    meta = {"native_filter_configuration": native_filters(ds, charts), "cross_filters_enabled": True,
            "color_scheme": SCHEME, "refresh_frequency": 0, "expanded_slices": {}, "label_colors": LABEL_COLORS,
            "shared_label_colors": [], "color_scheme_domain": [],
            "timed_refresh_immune_slices": [], "default_filters": "{}", "chart_configuration": {},
            "filter_bar_orientation": "HORIZONTAL"}
    dash = api.call("POST", "dashboard/", json={"dashboard_title": "Wie elektrisch ist Wiesbaden unterwegs?", "slug": DASH_SLUG,
                                                 "position_json": json.dumps(L.pos), "json_metadata": json.dumps(meta),
                                                 "css": DASH_CSS, "published": True})
    for c in charts.values():
        api.call("PUT", f"chart/{c['id']}", json={"dashboards": [dash["id"]]})
    print(f"Fertig: {URL}/superset/dashboard/{DASH_SLUG}/")


if __name__ == "__main__":
    main()
