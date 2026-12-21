"""Erzeugt CSV, SQLite und eine portable Ansicht aus Jahreswerten."""
import csv, json, sqlite3, random, sys
from pathlib import Path

areas = json.loads(Path("grenzen.json").read_text())
columns = "bezirk jahr bev ladepunkte neue_bev einwohner alter efh".split()


def demo():
    rng = random.Random(6)
    for name in areas:
        pop = rng.randint(2000, 21000)
        cars = int(pop * rng.uniform(.015, .048))
        points = round(cars / rng.uniform(8, 48))
        age, houses = rng.randint(37, 51), int(pop * rng.uniform(.02, .25))
        for i in range(5):
            yield [name, 2021+i, round(cars*[.18,.34,.58,.76,1][i]),
                   0 if name == 'Heßloch' else round(points*(.32+.17*i)),
                   round(cars*(.12+.022*i)) if i else None,
                   pop + i*25, age+i*.1, houses+i*6]


def validate(rows):
    seen = set()
    for name, year, cars, points, new, pop, age, houses in rows:
        key = name, year
        if name not in areas or key in seen or year < 2021:
            raise ValueError(key)
        seen.add(key)
        if min(cars, points, houses) < 0 or pop <= 0 or not 0 < age < 110 or (new is not None and new < 0):
            raise ValueError(key)
    if not seen or len(seen) != len(areas)*(max(y for _,y in seen)-2020):
        raise ValueError("Für jedes Jahr ab 2021 alle 26 Bezirke angeben")


def load(path):
    with open(path, encoding="utf-8-sig") as src:
        reader = csv.DictReader(src)
        if reader.fieldnames != columns:
            raise ValueError(columns)
        return [[r[k] if k=='bezirk' else float(r[k]) if k=='alter' else
                 None if k=='neue_bev' and not r[k] else int(r[k]) for k in columns] for r in reader]


if __name__ == "__main__":
    sample = len(sys.argv)==1
    rows = list(demo()) if sample else load(sys.argv[1])
    validate(rows)
    with open('werte.csv','w',newline='') as dst:
        writer=csv.writer(dst)
        writer.writerow(columns)
        writer.writerows(rows)
    with sqlite3.connect('monitor.db') as db:
        db.execute('DROP TABLE IF EXISTS monitor')
        db.execute('CREATE TABLE monitor(bezirk TEXT, jahr INTEGER, bev INTEGER, ladepunkte INTEGER, neue_bev INTEGER, einwohner INTEGER, alter_jahre REAL, efh INTEGER, quote REAL, geo TEXT, PRIMARY KEY(bezirk,jahr))')
        for r in rows:
            ratio = r[2]/r[3] if r[3] else None
            geo = dict(type="Feature",properties=dict(bezirk=r[0],quote=ratio),geometry=dict(type="Polygon",coordinates=[areas[r[0]]]))
            db.execute('INSERT INTO monitor VALUES(?,?,?,?,?,?,?,?,?,?)',r+[ratio,json.dumps(geo)])
    template=Path('vorlage.html').read_text()
    Path('index.html').write_text(template.replace('ROWS_HERE',json.dumps(rows)).replace('MAP_HERE',json.dumps(areas)).replace('STATUS_HERE','Simulierte Daten' if sample else 'CSV-Import'))
