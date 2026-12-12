"""Train the objective model and compare rules, model and rules+model.

    python -m backend.intent_engine.ml.train          (from the repository root)

Writes ``objective_model.joblib`` and ``evaluation.json`` / ``EVALUATION.md``
next to this file. Three test sets are scored:

- ``seen``:   new sentences built from the training phrasings
- ``unseen``: sentences built only from phrasings the model never saw
- ``hand``:   hand-written sentences in ``HAND_WRITTEN`` below
"""

from __future__ import annotations

import json
import os
import time
from typing import Dict, List, Sequence, Tuple

from .dataset import OBJECTIVES, generate
from . import model as M

HERE = os.path.dirname(__file__)

HAND_WRITTEN: List[Tuple[str, List[str]]] = [
    ("Prioritize business-critical traffic from R1 to R7, avoid highly utilized links", ["AVOID_CONGESTION"]),
    ("Video from R1 to R7 should not have high latency", ["MINIMIZE_LATENCY"]),
    ("Voice calls from R2 to R9 must sound clear, no choppy audio", ["MINIMIZE_JITTER"]),
    ("Backups from R1 to R10 need as much throughput as possible", ["MAXIMIZE_BANDWIDTH"]),
    ("Payments between R3 and R8: every packet has to get there", ["MINIMIZE_PACKET_LOSS"]),
    ("Route R4 to R10 over the quietest links you can find", ["AVOID_CONGESTION"]),
    ("Send gaming traffic from R1 to R6 with minimal lag", ["MINIMIZE_LATENCY"]),
    ("Spread web traffic from R2 to R7 over several paths", ["LOAD_BALANCE"]),
    ("Traffic from R1 to R9, latency doesn't matter", []),
    ("Move files from R5 to R10, best effort is fine", []),
    ("Database sync from R2 to R8 with low latency and no packet loss", ["MINIMIZE_LATENCY", "MINIMIZE_PACKET_LOSS"]),
    ("Stream video from R1 to R10, give it a fat pipe and keep timing steady", ["MAXIMIZE_BANDWIDTH", "MINIMIZE_JITTER"]),
    ("R3 -> R7 traffic should dodge busy links", ["AVOID_CONGESTION"]),
    ("From R1 to R7 keep the round trip short", ["MINIMIZE_LATENCY"]),
    ("Telemetry from R6 to R1 must be dependable", ["MINIMIZE_PACKET_LOSS"]),
    ("Traffic from R2 to R9 with throughput above 400 Mbps", ["MAXIMIZE_BANDWIDTH"]),
]


def _scores(gold: Sequence[Sequence[str]], pred: Sequence[Sequence[str]]) -> Dict[str, object]:
    per = {}
    tp_all = fp_all = fn_all = 0
    for o in OBJECTIVES:
        tp = sum(1 for g, p in zip(gold, pred) if o in g and o in p)
        fp = sum(1 for g, p in zip(gold, pred) if o not in g and o in p)
        fn = sum(1 for g, p in zip(gold, pred) if o in g and o not in p)
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + fp, fn_all + fn
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        per[o] = {"precision": round(prec, 3), "recall": round(rec, 3),
                  "f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0, "support": tp + fn}
    prec = tp_all / (tp_all + fp_all) if tp_all + fp_all else 0.0
    rec = tp_all / (tp_all + fn_all) if tp_all + fn_all else 0.0
    exact = sum(1 for g, p in zip(gold, pred) if set(g) == set(p)) / len(gold)
    return {"micro_precision": round(prec, 3), "micro_recall": round(rec, 3),
            "micro_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
            "exact_match": round(exact, 3), "per_objective": per, "n": len(gold)}


def _parser_labels(texts: Sequence[str], use_model: bool) -> List[List[str]]:
    """Objectives the full parser reports as stated in the text (application defaults excluded)."""
    from backend.intent_engine.parser import IntentParser
    from backend.intent_engine.topology import load_topology

    old = os.environ.get("INTENT_ML")
    os.environ["INTENT_ML"] = "1" if use_model else "0"
    try:
        parser = IntentParser(load_topology(), None)
        out = []
        for t in texts:
            c = parser.analyze(t).classification
            out.append(sorted(o.objective for o in c.objectives
                              if any(e.source in ("explicit", "constraint", "model") for e in o.evidence)))
        return out
    finally:
        if old is None:
            os.environ.pop("INTENT_ML", None)
        else:
            os.environ["INTENT_ML"] = old


def main() -> None:
    import joblib
    import sklearn

    t0 = time.time()
    train = generate(M.TRAIN_SIZE, "train", M.SEED)
    model = M.fit(train)
    train_secs = round(time.time() - t0, 1)
    joblib.dump(model, M.MODEL_PATH, compress=3)
    M._model = model  # the parser runs below use this model

    sets = {
        "seen": generate(800, "train", 1001),
        "unseen": generate(800, "unseen", 2002),
        "hand": HAND_WRITTEN,
    }
    report = {"trained_at": time.strftime("%Y-%m-%d %H:%M:%S"), "sklearn": sklearn.__version__,
              "train_size": len(train), "train_seconds": train_secs, "threshold": M.THRESHOLD,
              "model_file_kb": round(os.path.getsize(M.MODEL_PATH) / 1024), "results": {}}
    for name, data in sets.items():
        texts = [t for t, _ in data]
        gold = [g for _, g in data]
        report["results"][name] = {
            "rules": _scores(gold, _parser_labels(texts, use_model=False)),
            "model": _scores(gold, M.predict_labels(texts, model)),
            "rules+model": _scores(gold, _parser_labels(texts, use_model=True)),
        }

    with open(os.path.join(HERE, "evaluation.json"), "w") as f:
        json.dump(report, f, indent=2)

    lines = ["# Objective model evaluation", "",
             f"Trained {report['trained_at']} on {len(train)} synthetic sentences in {train_secs}s "
             f"(scikit-learn {sklearn.__version__}, model file {report['model_file_kb']} KB).", "",
             "Micro F1 = how well stated objectives are found (precision and recall combined). "
             "Exact match = share of sentences where the whole objective set is right.", "",
             "| Test set | Sentences | Rules F1 | Model F1 | Rules+model F1 | Rules exact | Rules+model exact |",
             "|---|---|---|---|---|---|---|"]
    for name, r in report["results"].items():
        lines.append(f"| {name} | {r['rules']['n']} | {r['rules']['micro_f1']} | {r['model']['micro_f1']} | "
                     f"{r['rules+model']['micro_f1']} | {r['rules']['exact_match']} | {r['rules+model']['exact_match']} |")
    lines += ["", "## Per objective, unseen phrasings (F1)", "",
              "| Objective | Rules | Model | Rules+model |", "|---|---|---|---|"]
    u = report["results"]["unseen"]
    for o in OBJECTIVES:
        lines.append(f"| {o} | {u['rules']['per_objective'][o]['f1']} | {u['model']['per_objective'][o]['f1']} | "
                     f"{u['rules+model']['per_objective'][o]['f1']} |")
    with open(os.path.join(HERE, "EVALUATION.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
