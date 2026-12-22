"""Initialisierung innerhalb des lokalen Superset-6-Containers."""

import json
from superset.app import create_app

app = create_app()
with app.app_context():
    from superset import db
    from superset.models.core import Database
    from superset.models.slice import Slice
    from superset.models.dashboard import Dashboard
    from superset.connectors.sqla.models import SqlaTable

    session = db.session
    if session.query(Dashboard).filter_by(slug="wiesbaden").first():
        raise SystemExit(0)
    source = Database(
        database_name="Wiesbaden", sqlalchemy_uri="sqlite:////db/monitor.db"
    )
    session.add(source)
    session.flush()
    ds = SqlaTable(database=source, table_name="monitor")
    session.add(ds)
    session.flush()
    ds.fetch_metadata()
    session.flush()
    dash = Dashboard(
        dashboard_title="Wie elektrisch ist Wiesbaden unterwegs?",
        slug="wiesbaden",
        published=True,
    )
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": dict(type="ROOT", id="ROOT_ID", children=["GRID_ID"]),
        "GRID_ID": dict(type="GRID", id="GRID_ID", children=[], parents=["ROOT_ID"]),
    }

    def metric(sql, label):
        return dict(
            expressionType="SQL",
            sqlExpression=sql,
            label=label,
            hasCustomLabel=True,
            optionName="metric_" + label,
        )

    cars = metric("SUM(bev)", "BEV")
    plugs = metric("SUM(ladepunkte)", "Ladepunkte")
    ratio = metric("1.0*SUM(bev)/NULLIF(SUM(ladepunkte),0)", "BEV je Ladepunkt")

    def row():
        global rid
        rid = "ROW-" + str(len(layout))
        layout["GRID_ID"]["children"].append(rid)
        layout[rid] = dict(
            id=rid,
            type="ROW",
            parents=["ROOT_ID", "GRID_ID"],
            children=[],
            meta={"background": "BACKGROUND_TRANSPARENT"},
        )

    def chart(title, viz, width, height, **kw):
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
        key = "CHART-" + str(item.id)
        layout[rid]["children"].append(key)
        layout[key] = dict(
            type="CHART",
            id=key,
            parents=["ROOT_ID", "GRID_ID", rid],
            children=[],
            meta=dict(
                chartId=item.id,
                width=width,
                height=height,
                sliceName=title,
                uuid=str(item.uuid),
            ),
        )

    row()
    for m in [ratio, cars, plugs]:
        chart(
            m["label"],
            "big_number_total",
            4,
            17,
            metric=m,
            y_axis_format=",.1f" if m == ratio else ",d",
        )
    row()
    chart(
        "Ortsbezirke · Grenzen",
        "deck_geojson",
        6,
        48,
        geojson="geo",
        mapbox_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
        viewport=dict(longitude=8.255, latitude=50.077, zoom=10.4, bearing=0, pitch=0),
        autozoom=True,
        filled=True,
        stroked=True,
        fill_color_picker=dict(r=13, g=149, b=145, a=0.35),
        stroke_color_picker=dict(r=14, g=57, b=105, a=1),
        line_width=2,
    )
    trend = []
    for title, m in [("BEV im Bestand", cars), ("Öffentliche Ladepunkte", plugs)]:
        chart(
            title + " nach Jahr",
            "echarts_timeseries_line",
            3,
            48,
            x_axis="jahr",
            metrics=[m],
            groupby=[],
            show_value=True,
            markerEnabled=True,
            sort_series_type="name",
            sort_series_ascending=True,
        )
        trend.append(layout[layout[rid]["children"][-1]]["meta"]["chartId"])
    row()
    chart(
        "Versorgung und Struktur nach Ortsbezirk",
        "table",
        12,
        60,
        query_mode="aggregate",
        groupby=["bezirk"],
        metrics=[
            ratio,
            cars,
            plugs,
            metric("SUM(neue_bev)", "Neue BEV"),
            metric("SUM(einwohner)", "Einwohner"),
            metric("ROUND(AVG(alter_jahre),1)", "Ø Alter"),
            metric("AVG(klein_pct)", "1–2 Wohnungen %"),
            metric("AVG(senioren_pct)", "65+ %"),
            metric("AVG(lp_1000)", "LP je 1000 Einwohner"),
            metric("AVG(lp_wohnungen)", "LP je 1000 Wohnungen"),
        ],
        order_by_cols=[],
        include_search=True,
        page_length=26,
    )
    row()
    chart(
        "Wohnortnahe Versorgung · 200 m",
        "table",
        12,
        46,
        query_mode="aggregate",
        groupby=["bezirk"],
        metrics=[plugs]
        + [
            metric("SUM(" + c + ")", label)
            for c, label in [
                ("wohnnah", "Wohnnah"),
                ("ohne_bahn", "Ohne Bahn"),
                ("ohne_zentrum", "Ohne Einkaufszentren"),
                ("gefiltert", "Ohne beide"),
                ("sammel", "Unklare Lage"),
                ("ladepunkte_dc", "DC"),
            ]
        ],
        order_by_cols=[],
        include_search=True,
        page_length=26,
    )
    filters = []
    for col, name, default, excluded in [
        ("jahr", "Jahr", [2025], trend),
        ("bezirk", "Ortsbezirk", [], []),
    ]:
        mask = dict(
            extraFormData={"filters": [dict(col=col, op="IN", val=default)]}
            if default
            else {},
            filterState=dict(value=default or None),
        )
        filters.append(
            dict(
                id="NATIVE_FILTER-" + col,
                name=name,
                filterType="filter_select",
                type="NATIVE_FILTER",
                targets=[dict(datasetId=ds.id, column=dict(name=col))],
                scope=dict(rootPath=["ROOT_ID"], excluded=excluded),
                defaultDataMask=mask,
                controlValues=dict(
                    multiSelect=col == "bezirk",
                    enableEmptyFilter=col == "jahr",
                    defaultToFirstItem=False,
                ),
                cascadeParentIds=[],
            )
        )
    dash.position_json = json.dumps(layout)
    dash.json_metadata = json.dumps(dict(native_filter_configuration=filters))
    session.add(dash)
    session.commit()
    print(dash.id)
