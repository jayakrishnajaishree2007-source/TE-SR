#!/bin/bash
source /home/jayakrishna/sr-project/.venv/bin/activate
cd /home/jayakrishna/sr-project
exec uvicorn backend.main:app --host 0.0.0.0 --port 8000 2>&1 | tee /tmp/backend.log

