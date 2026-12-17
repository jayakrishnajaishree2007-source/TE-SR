# Assurance engine ML: SLA breach risk + telemetry anomaly detection

Trained 2026-12-17T08:57:26Z with `python3 -m backend.intent_engine.sla_risk_train` on run-pc-1
(recorded lab telemetry with injected faults). Method: see the module docstring of `sla_risk_train.py`.

## SLA breach risk (per deployed intent)

300 intents on candidate paths of the ISP lab, limits drawn from typical requests. Rows only while the
SLA is still met; label = breached within the label window that follows (30 s, a training
setting, not a promised warning time). Rows: 179577 train, 42725 validation,
79276 test (positives in test: 4322, base rate 0.0545).
Link forecaster used as an input: True. Decision threshold (picked on validation): 0.85.

Test period (last 30 % of the timeline, never seen in training):

| Predictor | PR-AUC | Precision | Recall | F1 |
|---|---|---|---|---|
| **This model** (HistGradientBoostingClassifier) | 0.281 | 0.462 | 0.168 | 0.247 |
| Rules used before (util ≥ 70 %, any loss, RTT ≥ 80 % of limit, forecaster flag) | 0.116 | 0.293 | 0.258 | 0.274 |
| Link forecaster alone (path probability) | 0.229 | 0.358 | 0.229 | 0.279 |

Per breach (an intent going from met to breached):

| Predictor | Breaches | Flagged while still met | False alarms / intent-hour |
|---|---|---|---|
| This model | 996 | 344 (0.345) | 7.97 |
| Rules used before | 996 | 513 (0.515) | 25.35 |

Most useful inputs (permutation importance, PR-AUC drop on test):

| Feature | Importance |
|---|---|
| `fc_p_trouble_max` | 0.1501 |
| `lat_used_frac` | 0.0924 |
| `fc_p_trouble_path` | 0.0535 |
| `hops` | 0.0136 |
| `util_used_frac` | 0.0111 |
| `max_util_std` | 0.0107 |
| `max_rtt_ratio_now` | 0.009 |
| `max_rtt_ratio_max` | 0.0055 |

## Telemetry anomaly detector (per link)

IsolationForest (fitted on healthy periods only), 29005 healthy link samples. Threshold = the score that 1 % of
healthy validation samples fall below (-0.6773).

Injected faults in the test period, flagged on the faulty link after the fault started but **before** the ordinary
checks could see it (link still up and not yet congested, lossy or slow; at most 120 s):

| Fault kind | Faults | Flagged | Share |
|---|---|---|---|
| congestion_ramp | 5 | 4 | 80% |
| degrade_then_fail | 7 | 0 | 0% |
| flap_recover | 4 | 1 | 25% |
| microburst | 4 | 4 | 100% |
| sudden_fail | 4 | 0 | 0% |
| transient_loss | 3 | 0 | 0% |

Overall 0.333; false alarms on healthy test samples: 0.0122.

## Honest limits

* One recorded campaign (75 min, 48 links). The intents are synthetic (real telemetry, drawn limits); assurance
  history from the live lab (`assurance_samples`) can be added as training data once it has breaches in it.
* It predicts gradual trouble (rising load, loss, delay, unstable links). A sudden cut gives no warning; BFD and
  TI-LFA on the routers handle that. No fixed warning time is claimed.
* Path delay is the sum of per-link pings, path loss combines per-link loss; the live check also pings end to end.
