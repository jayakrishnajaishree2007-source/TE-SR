# TE-SR: Intent-Driven Traffic Engineering using Segment Routing

TE-SR is a closed-loop traffic engineering system. An administrator describes what a flow needs in plain English,
and the system turns it into a Segment Routing policy, deploys it on a live multi-router lab, and keeps checking
that the network still meets the request.

![Live Demo: an intent steered over the ISP backbone](docs/screenshots/live-demo-02-steer.png)

**Author:** Jayakrishna J

## How it works

```
 "North subscribers to the CDN, low latency, avoiding P3"
        │
        ▼
 1. Intent translation      plain English → validated, versioned policy
 2. Telemetry               live link state, load, delay, loss and errors
 3. ML prediction           congestion level and link-failure risk
 4. SR path computation     best route + SR label stack
 5. Policy validation       12 network policies checked before anything is deployed
 6. Route deployment        SR-MPLS label stack on the head-end router
 7. Assurance (every 10 s)  is the policy still satisfied?
        ├── yes → keep the route
        └── no  → re-evaluate: a new route or the next approved fallback (back to step 4)
```

Underneath the loop, BFD and TI-LFA repair a sudden link cut on their own, without waiting for the controller.

## Main results

| What | Result |
|---|---|
| Lab | 22-router ISP backbone (AS65000, 3 PoPs) with IS-IS, BGP and SR-MPLS |
| Link cut on a TI-LFA protected route | 10–30 ms of lost traffic |
| Silent link failure | about 29.6 s with plain IS-IS, 0.3–0.5 s with BFD |
| Early detection of degrading links | 13 of 28 with the ML forecaster, 7 of 28 with the old rules |
| SLA-breach risk model (PR-AUC) | 0.281, against 0.116 for the old rules |

These are lab measurements. The models see gradual degradation only: they cannot predict a sudden cut, and the
failure forecaster raises more false alarms than the rules it replaced. Details are in the
[forecaster](backend/intent_engine/ml/FORECAST_EVALUATION.md), [SLA risk](backend/intent_engine/ml/SLA_RISK.md) and
[worst-case](docs/worst-case-scenarios.md) reports.

## Repository layout

```
te-sr/
├── backend/               FastAPI controller
│   ├── main.py            API, path computation, congestion models
│   ├── intent_engine/     intents, policies, deployment, telemetry, assurance and their ML models
│   ├── topologies/        lab definitions: isp (22 routers) and enterprise (10 routers)
│   ├── tests/             automated tests (pytest)
│   └── smoke/             manual checks against a running backend
├── frontend/              React dashboard (port 3000)
├── traffic-generator/     React app for generating lab traffic (port 3001)
├── ml/                    congestion model research: data, training, evaluation, results
├── configs/               FRRouting configs and the scripts that generate them
├── docs/                  design documents and screenshots
├── tools/                 fault injection, failover measurements, MPLS kernel for WSL
├── topology.isp.clab.yml  Containerlab file for the ISP lab
├── topology.clab.yml      Containerlab file for the enterprise lab
└── start_services.sh      starts the backend and both web apps
```

## Getting started

You need Linux or WSL2 with Docker, [Containerlab](https://containerlab.dev), Python 3, Node.js and tmux. Real SR-MPLS
forwarding also needs a kernel with MPLS support, see [docs/mpls-kernel.md](docs/mpls-kernel.md).

```bash
# 1. Install
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
npm --prefix frontend install
npm --prefix traffic-generator install

# 2. Start the lab
sudo containerlab deploy -t topology.isp.clab.yml

# 3. Start the backend, dashboard and traffic generator
./start_services.sh                 # add SR_MPLS=1 in front on an MPLS kernel
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:3000 |
| Traffic generator | http://localhost:3001 |
| Backend API docs | http://localhost:8000/docs |

`start_services.sh` restarts its tmux sessions and frees ports 3000, 3001 and 8000 first.

## Tests

```bash
pip install -r backend/requirements-dev.txt
pytest
```

The tests do not need the lab to be running.

## Technology

Segment Routing (SR-MPLS), IS-IS, BGP, BFD and TI-LFA on FRRouting · Containerlab and Docker · Python, FastAPI and
SQLite · scikit-learn, XGBoost and PyTorch · React, Vite and Tailwind CSS

## More documentation

Start with the [documentation index](docs/README.md).
