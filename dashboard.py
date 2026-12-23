"""Legt Datenquelle, Diagramme und Dashboard im lokalen Superset-Container an.

Läuft bei jedem Start. Ein vorhandenes Dashboard bleibt unverändert, damit eigene
Anpassungen in der Oberfläche erhalten bleiben. Mit REBUILD=1 wird es ersetzt (Aufruf in der README).
"""

import json
import os
import sqlite3
from superset.app import create_app

HELL = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
EINE_STELLE = {
    "E-Fahrzeuge je Ladepunkt ohne Ladehubs",
    "E-Fahrzeuge je wohnortnahem Ladepunkt",
    "Ø Alter",
    "LP je 1.000 Einwohner",
}
BLAU, GRUEN = "#2D52E4", "#007C78"

CSS = """
.dashboard { background: #f4f6fa; }
.dashboard-component-chart-holder { border-radius: 16px; border: 1px solid #e5e9f1; box-shadow: 0 2px 8px #20396a0a; }
.dashboard-markdown { box-shadow: none !important; border: 0 !important; background: transparent !important; }
.header-title, .dashboard-markdown h2 { color: #142542; font-weight: 700; letter-spacing: -.4px; }
.dashboard-markdown p, .dashboard-markdown li { color: #46587a; line-height: 1.55; }
.superset-legacy-chart-big-number .header-line { color: #142542; font-weight: 700; }
"""

with sqlite3.connect("file:/db/monitor.db?mode=ro", uri=True) as con:
    NEUESTES_JAHR = con.execute("select max(jahr) from monitor").fetchone()[0]

