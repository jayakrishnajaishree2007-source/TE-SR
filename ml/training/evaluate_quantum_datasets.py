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

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import train_quantum as tq  # noqa: E402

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


def network_context(d, win):
    """What the whole network did in the last `win` seconds, as known when each flow record is complete.

    Uses only records that finished earlier, no labels and no addresses as such (only counts of them)."""
    d = d.reset_index(drop=True)
    o = np.argsort(d.end.to_numpy(), kind="stable")
    n, t, P = len(d), d.end.to_numpy()[o], d.protocol.to_numpy(str)[o]
    s, r, ip, mac = (np.array([str(v) for v in d[c].to_numpy()[o]]) for c in ("sAddress", "rAddress", "sIPs", "sMACs"))
    silent = d.rPackets.to_numpy()[o] == 0
    syn = d.sSynRate.fillna(0).to_numpy()[o]
    rst = (d.sRstRate.fillna(0) + d.rRstRate.fillna(0)).to_numpy()[o]
    packets, volume = (d.sPackets + d.rPackets).to_numpy()[o], (d.sBytesSum + d.rBytesSum).to_numpy(float)[o]
    wait = d.sInterPacketAvg.fillna(0).to_numpy()[o]
    outside = np.array([v not in ("nan", "0.0.0.0") and not v.startswith("198.18.134.") for v in ip])      # not the plant subnet
    pair = np.char.add(np.char.add(ip, "|"), mac)
    new_host, new_pair = np.zeros(n), np.zeros(n)
    new_host[np.unique(s, return_index=True)[1]] = 1
    new_pair[np.unique(pair, return_index=True)[1]] = 1
    flow = np.char.add(np.char.add(s, ">"), r)
    lo, tick = np.searchsorted(t, t - win), (t / .5).astype(np.int64)      # one snapshot per half second
    first = np.r_[0, np.flatnonzero(np.diff(tick)) + 1]
    out = np.zeros((n, 24))
    for k, i in enumerate(first):
        a = slice(lo[i], i + 1)
        p, u, known = P[a], silent[a], np.unique(pair[a][ip[a] != "nan"])
        ips, macs = {}, {}
        for v in known:
            x, m = v.split("|", 1); ips[x] = ips.get(x, 0) + 1; macs[m] = macs.get(m, 0) + 1
        ips.pop("0.0.0.0", None)
        flows = np.unique(flow[a]); fan = np.unique([f.split(">")[0] for f in flows], return_counts=True)[1].max()
        out[i:first[k + 1] if k + 1 < len(first) else n] = [
            len(p), *(np.sum(p == z) for z in ("IPV4-TCP", "ARP", "IPV4-2", "IPV4-UDP", "LLDP")), u.mean(),
            np.sum(u & (p == "ARP")), np.sum(u & (p == "IPV4-TCP")), syn[a].mean(), rst[a].mean(), outside[a].sum(),
            len(ips), len(macs), max(ips.values(), default=0), max(macs.values(), default=0), len(flows), fan,
            np.sum(ip[a] == "0.0.0.0"), new_host[a].sum(), new_pair[a].sum(), packets[a].sum(), volume[a].sum(), wait[a].max()]
    back = np.zeros_like(out); back[o] = out
    return back


def westermo_raw(folder, seed):
    """Industrial test network flows. Label: normal / misconfiguration / attack (not congestion). Split by time."""
    return westermo(folder, windows=())


def westermo_context(folder, seed):
    """The same flows and split, plus what the network did in the 10, 30 and 60 seconds before."""
    return westermo(folder, windows=(10, 30, 60))


