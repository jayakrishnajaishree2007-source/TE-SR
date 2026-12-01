#!/bin/bash
echo "=== Starting Persistent Services with tmux ==="

# Kill existing tmux sessions if any
tmux kill-session -t backend 2>/dev/null || true
tmux kill-session -t frontend 2>/dev/null || true
tmux kill-session -t trafficgen 2>/dev/null || true

# Kill ports just in case
fuser -k 8000/tcp 2>/dev/null || true
fuser -k 3000/tcp 2>/dev/null || true
fuser -k 3001/tcp 2>/dev/null || true
sleep 1

# Which lab is deployed? TOPOLOGY=enterprise|isp, or auto-detect from the running containers.
if [ -z "$TOPOLOGY" ]; then
  if docker ps --format '{{.Names}}' | grep -qx 'clab-sr-project-P1'; then TOPOLOGY=isp; else TOPOLOGY=enterprise; fi
fi
DATA=/home/jayakrishna/sr-project/backend/data
if [ "$TOPOLOGY" = "isp" ]; then
  ENVS="TOPOLOGY=isp INTENT_DB_PATH=$DATA/intents-isp.db POLICY_DEPLOY_STATE=$DATA/policy_deployments-isp.json"
else
  ENVS="TOPOLOGY=enterprise"
fi

# Start Backend
echo "Starting Backend on port 8000 in tmux:backend (topology: $TOPOLOGY)..."
tmux new-session -d -s backend "bash -c 'source /home/jayakrishna/sr-project/.venv/bin/activate && $ENVS uvicorn backend.main:app --host 0.0.0.0 --port 8000 2>&1 | tee /tmp/backend.log'"

# Start Frontend
echo "Starting Frontend on port 3000 in tmux:frontend..."
tmux new-session -d -s frontend "bash -c 'cd /home/jayakrishna/sr-project/frontend && npm run dev -- --host 0.0.0.0 --port 3000 2>&1 | tee /tmp/frontend.log'"

# Start Traffic Generator
echo "Starting Traffic Generator on port 3001 in tmux:trafficgen..."
tmux new-session -d -s trafficgen "bash -c 'cd /home/jayakrishna/sr-project/traffic-generator && npm run dev -- --host 0.0.0.0 --port 3001 2>&1 | tee /tmp/traffic_gen.log'"

sleep 5

echo "=== Active tmux Sessions ==="
tmux ls

echo "=== Listening Ports ==="
ss -tulpn | grep -E '3000|3001|8000'

echo "=== Service HTTP Checks ==="
curl -s http://localhost:8000/telemetry/live | grep -o '"status":"[^"]*"' || echo "Backend check failed"
curl -s -I http://localhost:3000/ | head -n 1 || echo "Frontend check failed"
curl -s -I http://localhost:3001/ | head -n 1 || echo "Traffic Generator check failed"

echo "=== All Services Up and Running in tmux ==="
