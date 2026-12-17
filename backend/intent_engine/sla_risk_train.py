"""Train and evaluate the assurance engine's SLA breach risk model and telemetry anomaly detector.

    python3 -m backend.intent_engine.sla_risk_train <run dir> [<run dir> ...] [--out MODEL] [--report MD]

Run dirs are the recorded lab campaigns the link forecaster is trained on (``tools/chaos/campaign.py``:
``telemetry.jsonl`` + ``events.jsonl``; ``backend/intent_engine/ml/data/run-pc-1.tgz`` is one).

Method
------
* **Intents on real telemetry.** Candidate paths are taken from the ISP lab topology (up to 3 shortest paths
  between router pairs); each path gets intent limits drawn from typical requests (max latency, max loss, max
  utilisation, min bandwidth, or none). For every telemetry sample the path's SLA state is computed with the
  assurance rules on the recorded link values (hop down, path loss, path delay vs limit, utilisation), so the
  labels are what assurance would have seen on the lab.
* **Rows**: one per (intent, sample) while the SLA is still met. Label 1 when it is breached within the
  label window that follows (``LABEL_WINDOW_S``, a training setting, not a promised warning time).
* **Split by time** like the link forecaster: first 70 % trains (its last 20 % picks the threshold), last 30 %
  tests, with a gap of one label window at each cut.
* **Models**: HistGradientBoosting (class-weighted). Compared on the test period, on the same rows, with (a)
  the rules assurance used before (AT_RISK on utilisation >= 70 %, any loss, RTT >= 80 % of the limit, or the
  link forecaster flagging a hop) and (b) the link forecaster alone (its path probability).
* **Anomaly detector**: IsolationForest on per-link features, fitted only on training rows where the link was
  healthy then and stayed healthy. Threshold = the score that 1 % of healthy validation rows fall below.
  Evaluated on the injected faults of the test period (``events.jsonl``): flagged only counts while the link
  still looked healthy to the ordinary checks.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict, deque
from typing import Any, Dict, List, Optional, Tuple

from .forecast import FEATURES as LINK_FEATURES
from .forecast import WINDOW_S, degraded, link_features, rtt_baseline
from .forecast_train import load_run
from .sla_risk import ANOMALY_FEATURES, DEFAULT_MODEL_PATH, PATH_FEATURES, path_features, path_state

LABEL_WINDOW_S = 30.0
TRAIN_SHARE, VAL_SHARE = 0.7, 0.2
LIMIT_CHOICES = {
    "max_latency_ms": [None, None, 2.0, 5.0, 10.0, 25.0, 50.0],
    "max_packet_loss_pct": [None, None, 0.5, 1.0, 5.0],
    "max_utilization_pct": [None, None, None, 70.0, 80.0],
    "min_bandwidth_mbps": [None, None, 50.0, 100.0, 200.0],
}


# ------------------------------------------------------------------ topology -> candidate paths
def candidate_paths(links: List[Dict[str, Any]], have: set, n_pairs: int, seed: int) -> List[Tuple[List[str], List[str]]]:
    """(routers, link ids) of up to 3 shortest simple paths for random router pairs, on links with telemetry."""
    adj = defaultdict(list)
    for l in links:
        if l["id"] in have:
            adj[l["source"]].append((l["target"], l["id"]))
            adj[l["target"]].append((l["source"], l["id"]))
    nodes = sorted(adj)
    rnd = random.Random(seed)
    out, seen = [], set()
    for _ in range(n_pairs * 3):
        if len(seen) >= n_pairs:
            break
        a, b = rnd.sample(nodes, 2)
        if (a, b) in seen:
            continue
        seen.add((a, b))
        found: List[Tuple[List[str], List[str]]] = []
        q = deque([([a], [])])
        while q and len(found) < 3:
            path, lids = q.popleft()
            if len(path) > 7:
                break
            for nxt, lid in adj[path[-1]]:
                if nxt in path:
                    continue
                if nxt == b:
                    found.append((path + [nxt], lids + [lid]))
                elif len(path) < 7:
                    q.append((path + [nxt], lids + [lid]))
        out.extend(found)
    return out


def draw_limits(rnd: random.Random) -> Dict[str, Any]:
    lim = {k: rnd.choice(v) for k, v in LIMIT_CHOICES.items()}
    if not any(lim.values()):
        lim["max_latency_ms"] = rnd.choice([5.0, 10.0, 25.0])
    return lim


# ------------------------------------------------------------------ per-link timeline
def link_timeline(series: Dict[str, List[Dict[str, Any]]], times: List[float], forecaster=None):
    """For each link, at each snapshot time: (latest point, link features, forecaster p_trouble)."""
    out: Dict[str, List[Optional[Tuple[Dict[str, Any], Dict[str, float], float]]]] = {}
    for lid, pts in series.items():
        pts = sorted(pts, key=lambda p: p["t"])
        base = rtt_baseline(pts)
        by_t = {p["t"]: i for i, p in enumerate(pts)}
        rows: List[Optional[Tuple[Dict[str, Any], Dict[str, float], float]]] = []
        j, last_down = 0, None
        for t in times:
            i = by_t.get(t)
            if i is None:
                rows.append(None)
                continue
            if pts[i].get("up") == 0.0:
                last_down = t
            while pts[j]["t"] < t - WINDOW_S:
                j += 1
            f = link_features(pts[j:i + 1], baseline_rtt=base, last_down_t=last_down)
            f["_healthy"] = pts[i].get("up") == 1.0 and not degraded(pts[i], base)
            rows.append((pts[i], f, 0.0))
        out[lid] = rows
    if forecaster is not None and getattr(forecaster, "available", False):
        b = forecaster.bundle
        names, classes = b.get("features", LINK_FEATURES), list(b.get("classes"))
        for lid, rows in out.items():
            idx = [k for k, r in enumerate(rows) if r]
            if not idx:
                continue
            probs = b["model"].predict_proba([[rows[k][1][n] for n in names] for k in idx])
            for k, pr in zip(idx, probs):
                p = dict(zip(classes, pr))
                rows[k] = (rows[k][0], rows[k][1], float(p.get("FAIL", 0.0) + p.get("DEGRADE", 0.0)))
    return out


def rule_baseline(f: Dict[str, float], limits: Dict[str, Any], fc_flag: bool) -> int:
    """The assurance AT_RISK rules before this model (on the same telemetry)."""
    lat = limits.get("max_latency_ms")
    return int(f["max_util_now"] >= 70 or f["path_loss_pct"] > 0 or (lat and f["path_rtt_ms"] >= 0.8 * lat) or fc_flag)


# ------------------------------------------------------------------ rows
def build_rows(run: str, series, paths, n_intents: int, seed: int, forecaster=None, fc_threshold: float = 0.5):
    times = sorted({p["t"] for pts in series.values() for p in pts})
    tl = link_timeline(series, times, forecaster)
    rnd = random.Random(seed)
    intents = [(paths[i % len(paths)], draw_limits(rnd)) for i in range(n_intents)]
    rows = []
    for k, ((routers, lids), lim) in enumerate(intents):
        states = []
        for ti in range(len(times)):
            hop = [tl[l][ti] for l in lids]
            states.append(None if any(h is None for h in hop) else path_state([h[0] for h in hop], lim))
        for ti, t in enumerate(times):
            if states[ti] != "OK":
                continue
            fut = [states[x] for x in range(ti + 1, len(times)) if times[x] <= t + LABEL_WINDOW_S]
            if not fut or times[-1] < t + LABEL_WINDOW_S or any(s is None for s in fut):
                continue
            breach_t = next((times[x] for x in range(ti + 1, len(times))
                             if times[x] <= t + LABEL_WINDOW_S and states[x] == "VIOLATED"), None)
            hop = [tl[l][ti] for l in lids]
            fcp = [h[2] for h in hop]
            f = path_features([h[1] for h in hop], [h[0] for h in hop], lim, fcp if forecaster else None)
            rows.append({"run": run, "intent": k, "t": t, "y": int("VIOLATED" in fut), "breach_t": breach_t, "x": [f[n] for n in PATH_FEATURES],
                         "f": f, "rule": rule_baseline(f, lim, any(p >= fc_threshold for p in fcp) if forecaster else False),
                         "fc": f["fc_p_trouble_path"]})
    link_rows = [{"run": run, "link": lid, "t": times[ti], "healthy": r[1]["_healthy"],
                  "x": [r[1][n] for n in ANOMALY_FEATURES], "fut_ok": None}
                 for lid, rs in tl.items() for ti, r in enumerate(rs) if r]
    # a link row is "healthy and stays healthy" when the label window after it has no unhealthy point
    by_link = defaultdict(list)
    for r in link_rows:
        by_link[r["link"]].append(r)
    for rs in by_link.values():
        rs.sort(key=lambda r: r["t"])
        bad_t = [r["t"] for r in rs if not r["healthy"]]
        k = 0
        for r in rs:
            while k < len(bad_t) and bad_t[k] <= r["t"]:
                k += 1
            r["fut_ok"] = r["healthy"] and not (k < len(bad_t) and bad_t[k] <= r["t"] + LABEL_WINDOW_S)
    return rows, link_rows, (times[0], times[-1])


def split(rows, spans):
    tr, va, te = [], [], []
    for r in rows:
        t0, t1 = spans[r["run"]]
        cut = t0 + TRAIN_SHARE * (t1 - t0)
        vcut = t0 + (1 - VAL_SHARE) * TRAIN_SHARE * (t1 - t0)
        if r["t"] < vcut - LABEL_WINDOW_S:
            tr.append(r)
        elif vcut <= r["t"] < cut - LABEL_WINDOW_S:
            va.append(r)
        elif r["t"] >= cut:
            te.append(r)
    return tr, va, te


# ------------------------------------------------------------------ metrics
def prf(y, yp) -> Dict[str, float]:
    tp = sum(1 for a, b in zip(y, yp) if a and b)
    fp = sum(1 for a, b in zip(y, yp) if not a and b)
    fn = sum(1 for a, b in zip(y, yp) if a and not b)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def pr_auc(y, s) -> Optional[float]:
    from sklearn.metrics import average_precision_score
    return round(float(average_precision_score(y, s)), 3) if any(y) and not all(y) else None


def episodes_eval(rows, pred) -> Dict[str, Any]:
    """Per breach (an intent going from met to breached): was it flagged by a row while the SLA was still met?
    Only breaches whose start lies in the evaluated rows' period count."""
    flagged: Dict[Tuple[str, int, float], bool] = {}
    fa, ok_s = 0, 0.0
    last_t: Dict[Tuple[str, int], float] = {}
    for r, p in sorted(zip(rows, pred), key=lambda x: (x[0]["run"], x[0]["intent"], x[0]["t"])):
        key = (r["run"], r["intent"])
        if key in last_t:
            ok_s += min(r["t"] - last_t[key], 10.0)
        last_t[key] = r["t"]
        if r["breach_t"] is not None:
            b = (r["run"], r["intent"], r["breach_t"])
            flagged[b] = flagged.get(b, False) or bool(p)
        elif p:
            fa += 1
    total, caught = len(flagged), sum(flagged.values())
    hours = ok_s / 3600.0
    return {"breaches": total, "flagged_before": caught, "flagged_share": round(caught / total, 3) if total else None,
            "false_alarms": fa, "false_alarms_per_intent_hour": round(fa / hours, 2) if hours else None}