def westermo(folder, windows):
    d = pd.concat([pd.read_csv(os.path.join(folder, f"output_{p}.csv"), low_memory=False) for p in ("bottom", "left", "right")])
    d = d.sort_values("start").reset_index(drop=True)
    lab = d.NST_M_Label.fillna("Normal")
    y = np.where(lab.str.contains("BAD-SSH|PORTSCAN|MITM"), 2, np.where(lab.str.contains("MISCONF"), 1, 0))
    drop = [c for c in d if "Label" in c or "Address" in c or c in ("start", "end", "startOffset", "endOffset", "startDate", "endDate")
            or c.endswith(("IPs", "MACs"))]
    x = pd.concat([d.drop(columns=drop + ["protocol"]).apply(pd.to_numeric, errors="coerce"), pd.get_dummies(d.protocol, dtype=float)], axis=1)
    x = pd.concat([x.fillna(0)] + [pd.DataFrame(network_context(d, w)).add_prefix(f"last{w}s_") for w in windows], axis=1)
    n, t = len(x), d.start.to_numpy()
    tr, va, te = by_time(n, int(.6 * n), int(.8 * n))
    if windows:      # leave a gap, so that no window reaches back into the part before it
        va, te = va[t[va] > d.end.to_numpy()[tr].max() + max(windows)], te[t[te] > d.end.to_numpy()[va].max() + max(windows)]
    return x, y, (tr, va, te), {"split": "by time", "label": "normal / misconfiguration / attack"}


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


TASKS = {"packets_raw": packets_raw, "westermo_raw": westermo_raw, "westermo_context": westermo_context, "embedded_raw": embedded_raw, "vanet_raw": vanet_raw,
         "packets_prepared": prepared("ravikumar_network_20_features.csv"),
         "westermo_prepared": prepared("westermo_network_20_features.csv"),
         "embedded_prepared": prepared("ziya07_network_20_features.csv"),
         "vanet_prepared": prepared("vanet_traffic_20_features_calibrated.csv")}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--data", required=True); a.add_argument("--task", required=True, choices=TASKS)
    a.add_argument("--seed", type=int, default=0); a.add_argument("--rows", type=int, default=5000)
    a.add_argument("--out", required=True); a = a.parse_args()
    x, y, (tr, va, te), info = TASKS[a.task](a.data, a.seed)
    r = np.random.default_rng(a.seed)
    tr, va, te = (np.sort(r.choice(i, min(n, len(i)), replace=False)) for i, n in ((tr, a.rows), (va, 3000), (te, 10000)))
    raw = x.to_numpy(float)
    Z = np.sign(raw) * np.log1p(np.abs(raw))
    Y, Yv, Yt, classes = y[tr], y[va], y[te], np.unique(y)
    cols = tq.choose_inputs(Z[tr], Y, tq.Q_KERNEL)
    sc = StandardScaler().fit(Z[tr][:, cols])
    X, Xv, Xt = (np.clip(sc.transform(Z[i][:, cols]), -3, 3) for i in (tr, va, te))
    out = {"task": a.task, "seed": a.seed, "inputs": [str(x.columns[i]) for i in cols], "train": len(tr), "validation": len(va), "test": len(te),
           "test_classes": np.bincount(Yt, minlength=len(classes)).tolist(), **info, "models": {}}

    def add(name, pred):
        out["models"][name] = {"accuracy": accuracy_score(Yt, pred), "macro_f1": f1_score(Yt, pred, average="macro", labels=classes, zero_division=0),
                               "recall": recall_score(Yt, pred, average=None, labels=classes, zero_division=0).tolist()}

    add("always_most_common", np.full(len(Yt), np.bincount(Y).argmax()))
    add("quantum_kernel_svm", tq.kernel_svm_predict(tq.tune_kernel_svm(X, Y, Xv, Yv), Xt))
    q = min(tq.Q_NET, len(cols))
    net = max((tq.train_qnn(X[:, :q], Y, Xv[:, :q], Yv, lr, a.seed, classes=len(classes)) for lr in (.02, .04, .08)), key=lambda b: b[0])
    add("quantum_neural_network", tq.qnn_predict(net[1], Xt[:, :q]))
    for name, models in tq.classical(a.seed).items():
        add(name, tq.fit_best(models, X, Y, Xv, Yv).predict(Xt))
    add("classical_xgboost_all", tq.fit_best(tq.classical(a.seed)["classical_xgboost"], Z[tr], Y, Z[va], Yv).predict(Z[te]))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"{a.task}_{a.seed}.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(a.task, a.seed, out["train"], out["test"], out["test_classes"], {k: (round(v["accuracy"], 3), round(v["macro_f1"], 3), np.round(v["recall"], 2).tolist()) for k, v in out["models"].items()}, out["inputs"], flush=True)


if __name__ == "__main__":
    main()
