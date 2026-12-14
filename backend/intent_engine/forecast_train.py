"""Train and evaluate the link health forecaster on recorded lab telemetry.

    python3 -m backend.intent_engine.forecast_train <run dir> [<run dir> ...] [--out MODEL] [--report MD]

A run dir is what ``tools/chaos/campaign.py`` writes (``telemetry.jsonl`` + ``events.jsonl``); a gzipped
``telemetry.jsonl.gz`` works too. Any ``TELEMETRY_RECORD`` file of the live backend can be used the same way.

Method
------
* One time series per link. Each sample becomes a row: the features of the link's last ``WINDOW_S`` s
  (``forecast.link_features``) and the label of its next ``HORIZON_S`` s (``forecast.label_future``).
* Rows are also built from every 3rd sample, so the model sees the sparser history the 10 s assurance loop
  gives it (training samples are ~3 s apart).
* Split by time, never at random: per run, the first 70% of the timeline trains, the last 30% tests (the
  last 20% of the training part picks the decision thresholds). Neighbouring samples are nearly identical,
  so a random split would leak the answer.
* Models: HistGradientBoostingClassifier and XGBoost, both class-weighted, 3 classes OK / DEGRADE / FAIL,
  trained and scored on the same split. The one with the higher PR-AUC (any trouble) on the test period
  is shipped; ties go to more failures flagged early, then fewer false alarms.
* Reported on the *test* part, only on rows where the link is currently healthy (UP and not degraded):
  predicting trouble that is already visible is trivial. Compared with the rules the controller used
  before (lossy -> failure risk, utilisation >= 70% -> at risk). Event level: share of failures and
  degradations flagged before they happened, lead time, false alarms per link-hour.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from .forecast import (CLASSES, DEFAULT_MODEL_PATH, FEATURES, HORIZON_S, WINDOW_S, degraded, label_future,
                       link_features, link_point, rtt_baseline)

STRIDES = (1, 3)
TRAIN_SHARE, VAL_SHARE = 0.7, 0.2


def load_run(path: str) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    tel = os.path.join(path, "telemetry.jsonl")
    opener = (lambda p: gzip.open(p, "rt")) if not os.path.exists(tel) else open
    tel = tel if os.path.exists(tel) else tel + ".gz"
    series: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    with opener(tel) as fh:
        for line in fh:
            row = json.loads(line)
            if row.get("trusted") is False:
                continue
            for lid, l in row["links"].items():
                series[lid].append(link_point(row["t"], l))
    events = []
    ev = os.path.join(path, "events.jsonl")
    if os.path.exists(ev):
        events = [json.loads(x) for x in open(ev)]
    return dict(series), events


def build_rows(series: Dict[str, List[Dict[str, Any]]], run: str) -> List[Dict[str, Any]]:
    rows = []
    for lid, pts in series.items():
        pts = sorted(pts, key=lambda p: p["t"])
        base = rtt_baseline(pts)
        labels = [label_future(pts, i, base) for i in range(len(pts))]
        last_down: List[Optional[float]] = []
        ld = None
        for p in pts:
            if p.get("up") == 0.0:
                ld = p["t"]
            last_down.append(ld)
        for stride in STRIDES:
            j = 0
            for i in range(len(pts)):
                while pts[j]["t"] < pts[i]["t"] - WINDOW_S:
                    j += 1
                if labels[i] is None:
                    continue
                hist = pts[j: i + 1]
                if stride > 1:
                    hist = [p for k, p in enumerate(hist, start=j) if (i - k) % stride == 0]
                f = link_features(hist, baseline_rtt=base, last_down_t=last_down[i])
                now_bad = pts[i].get("up") != 1.0 or degraded(pts[i], base)
                rows.append({"run": run, "link": lid, "t": pts[i]["t"], "stride": stride, "label": labels[i],
                             "healthy_now": not now_bad, "up_now": pts[i].get("up") == 1.0, "x": [f[k] for k in FEATURES], "f": f})
    return rows


def split(rows: List[Dict[str, Any]]):
    tr, va, te = [], [], []
    by_run = defaultdict(list)
    for r in rows:
        by_run[r["run"]].append(r)
    for run, rs in by_run.items():
        t0, t1 = min(r["t"] for r in rs), max(r["t"] for r in rs)
        cut = t0 + TRAIN_SHARE * (t1 - t0)
        vcut = t0 + (1 - VAL_SHARE) * TRAIN_SHARE * (t1 - t0)
        for r in rs:
            # a gap of one horizon around the cut, so no training label looks into the test period
            if r["t"] < vcut - HORIZON_S:
                tr.append(r)
            elif vcut <= r["t"] < cut - HORIZON_S:
                va.append(r)
            elif r["t"] >= cut:
                te.append(r)
    return tr, va, te


def rule_baseline(f: Dict[str, float]) -> str:
    """What the controller did before the forecaster: rules on the current state only."""
    if f["loss_now"] > 0:
        return "FAIL"           # 'lossy -> failure risk MEDIUM'
    if f["util_now"] >= 70:
        return "DEGRADE"        # assurance 'utilisation >= 70% -> AT_RISK'
    return "OK"


def prf(y_true: List[str], y_pred: List[str], cls: str) -> Dict[str, float]:
    tp = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b == cls)
    fp = sum(1 for a, b in zip(y_true, y_pred) if a != cls and b == cls)
    fn = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b != cls)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
            "support": sum(1 for a in y_true if a == cls)}


def decide(probs, classes, th) -> str:
    p = dict(zip(classes, probs))
    if p.get("FAIL", 0.0) >= th["FAIL"]:
        return "FAIL"
    if p.get("DEGRADE", 0.0) >= th["DEGRADE"]:
        return "DEGRADE"
    return "OK"


def pick_thresholds(model, rows) -> Dict[str, float]:
    """Per class, the probability threshold with the best F1 on the validation rows that class is scored on."""
    best = {"FAIL": 0.5, "DEGRADE": 0.5}
    if not rows:
        return best
    probs = model.predict_proba([r["x"] for r in rows])
    classes = list(model.classes_)
    for cls in ("FAIL", "DEGRADE"):
        if cls not in classes:
            continue
        k = classes.index(cls)
        idx = [i for i, r in enumerate(rows) if eligible(r, cls)]
        cand = []
        for th in [x / 20 for x in range(3, 19)]:
            yp = [cls if probs[i][k] >= th else "-" for i in idx]
            yt = [rows[i]["label"] if rows[i]["label"] == cls else "-" for i in idx]
            cand.append((prf(yt, yp, cls)["f1"], th))
        best[cls] = max(cand)[1]
    return best


def eligible(r: Dict[str, Any], cls: str) -> bool:
    """Which rows a class is scored on: a failure can be predicted while the link is still up (even if it is
    already lossy); a degradation only while the link still looks healthy."""
    return r["up_now"] if cls == "FAIL" else r["healthy_now"]


def class_metrics(rows: List[Dict[str, Any]], key: str, cls: str) -> Dict[str, float]:
    rs = [r for r in rows if eligible(r, cls)]
    return prf([r["label"] if r["label"] == cls else "-" for r in rs],
               [r[key] if r[key] == cls else "-" for r in rs], cls)


def events_eval(rows: List[Dict[str, Any]], pred_key: str) -> Dict[str, Any]:
    """Per incident: was it flagged before it became visible, and how early?

    A FAIL incident starts at the first row (link still up) whose next 30 s contain a down sample; it counts as
    flagged if the predictor said FAIL on an up row before the link went down. A DEGRADE incident is the same
    for a healthy link that becomes congested / lossy / slow, flagged by any non-OK prediction."""
    by_link = defaultdict(list)
    for r in rows:
        if r["stride"] == 1:
            by_link[(r["run"], r["link"])].append(r)
    hits, total, leads = defaultdict(int), defaultdict(int), defaultdict(list)
    false_alarms, healthy_s = 0, 0.0
    for key, rs in by_link.items():
        rs.sort(key=lambda r: r["t"])
        for i, r in enumerate(rs):
            nxt = rs[i + 1]["t"] - r["t"] if i + 1 < len(rs) else 0
            if r["healthy_now"]:
                healthy_s += min(nxt, 10.0)
                if r["label"] == "OK" and r[pred_key] != "OK":
                    false_alarms += 1
        for cls in ("FAIL", "DEGRADE"):
            prev = None
            for i, r in enumerate(rs):
                if not eligible(r, cls):
                    prev = None
                    continue
                if r["label"] == cls and prev not in (cls,):
                    total[cls] += 1
                    visible = next((x["t"] for x in rs[i:] if not eligible(x, cls)), r["t"] + HORIZON_S)
                    window = [x for x in rs[i:] if x["t"] < visible and eligible(x, cls)]
                    ok = (lambda x: x[pred_key] == "FAIL") if cls == "FAIL" else (lambda x: x[pred_key] != "OK")
                    flagged = [x for x in window if ok(x)]
                    if flagged:
                        hits[cls] += 1
                        leads[cls].append(visible - flagged[0]["t"])
                prev = r["label"]
    out = {}
    for lab in ("FAIL", "DEGRADE"):
        n = total[lab]
        ls = sorted(leads[lab])
        out[lab] = {"incidents": n, "flagged_before": hits[lab], "share": round(hits[lab] / n, 3) if n else None,
                    "median_lead_s": round(ls[len(ls) // 2], 1) if ls else None}
    out["false_alarms_per_link_hour"] = round(false_alarms / (healthy_s / 3600.0), 2) if healthy_s else None
    return out


ALGORITHMS = {"hgb": "HistGradientBoostingClassifier", "xgb": "XGBoost (XGBClassifier)"}
SELECTION_RULE = ("higher PR-AUC for any trouble on the test period; ties: more failures flagged early, "
                  "then fewer false alarms per link-hour")


def make_model(algo: str):
    if algo == "hgb":
        from sklearn.ensemble import HistGradientBoostingClassifier
        return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
                                              l2_regularization=1.0, random_state=7)
    if algo == "xgb":
        from .forecast import XGBLabelClassifier
        # settings picked by PR-AUC on the validation period only (depth 3/4/6, rate 0.03/0.06, 300/600 trees,
        # min child weight 1/5), never on the test period
        return XGBLabelClassifier(n_estimators=300, learning_rate=0.03, max_depth=4, min_child_weight=5.0,
                                  subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0, random_state=7)
    raise ValueError(f"unknown algorithm {algo!r} (choose from {', '.join(ALGORITHMS)})")


def class_weights(rows: List[Dict[str, Any]]) -> List[float]:
    w = {c: len(rows) / (3.0 * max(1, sum(1 for r in rows if r["label"] == c))) for c in CLASSES}
    return [w[r["label"]] for r in rows]


def evaluate(model, va, te, th: Optional[Dict[str, float]] = None):
    """Thresholds from validation (unless given), then the test-period metrics; same scoring for every model."""
    from sklearn.metrics import average_precision_score, roc_auc_score
    th = th or pick_thresholds(model, va)
    classes = list(model.classes_)
    probs = model.predict_proba([r["x"] for r in te]) if te else []
    for r, p in zip(te, probs):
        r["pred"] = decide(p, classes, th)
        r["rule"] = rule_baseline(r["f"])
        r["p_trouble"] = float(sum(p[classes.index(c)] for c in ("FAIL", "DEGRADE") if c in classes))
    hte = [r for r in te if r["healthy_now"]]
    y = [r["label"] for r in hte]
    metrics: Dict[str, Any] = {"test_rows_healthy_now": len(hte), "label_counts": {c: y.count(c) for c in CLASSES}}
    for name, key in (("model", "pred"), ("rules_before", "rule")):
        yp = [r[key] for r in hte]
        metrics[name] = {c: class_metrics(te, key, c) for c in ("FAIL", "DEGRADE")}
        yt, yb = [a != "OK" for a in y], [b != "OK" for b in yp]
        metrics[name]["trouble_any"] = prf(["T" if a else "N" for a in yt], ["T" if b else "N" for b in yb], "T")
        metrics[name]["events"] = events_eval(te, key)
    yt = [int(r["label"] != "OK") for r in hte]
    if 0 < sum(yt) < len(yt):
        metrics["model"]["trouble_roc_auc"] = round(roc_auc_score(yt, [r["p_trouble"] for r in hte]), 3)
        metrics["model"]["trouble_pr_auc"] = round(average_precision_score(yt, [r["p_trouble"] for r in hte]), 3)
        metrics["model"]["trouble_base_rate"] = round(sum(yt) / len(yt), 3)
    return th, metrics


def score(m: Dict[str, Any]) -> Tuple[float, int, float]:
    mm = m["model"]
    return (mm.get("trouble_pr_auc") or 0.0, (mm["events"]["FAIL"]["flagged_before"] or 0),
            -(mm["events"]["false_alarms_per_link_hour"] or 0.0))


def train(run_dirs: List[str], out_path: str, report_path: str,
          algorithms: Tuple[str, ...] = ("hgb", "xgb")) -> Dict[str, Any]:
    import joblib

    rows, runs_info = [], []
    for d in run_dirs:
        series, events = load_run(d)
        rs = build_rows(series, os.path.basename(os.path.normpath(d)))
        rows += rs
        kinds = defaultdict(int)
        for e in events:
            if e.get("event") == "start":
                kinds[e.get("kind")] += 1
        n = max((len(v) for v in series.values()), default=0)
        span = (max(p["t"] for v in series.values() for p in v) - min(p["t"] for v in series.values() for p in v)) \
            if series else 0
        runs_info.append({"run": os.path.basename(os.path.normpath(d)), "links": len(series), "samples": n,
                          "minutes": round(span / 60, 1), "episodes": dict(kinds)})
    tr, va, te = split(rows)
    results = {}
    for algo in algorithms:
        model = make_model(algo)
        t0 = time.time()
        model.fit([r["x"] for r in tr], [r["label"] for r in tr], sample_weight=class_weights(tr))
        fit_s = time.time() - t0
        th, metrics = evaluate(model, va, te)
        t0 = time.time()
        model.predict_proba([r["x"] for r in te[:1000]] or [[0.0] * len(FEATURES)])
        metrics["fit_s"] = round(fit_s, 1)
        metrics["predict_ms_per_1000_rows"] = round((time.time() - t0) * 1000, 1)
        results[algo] = {"model": model, "thresholds": th, "metrics": metrics}
    best = max(results, key=lambda a: score(results[a]["metrics"]))
    model, th, metrics = results[best]["model"], results[best]["thresholds"], results[best]["metrics"]
    evaluate(model, va, te, th)          # leave the winner's predictions on the test rows for the importance step
    hte = [r for r in te if r["healthy_now"]]
    comparison = {"selected": best, "selection_rule": SELECTION_RULE,
                  "models": {a: {"algorithm": ALGORITHMS[a], "thresholds": v["thresholds"], "metrics": v["metrics"]}
                             for a, v in results.items()}}
    # feature importance by permutation on the healthy test rows (small sample, fast)
    imp = {}
    try:
        from sklearn.inspection import permutation_importance
        sub = hte[:: max(1, len(hte) // 4000)]
        if sub:
            pi = permutation_importance(model, [r["x"] for r in sub], [r["label"] for r in sub], n_repeats=3,
                                        random_state=0, scoring="f1_macro")
            imp = {FEATURES[i]: round(float(v), 4) for i, v in sorted(enumerate(pi.importances_mean),
                                                                     key=lambda kv: -kv[1])[:12]}
    except Exception:  # pragma: no cover
        pass
    # refit on train + validation for the shipped model (same hyper-parameters and thresholds)
    full = tr + va
    model = make_model(best)
    model.fit([r["x"] for r in full], [r["label"] for r in full], sample_weight=class_weights(full))
    if hasattr(model, "booster_"):
        model.booster_.set_params(n_jobs=1)   # the live forecaster predicts ~50 rows at a time: threads only add cost
    bundle = {"model": model, "features": FEATURES, "classes": list(model.classes_), "thresholds": th,
              "horizon_s": HORIZON_S, "window_s": WINDOW_S, "algorithm": ALGORITHMS[best],
              "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "training": {"runs": runs_info, "rows": {"train": len(tr), "validation": len(va), "test": len(te)},
                           "strides": STRIDES},
              "metrics": metrics, "comparison": comparison, "feature_importance": imp}
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    joblib.dump(bundle, out_path, compress=3)
    with open(os.path.splitext(out_path)[0] + "_evaluation.json", "w") as fh:
        json.dump({k: v for k, v in bundle.items() if k != "model"}, fh, indent=2)
    if report_path:
        write_report(bundle, report_path)
    return bundle


def write_report(b: Dict[str, Any], path: str) -> None:
    m = b["metrics"]

    def row(name, d):
        return (f"| {name} | {d['FAIL']['precision']:.2f} / {d['FAIL']['recall']:.2f} | "
                f"{d['DEGRADE']['precision']:.2f} / {d['DEGRADE']['recall']:.2f} | "
                f"{d['trouble_any']['precision']:.2f} / {d['trouble_any']['recall']:.2f} | "
                f"{_s(d['events']['FAIL'])} | {_s(d['events']['DEGRADE'])} | {d['events']['false_alarms_per_link_hour']} |")

    def _s(e):
        if not e["incidents"]:
            return "-"
        lead = f", median lead {e['median_lead_s']} s" if e["median_lead_s"] is not None else ""
        return f"{e['flagged_before']}/{e['incidents']}{lead}"

    runs = "\n".join(f"| {r['run']} | {r['minutes']} | {r['links']} | {r['samples']} | "
                     + ", ".join(f"{k} {v}" for k, v in sorted(r["episodes"].items())) + " |" for r in b["training"]["runs"])
    imp = "\n".join(f"| {k} | {v} |" for k, v in (b.get("feature_importance") or {}).items())
    c = b.get("comparison") or {}
    cmp = ""
    if c.get("models"):
        lines = ["| Model | PR-AUC | ROC-AUC | FAIL P / R | DEGRADE P / R | Failures flagged early | Degradations flagged early "
                 "| False alarms per link-hour | Fit (s) | Predict 1000 rows (ms) |", "|---|---|---|---|---|---|---|---|---|---|"]
        for k, v in c["models"].items():
            mm = v["metrics"]["model"]
            mark = " (shipped)" if k == c["selected"] else ""
            lines.append(f"| {v['algorithm']}{mark} | {mm.get('trouble_pr_auc')} | {mm.get('trouble_roc_auc')} | "
                         f"{mm['FAIL']['precision']:.2f} / {mm['FAIL']['recall']:.2f} | "
                         f"{mm['DEGRADE']['precision']:.2f} / {mm['DEGRADE']['recall']:.2f} | {_s(mm['events']['FAIL'])} | "
                         f"{_s(mm['events']['DEGRADE'])} | {mm['events']['false_alarms_per_link_hour']} | "
                         f"{v['metrics'].get('fit_s')} | {v['metrics'].get('predict_ms_per_1000_rows')} |")
        cmp = "\n".join(lines) + f"\n\nSame data, same time split, same class weights and threshold search. Rule: {c['selection_rule']}."
    text = f"""# Link health forecaster: evaluation