def anomaly_eval(iso, thr, test_links, events, spans) -> Dict[str, Any]:
    """Injected faults of the test period: was the faulty link flagged between the fault's start and +120 s?"""
    by_link = defaultdict(list)
    for r in test_links:
        by_link[r["link"]].append(r)
    scores = {}
    for lid, rs in by_link.items():
        rs.sort(key=lambda r: r["t"])
        s = iso.score_samples([r["x"] for r in rs])
        scores[lid] = [(r["t"], float(v), r["fut_ok"], r["healthy"]) for r, v in zip(rs, s)]
    by_kind, found = defaultdict(int), defaultdict(int)
    for run, evs in events.items():
        t0, t1 = spans[run]
        cut = t0 + TRAIN_SHARE * (t1 - t0)
        for e in evs:
            if e.get("event") != "start" or e["t"] < cut or e.get("link") not in scores:
                continue
            k = e.get("kind") or "fault"
            pts = scores[e["link"]]
            # until the fault becomes visible to the ordinary checks (link down, congested, lossy or slow)
            visible = next((t for t, _, _, h in pts if t >= e["t"] and not h), e["t"] + 120)
            by_kind[k] += 1
            found[k] += int(any(e["t"] <= t < visible and h and s < thr for t, s, _, h in pts))
    healthy = [(s < thr) for v in scores.values() for _, s, ok, _ in v if ok]
    return {"faults": dict(by_kind), "flagged": dict(found),
            "flagged_share": round(sum(found.values()) / sum(by_kind.values()), 3) if by_kind else None,
            "by_kind": {k: round(found[k] / n, 3) for k, n in by_kind.items()},
            "false_alarm_rate_healthy": round(sum(healthy) / len(healthy), 4) if healthy else None}


