#!/bin/bash
set -eu
: "${DEMO_PASSWORD:?Bitte DEMO_PASSWORD setzen}"
cd "$(dirname "$0")"
python3 build.py "$@"
docker run -d --name wi-demo -p 127.0.0.1:8088:8088 -v "$PWD:/demo:ro" -e SUPERSET_CONFIG_PATH=/demo/superset_config.py -e SUPERSET_SECRET_KEY="$(openssl rand -hex 36)" apache/superset:6.0.0 sleep infinity
docker exec wi-demo superset db upgrade
docker exec wi-demo superset fab create-admin --username demo --firstname Demo --lastname Wiesbaden --email demo@example.org --password "${DEMO_PASSWORD:?Bitte DEMO_PASSWORD setzen}"
docker exec wi-demo superset init
docker exec wi-demo python /demo/dashboard.py
docker exec -d wi-demo superset run -h 0.0.0.0 -p 8088 --with-threads
echo 'http://127.0.0.1:8088/superset/dashboard/wiesbaden/'
