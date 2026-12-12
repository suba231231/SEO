#!/usr/bin/env sh
set -eu
if command -v docker >/dev/null 2>&1; then
  docker compose up --build
else
  PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
fi
