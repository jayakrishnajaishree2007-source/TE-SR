"""Train and compare quantum and classical congestion classifiers (Low / Medium / High). Research only.

The quantum circuits run on a SIMULATOR, not on a quantum computer. Every model gets the same training rows and is tuned
on the same validation rows; the test rows are used once, at the end. Each qubit gets one telemetry value: the values are
ranked by an XGBoost model fitted on the training rows only, and near-copies of a value already chosen are skipped.

Run from the repository root (JAX and PennyLane are needed only here, not by the backend):
    pip install pennylane==0.45.1 jax==0.7.1 jaxlib==0.7.1 optax scikit-learn==1.9.1 xgboost pandas
    python ml/training/train_quantum.py --n 5000 --seed 0          # one repeat -> ml/results/quantum/selected/
    python ml/training/train_quantum.py --n 5000 --seed 0 --save   # also save the models the backend shows
    python ml/training/train_quantum.py --summary                  # average the repeats -> summary.json

The first version squeezed all 20 values into 6 with PCA. Its results are in ml/results/quantum/pca/ (script: ceaedca).
"""
import argparse
import glob
import json
import os
import sys
import time
from functools import lru_cache

import jax
import jax.numpy as jnp
import numpy as np
import optax
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from ml.inference import quantum_model as qm  # noqa: E402

DATA = os.path.join(ROOT, "ml", "data")
RESULTS = os.path.join(ROOT, "ml", "results", "quantum")
Q_KERNEL, Q_NET, LAYERS = 10, 8, 6      # qubits of each quantum model, and layers of the network
CMAP = {"Low": 0, "Medium": 1, "High": 2}


# ── choosing the inputs ─────────────────────────────────────────────────────────────────────────
def choose_inputs(Z, y, k):
    """Columns of the k most useful training inputs, best first, skipping any that nearly repeats a chosen one."""
    w = compute_sample_weight("balanced", y)
    rank = np.argsort(-XGBClassifier(n_estimators=200, max_depth=4, n_jobs=1).fit(Z, y, sample_weight=w).feature_importances_)
    c, out = np.abs(np.corrcoef(Z.T)), []
    for i in rank:
        if len(out) < k and Z[:, i].std() > 1e-9 and all(c[i, j] < .97 for j in out):
            out.append(int(i))
    return out


# ── quantum neural network, trained on a simulator written in JAX ───────────────────────────────
@lru_cache
def _fixed(n):
    bits = (np.arange(2 ** n)[:, None] >> np.arange(n - 1, -1, -1)) & 1
    ring = np.prod([1 - 2 * (bits[:, i] & bits[:, (i + 1) % n]) for i in range(n)], axis=0).reshape([2] * n)
    z = 1 - 2 * bits
    pairs = [z[:, i] * z[:, j] for i in range(n) for j in range(i + 1, n)]
    return ring.astype("f4"), np.column_stack([z] + pairs).astype("f4")


def _ry(a):
    c, s = jnp.cos(a / 2), jnp.sin(a / 2)
    return jnp.stack([jnp.stack([c, -s], -1), jnp.stack([s, c], -1)], -2).astype(jnp.complex64)


def _rz(a):
    o = jnp.zeros_like(a) + 0j
    return jnp.stack([jnp.stack([jnp.exp(-.5j * a), o], -1), jnp.stack([o, jnp.exp(.5j * a)], -1)], -2).astype(jnp.complex64)


def _one(p, x):
    n = x.shape[0]
    ring, z = _fixed(n)
    s = jnp.zeros([2] * n, jnp.complex64).at[(0,) * n].set(1)
    for w, sc in zip(p["w"], p["s"]):
        u = _rz(w[:, 2]) @ _ry(w[:, 1]) @ _rz(w[:, 0]) @ _ry(sc * x)
        for i in range(n):
            s = jnp.moveaxis(jnp.tensordot(u[i], s, ([1], [i])), 0, i)
        s = s * ring
    return (jnp.abs(s.reshape(-1)) ** 2) @ z @ p["r"] + p["b"]


