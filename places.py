"""Group station buildings with their stops, retaining all original footprints."""
import csv
import shapely as geo
from pyproj import Transformer


def places(sites):
    def records(key, sep=","):
        with open(f"data/{key}.csv", encoding="utf-8-sig") as file:
            return list(csv.DictReader(file, delimiter=sep))

    tr = Transformer.from_crs(4326, 25832, always_xy=True).transform
    points = geo.points([tr(t["laengengrad"], t["breitengrad"]) for t in sites])
    districts = [(r["bezirk"], geo.from_geojson(r["geometrie"])) for r in records("bezirke")]
    addresses = {r["Quelle"].split(".org/")[1]: r for r in records("zentren", ";")}
    buildings = dict(zip("10260640 66286107 93598030 111366334 118303232 118303233 137530577 384744330".split(),
                         "10688209087 3175312896 2408291238 658704733 654156000 654156000 3175310453 428648266".split()))
    result = {}
    for r in sorted(records("umfeld"), key=lambda r: r["osm_id"]):
        if r["typ"] not in ("Bahnhof", "Einkaufszentrum"):
            continue
        shape = geo.from_wkt(r["wkt"])
        p = shape.representative_point()
        district = next((name for name, g in districts if g.covers(p)), None)
        if not district:
            continue
        key = r["osm_id"]
        address = addresses.get(key, {})
        if key.startswith("way/") and key[4:] in buildings:
            key = "node/" + buildings[key[4:]]
        entry = result.setdefault(key, dict(id=key, district=district, name=address.get("Name") or r["name"],
            address=address.get("Straße", ""), lat=p.y, lng=p.x, kind=r["typ"], hits=[]))
        mask = geo.distance(points, geo.transform(shape, tr, interleaved=False)) <= 200
        entry["hits"] = sorted(set(entry["hits"]).union(i for i, ok in enumerate(mask) if ok))
    return sorted(result.values(), key=lambda p: (p["district"], p["name"]))