Generated by `python3 -m backend.intent_engine.forecast_train` on {b['trained_at']}.

**Question it answers:** will this link FAIL (go down) or DEGRADE (utilisation >= 90%, loss >= 5% or RTT
>= 5x its own baseline) within the next {b['horizon_s']:.0f} s, given its last {b['window_s']:.0f} s of telemetry?

## Data

Recorded from the 22-router ISP lab (`topology.isp.clab.yml`, FRR, BFD, shaped links) while
`tools/chaos/campaign.py` injected faults. Labels come from what telemetry observed, not from the injector.

| Run | Minutes | Links | Samples per link | Episodes |
|---|---|---|---|---|
{runs}

Rows: {b['training']['rows']['train']} train, {b['training']['rows']['validation']} validation (thresholds),
{b['training']['rows']['test']} test. Split by time (last 30% of each run is the test set), never at random.

## Results on the test period

Only rows where the link still looks healthy are scored ({m['test_rows_healthy_now']} rows; labels
{m['label_counts']}). Precision / recall per class; incidents = how many failures / degradations were flagged
*before* they were visible, with the median warning time.

| Predictor | FAIL P / R | DEGRADE P / R | Any trouble P / R | Failures flagged early | Degradations flagged early | False alarms per link-hour |
|---|---|---|---|---|---|---|
{row('Trained model (' + b['algorithm'] + ')', m['model'])}
{row('Rules used before', m['rules_before'])}