logits = jax.jit(jax.vmap(_one, (None, 0)))


def qnn_predict(p, x):
    return np.concatenate([np.argmax(logits(p, c), 1) for c in np.array_split(np.asarray(x, "f4"), max(1, len(x) // 500))])


def train_qnn(X, y, Xv, yv, lr, seed, steps=1000, classes=3):
    """Data re-uploading network. Returns (best validation macro F1, its parameters)."""
    r, n = np.random.default_rng(seed), X.shape[1]
    X, w = np.asarray(X, "f4"), compute_sample_weight("balanced", y).astype("f4")
    p = {"w": jnp.array(r.normal(0, .3, (LAYERS, n, 3)), "f4"), "s": jnp.full((LAYERS, n), .5, "f4"),
         "r": jnp.array(r.normal(0, .3, (n + n * (n - 1) // 2, classes)), "f4"), "b": jnp.zeros(classes, "f4")}
    opt = optax.adam(optax.cosine_decay_schedule(lr, steps)); st = opt.init(p); best = (-1, None)

    @jax.jit
    def step(p, st, x, t, w):
        def loss(p):
            return (w * optax.softmax_cross_entropy_with_integer_labels(logits(p, x), t)).mean()
        u, st = opt.update(jax.grad(loss)(p), st)
        return optax.apply_updates(p, u), st
    for t in range(steps):
        i = r.integers(0, len(y), 128)
        p, st = step(p, st, X[i], y[i], w[i])
        if t % 100 == 99:
            f = f1_score(yv, qnn_predict(p, Xv), average="macro")
            if f > best[0]:
                best = (f, p)
    return best


def states(x):
    return qm.feature_state(x).astype(np.complex64)


def with_shots(k, rng, shots=1000):
    """A real device estimates each entry of the kernel from a limited number of runs."""
    return (rng.binomial(shots, np.clip(k, 0, 1)) / shots).astype("f4")


def tune_kernel_svm(X, y, Xv, yv):
    """6 settings (3 angle scales x 2 C). Returns (validation macro F1, angle scale, C, model, training states)."""
    best = (-1,)
    for scale in (.3, .5, .7):
        s, sv = states(X * scale), states(Xv * scale)
        K, Kv = qm.kernel(s, s), qm.kernel(sv, s)
        for C in (3, 30):
            m = SVC(kernel="precomputed", C=C, class_weight="balanced").fit(K, y)
            f = f1_score(yv, m.predict(Kv), average="macro")
            if f > best[0]:
                best = (f, scale, C, m, s)
    return best


def kernel_svm_predict(best, X):
    return np.concatenate([best[3].predict(qm.kernel(states(c * best[1]), best[4])) for c in np.array_split(X, max(1, len(X) // 1000))])


def classical(seed):
    """The normal models, with as many settings as the quantum ones or more."""
    return {"classical_rbf_svm": [SVC(gamma=g, C=c, class_weight="balanced") for g in (.05, .1, .2) for c in (3, 30)],
            "classical_mlp": [MLPClassifier((64, 32), learning_rate_init=l, alpha=a, max_iter=200, early_stopping=True, random_state=seed)
                              for l in (.001, .003, .01) for a in (1e-4, 1e-1)],
            "classical_xgboost": [XGBClassifier(n_estimators=n, max_depth=d, learning_rate=.1, n_jobs=1) for n in (100, 300) for d in (2, 4, 6)]}


def fit_best(models, X, y, Xv, yv):
    w = compute_sample_weight("balanced", y)
    fitted = [m.fit(X, y) if isinstance(m, SVC) else m.fit(X, y, sample_weight=w) for m in models]
    return max(fitted, key=lambda m: f1_score(yv, m.predict(Xv), average="macro"))


# ── saving for the backend ──────────────────────────────────────────────────────────────────────
def check_against_pennylane(x_kernel, x_net, p):
    """The NumPy simulator the backend uses must give what PennyLane gives."""
    import pennylane as qml
    dev = qml.device("default.qubit")

    @qml.qnode(dev)
    def feature_map(x):
        n = x.shape[1]
        for _ in range(2):
            for i in range(n):
                qml.Hadamard(i)
                qml.RZ(x[:, i], wires=i)
            for i in range(n - 1):
                qml.IsingZZ(x[:, i] * x[:, i + 1], wires=[i, i + 1])
        return qml.state()

    @qml.qnode(dev)
    def network(x):
        n = x.shape[1]
        for w, s in zip(np.asarray(p["w"], float), np.asarray(p["s"], float)):
            for i in range(n):
                qml.RY(s[i] * x[:, i], wires=i)
                qml.Rot(*w[i], wires=i)
            for i in range(n):
                qml.CZ([i, (i + 1) % n])
        return ([qml.expval(qml.PauliZ(i)) for i in range(n)]
                + [qml.expval(qml.PauliZ(i) @ qml.PauliZ(j)) for i in range(n) for j in range(i + 1, n)])
    a, b = qm.feature_state(x_kernel), np.asarray(feature_map(x_kernel))
    assert np.allclose(qm.kernel(a, a), qm.kernel(b, b), atol=1e-8)
    out = qm.qnn_outputs(p["w"], p["s"], x_net)
    assert np.allclose(out, np.stack(network(x_net), 1), atol=1e-6)
    assert np.allclose(out @ p["r"] + p["b"], logits(p, np.asarray(x_net, "f4")), atol=1e-3)


def save_models(F, inputs, sc, best, X, p, info):
    _, scale, _, m, _ = best
    spec = {**info, "features": F, "qubits": Q_KERNEL,
            "preprocess": {"inputs": inputs, "mean": sc.mean_.tolist(), "scale": sc.scale_.tolist()},
            "quantum_kernel_svm": {"qubits": Q_KERNEL, "feature_scale": scale, "support_vectors": np.round(X[m.support_], 6).tolist(),
                                   "dual_coef": m.dual_coef_.tolist(), "intercept": m.intercept_.tolist(), "n_support": m.n_support_.tolist()},
            "quantum_neural_network": {"qubits": Q_NET, "layers": LAYERS, "weights": np.asarray(p["w"], float).tolist(),
                                       "input_scales": np.asarray(p["s"], float).tolist(), "readout": np.asarray(p["r"], float).tolist(),
                                       "bias": np.asarray(p["b"], float).tolist()}}
    model = qm.QuantumCongestionModel(spec)
    te = pd.read_csv(os.path.join(DATA, "peak_stress_final_test_75000.csv"))
    yt = te.congestion_level.map(CMAP).to_numpy()
    x = model.compress(te[F].to_numpy())
    check_against_pennylane(x[:50] * scale, x[:50, :Q_NET], p)
    assert (model.svm_classes(x[:1000]) == kernel_svm_predict(best, x[:1000])).mean() > .998
    parts = np.array_split(x, 150)
    for name, pred in (("quantum_kernel_svm", np.concatenate([model.svm_classes(c) for c in parts])),
                       ("quantum_neural_network", np.concatenate([model.qnn_probabilities(c).argmax(1) for c in parts]))):
        spec[name]["full_test"] = {"rows": len(yt), "accuracy": round(accuracy_score(yt, pred), 4),
                                   "macro_f1": round(f1_score(yt, pred, average="macro"), 4)}
        print("saved", name, spec[name]["full_test"], flush=True)
    with open(qm.MODEL_PATH, "w") as f:
        json.dump(spec, f)


def summary():
    out = {"dataset": "peak_stress", "test_rows_per_repeat": 3000, "simulator": True, "columns": []}
    for folder, n, label, qubits in (("pca", 1000, "Before: 6 mixed inputs", 6), ("selected", 1000, "Best inputs", Q_KERNEL),
                                     ("selected", 5000, "Best inputs, more rows", Q_KERNEL)):
        rs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(RESULTS, folder, f"run_{n}_*.json")))]
        out["columns"].append({"label": label, "rows": n, "qubits": qubits, "repeats": len(rs), "models": {
            {"classical_xgboost_all20": "classical_xgboost_all"}.get(k, k): {
                "accuracy": round(float(np.mean([r[k]["acc"] for r in rs])), 4),
                "accuracy_sd": round(float(np.std([r[k]["acc"] for r in rs], ddof=1)), 4),
                "macro_f1": round(float(np.mean([r[k]["f1"] for r in rs])), 4)} for k in rs[0] if isinstance(rs[0][k], dict)}})
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(out, f, indent=1)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--n", type=int, default=5000); a.add_argument("--seed", type=int, default=0)
    a.add_argument("--steps", type=int, default=1000); a.add_argument("--save", action="store_true")
    a.add_argument("--summary", action="store_true"); a = a.parse_args()
    if a.summary:
        return summary()
    rng = np.random.default_rng(a.seed)

    def take(path, n):
        d = pd.read_csv(path)
        return d.groupby("congestion_level", group_keys=False).sample(frac=min(1, n / len(d)), random_state=a.seed)
    tr, va, te = (take(os.path.join(DATA, f"peak_stress_{f}.csv"), n) for f, n in
                  (("train_350000", a.n), ("validation_75000", 3000), ("final_test_75000", 3000)))
    F = [c for c in tr if c != "congestion_level"]
    y, yv, yt = (d.congestion_level.map(CMAP).to_numpy() for d in (tr, va, te))
    Z, Zv, Zt = (qm.model_inputs(d[F].to_numpy(), F) for d in (tr, va, te))
    cols = choose_inputs(Z, y, Q_KERNEL); inputs = [(F + qm.RATIOS)[i] for i in cols]
    sc = StandardScaler().fit(Z[:, cols])
    X, Xv, Xt = (np.clip(sc.transform(z[:, cols]), -3, 3) for z in (Z, Zv, Zt))
    res = {"n": len(y), "seed": a.seed, "inputs": inputs}

    def add(name, pred, t0, **k):
        res[name] = dict(acc=accuracy_score(yt, pred), f1=f1_score(yt, pred, average="macro"), seconds=time.time() - t0, **k)

    t0 = time.time(); best = tune_kernel_svm(X, y, Xv, yv); _, scale, C, m, s = best
    add("quantum_kernel_svm", kernel_svm_predict(best, Xt), t0, scale=scale, C=C, circuits_per_prediction=int(len(m.support_)))
    t0 = time.time()
    K = np.triu(with_shots(qm.kernel(s, s), rng), 1); K = K + K.T + np.eye(len(K), dtype="f4")
    noisy = SVC(kernel="precomputed", C=C, class_weight="balanced").fit(K, y)
    add("quantum_kernel_svm_1000_shots", noisy.predict(with_shots(qm.kernel(states(Xt * scale), s), rng)), t0)
    t0 = time.time()
    net = max((train_qnn(X[:, :Q_NET], y, Xv[:, :Q_NET], yv, lr, a.seed, a.steps) for lr in (.02, .04, .08)), key=lambda b: b[0])
    add("quantum_neural_network", qnn_predict(net[1], Xt[:, :Q_NET]), t0, parameters=int(sum(v.size for v in net[1].values())))
    for name, models in classical(a.seed).items():
        t0 = time.time(); add(name, fit_best(models, X, y, Xv, yv).predict(Xt), t0)
    t0 = time.time(); add("classical_xgboost_all", fit_best(classical(a.seed)["classical_xgboost"], Z, y, Zv, yv).predict(Zt), t0)
    os.makedirs(os.path.join(RESULTS, "selected"), exist_ok=True)
    with open(os.path.join(RESULTS, "selected", f"run_{a.n}_{a.seed}.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(a.n, a.seed, {k: round(v["acc"], 4) for k, v in res.items() if isinstance(v, dict)}, inputs, flush=True)
    if a.save:
        save_models(F, inputs, sc, best, X, net[1], {"trained_on": f"{len(y)} rows of peak_stress_train_350000.csv", "seed": a.seed})


if __name__ == "__main__":
    main()
