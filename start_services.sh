#!/bin/bash
ROOT="$(cd "$(dirname "$0")" && pwd)"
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

# Which lab? TOPOLOGY=isp (default) or TOPOLOGY=enterprise; without TOPOLOGY, enterprise only if its R1 container runs.
if [ -z "$TOPOLOGY" ]; then
  if docker ps --format "{{.Names}}" | grep -qx "clab-sr-project-R1"; then TOPOLOGY=enterprise; else TOPOLOGY=isp; fi
fi
DATA=$ROOT/backend/data
if [ "$TOPOLOGY" = "isp" ]; then
  ENVS="TOPOLOGY=isp INTENT_DB_PATH=$DATA/intents-isp.db POLICY_DEPLOY_STATE=$DATA/policy_deployments-isp.json"
else
  ENVS="TOPOLOGY=enterprise"
fi
# SR_MPLS=1 (MPLS kernel, see docs/mpls-kernel.md): SR-MPLS topology metadata + label-stack deployment
[ -n "$SR_MPLS" ] && ENVS="$ENVS SR_MPLS=$SR_MPLS"

# Start Backend
echo "Starting Backend on port 8000 in tmux:backend (topology: $TOPOLOGY)..."
tmux new-session -d -s backend "bash -c 'source $ROOT/.venv/bin/activate && $ENVS uvicorn backend.main:app --host 0.0.0.0 --port 8000 2>&1 | tee /tmp/backend.log'"

# Start Frontend
echo "Starting Frontend on port 3000 in tmux:frontend..."
tmux new-session -d -s frontend "bash -c 'cd $ROOT/frontend && npm run dev -- --host 0.0.0.0 --port 3000 2>&1 | tee /tmp/frontend.log'"

# Start Traffic Generator
echo "Starting Traffic Generator on port 3001 in tmux:trafficgen..."
tmux new-session -d -s trafficgen "bash -c 'cd $ROOT/traffic-generator && npm run dev -- --host 0.0.0.0 --port 3001 2>&1 | tee /tmp/traffic_gen.log'"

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
