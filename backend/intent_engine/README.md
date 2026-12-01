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

**Priority**, first rule that applies:
1. Explicit words (`critical`, `urgent`, `high priority`, `best effort`, ...). Several different levels → highest wins, flagged.
2. Application default (voice, video conferencing, transactional, control: HIGH; streaming, gaming, web: MEDIUM; bulk: LOW).
3. Strict SLA (latency ≤ 10 ms, jitter ≤ 5 ms or loss ≤ 0.1%) raises the level to at least HIGH.
4. Otherwise MEDIUM.

**Valid vs feasible.** `INVALID` means the request itself is wrong (unknown router, missing endpoint,
contradictory bounds, unsupported operation, bad unit). A valid request can still be `INFEASIBLE` or
`AT_RISK` (no path when avoiding a router, bandwidth above link capacity, low headroom). Latency, jitter, loss
and utilisation limits are checked at path computation against the path engine's estimates.

**Statuses.** `INVALID` → fix errors. `NEEDS_REVIEW` → valid with warnings; an admin review with
`approve` moves it to `VALIDATED`. `PATH_COMPUTED` → a candidate meets all constraints.
`DEPLOYED` only when the existing `/sr-policy/apply` engine reports `FORWARDING_VERIFIED`; otherwise
`DEPLOY_FAILED`. That engine sets the headend next hop with `ip route replace`; it does not program an SR
label stack.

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
| POST | `/api/intents/{id}/deploy` | Hand the computed path to `/sr-policy/apply` |

## Tests

```bash
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
pytest            # runs backend/tests (pytest.ini)
```
