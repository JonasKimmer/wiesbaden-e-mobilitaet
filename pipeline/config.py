"""Zentrale Einstellungen der Datenstrecke."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

# Erstes Auswertungsjahr (Kfz-Bestand liegt ab 31.12.2021 vor)
FIRST_YEAR = 2021

# Ziel-Datenbank, die Superset liest (siehe docker-compose.yml).
# Port 5433, damit eine evtl. lokal installierte Postgres-Instanz nicht stört.
DATABASE_URL = os.environ.get("EMOB_DATABASE_URL", "postgresql+psycopg://emob:emob@localhost:5433/emob")
DB_SCHEMA = "emob"

# Antriebsarten, die als "E-Fahrzeug" mit Ladebedarf zählen.
# BEV = reines Batteriefahrzeug, PHEV = Plug-in-Hybrid (lädt ebenfalls extern).
# HEV (Vollhybrid ohne Stecker) zählt bewusst NICHT dazu.
E_ANTRIEBE = ["BEV", "PHEV"]

# Ab so vielen Ladepunkten an einem Standort sprechen wir von einem "Ladehub"
# (z. B. Parkhaus Elsässer Platz mit 422 Ladepunkten). Hubs versorgen die ganze
# Stadt und verzerren die Kennzahl ihres Ortsbezirks – deshalb gibt es die
# Kernkennzahl zusätzlich "ohne Hubs".
HUB_MIN_LADEPUNKTE = 50

# AFIR – Verordnung (EU) 2023/1804, Art. 3 (gilt seit 13.04.2024): flottenbasierte Vorgabe für
# öffentlich zugängliche Ladeleistung je zugelassenem Fahrzeug.
AFIR_KW_JE_BEV = 1.3
AFIR_KW_JE_PHEV = 0.8