app = create_app()
with app.app_context():
    from superset import db
    from superset.models.core import Database
    from superset.models.slice import Slice
    from superset.models.dashboard import Dashboard
    from superset.connectors.sqla.models import SqlaTable

    session = db.session
    old = session.query(Dashboard).filter_by(slug="wiesbaden").first()
    if old and os.getenv("REBUILD") != "1":
        raise SystemExit(0)
    if old:
        for item in list(old.slices):
            session.delete(item)
        session.delete(old)
        session.flush()
    source = session.query(Database).filter_by(database_name="Wiesbaden").first()
    if not source:
        source = Database(
            database_name="Wiesbaden", sqlalchemy_uri="sqlite:////db/monitor.db"
        )
        session.add(source)
        session.flush()
    ds = (
        session.query(SqlaTable)
        .filter_by(table_name="monitor", database_id=source.id)
        .first()
    )
    if not ds:
        ds = SqlaTable(database=source, table_name="monitor")
        session.add(ds)
        session.flush()
    ds.fetch_metadata()
    session.flush()

    dash = Dashboard(
        dashboard_title="Wie elektrisch ist Wiesbaden unterwegs?",
        slug="wiesbaden",
        published=True,
        css=CSS,
    )
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": dict(type="ROOT", id="ROOT_ID", children=["GRID_ID"]),
        "GRID_ID": dict(
            type="GRID", id="GRID_ID", children=["TABS"], parents=["ROOT_ID"]
        ),
        "TABS": dict(
            type="TABS", id="TABS", children=[], parents=["ROOT_ID", "GRID_ID"], meta={}
        ),
    }
    parents, trend = [], []

    def add(kind, parent, meta, children=None):
        key = f"{kind}-{len(layout)}"
        layout[parent]["children"].append(key)
        layout[key] = dict(
            id=key,
            type=kind,
            children=[],
            parents=layout[parent]["parents"] + [parent],
            meta=meta,
        )
        return key

    def tab(title):
        parents[:] = [add("TAB", "TABS", dict(text=title))]

    def row():
        parents[1:] = [add("ROW", parents[0], {"background": "BACKGROUND_TRANSPARENT"})]

    def text(code, width=12, height=14):
        add("MARKDOWN", parents[1], dict(width=width, height=height, code=code))

    def metric(sql, label):
        return dict(
            expressionType="SQL",
            sqlExpression=sql,
            label=label,
            hasCustomLabel=True,
            optionName="metric_" + label,
        )

    def chart(title, viz, width, height, yearly=False, **kw):
        cfg = dict(
            datasource=f"{ds.id}__table",
            viz_type=viz,
            adhoc_filters=[],
            row_limit=1000,
            **kw,
        )
        item = Slice(
            slice_name=title,
            datasource_id=ds.id,
            datasource_type="table",
            viz_type=viz,
            params=json.dumps(cfg),
        )
        session.add(item)
        session.flush()
        dash.slices.append(item)
        add(
            "CHART",
            parents[1],
            dict(
                chartId=item.id,
                width=width,
                height=height,
                sliceName=title,
                uuid=str(item.uuid),
            ),
        )
        if yearly:
            trend.append(item.id)

    def number(m, title, note, fmt):
        chart(
            title, "big_number_total", 3, 20, metric=m, y_axis_format=fmt,
            subtitle=note, header_font_size=0.4, subtitle_font_size=0.125,
        )

    def balken(title, m, width, height, colour, ref=None, fmt=",.1f"):
        kw = {}
        if ref:
            kw["annotation_layers"] = [
                dict(
                    name=ref[1],
                    annotationType="FORMULA",
                    value=str(ref[0]),
                    style="dashed",
                    color="#516384",
                    width=2,
                    opacity="",
                    show=True,
                    showLabel=False,
                    showMarkers=False,
                    hideLine=False,
                    sourceType="",
                )
            ]
        chart(
            title,
            "echarts_timeseries_bar",
            width,
            height,
            x_axis="bezirk",
            metrics=[m],
            groupby=[],
            orientation="horizontal",
            x_axis_sort=m["label"],
            x_axis_sort_asc=True,
            show_value=True,
            show_legend=bool(ref),
            y_axis_format=fmt,
            color_scheme="supersetColors",
            label_colors={m["label"]: colour},
            **kw,
        )

    def linie(title, metrics, width, height, fmt=",d"):
        chart(
            title,
            "echarts_timeseries_line",
            width,
            height,
            yearly=True,
            x_axis="jahr",
            metrics=metrics,
            groupby=[],
            show_value=True,
            markerEnabled=True,
            show_legend=len(metrics) > 1,
            y_axis_format=fmt,
            sort_series_type="name",
            sort_series_ascending=True,
        )

    def tabelle(title, metrics, height, groupby=("bezirk",), **kw):
        chart(
            title,
            "table",
            12,
            height,
            query_mode="aggregate",
            groupby=list(groupby),
            metrics=metrics,
            order_by_cols=[],
            include_search=True,
            page_length=26,
            show_cell_bars=False,
            column_config={
                m["label"]: dict(
                    d3NumberFormat=",.1f" if m["label"] in EINE_STELLE else ",d"
                )
                for m in metrics
            },
            **kw,
        )

    efz = metric("SUM(efz)", "E-Fahrzeuge")
    bev = metric("SUM(bev)", "BEV")
    phev = metric("SUM(phev)", "PHEV")
    lp = metric("SUM(ladepunkte)", "Ladepunkte")
    lp_oh = metric("SUM(ladepunkte_ohne_hub)", "Ladepunkte ohne Ladehubs")
    quote = metric(
        "1.0*SUM(efz)/NULLIF(SUM(ladepunkte),0)", "E-Fahrzeuge je Ladepunkt"
    )
    quote_oh = metric(
        "1.0*SUM(efz)/NULLIF(SUM(ladepunkte_ohne_hub),0)",
        "E-Fahrzeuge je Ladepunkt ohne Ladehubs",
    )
    afir = metric(
        "100.0*SUM(leistung_kw_ohne_hub)/NULLIF(SUM(afir_soll_kw),0)",
        "Ladeleistung in % der EU-Vorgabe",
    )
    fehlend = metric("SUM(fehlende_lp)", "Fehlende Ladepunkte")
    nachhol = metric(
        "SUM(CASE WHEN klasse='Nachholbedarf' THEN 1 ELSE 0 END)",
        "Bezirke mit Nachholbedarf",
    )

    # Wohnortnah: Wohnumfeld ohne Bahnhöfe, Einkaufszentren und Ladehubs.
    quote_wohn = metric(
        "1.0*SUM(efz)/NULLIF(SUM(gefiltert_ohne_hub),0)",
        "E-Fahrzeuge je wohnortnahem Ladepunkt",
    )
    nachhol_wohn = metric(
        "SUM(CASE WHEN efz > 20*gefiltert_ohne_hub THEN 1 ELSE 0 END)",
        "Bezirke mit Nachholbedarf, wohnortnah",
    )

    tab("Überblick")
    row()
    number(efz, "E-Fahrzeuge", "BEV und PHEV", ",d")
    number(lp, "Ladepunkte", "öffentlich, in Betrieb", ",d")
    number(quote_oh, "Je Ladepunkt", "E-Fahrzeuge, ohne Ladehubs", ",.1f")
    number(nachhol, "Nachholbedarf", "von 26 Ortsbezirken", ",d")
    row()
    chart(
        "Ladeversorgung nach Ortsbezirk",
        "deck_geojson",
        7,
        62,
        geojson="geo",
        mapbox_style=HELL,
        viewport=dict(longitude=8.255, latitude=50.077, zoom=10.4, bearing=0, pitch=0),
        autozoom=True,
        filled=True,
        stroked=True,
        extruded=False,
        fill_color_picker=dict(r=0, g=0, b=0, a=0),
        stroke_color_picker=dict(r=255, g=255, b=255, a=1),
        line_width=2,
    )
    text(
        "## So liest man die Karte\n\n"
        "Die Farbe zeigt, wie viele E-Fahrzeuge (BEV und PHEV) sich einen öffentlichen Ladepunkt teilen. "
        "**Ladehubs ab 50 Ladepunkten sind herausgerechnet**, weil dort Fahrzeuge aus der ganzen Stadt laden können.\n\n"
        "- **Gut (grün)**: bis 10 (Richtwert der EU von 2014)\n"
        "- **Angespannt (lila)**: über 10 bis 20\n"
        "- **Nachholbedarf (orange)**: über 20 oder kein Ladepunkt\n\n"
        "Stand 2025 zählen zwei Orte als Ladehub: das Parkhaus Elsässer Platz mit 422 und die Tiefgarage Kurhaus mit 60 Ladepunkten.\n\n"
        "Private Wallboxen und die Auslastung sind nicht erfasst.",
        5,
        62,
    )
    tab("Bedarf")
    row()
    number(quote, "Mit Ladehubs", "E-Fahrzeuge je Ladepunkt", ",.1f")
    number(quote_oh, "Ohne Ladehubs", "E-Fahrzeuge je Ladepunkt", ",.1f")
    number(afir, "Ladeleistung in %", "der EU-Vorgabe, ohne Ladehubs", ",.0f")
    number(fehlend, "Fehlende Punkte", "bis zum Richtwert je Bezirk", ",d")
    row()
    balken(
        "E-Fahrzeuge je Ladepunkt, ohne Ladehubs",
        quote_oh, 6, 90, BLAU, (10, "Richtwert 10"),
    )
    balken(
        "Ladeleistung in % der EU-Vorgabe, ohne Ladehubs",
        afir, 6, 90, GRUEN, (100, "Vorgabe 100 %"), ",.0f",
    )

    tab("Entwicklung")
    row()
    linie("Bestand an BEV und PHEV", [bev, phev], 6, 50)
    linie("Öffentliche Ladepunkte mit und ohne Ladehubs", [lp, lp_oh], 6, 50)
    row()
    linie("E-Fahrzeuge je Ladepunkt im Zeitverlauf", [quote, quote_oh], 6, 50, ",.1f")
    linie("Ortsbezirke mit Nachholbedarf", [nachhol], 6, 50)

    tab("Wohnortnähe")
    row()
    text(
        "## Ladepunkte im Umkreis von 200 m um Wohngebiete\n\n"
        "Das Parkhaus Elsässer Platz liegt 78 m vom nächsten Wohngebiet entfernt und zählt mit. "
        "\"Zusätzlich ohne Ladehubs\" zeigt, was ohne die beiden großen Standorte übrig bleibt. "
        "Die beiden Zahlen rechnen nur mit diesen wohnortnahen Ladepunkten.",
        6,
        24,
    )
    number(quote_wohn, "Je wohnortnahem Punkt", "E-Fahrzeuge, ohne Ladehubs", ",.1f")
    number(nachhol_wohn, "Nachholbedarf wohnortnah", "Bezirke mit einer Quote über 20", ",d")
    row()
    tabelle(
        "Wohnortnahe Versorgung nach Ortsbezirk",
        [lp]
        + [
            metric(f"SUM({c})", label)
            for c, label in [
                ("wohnnah", "Im Wohnumfeld"),
                ("ohne_bahn", "Ohne Bahnhöfe"),
                ("ohne_zentrum", "Ohne Einkaufszentren"),
                ("gefiltert", "Ohne beide"),
                ("gefiltert_ohne_hub", "Zusätzlich ohne Ladehubs"),
                ("sammel", "Sammelkoordinate"),
                ("ladepunkte_dc", "DC"),
            ]
        ]
        + [quote_wohn],
        80,
    )

    tab("Alle Werte")
    row()
    tabelle(
        "Versorgung und Struktur nach Ortsbezirk",
        [
            quote_oh,
            fehlend,
            afir,
            bev,
            phev,
            lp,
            lp_oh,
            metric("SUM(neue_bev)", "Neue BEV"),
            metric("SUM(einwohner)", "Einwohner"),
            metric("ROUND(AVG(alter_jahre),1)", "Ø Alter"),
            metric("AVG(klein_pct)", "1–2 Wohnungen %"),
            metric("AVG(senioren_pct)", "65+ %"),
            metric("AVG(lp_1000)", "LP je 1.000 Einwohner"),
            metric("AVG(lp_wohnungen)", "LP je 1.000 Wohnungen"),
        ],
        90,
        groupby=("bezirk", "klasse"),
    )

    filters = []
    for name, label, default, excluded in [
        ("jahr", "Jahr", [NEUESTES_JAHR], trend),
        ("bezirk", "Ortsbezirk", [], []),
    ]:
        mask = dict(
            extraFormData={"filters": [dict(col=name, op="IN", val=default)]}
            if default
            else {},
            filterState=dict(value=default or None),
        )
        filters.append(
            dict(
                id="NATIVE_FILTER-" + name,
                name=label,
                filterType="filter_select",
                type="NATIVE_FILTER",
                targets=[dict(datasetId=ds.id, column=dict(name=name))],
                scope=dict(rootPath=["ROOT_ID"], excluded=excluded),
                defaultDataMask=mask,
                controlValues=dict(
                    multiSelect=name == "bezirk",
                    enableEmptyFilter=name == "jahr",
                    defaultToFirstItem=False,
                ),
                cascadeParentIds=[],
            )
        )
    dash.position_json = json.dumps(layout)
    dash.json_metadata = json.dumps(
        dict(
            native_filter_configuration=filters,
            label_colors={
                "BEV": BLAU,
                "PHEV": "#8250CC",
                "Ladepunkte": GRUEN,
                "Ladepunkte ohne Ladehubs": "#C65B13",
                "E-Fahrzeuge je Ladepunkt": BLAU,
                "E-Fahrzeuge je Ladepunkt ohne Ladehubs": "#C65B13",
                "Ladeleistung in % der EU-Vorgabe": GRUEN,
                "Bezirke mit Nachholbedarf": "#B8520D",
            },
        )
    )
    session.add(dash)
    session.commit()
    print(dash.id)
