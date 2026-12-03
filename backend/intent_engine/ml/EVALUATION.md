# Objective model evaluation

Trained 2026-12-03 09:13:15 on 6000 synthetic sentences in 0.9s (scikit-learn 1.9.1, model file 226 KB).

Micro F1 = how well stated objectives are found (precision and recall combined). Exact match = share of sentences where the whole objective set is right.

| Test set | Sentences | Rules F1 | Model F1 | Rules+model F1 | Rules exact | Rules+model exact |
|---|---|---|---|---|---|---|
| seen | 800 | 0.953 | 1.0 | 0.988 | 0.894 | 0.973 |
| unseen | 800 | 0.239 | 0.437 | 0.521 | 0.194 | 0.357 |
| hand | 16 | 0.545 | 0.714 | 0.759 | 0.375 | 0.625 |

## Per objective, unseen phrasings (F1)

| Objective | Rules | Model | Rules+model |
|---|---|---|---|
| MINIMIZE_LATENCY | 0.163 | 0.248 | 0.234 |
| MAXIMIZE_BANDWIDTH | 0.229 | 0.441 | 0.61 |
| MINIMIZE_PACKET_LOSS | 0.233 | 0.387 | 0.586 |
| MINIMIZE_JITTER | 0.258 | 0.27 | 0.27 |
| AVOID_CONGESTION | 0.52 | 0.613 | 0.736 |
| LOAD_BALANCE | 0.0 | 0.63 | 0.63 |
