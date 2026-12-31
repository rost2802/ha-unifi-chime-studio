#!/usr/bin/env sh
set -e

mkdir -p "${DATA_DIR:-/data}/audio/raw" "${DATA_DIR:-/data}/audio/exports"

exec uvicorn app.main:create_app \
  --factory \
  --host 0.0.0.0 \
  --port "${PORT:-8099}" \
  --proxy-headers \
  --forwarded-allow-ips="*"