# ------------------------------------------------------------------ training
def train(run_dirs: List[str], out_path: str, report_path: str, n_pairs: int = 120, n_intents: int = 300,
          seed: int = 17) -> Dict[str, Any]:
    from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest

    from backend.topologies import isp

    from .forecast import LinkForecaster
    fc = LinkForecaster()
    fc_thr = min(fc.fail_threshold, fc.degrade_threshold) if fc.available else 0.5

    rows, link_rows, spans, events = [], [], {}, {}
    for d in run_dirs:
        series, evs = load_run(d)
        run = d.rstrip("/").split("/")[-1]
        paths = candidate_paths(isp.LINKS, set(series), n_pairs, seed)
        r, lr, span = build_rows(run, series, paths, n_intents, seed, fc if fc.available else None, fc_thr)
        rows += r
        link_rows += lr
        spans[run], events[run] = span, evs
    tr, va, te = split(rows, spans)
    ltr, lva, lte = split(link_rows, spans)
    pos = sum(r["y"] for r in tr) or 1
    w_pos = (len(tr) - pos) / pos
    model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=31, l2_regularization=1.0,
                                           random_state=seed)
    model.fit([r["x"] for r in tr], [r["y"] for r in tr], sample_weight=[w_pos if r["y"] else 1.0 for r in tr])

    # threshold: best F1 on validation
    pv = model.predict_proba([r["x"] for r in va])[:, 1] if va else []
    best = (0.0, 0.5)
    for th in [x / 20 for x in range(2, 19)]:
        best = max(best, (prf([r["y"] for r in va], [p >= th for p in pv])["f1"], th))
    th = best[1]

    y = [r["y"] for r in te]
    pt = model.predict_proba([r["x"] for r in te])[:, 1]
    fc_best = (0.0, 0.5)
    if fc.available:
        for t2 in [x / 20 for x in range(1, 19)]:
            fc_best = max(fc_best, (prf([r["y"] for r in va], [r["fc"] >= t2 for r in va])["f1"], t2))
    m = {"model": dict(prf(y, [p >= th for p in pt]), pr_auc=pr_auc(y, list(pt))),
         "rules_before": dict(prf(y, [r["rule"] for r in te]), pr_auc=pr_auc(y, [r["rule"] for r in te])),
         "link_forecaster_only": dict(prf(y, [r["fc"] >= fc_best[1] for r in te]), pr_auc=pr_auc(y, [r["fc"] for r in te]),
                                      threshold=fc_best[1]) if fc.available else None,
         "base_rate": round(sum(y) / len(y), 4) if y else None,
         "episodes": {"model": episodes_eval(te, [p >= th for p in pt]),
                      "rules_before": episodes_eval(te, [r["rule"] for r in te])}}

    # feature importance (permutation on a test sample)
    top = []
    try:
        from sklearn.inspection import permutation_importance
        rnd = random.Random(seed)
        sample = rnd.sample(te, min(len(te), 20000))
        pi = permutation_importance(model, [r["x"] for r in sample], [r["y"] for r in sample], n_repeats=3,
                                    random_state=seed, scoring="average_precision")
        top = sorted(zip(PATH_FEATURES, pi.importances_mean), key=lambda kv: -kv[1])[:8]
        top = [{"feature": k, "importance": round(float(v), 4)} for k, v in top]
    except Exception:  # pragma: no cover
        pass

    # anomaly detector: healthy training rows only
    healthy_tr = [r["x"] for r in ltr if r["fut_ok"]]
    iso = IsolationForest(n_estimators=200, contamination="auto", random_state=seed).fit(healthy_tr)
    sv = sorted(float(s) for s in iso.score_samples([r["x"] for r in lva if r["fut_ok"]]))
    a_thr = sv[int(0.01 * (len(sv) - 1))] if sv else -0.6
    am = anomaly_eval(iso, a_thr, lte, events, spans)

    # refit the risk model on train + validation (same settings and threshold) for the shipped bundle
    full = tr + va
    pos = sum(r["y"] for r in full) or 1
    w_pos = (len(full) - pos) / pos
    model.fit([r["x"] for r in full], [r["y"] for r in full], sample_weight=[w_pos if r["y"] else 1.0 for r in full])

    bundle = {"model": model, "features": PATH_FEATURES, "threshold": th, "algorithm": "HistGradientBoostingClassifier",
              "anomaly_model": iso, "anomaly_features": ANOMALY_FEATURES, "anomaly_threshold": a_thr,
              "anomaly_algorithm": "IsolationForest (fitted on healthy periods only)",
              "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "training": {"runs": list(spans), "label_window_s": LABEL_WINDOW_S, "intents": n_intents,
                           "rows": {"train": len(tr), "validation": len(va), "test": len(te)},
                           "positives": {"train": sum(r["y"] for r in tr), "test": sum(y)},
                           "link_rows": {"train_healthy": len(healthy_tr), "test": len(lte)},
                           "uses_link_forecaster": fc.available},
              "metrics": {"risk": m, "anomaly": am}, "top_features": top}
    import joblib
    joblib.dump(bundle, out_path)
    with open(out_path.replace(".joblib", "_evaluation.json"), "w") as fh:
        json.dump({k: v for k, v in bundle.items() if k not in ("model", "anomaly_model")}, fh, indent=2, default=str)
    write_report(bundle, report_path)
    return bundle


