"""CSV-Vollbestände validieren und einen neuen SQLite-Snapshot erstellen."""

import json, sqlite3, os, tempfile
from pathlib import Path
import pandas as pd
import numpy as np
import shapely as geo
from pyproj import Transformer

BASE = Path("data")
ROOT = Path(os.getenv("WI_DIR", "runtime"))
ID = "ortsbezirk_id"
KEY = [ID, "jahr"]
SOURCES = {
    k: next(BASE.glob(k + "*.csv"))
    for k in [
        "kfz_bestand",
        "kfz_neu",
        "ladeinfrastruktur",
        "wohnungs",
        "bevoelkerung",
        "bezirke",
        "umfeld",
        "zentren",
    ]
}
UPLOAD = list(SOURCES)[:5]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(k, path):
    sep = ";" if k in ["ladeinfrastruktur", "wohnungs", "zentren"] else ","
    df = pd.read_csv(
        path, sep=sep, dtype={ID: str, "ladeeinrichtung_id": str, "postleitzahl": str}
    )
    check(
        list(df) == list(pd.read_csv(SOURCES[k], sep=sep, nrows=0)),
        f"{k}: Spalten oder Trennzeichen falsch",
    )
    check(len(df) > 0, "Leere Datei")
    if ID in df:
        df[ID] = df[ID].str.zfill(2)
    return df


def counts(df, cols):
    for col in cols:
        v = pd.to_numeric(df[col])
        check((v.ge(0) & v.mod(1).eq(0)).all(), f"{col}: nur ganze nichtnegative Werte")
        df[col] = v.astype(int)


def locations(l, u):
    tr = Transformer.from_crs(4326, 25832, always_xy=True).transform
    coords = l[["laengengrad", "breitengrad"]].astype(float)
    check(
        coords.laengengrad.between(7, 10).all()
        and coords.breitengrad.between(49, 51).all(),
        "Koordinaten prüfen",
    )
    check(l.sammelkoordinate.dtype == bool, "Sammelkoordinate muss true/false sein")
    points = geo.points(*tr(*coords.to_numpy().T))
    for label, field in zip(
        [
            "Wohngebiet",
            "Bahnhof",
            "Einkaufszentrum",
            "Bürogebäude",
            "Supermarkt/Kaufhaus",
        ],
        ["wohn", "bahn", "zentrum", "buero", "markt"],
    ):
        shapes = geo.transform(
            geo.from_wkt(u.loc[u.typ == label, "wkt"].to_numpy()), tr, interleaved=False
        )
        idx = geo.STRtree(shapes).nearest(points)
        dist = geo.distance(points, shapes[idx])
        l[field + "_m"] = np.where(l.sammelkoordinate, np.nan, dist)
        l[field] = (dist <= 200) & ~l.sammelkoordinate


