"""Train and test the quantum and classical classifiers on the project's external telemetry datasets. Research only.

Two kinds of input:
  *_raw       original columns of the dataset. The score reflects what the measurements can tell.
  *_prepared  the *_20_features.csv files. Their features were partly calculated from the label (see
              ml/data_prep), so a high score there does not show that a model works on real traffic.

    python ml/training/evaluate_quantum_datasets.py --data <folder> --task packets_raw --seed 0 --out <folder>
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import train_quantum as tq  # noqa: E402
from ml.inference import quantum_model as qm  # noqa: E402

LEVEL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def by_time(n, a, b, gap=0):
    i = np.arange(n)
    return i[:a - gap], i[a:b - gap], i[b:]


def at_random(n, seed):
    i = np.random.default_rng(seed).permutation(n)
    return i[:int(.7 * n)], i[int(.7 * n):int(.85 * n)], i[int(.85 * n):]


def packets_raw(folder, seed):
    """Wireshark capture -> 1-second telemetry. Task: load level (Low/Medium/High) of the NEXT second.

    Trained on the past and tested on later traffic; seeds 0-3 are four successive test periods."""
    d = pd.read_csv(os.path.join(folder, "Midterm_53_group.csv"), encoding_errors="replace").sort_values("Time")
    d["s"] = d.Time.astype(int)
    d["re"] = d.Info.astype(str).str.contains("Retransmission|Dup ACK|previous segment", case=False)
    d["flow"] = d.Source + ">" + d.Destination
    d["gap"] = d.Time.diff().fillna(0)
    d["tcp"] = d.Protocol.eq("TCP")
    g = d.groupby("s").agg(mbit=("Length", lambda x: x.sum() * 8e-6), packets=("Length", "size"), size=("Length", "mean"),
                           flows=("flow", "nunique"), loss_pct=("re", "mean"), jitter=("gap", "std"), tcp=("tcp", "mean"))
    g = g.reindex(range(d.s.max())).fillna(0)
    for c in ("mbit", "packets", "flows", "loss_pct"):
        for w in (3, 10):
            g[f"{c}_mean{w}"] = g[c].rolling(w, min_periods=1).mean()
    g["mbit_max10"], g["mbit_sd10"] = g.mbit.rolling(10, min_periods=1).max(), g.mbit.rolling(10, min_periods=1).std()
    g["growth"] = g.mbit - g.mbit.shift(1)
    nxt = g.mbit.shift(-1)
    keep = (g.index >= 180) & nxt.notna()      # the capture is idle for its first three minutes
    g, nxt = g[keep].fillna(0), nxt[keep].to_numpy()
    n = len(g)
    b = int(n * (.6 + .1 * seed))
    tr, va, te = by_time(n, b - int(.15 * n), b, gap=1)
    te = te[:int(.1 * n)]
    lo, hi = np.quantile(nxt[tr], [1 / 3, 2 / 3])
    return g, np.digitize(nxt, [lo, hi]), (tr, va, te), {"split": "by time", "label": "load level of the next second"}


def westermo_raw(folder, seed):
    """Industrial test network flows. Label: normal / misconfiguration / attack (not congestion). Split by time."""
    d = pd.concat([pd.read_csv(os.path.join(folder, f"output_{p}.csv"), low_memory=False) for p in ("bottom", "left", "right")])
    d = d.sort_values("start").reset_index(drop=True)
    lab = d.NST_M_Label.fillna("Normal")
    y = np.where(lab.str.contains("BAD-SSH|PORTSCAN|MITM"), 2, np.where(lab.str.contains("MISCONF"), 1, 0))
    drop = [c for c in d if "Label" in c or "Address" in c or c in ("start", "end", "startOffset", "endOffset", "startDate", "endDate")
            or c.endswith(("IPs", "MACs"))]
    x = pd.concat([d.drop(columns=drop + ["protocol"]).apply(pd.to_numeric, errors="coerce"), pd.get_dummies(d.protocol, dtype=float)], axis=1)
    n = len(x)
    return x.fillna(0), y, by_time(n, int(.6 * n), int(.8 * n)), {"split": "by time", "label": "normal / misconfiguration / attack"}


def embedded_raw(folder, seed):
    d = pd.read_csv(os.path.join(folder, "embedded_system_network_security_dataset.csv"))
    return d.drop(columns="label").astype(float), d.label.astype(int).to_numpy(), at_random(len(d), seed), {"split": "random", "label": "normal / anomaly"}


def vanet_raw(folder, seed):
    d = pd.read_csv(os.path.join(folder, "vanet_traffic_data.csv"))
    y = d.label.map({"Free-flow": 0, "Moderate": 1, "Heavy": 2, "Gridlock": 2}).to_numpy()
    return d.drop(columns=["label", "timestamp", "road_segment_id"]), y, at_random(len(d), seed), {"split": "random", "label": "road traffic level"}


def prepared(name):
    def load(folder, seed):
        d = pd.read_csv(os.path.join(folder, name)).drop_duplicates().reset_index(drop=True)
        y = d.pop("congestion_level").str.upper().map(LEVEL).to_numpy()
        return d, y, at_random(len(d), seed), {"split": "random", "label": "congestion level"}
    return load


TASKS = {"packets_raw": packets_raw, "westermo_raw": westermo_raw, "embedded_raw": embedded_raw, "vanet_raw": vanet_raw,
         "packets_prepared": prepared("ravikumar_network_20_features.csv"),
         "westermo_prepared": prepared("westermo_network_20_features.csv"),
         "embedded_prepared": prepared("ziya07_network_20_features.csv"),
         "vanet_prepared": prepared("vanet_traffic_20_features_calibrated.csv")}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", required=True); a.add_argument("--task", required=True, choices=TASKS)
    a.add_argument("--seed", type=int, default=0); a.add_argument("--qubits", type=int, default=8)
    a.add_argument("--rows", type=int, default=3000); a.add_argument("--out", required=True)
    a.add_argument("--skip-qnn", action="store_true"); a = a.parse_args()
    x, y, (tr, va, te), info = TASKS[a.task](a.data, a.seed)
    r = np.random.default_rng(a.seed)
    tr, va, te = (np.sort(r.choice(i, min(n, len(i)), replace=False)) for i, n in ((tr, a.rows), (va, 1000), (te, 10000)))
    raw = x.to_numpy(float)
    skew = np.sign(raw) * np.log1p(np.abs(raw))
    use = skew[tr].std(0) > 1e-9
    raw, skew = raw[:, use], skew[:, use]
    q = min(a.qubits, raw.shape[1])
    sc = StandardScaler().fit(skew[tr]); pca = PCA(q, whiten=True, random_state=0).fit(sc.transform(skew[tr]))
    X, Xv, Xt = (np.clip(pca.transform(sc.transform(skew[i])), -3, 3) for i in (tr, va, te))
    Y, Yv, Yt = y[tr], y[va], y[te]
    classes = np.unique(y)
    out = {"task": a.task, "seed": a.seed, "qubits": q, "features": int(use.sum()), "train": len(tr), "validation": len(va),
           "test": len(te), "test_classes": np.bincount(Yt, minlength=len(classes)).tolist(), **info, "models": {}}

    def add(name, pred, t0):
        out["models"][name] = {"accuracy": accuracy_score(Yt, pred), "macro_f1": f1_score(Yt, pred, average="macro", labels=classes, zero_division=0),
                               "recall": recall_score(Yt, pred, average=None, labels=classes, zero_division=0).tolist(), "seconds": time.time() - t0}

    def score(pred):
        return f1_score(Yv, pred, average="macro", labels=classes, zero_division=0)

    add("always_most_common", np.full(len(Yt), np.bincount(Y).argmax()), time.time())
    t0, best = time.time(), (-1,)
    for bw in (.07, .15, .35):
        s, sv = qm.feature_state(X * bw), qm.feature_state(Xv * bw)
        K, Kv = qm.kernel(s, s), qm.kernel(sv, s)
        for C in (1, 30):
            m = SVC(kernel="precomputed", C=C).fit(K, Y); f = score(m.predict(Kv))
            if f > best[0]:
                best = (f, bw, m, s)
    add("quantum_kernel_svm", best[2].predict(qm.kernel(qm.feature_state(Xt * best[1]), best[3])), t0)
    if not a.skip_qnn:
        t0 = time.time()
        b = max((tq.train_qnn(X, Y, Xv, Yv, lr, a.seed * 10 + k, 250) for lr in (.02, .05, .1) for k in (0, 1)), key=lambda z: z[0])
        add("quantum_neural_network", np.concatenate([np.argmax(tq.logits(b[1], c), 1) for c in np.array_split(Xt, max(1, len(Xt) // 500))]), t0)

    def classic(name, models, A=X, V=Xv, T=Xt):
        t0 = time.time(); m = max((z.fit(A, Y) for z in models), key=lambda z: score(z.predict(V))); add(name, m.predict(T), t0)

    def xgbs():
        return [XGBClassifier(n_estimators=n, max_depth=d, learning_rate=.1, n_jobs=1) for n in (100, 300) for d in (2, 4, 6)]
    classic("classical_rbf_svm", [SVC(gamma=g, C=c) for g in (.01, .05, .25) for c in (1, 30)])
    classic("classical_mlp", [MLPClassifier((64, 32), learning_rate_init=l, alpha=al, max_iter=300, random_state=a.seed) for l in (.001, .003, .01) for al in (1e-4, 1e-1)])
    classic("classical_xgboost", xgbs())
    classic("classical_xgboost_all_features", xgbs(), raw[tr], raw[va], raw[te])
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"{a.task}_{a.seed}.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(a.task, a.seed, out["train"], out["test"], out["test_classes"], {k: (round(v["accuracy"], 3), round(v["macro_f1"], 3), round(v["seconds"], 1)) for k, v in out["models"].items()})


if __name__ == "__main__":
    main()
