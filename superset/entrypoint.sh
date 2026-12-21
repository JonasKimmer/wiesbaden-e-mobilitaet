#!/usr/bin/env bash
# Initialisiert Superset beim ersten Start (idempotent) und startet den Webserver.
set -euo pipefail

superset db upgrade
superset fab create-admin \
  --username "${SUPERSET_ADMIN_USER}" --password "${SUPERSET_ADMIN_PASSWORD}" \
  --firstname Admin --lastname EMob --email admin@example.org || true
superset init

exec gunicorn --bind 0.0.0.0:8088 --workers 2 --threads 4 --timeout 120 \
  "superset.app:create_app()"