def calculate(raw):
    a, b, l, d, p, g, u, _ = [raw[k].copy() for k in SOURCES]
    ids = set(g[ID])
    for k in UPLOAD:
        check(
            set(raw[k][ID]) <= ids | ({"00"} if k == "wohnungs" else {"99"}),
            k + ": unbekannte Bezirks-ID",
        )
    for t in (a, b):
        counts(t, ["fahrzeuge"])
        check(
            not t.duplicated([ID, "datum", "antriebsart"]).any(), "Doppelte Kfz-Zeile"
        )
        check(
            t.antriebsart.isin(
                ["Gas", "Sonstige", "HEV", "PHEV", "Verbrenner", "BEV"]
            ).all(),
            "Antriebsart unbekannt",
        )
        t["jahr"] = pd.to_datetime(t.datum, format="%Y-%m-%d", errors="raise").dt.year
    a = a[a.datum.str.endswith("-12-31") & a[ID].isin(ids)]
    years = sorted(a.jahr.unique())
    check(years == list(range(2021, max(years) + 1)), "Bestandsjahr fehlt")
    for y in years:
        check(
            set(a.loc[(a.jahr == y) & (a.antriebsart == "BEV"), ID]) == ids,
            f"{y}: BEV-Bestand für 26 Bezirke nötig",
        )
    check(b.datum.str.endswith("-12-31").all(), "Neuzulassungen zum Jahresende angeben")
    for t in (p, d):
        counts(t, ["jahr"])
        check(not t.duplicated(KEY).any(), "Doppelter Strukturwert")
    counts(p, ["einwohner", "ab65", "unter18"])
    check(
        (
            (p.ab65 + p.unter18 <= p.einwohner)
            & (p.einwohner > 0)
            & p.alter_jahre.between(0, 110)
        ).all(),
        "Bevölkerungswerte prüfen",
    )
    counts(d, list(d.columns[:4]))
    check((d.iloc[:, 2] + d.iloc[:, 3] == d.wohngebaeude).all(), "Gebäudesumme falsch")
    counts(l, ["ladepunkte", "ladepunkte_ac", "ladepunkte_dc"])
    check(
        l.ladeeinrichtung_id.notna().all() and l.ladeeinrichtung_id.is_unique,
        "Lade-ID fehlt oder doppelt",
    )
    check(
        (l.ladepunkte == l.ladepunkte_ac + l.ladepunkte_dc).all(),
        "AC + DC stimmt nicht",
    )
    check(
        l.status.eq("In Betrieb").all(), "Nur aktive Einrichtungen im Register zulässig"
    )
    l["start"] = pd.to_datetime(l.inbetriebnahmedatum, format="%Y-%m-%d").dt.year
    check(l.start.notna().all(), "Inbetriebnahmedatum fehlt")
    locations(l, u)
    g["flaeche_km2"] = (
        geo.area(
            geo.transform(
                geo.from_geojson(g.geometrie.to_numpy()),
                Transformer.from_crs(4326, 25832, always_xy=True).transform,
                interleaved=False,
            )
        )
        / 1e6
    )
    m = a.groupby(KEY).fahrzeuge.sum().rename("kfz").to_frame()
    for t, name in [(a, "bev"), (b, "neue_bev")]:
        m[name] = t[t.antriebsart == "BEV"].set_index(KEY).fahrzeuge
    for t in (d.drop(columns="ortsbezirk_name"), p):
        m = m.join(t.set_index(KEY))
    m = m.reset_index().merge(g, on=ID)
    for y in years:
        z = l[l.start <= y].copy()
        for col, mask in {
            "wohnnah": z.wohn,
            "ohne_bahn": z.wohn & ~z.bahn,
            "ohne_zentrum": z.wohn & ~z.zentrum,
            "gefiltert": z.wohn & ~z.bahn & ~z.zentrum,
            "sammel": z.sammelkoordinate,
        }.items():
            z[col] = z.ladepunkte.where(mask, 0)
        cols = "ladepunkte ladepunkte_ac ladepunkte_dc wohnnah ohne_bahn ohne_zentrum gefiltert sammel".split()
        totals = z.groupby(ID)[cols].sum()
        for col in cols:
            sel = m.jahr == y
            m.loc[sel, col] = m.loc[sel, ID].map(totals[col]).fillna(0)
    for col, n, den, f in [
        ("quote", "bev", "ladepunkte", 1),
        ("bev_pct", "bev", "kfz", 100),
        ("klein_pct", "1_2_wohnungen_im_gebaeude", "wohngebaeude", 100),
        ("senioren_pct", "ab65", "einwohner", 100),
        ("lp_1000", "ladepunkte", "einwohner", 1000),
        ("lp_wohnungen", "ladepunkte", "wohnungen", 1000),
        ("lp_km2", "ladepunkte", "flaeche_km2", 1),
        ("dc_pct", "ladepunkte_dc", "ladepunkte", 100),
        ("dichte", "einwohner", "flaeche_km2", 1),
    ]:
        m[col] = m[n] * f / m[den].replace(0, np.nan)
    m["geo"] = [
        json.dumps(
            dict(
                type="Feature",
                geometry=json.loads(r.geometrie),
                properties=dict(
                    bezirk=r.bezirk, quote=None if pd.isna(r.quote) else r.quote
                ),
            )
        )
        for r in m.itertuples()
    ]
    stats = []
    for y, t in m.groupby("jahr"):
        for scope, v in [("alle", t), ("ohne Sammelbezirk", t[t.sammel == 0])]:
            for x in ["klein_pct", "senioren_pct", "alter_jahre", "dichte"]:
                for target in ["lp_1000", "lp_wohnungen", "quote", "bev_pct", "lp_km2"]:
                    pair = v[[x, target]].dropna()
                    if len(pair) >= 3 and pair.nunique().min() > 1:
                        stats.append(
                            [y, scope, x, target, len(pair), pair.corr().iloc[0, 1]]
                        )
    return {
        "monitor": m.drop(columns="geometrie"),
        "standorte": l,
        "korrelationen": pd.DataFrame(
            stats, columns=["jahr", "auswahl", "merkmal", "kennzahl", "n", "pearson_r"]
        ),
    }


def build(src=BASE, dest=ROOT):
    dest.mkdir(exist_ok=True, parents=True)
    raw = {k: read(k, src / p.name) for k, p in SOURCES.items()}
    tables = calculate(raw)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        db = Path(tmp) / "monitor.db"
        with sqlite3.connect(db) as con:
            for name, t in {**raw, **tables}.items():
                t.to_sql(name, con, index=False)
                if name in tables:
                    t.to_csv(Path(tmp) / (name + ".csv"), index=False)
            con.execute(
                "CREATE UNIQUE INDEX bezirk_jahr ON monitor(ortsbezirk_id,jahr)"
            )
        con.close()
        db.chmod(0o644)
        for name in tables:
            os.replace(Path(tmp) / (name + ".csv"), dest / (name + ".csv"))
        os.replace(db, dest / "monitor.db")
    return tables["monitor"]


if __name__ == "__main__":
    print(build().groupby("jahr")[["bev", "ladepunkte", "wohnnah", "gefiltert"]].sum())
