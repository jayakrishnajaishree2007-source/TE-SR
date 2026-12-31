"""Train and compare quantum and classical congestion classifiers (Low / Medium / High). Research only.

The quantum circuits run on a SIMULATOR (PennyLane), not on a quantum computer. Every small-data model gets the same
rows and the same 6 PCA features, and is tuned with 6 settings on the same validation rows.

Run from the repository root (PennyLane is needed only here, not by the backend):
    pip install pennylane==0.45.1 jax==0.7.1 jaxlib==0.7.1 optax scikit-learn==1.9.1 xgboost pandas
    python ml/training/train_quantum.py --n 1000 --seed 0          # one repeat -> ml/results/quantum/
    python ml/training/train_quantum.py --n 1000 --seed 0 --save   # also save the models the backend shows
    python ml/training/train_quantum.py --summary                  # average the repeats -> summary.json
"""
import argparse, glob, json, os, sys, time
import numpy as np
import pandas as pd
import pennylane as qml
import jax, jax.numpy as jnp, optax
from sklearn.decomposition import PCA
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from ml.inference import quantum_model as served  # noqa: E402

DATA = os.path.join(ROOT, "ml", "data")
RESULTS = os.path.join(ROOT, "ml", "results", "quantum")
Q = 6          # qubits = PCA features
LAYERS = 4     # trainable layers in the quantum neural network
CMAP = {"Low": 0, "Medium": 1, "High": 2}
dev = qml.device("default.qubit")


@qml.qnode(dev)
def feature_state(x):
    """ZZ-style feature map, repeated twice: data becomes a quantum state with one qubit per feature."""
    n = x.shape[1]
    for _ in range(2):
        for i in range(n):
            qml.Hadamard(i)
            qml.RZ(x[:, i], wires=i)
        for i in range(n - 1):
            qml.IsingZZ(x[:, i] * x[:, i + 1], wires=[i, i + 1])
    return qml.state()


def kernel(a, b, shots=None, rng=None):
    k = np.abs(np.asarray(a) @ np.asarray(b).conj().T) ** 2
    if shots:      # a real device estimates each entry from a limited number of runs
        k = rng.binomial(shots, np.clip(k, 0, 1)) / shots
    return k


@qml.qnode(dev, diff_method="backprop", interface="jax")
def qnn(w, s, x):
    """Data re-uploading quantum neural network."""
    n = x.shape[1]
    for l in range(LAYERS):
        for i in range(n):
            qml.RY(s[l, i] * x[:, i], wires=i)
            qml.Rot(*w[l, i], wires=i)
        for i in range(n):
            qml.CZ([i, (i + 1) % n])
    return [qml.expval(qml.PauliZ(i)) for i in range(n)]


@jax.jit
def logits(p, x):
    return jnp.stack(qnn(p["w"], p["s"], x)).T @ p["r"] + p["b"]


def loss(p, x, y):
    return optax.softmax_cross_entropy_with_integer_labels(logits(p, x), y).mean()


def train_qnn(X, y, Xv, yv, lr, seed, steps):
    r, n = np.random.default_rng(seed), X.shape[1]
    p = {"w": jnp.array(r.normal(0, .3, (LAYERS, n, 3))), "s": jnp.ones((LAYERS, n)),
         "r": jnp.array(r.normal(0, .5, (n, 3))), "b": jnp.zeros(3)}
    opt = optax.adam(lr); st = opt.init(p); best = (-1, None)

    @jax.jit
    def step(p, st, x, t):
        u, st = opt.update(jax.grad(loss)(p, x, t), st)
        return optax.apply_updates(p, u), st
    for t in range(steps):
        i = r.choice(len(y), min(64, len(y)), replace=False)
        p, st = step(p, st, X[i], y[i])
        if t % 25 == 24:
            s = f1_score(yv, np.argmax(logits(p, Xv), 1), average="macro")
            if s > best[0]:
                best = (s, p)
    return best


