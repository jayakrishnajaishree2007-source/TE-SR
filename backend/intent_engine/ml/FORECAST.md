# Link health forecaster

Predicts, for every lab link, whether it will **fail** (go down) or **degrade** (utilisation ≥ 90%, loss ≥ 5%,
or RTT ≥ 5× its own baseline and ≥ 5 ms above it) within the next **30 s**, from the link's last 60 s of
telemetry. The assurance loop uses it to move intents off a link *before* the SLA breaks.

Results on held-out data: [FORECAST_EVALUATION.md](FORECAST_EVALUATION.md).

## Why a separate model

The congestion models in `backend/main.py` (XGBoost / RF / MLP / hybrids) classify the load a path carries *now*,
and were trained on public datasets mapped onto 20 features. Link failure risk used to be a rule on the current
state (down → HIGH, lossy → MEDIUM). Neither looks ahead, and neither learned from this network. The forecaster
is trained on telemetry recorded on this lab while faults happen, so it learns what comes *before* trouble here.

## Pipeline

| Step | Code |
|---|---|
| Telemetry every cycle: link state, utilisation, RTT and loss (ping burst), tbf queue drops and backlog, interface errors | `telemetry.py` (`LabTelemetry.sample`) |
| Rolling per-link history | `forecast.py` (`LinkHistory`) |
| 25 features from the last 60 s: levels, maxima, trends (slopes), loss persistence, queue build-up, flap count, time since last down | `forecast.py` (`link_features`) |
| Labels from the next 30 s as observed (not from the injector) | `forecast.py` (`label_future`) |
| Training data: fault-injection campaign on the running lab | `tools/chaos/campaign.py` |
| Training and evaluation (time split, comparison with the old rules) | `forecast_train.py` |
| Live use: per-link outlook, path forecast, penalty in path scoring, `forecast` assurance check, proactive re-evaluation | `forecast.py`, `telemetry.py` (`path_risk`), `assurance.py` |
| API: `GET /api/forecast/links`, `GET /api/forecast/model`, what-if faults `GET/POST/DELETE /api/lab/faults` | `assurance.py`, `faults.py` |
| Dashboard: **Failure Forecast** page | `frontend/src/pages/LinkForecast.jsx` |

## Fault-injection campaign

`tools/chaos/campaign.py` runs on the live lab and records `telemetry.jsonl` (the same snapshots the controller
sees) and `events.jsonl` (ground truth, used only for reporting). Episodes, on random IS-IS links, one to three at
a time, with background traffic always on:

| Episode | What happens | What the model should learn |
|---|---|---|
| `degrade_then_fail` | loss creeps up 0.5% → 12% (dirty optic), sometimes short flaps, then the link dies for 15–40 s | rising loss and flaps come before failures |
| `sudden_fail` | the link dies with no warning | nothing can predict a cut fibre: kept in on purpose |
| `congestion_ramp` | real iperf3 TCP over the link climbs 30% → 120% of its shaped capacity | utilisation trend, queue build-up and RTT growth come before saturation |
| `microburst` | 4–6 s over capacity, then quiet | short bursts are not lasting trouble |
| `transient_loss` | 1–4% loss for a few seconds, then clean | false alarms |
| `flap_recover` | one 2 s flap, then fine | a single flap is not always the end |

Loss uses iptables `statistic` drop where the router image has iptables, otherwise `tc netem` (the FRR 10.5 image
has no iptables; the link's tbf shaper is re-attached under netem). Failures use `ip link set down`; load uses
iperf3 inside the routers (or a sidecar container sharing the router's network namespace when the image has no
iperf3). Everything is undone on exit.

## How the controller uses it

* **Path scoring.** `path_risk` adds `200 × P(fail) + 100 × P(degrade)` of the path to the candidate's live
  score, and a predicted hop raises the path's failure risk to MEDIUM (`failure_basis: forecast`). A healthy
  alternative therefore wins before the risky path has any visible problem.
* **Assurance.** New `forecast` check: AT_RISK when a hop is predicted to fail or degrade.
* **Proactive re-evaluation.** When the forecast flags the path two cycles in a row (`ASSURANCE_FORECAST_CYCLES`)
  or once with probability ≥ 0.8 (`ASSURANCE_FORECAST_URGENT_P`), the intent is re-evaluated at once with
  trigger `predicted`, instead of waiting for three AT_RISK cycles or a violation. The usual hysteresis,
  cooldown and flap damping still apply.

`LINK_FORECAST=0` turns the forecaster off (rules only). `LINK_FORECAST_MODEL` points at another model file.
`FORECAST_FAIL_THRESHOLD` / `FORECAST_DEGRADE_THRESHOLD` override the thresholds chosen on validation data.

## Retrain

```bash
cd ~/sr-project
TOPOLOGY=isp .venv/bin/python -m tools.chaos.campaign --minutes 75 --out backend/data/forecast/run-$(date +%Y%m%d-%H%M)
.venv/bin/python -m backend.intent_engine.forecast_train backend/data/forecast/run-*
```

The trainer writes `link_forecast_model.joblib`, `link_forecast_model_evaluation.json` and
`FORECAST_EVALUATION.md` next to this file. Restart the backend to load a new model.

## End-to-end test on the SR-MPLS lab (Dec 12, 2026)

Intent: voice, Central subscribers (AGG4) to South subscribers 1 (AGG6), max 30 ms. Deployed path
AGG4 → P1 → P2 → P6 → AGG6, pushed as `encap mpls 16002/16026` at AGG4 (SR-TE policy color 1008 active).
Ping at 0.2 s between the sites throughout.

| Test | What happened |
|---|---|
| Slow failure on C7 (P2–P6): 3% loss, then 8%, then down | Forecaster put C7 at p_fail 0.95 seven seconds after the loss started; the intent went AT_RISK and was rerouted *proactively* to AGG4 → P1 → P5 → AGG6 (16005/16026) about 25 s in, 57 s before C7 went down. 6 of 1,045 pings lost, all before the reroute; none when the link failed. |
| Sudden failure on C6 (P1–P5), no warning | Not predictable (as expected). BFD + IS-IS rerouted in 0.4 s (2 pings lost); the intent went VIOLATED and was moved by the normal reactive re-evaluation 28 s later. |

Fixed after the test: the fault API rejected JSON bodies (422), segment lists computed while a link was
down could be pulled off the path when it recovered, and SR deployments were labelled "policy routing".

Re-run after the fixes (same day): fault API 200 with netem applied; deployment records say SR-MPLS with the
pushed labels; slow failure on C7 rerouted proactively 74 s before the link went down (4 of 1,125 pings lost);
after a reroute computed with C6 down the headend pushed 16002/16006/16005/16026, and when C6 recovered the
traffic stayed on the planned path (no second violation for 95 s).
