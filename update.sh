#!/usr/bin/env bash
# Komplette Aktualisierung mit einem Befehl (z. B. einmal jährlich):
#   1. neue Kfz-/Ladepunkt-Dateien des Amts nach data/raw/ legen (gleiche Dateinamen)
#   2. ./update.sh
set -euo pipefail
cd "$(dirname "$0")"

[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }

docker compose up -d --build --wait
.venv/bin/python pipeline/fetch_opendata.py      # Bevölkerung & Alter von der Open-Data-Plattform
.venv/bin/python pipeline/build.py               # Kennzahlen berechnen, Prüfbericht, Datenbank laden
.venv/bin/python -m pytest -q               # Gegenproben: bricht ab, bevor falsche Zahlen ins Dashboard kommen
.venv/bin/python superset/setup_dashboard.py     # Datensätze/Diagramme/Dashboard (neu) anlegen

echo
echo "Prüfbericht: data/processed/pruefbericht.md"
echo "Dashboard:   http://localhost:8088/superset/dashboard/e-mobilitaet-wiesbaden/"
