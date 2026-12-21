"""Lädt ergänzende Strukturdaten von der Open-Data-Plattform Wiesbaden.

Quelle: https://opendata.cloud.wiesbaden.de (Lizenz CC BY 4.0, Amt für Statistik
und Stadtforschung Wiesbaden).

Die Datensätze werden nicht über feste IDs, sondern über ihren Titel gesucht
(z. B. "Kurzinfo Bevölkerungsbestand nach Ortsbezirken in Wiesbaden - Dezember 2025").
Dadurch findet das Skript bei der jährlichen Aktualisierung neue Jahrgänge
automatisch, sobald das Amt sie veröffentlicht.

Aufruf:  python pipeline/fetch_opendata.py
Ergebnis: Dateien in data/raw/opendata/ und eine Quellenliste quellen.csv
"""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import requests

from config import FIRST_YEAR, RAW_DIR

API = "https://opendata.cloud.wiesbaden.de/api/hub/search"
OUT_DIR = RAW_DIR / "opendata"
TIMEOUT = 60
# Die Plattform lehnt den Standard-User-Agent von "requests" ab (HTTP 403).
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "emob-wiesbaden-pipeline/1.0 (Open Data Hackathon)"

# Titelmuster der Monats-Kurzinfos; {year} wird ersetzt. Wir nehmen jeweils den
# Dezember-Stand, weil Kfz-Bestand und Ladepunkte ebenfalls zum 31.12. ausgewertet werden.
MONTHLY_SERIES = {
    "bevoelkerung": "Kurzinfo Bevölkerungsbestand nach Ortsbezirken in Wiesbaden - Dezember {year}",
    "durchschnittsalter": "Kurzinfo Durchschnittsalter nach Ortsbezirken in Wiesbaden - Dezember {year}",
}
# Gesamtstädtische Altersgruppen 2010 ff. (ein Datensatz, wird jährlich fortgeschrieben)
FIXED_DATASETS = {"altersgruppen_gesamtstadt": "bevoelkerung-kapital5-alter"}


def _title(ds: dict) -> str:
    t = ds.get("title") or {}
    return t.get("de") or next(iter(t.values()), "")


def find_dataset(title: str) -> dict | None:
    """Sucht einen Datensatz mit exakt diesem Titel über die Such-API."""
    r = SESSION.get(f"{API}/search", params={"q": title, "filter": "dataset", "limit": 20}, timeout=TIMEOUT)
    r.raise_for_status()
    for ds in r.json()["result"]["results"]:
        if _title(ds).strip() == title:
            return ds
    return None


def get_dataset(dataset_id: str) -> dict:
    r = SESSION.get(f"{API}/datasets/{dataset_id}", timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()["result"]


def pick_distribution(ds: dict, preferred=("CSV", "XLSX")) -> tuple[str, str]:
    """Gibt (Format, Download-URL) der bevorzugten Distribution zurück."""
    dists = ds.get("distributions") or []
    for fmt in preferred:
        for d in dists:
            if ((d.get("format") or {}).get("id") or "").upper() == fmt:
                urls = d.get("download_url") or d.get("access_url") or []
                url = urls[0] if isinstance(urls, list) else urls
                return fmt.lower(), url.replace("/store//", "/store/")
    raise ValueError(f"Keine passende Distribution für {_title(ds)}")


def download(url: str, target: Path) -> None:
    r = SESSION.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    target.write_bytes(r.content)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sources: list[dict] = []
    last_year = dt.date.today().year

    for key, pattern in MONTHLY_SERIES.items():
        for year in range(FIRST_YEAR, last_year + 1):
            title = pattern.format(year=year)
            ds = find_dataset(title)
            if ds is None:
                print(f"  – nicht gefunden: {title}")
                continue
            fmt, url = pick_distribution(ds)
            target = OUT_DIR / f"{key}_{year}-12.{fmt}"
            download(url, target)
            if fmt == "xlsx":
                # build.py liest die Jahresdateien als CSV: Excel-Lieferungen gleich umwandeln
                import pandas as pd
                csv_target = target.with_suffix(".csv")
                pd.read_excel(target).to_csv(csv_target, sep=";", index=False, encoding="utf-8-sig")
                target.unlink()
                target = csv_target
            sources.append({"datei": target.name, "titel": title, "dataset_id": ds["id"], "url": url})
            print(f"  ✓ {target.name}")

    for key, dataset_id in FIXED_DATASETS.items():
        ds = get_dataset(dataset_id)
        fmt, url = pick_distribution(ds, preferred=("CSV", "XLSX"))
        target = OUT_DIR / f"{key}.{fmt}"
        download(url, target)
        sources.append({"datei": target.name, "titel": _title(ds), "dataset_id": dataset_id, "url": url})
        print(f"  ✓ {target.name}")

    with open(OUT_DIR / "quellen.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["datei", "titel", "dataset_id", "url"])
        w.writeheader()
        w.writerows(sources)
    print(f"{len(sources)} Dateien nach {OUT_DIR} geladen (Abruf {dt.date.today():%d.%m.%Y}).")


if __name__ == "__main__":
    main()