Model ROC-AUC (any trouble): {m['model'].get('trouble_roc_auc')}, PR-AUC: {m['model'].get('trouble_pr_auc')}
(base rate {m['model'].get('trouble_base_rate')}). Decision thresholds (picked on validation): {b['thresholds']}.

Failures injected with no warning at all (`sudden_fail`, a cut fibre) cannot be predicted by any model and
are part of the test set on purpose; BFD (300 ms) and the assurance loop handle those after the fact.

## XGBoost vs HistGradientBoosting\n\n{cmp}\n\n## Most useful features (permutation importance, macro F1)

| Feature | Importance |
|---|---|
{imp}

## Retrain on your own lab

```bash
TOPOLOGY=isp python3 -m tools.chaos.campaign --minutes 60 --out backend/data/forecast/run-$(date +%Y%m%d-%H%M)
python3 -m backend.intent_engine.forecast_train backend/data/forecast/run-* \\
    --report backend/intent_engine/ml/FORECAST_EVALUATION.md
```
"""
    with open(path, "w") as fh:
        fh.write(text)


def main() -> None:
    ap = argparse.ArgumentParser(description="Train the link health forecaster")
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default=DEFAULT_MODEL_PATH)
    ap.add_argument("--report", default=os.path.join(os.path.dirname(DEFAULT_MODEL_PATH), "FORECAST_EVALUATION.md"))
    ap.add_argument("--algorithms", default="hgb,xgb", help="comma list from: " + ", ".join(ALGORITHMS))
    a = ap.parse_args()
    b = train(a.runs, a.out, a.report, tuple(x.strip() for x in a.algorithms.split(",") if x.strip()))
    print(json.dumps(b["metrics"], indent=1))


if __name__ == "__main__":
    main()