def write_report(b: Dict[str, Any], path: str) -> None:
    m, a, t = b["metrics"]["risk"], b["metrics"]["anomaly"], b["training"]

    def row(name, d):
        if not d:
            return f"| {name} | – | – | – | – |"
        return f"| {name} | {d.get('pr_auc')} | {d['precision']} | {d['recall']} | {d['f1']} |"
    e1, e0 = m["episodes"]["model"], m["episodes"]["rules_before"]
    feats = "\n".join(f"| `{x['feature']}` | {x['importance']} |" for x in b.get("top_features") or [])
    kinds = "\n".join(f"| {k} | {n} | {a['flagged'].get(k, 0)} | {a['by_kind'][k]:.0%} |" for k, n in sorted(a["faults"].items()))
    text = f"""# Assurance engine ML: SLA breach risk + telemetry anomaly detection

Trained {b['trained_at']} with `python3 -m backend.intent_engine.sla_risk_train` on {', '.join(t['runs'])}
(recorded lab telemetry with injected faults). Method: see the module docstring of `sla_risk_train.py`.

## SLA breach risk (per deployed intent)

{t['intents']} intents on candidate paths of the ISP lab, limits drawn from typical requests. Rows only while the
SLA is still met; label = breached within the label window that follows ({t['label_window_s']:.0f} s, a training
setting, not a promised warning time). Rows: {t['rows']['train']} train, {t['rows']['validation']} validation,
{t['rows']['test']} test (positives in test: {t['positives']['test']}, base rate {m['base_rate']}).
Link forecaster used as an input: {t['uses_link_forecaster']}. Decision threshold (picked on validation): {b['threshold']}.

Test period (last 30 % of the timeline, never seen in training):

| Predictor | PR-AUC | Precision | Recall | F1 |
|---|---|---|---|---|
{row('**This model** (' + b['algorithm'] + ')', m['model'])}
{row('Rules used before (util ≥ 70 %, any loss, RTT ≥ 80 % of limit, forecaster flag)', m['rules_before'])}
{row('Link forecaster alone (path probability)', m.get('link_forecaster_only'))}

Per breach (an intent going from met to breached):

| Predictor | Breaches | Flagged while still met | False alarms / intent-hour |
|---|---|---|---|
| This model | {e1['breaches']} | {e1['flagged_before']} ({e1['flagged_share']}) | {e1['false_alarms_per_intent_hour']} |
| Rules used before | {e0['breaches']} | {e0['flagged_before']} ({e0['flagged_share']}) | {e0['false_alarms_per_intent_hour']} |

Most useful inputs (permutation importance, PR-AUC drop on test):

| Feature | Importance |
|---|---|
{feats}

## Telemetry anomaly detector (per link)

{b['anomaly_algorithm']}, {t['link_rows']['train_healthy']} healthy link samples. Threshold = the score that 1 % of
healthy validation samples fall below ({b['anomaly_threshold']:.4f}).

Injected faults in the test period, flagged on the faulty link after the fault started but **before** the ordinary
checks could see it (link still up and not yet congested, lossy or slow; at most 120 s):

| Fault kind | Faults | Flagged | Share |
|---|---|---|---|
{kinds}

Overall {a['flagged_share']}; false alarms on healthy test samples: {a['false_alarm_rate_healthy']}.

## Honest limits

* One recorded campaign (75 min, 48 links). The intents are synthetic (real telemetry, drawn limits); assurance
  history from the live lab (`assurance_samples`) can be added as training data once it has breaches in it.
* It predicts gradual trouble (rising load, loss, delay, unstable links). A sudden cut gives no warning; BFD and
  TI-LFA on the routers handle that. No fixed warning time is claimed.
* Path delay is the sum of per-link pings, path loss combines per-link loss; the live check also pings end to end.
"""
    with open(path, "w") as fh:
        fh.write(text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default=DEFAULT_MODEL_PATH)
    ap.add_argument("--report", default=DEFAULT_MODEL_PATH.replace("sla_risk_model.joblib", "SLA_RISK.md"))
    ap.add_argument("--intents", type=int, default=300)
    a = ap.parse_args()
    b = train(a.runs, a.out, a.report, n_intents=a.intents)
    print(json.dumps(b["metrics"], indent=2, default=str))


if __name__ == "__main__":
    main()
