# Offizielles Superset-6.1-Image (aktuelle Version, Stand 12/2026) + Postgres-Treiber (im Basis-Image nicht enthalten)
FROM apache/superset:6.1.0

USER root
RUN uv pip install --python /app/.venv/bin/python --no-cache psycopg2-binary
COPY --chmod=755 entrypoint.sh /app/entrypoint-emob.sh
USER superset

ENTRYPOINT ["/app/entrypoint-emob.sh"]
