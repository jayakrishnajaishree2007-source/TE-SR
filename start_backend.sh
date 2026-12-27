#!/bin/bash
cd "$(dirname "$0")" || exit 1
source .venv/bin/activate
exec uvicorn backend.main:app --host 0.0.0.0 --port 8000 2>&1 | tee /tmp/backend.log