def save_models(sc, pca, F, bw, m, X, p, info):
    """Write the models as JSON and check that the backend's NumPy simulator gives the same answers."""
    std = np.sqrt(pca.explained_variance_)
    spec = {
        **info, "features": F, "qubits": Q,
        "preprocess": {"mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(), "pca_mean": pca.mean_.tolist(),
                       "components": (pca.components_ / std[:, None]).tolist()},
        "quantum_kernel_svm": {"feature_scale": bw, "support_vectors": X[m.support_].tolist(),
                               "dual_coef": m.dual_coef_.tolist(), "intercept": m.intercept_.tolist(),
                               "n_support": m.n_support_.tolist()},
        "quantum_neural_network": {"layers": LAYERS, "weights": np.asarray(p["w"]).tolist(),
                                   "input_scales": np.asarray(p["s"]).tolist(), "readout": np.asarray(p["r"]).tolist(),
                                   "bias": np.asarray(p["b"]).tolist()}}
    model = served.QuantumCongestionModel(spec)
    te = pd.read_csv(os.path.join(DATA, "peak_stress_final_test_75000.csv"))
    yt = te.congestion_level.map(CMAP).to_numpy()
    x = np.concatenate([model.compress(c) for c in np.array_split(te[F].to_numpy(), 30)])
    ref = np.clip(pca.transform(sc.transform(te[F])), -3, 3)
    assert np.allclose(x, ref, atol=1e-6)
    a, b = ref[:400], feature_state(X[m.support_] * bw)
    assert (model.svm_classes(a) == m.predict(kernel(feature_state(a * bw), feature_state(X * bw)))).all()
    assert np.allclose(served.kernel(served.feature_state(a * bw), model.support_states),
                       kernel(feature_state(a * bw), b), atol=1e-6)
    assert np.allclose(model.qnn_probabilities(a), jax.nn.softmax(logits(p, a)), atol=1e-4)
    parts = np.array_split(x, 75)
    for name, pred in (("quantum_kernel_svm", np.concatenate([model.svm_classes(c) for c in parts])),
                       ("quantum_neural_network", np.concatenate([model.qnn_probabilities(c).argmax(1) for c in parts]))):
        spec[name]["full_test"] = {"rows": len(yt), "accuracy": round(accuracy_score(yt, pred), 4),
                                   "macro_f1": round(f1_score(yt, pred, average="macro"), 4)}
        print("saved", name, spec[name]["full_test"])
    with open(served.MODEL_PATH, "w") as f:
        json.dump(spec, f)


