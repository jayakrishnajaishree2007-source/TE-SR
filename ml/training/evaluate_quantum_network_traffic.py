"""Train on network_traffic_train_70000.csv, tune on the 15,000 validation rows, test on the 15,000 final test rows.

The quantum models and their direct rivals learn from --rows training rows. XGBoost and MLP are also trained on all
70,000. The one-column rule (two limits on link utilization) shows how much of the task a simple threshold solves.

    python ml/training/evaluate_quantum_network_traffic.py --seed 0      # one repeat -> ml/results/quantum/network_traffic/
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import train_quantum as tq  # noqa: E402
from ml.inference import quantum_model as qm  # noqa: E402


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--rows", type=int, default=5000); a.add_argument("--seed", type=int, default=0)
    a.add_argument("--full", action="store_true", help="only the models trained on all 70,000 rows"); a = a.parse_args()
    tr, va, te = (pd.read_csv(os.path.join(tq.DATA, f"network_traffic_{f}.csv")) for f in ("train_70000", "validation_15000", "final_test_15000"))
    F = [c for c in tr if c != "congestion_level"]
    if not a.full:
        tr = tr.groupby("congestion_level", group_keys=False).sample(frac=a.rows / len(tr), random_state=a.seed)
        va = va.sample(3000, random_state=a.seed)
    y, yv, yt = (d.congestion_level.map(tq.CMAP).to_numpy() for d in (tr, va, te))
    Z, Zv, Zt = (qm.model_inputs(d[F].to_numpy(), F) for d in (tr, va, te))
    cols = tq.choose_inputs(Z, y, tq.Q_KERNEL)
    sc = StandardScaler().fit(Z[:, cols])
    X, Xv, Xt = (np.clip(sc.transform(z[:, cols]), -3, 3) for z in (Z, Zv, Zt))
    out = {"train": len(y), "test": len(yt), "seed": a.seed, "inputs": [(F + qm.RATIOS)[i] for i in cols], "models": {}}

    def add(name, pred):
        out["models"][name] = {"accuracy": accuracy_score(yt, pred), "macro_f1": f1_score(yt, pred, average="macro"),
                               "confusion": confusion_matrix(yt, pred).tolist()}
        print(len(y), a.seed, name, round(out["models"][name]["accuracy"], 4), round(out["models"][name]["macro_f1"], 4), flush=True)

    u = ["link_utilization_pct"]
    add("one_column_rule", DecisionTreeClassifier(max_leaf_nodes=3).fit(tr[u], y).predict(te[u]))
    models = tq.classical(a.seed)
    if a.full:
        std = StandardScaler().fit(Z)
        add("classical_xgboost_all", tq.fit_best(models["classical_xgboost"][3:], Z, y, Zv, yv).predict(Zt))
        add("classical_mlp_all", tq.fit_best(models["classical_mlp"][:3:2], std.transform(Z), y, std.transform(Zv), yv).predict(std.transform(Zt)))
    else:
        add("quantum_kernel_svm", tq.kernel_svm_predict(tq.tune_kernel_svm(X, y, Xv, yv), Xt))
        q = tq.Q_NET
        net = max((tq.train_qnn(X[:, :q], y, Xv[:, :q], yv, lr, a.seed) for lr in (.02, .04, .08)), key=lambda b: b[0])
        add("quantum_neural_network", tq.qnn_predict(net[1], Xt[:, :q]))
        for name, m in models.items():
            add(name, tq.fit_best(m, X, y, Xv, yv).predict(Xt))
        add("classical_xgboost_all", tq.fit_best(tq.classical(a.seed)["classical_xgboost"], Z, y, Zv, yv).predict(Zt))
    folder = os.path.join(tq.RESULTS, "network_traffic")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"run_{len(y)}_{a.seed}.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
