"""Probe für die jährliche Aktualisierung (Anforderung A2).

Simuliert, dass der letzte Jahrgang noch nicht geliefert ist, und spielt ihn danach als neue Lieferung ein:
  1. Kopie des Projekts ohne den letzten Jahrgang (Kfz, Neuzulassungen, Ladepunkte, Open Data) rechnen und testen.
  2. Den Jahrgang wieder hinzufügen, erneut rechnen und testen.
  3. Die Ergebnisse müssen Byte für Byte denen des Projekts entsprechen. Am Code wird nichts geändert.

Aufruf:  .venv/bin/python tests/jahrgangsprobe.py
Schreibt nur in ein temporäres Verzeichnis, Datenbank und Dashboard bleiben unberührt.
"""
from __future__ import annotations

import filecmp
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def lauf(ordner: Path, schritt: str) -> None:
    for befehl in ([PY, "pipeline/build.py", "--no-db"], [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"]):
        r = subprocess.run(befehl, cwd=ordner, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"{schritt}: {' '.join(befehl[1:])} fehlgeschlagen\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
    print(f"  ✓ {schritt}: Datenstrecke und Tests ohne Fehler")


def main() -> None:
    kfz = pd.read_csv(ROOT / "data/raw/kfz_bestand_antriebsart.csv", dtype=str)
    jahr = kfz.datum.str[:4].max()
    print(f"Jahrgangsprobe: {jahr} zunächst weglassen, dann als neue Lieferung einspielen")

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        for teil in ["pipeline", "tests"]:
            shutil.copytree(ROOT / teil, p / teil, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "data/raw", p / "data/raw")
        (p / "data/processed").mkdir()
        raw = p / "data/raw"

        # 1. Stand vor der Lieferung
        for f in ["kfz_bestand_antriebsart.csv", "kfz_neuzulassungen_antriebsart.csv"]:
            d = pd.read_csv(raw / f, dtype=str)
            d[d.datum < f"{jahr}-01-01"].to_csv(raw / f, index=False)
        lp = pd.read_csv(raw / "ladeinfrastruktur_ladepunkte.csv", sep=";", dtype=str)
        lp[lp.inbetriebnahmedatum < f"{jahr}-01-01"].to_csv(raw / "ladeinfrastruktur_ladepunkte.csv", sep=";", index=False)
        for f in (raw / "opendata").glob(f"*_{jahr}-12.csv"):
            f.unlink()
        lauf(p, f"Stand bis {int(jahr) - 1}")

        # 2. Lieferung einspielen
        shutil.rmtree(raw)
        shutil.copytree(ROOT / "data/raw", raw)
        lauf(p, f"nach Lieferung {jahr}")

        # 3. Vergleich mit dem Projekt (dessen CSV vorher mit build.py --no-db aktuell halten)
        abweichend = [f.name for f in sorted((p / "data/processed").glob("*.csv"))
                      if not filecmp.cmp(f, ROOT / "data/processed" / f.name, shallow=False)]
        if abweichend:
            sys.exit(f"  ✗ Ergebnisse weichen ab: {', '.join(abweichend)}")
        n = len(list((p / "data/processed").glob("*.csv")))
        print(f"  ✓ alle {n} Ergebnisdateien gleich wie im Projekt, ohne Änderung am Code")


if __name__ == "__main__":
    main()