def summary():
    runs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(RESULTS, "run_*.json")))]
    out = {"dataset": "peak_stress", "test_rows_per_repeat": 3000, "qubits": Q, "simulator": True, "sizes": {}}
    for n in sorted({r["n"] for r in runs}):
        rs = [r for r in runs if r["n"] == n]
        out["sizes"][n] = {"repeats": len(rs), "models": {k: {
            "accuracy": round(float(np.mean([r[k]["acc"] for r in rs])), 4),
            "accuracy_sd": round(float(np.std([r[k]["acc"] for r in rs], ddof=1)), 4),
            "macro_f1": round(float(np.mean([r[k]["f1"] for r in rs])), 4)}
            for k in rs[0] if isinstance(rs[0][k], dict)}}
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(out, f, indent=1)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--n", type=int, default=300); a.add_argument("--seed", type=int, default=0)
    a.add_argument("--steps", type=int, default=250); a.add_argument("--save", action="store_true")
    a.add_argument("--summary", action="store_true"); a = a.parse_args()
    os.makedirs(RESULTS, exist_ok=True)
    if a.summary:
        return summary()
    rng = np.random.default_rng(a.seed)

    def take(path, n):
        d = pd.read_csv(path)
        return d.groupby("congestion_level", group_keys=False).sample(frac=min(1, n / len(d)), random_state=a.seed)
    tr, va, te = (take(os.path.join(DATA, f"peak_stress_{f}.csv"), n) for f, n in
                  (("train_350000", a.n), ("validation_75000", 600), ("final_test_75000", 3000)))
    F = [c for c in tr if c != "congestion_level"]
    y, yv, yt = (d.congestion_level.map(CMAP).to_numpy() for d in (tr, va, te))
    sc = StandardScaler().fit(tr[F]); pca = PCA(Q, whiten=True, random_state=0).fit(sc.transform(tr[F]))
    X, Xv, Xt = (np.clip(pca.transform(sc.transform(d[F])), -3, 3) for d in (tr, va, te))
    res = {"n": len(y), "seed": a.seed, "pca_variance": float(pca.explained_variance_ratio_.sum())}

    def add(name, pred, t0, **k):
        res[name] = dict(acc=accuracy_score(yt, pred), f1=f1_score(yt, pred, average="macro"),
                         seconds=time.time() - t0, **k)

    f1v = lambda pred: f1_score(yv, pred, average="macro")
    # quantum kernel SVM: 6 settings (3 scales x 2 C)
    t0 = time.time(); best = (-1,)
    for bw in (.07, .15, .35):
        s, sv = feature_state(X * bw), feature_state(Xv * bw)
        K, Kv = kernel(s, s), kernel(sv, s)
        for C in (1, 30):
            m = SVC(kernel="precomputed", C=C).fit(K, y); f = f1v(m.predict(Kv))
            if f > best[0]: best = (f, bw, C, m)
    _, bw, C, qsvm = best; s, st = feature_state(X * bw), feature_state(Xt * bw)
    add("quantum_kernel_svm", qsvm.predict(kernel(st, s)), t0, scale=bw, C=C, circuits_per_prediction=int(len(qsvm.support_)))
    t0 = time.time()
    K = kernel(s, s, 1000, rng); K = np.triu(K, 1); K = K + K.T + np.eye(len(K))
    noisy = SVC(kernel="precomputed", C=C).fit(K, y)
    add("quantum_kernel_svm_1000_shots", noisy.predict(kernel(st, s, 1000, rng)), t0)
    # quantum neural network: 6 settings (3 learning rates x 2 starts)
    t0 = time.time()
    b = max((train_qnn(X, y, Xv, yv, lr, a.seed * 10 + k, a.steps) for lr in (.02, .05, .1) for k in (0, 1)), key=lambda q: q[0])
    add("quantum_neural_network", np.argmax(logits(b[1], Xt), 1), t0, parameters=int(sum(q.size for q in b[1].values())))
    # classical, same 6 features, 6 settings each
    def classic(name, models, A=X, V=Xv, T=Xt):
        t0 = time.time(); m = max((q.fit(A, y) for q in models), key=lambda q: f1v(q.predict(V))); add(name, m.predict(T), t0)
    svms = lambda: [SVC(gamma=g, C=c) for g in (.01, .05, .25) for c in (1, 30)]
    mlps = lambda: [MLPClassifier((64, 32), learning_rate_init=l, alpha=al, max_iter=600, random_state=a.seed) for l in (.001, .003, .01) for al in (1e-4, 1e-1)]
    xgbs = lambda: [XGBClassifier(n_estimators=n, max_depth=d, learning_rate=.1, n_jobs=1) for n in (100, 300) for d in (2, 4, 6)]
    classic("classical_rbf_svm", svms()); classic("classical_mlp", mlps()); classic("classical_xgboost", xgbs())
    full = [d[F].to_numpy() for d in (tr, va, te)]
    classic("classical_xgboost_all20", xgbs(), *full)
    with open(os.path.join(RESULTS, f"run_{a.n}_{a.seed}.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res))
    if a.save:
        save_models(sc, pca, F, bw, qsvm, X, b[1], {"trained_on": f"{len(y)} rows of peak_stress_train_350000.csv", "seed": a.seed})


if __name__ == "__main__":
    main()
