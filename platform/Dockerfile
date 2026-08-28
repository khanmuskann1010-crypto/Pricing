# Portable image -- works on Render, Fly.io, Railway, a plain VPS, or
# just `docker run` locally. Nothing here is tied to a specific host;
# render.yaml is the only Render-specific file, and it's optional.
FROM python:3.12-slim

WORKDIR /app

# System deps for psycopg2 (Postgres driver) build/runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# $PORT is set by most PaaS hosts (Render, Railway, ...) and must be
# honored -- they route traffic to whatever port they tell the
# container to bind, not a fixed one. Falls back to 8000 for a plain
# `docker run` where $PORT isn't set.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
