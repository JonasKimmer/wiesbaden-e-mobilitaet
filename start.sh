#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -e .env ]; then
  (umask 077; for key in IMPORT_PASSWORD ADMIN_PASSWORD SUPERSET_SECRET_KEY; do
    echo "$key=$(openssl rand -hex 36)"
  done > .env)
fi
mkdir -p runtime
chmod 755 runtime
docker compose up -d --build
echo "Portal http://localhost:${PORTAL_PORT:-3000} | Superset http://localhost:${SUPERSET_PORT:-8088}/superset/dashboard/wiesbaden/ (admin). Passwörter stehen in .env"
