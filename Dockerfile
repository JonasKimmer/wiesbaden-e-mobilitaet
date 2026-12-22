FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=cert if [ -f /run/secrets/cert ]; then export PIP_CERT=/run/secrets/cert; fi; pip install --no-cache-dir -r requirements.txt
COPY *.py *.html ./
COPY static static
COPY data data
CMD ["gunicorn","--bind=0.0.0.0:3000","--timeout=120","--threads=4","portal:app"]
