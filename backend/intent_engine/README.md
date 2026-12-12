# Intent Translation Module

Turns natural-language requests into validated, versioned Segment Routing policies and hands them to the
existing path engine in `backend/main.py`.

```
text ──► split_requests ──► entities ──► constraints ──► classifier ──► validator ──► policy ──► SQLite
                              (routers,    (latency, bw,   (objectives,   (validity +    (JSON,      (history,
                               app)         jitter, loss,   category,      feasibility)   versions)   versions,
                                            utilisation)    priority)                                 events)
                                                                                 │
                              compute-path ──► evaluate_candidate_paths (main.py) ┘──► deploy ──► /sr-policy/apply
```

| File | Responsibility |
|------|----------------|
| `topology.py` | Reads routers/links from `topology.clab.yml`; capacities and node SIDs come from `main.py`. |
| `lexicon.py` | Every keyword, synonym, comparator, application and priority word the parser knows. |
| `units.py` | Unit parsing and conversion to ms / Mbps / %. |
| `entities.py` | Source, destination, waypoints (`via`), exclusions (`avoid`), application and traffic class. |
| `constraints.py` | Numeric constraints with comparators, ranges, unit conversion and normalisation. |
| `classifier.py` | Objectives with evidence, mapping to the existing `INTENTS` categories, priority rules, conflicts. |
| `validator.py` | Validation report. Errors make a request invalid; feasibility problems are warnings. |
| `parser.py` | Pipeline, multi-request splitting and administrator re-analysis. |
| `policy.py` | Policy JSON, content hash and versioning. |
| `repository.py` | SQLite (`backend/data/intents.db`, override with `INTENT_DB_PATH`). |
| `service.py` | History, review, policy versions, SR path computation and deployment hand-off. |
| `api.py` | FastAPI routes. |

## Rules worth knowing

**Confidence** is an evidence share, not a probability. Explicit wording ("lowest latency") and numeric
constraints weigh 1.0; an application's usual needs ("voice") weigh 0.5. Confidence is the chosen
category's share of all evidence. With no evidence, or when three or more categories have direct evidence
and none has a clear majority (BALANCED_QOS by rule), no confidence is reported.

**Mixed goals.** When two categories have direct evidence with exactly equal weight ("low latency and high
bandwidth"), BALANCED_QOS is used so neither goal is dropped, with a `MIXED_OBJECTIVES` note. Otherwise the
stronger goal wins and the others are listed as secondary categories.

**Negation and paraphrases.** "doesn't go through R2" / "must not use R4" exclude the router (they used to read as
waypoints). "should not have high latency", "avoid high packet loss", "avoid highly utilised links" state the
matching objective. A limit with no metric or unit ("keep it under 30") raises an `AMBIGUOUS_VALUE` warning
instead of being dropped.

**Priority**, first rule that applies:
1. Explicit words (`critical`, `urgent`, `high priority`, `best effort`, ...). Several different levels → highest wins, flagged.
   "Prioritise" with no level named means HIGH.
2. Application default (voice, video conferencing, transactional, control: HIGH; streaming, gaming, web: MEDIUM; bulk: LOW).
3. Strict SLA (latency ≤ 10 ms, jitter ≤ 5 ms or loss ≤ 0.1%) raises the level to at least HIGH.
4. Otherwise MEDIUM.

**Valid vs feasible.** `INVALID` means the request itself is wrong (unknown router, missing endpoint,
contradictory bounds, unsupported operation, bad unit). A valid request can still be `INFEASIBLE` or
`AT_RISK` (no path when avoiding a router, bandwidth above link capacity, low headroom). Latency, jitter, loss
and utilisation limits are checked at path computation against the path engine's estimates.

**When no path meets the intent** (e.g. 5 ms latency where the best path is 6.42 ms), compute-path returns
`NO_COMPLIANT_PATH` plus a `best_effort` suggestion: the candidate with no hard violation (down or saturated link,
excluded router) that misses the soft limits (latency, jitter, loss, utilisation, bandwidth) by the smallest total
percentage, with a relaxed limit it would meet.
- *New intent*: nothing is installed until an administrator accepts it (`POST /api/intents/{id}/deploy?best_effort=true`);
  the intent is then `DEGRADED`.
- *Live flow*: re-evaluation moves the traffic to the closest path automatically (make-before-break), marks it
  `DEGRADED` and logs an `ALERT`, unless the current path is within 10 points of it (hysteresis). As soon as a
  compliant path exists again it is moved back and becomes `DEPLOYED`.

**Statuses.** `INVALID` → fix errors. `NEEDS_REVIEW` → valid with warnings; an admin review with
`approve` moves it to `VALIDATED`. `PATH_COMPUTED` → a candidate meets all constraints.
`DEPLOYED` only when the existing `/sr-policy/apply` engine reports `FORWARDING_VERIFIED`; otherwise
`DEPLOY_FAILED`. That engine sets the headend next hop with `ip route replace`; it does not program an SR
label stack.

## Trained objective model (`ml/`)

The rules are backed by a small offline model (TF-IDF word + character n-grams, one-vs-rest logistic regression,
scikit-learn). It is trained on synthetic labelled intents (`ml/dataset.py`) and only adds evidence (weight 0.75)
for objectives the rules missed. It is skipped for text that names no router or application, never overrides a
negated or dismissed metric ("we don't care about latency", "throughput is not important"), and everything still
goes through the validator.

- Retrain and re-score: `python -m backend.intent_engine.ml.train` (writes `objective_model.joblib`,
  `evaluation.json`, `EVALUATION.md`). If the saved model can't be loaded (e.g. another scikit-learn version), it is
  retrained in memory at startup in about a second.
- Disable: `INTENT_ML=0` (rules only).
- Results: see `ml/EVALUATION.md`. On phrasings never seen in training, rules alone find 14% of stated objectives
  (precision 1.0); rules + model find about 37% at about 0.86 precision.

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/intents/catalog` | Categories, objectives, applications, topology |
| GET | `/api/intents/stats` | Counts by status, validation, priority, category |
| POST | `/api/intents/parse` | Parse without saving (`{"text": ...}`) |
| POST | `/api/intents` | Submit; one intent + policy per detected request |
| GET | `/api/intents` | List with `search`, `status`, `priority`, `category`, `validation_status`, `feasibility`, `sort`, `order`, `limit`, `offset` |
| GET / PUT / DELETE | `/api/intents/{id}` | View, edit text or name (new revision), delete |
| PATCH | `/api/intents/{id}/review` | Administrator corrections and approval |
| GET | `/api/intents/{id}/events` | Intent history |
| GET / POST | `/api/intents/{id}/policy` | Current (or `?version=`) policy / regenerate |
| GET | `/api/intents/{id}/policy/versions` | Version list |
| GET | `/api/policies`, `/api/policies/{policy_id}`, `/api/policies/{policy_id}/export` | Policies and JSON download |
| POST | `/api/intents/{id}/compute-path` | Run the SR path engine and check constraints |
| POST | `/api/intents/{id}/deploy` | Hand the computed path to `/sr-policy/apply` (`?best_effort=true` accepts the closest path) |

## Tests

```bash
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
pytest            # runs backend/tests (pytest.ini)
```

## Fallback orders and worst cases

Each intent can carry an administrator-approved fallback order (`fallback.py`). Live flows walk down it on their
own when the intent can't be met (DEGRADED + ALERT) and climb back up when it can; only new intents ask the
administrator, with a timeout and a safe default. See `docs/worst-case-scenarios.md` for every worst case
(controller crash or blindness, multiple failures, no path, partial deploys, flapping) and its test.
