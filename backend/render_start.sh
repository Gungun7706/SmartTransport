#!/usr/bin/env bash
# Render start script for SmartTransport Backend
set -o errexit

# Ensure tables exist and demo data is seeded (idempotent)
python seed.py

# Start FastAPI with Uvicorn
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 2 --proxy-headers --forwarded-allow-ips '*'
