"""Quantum congestion classifiers for comparison with XGBoost + MLP. Research only: nothing here steers traffic.

The circuits run on a small exact simulator written in NumPy, so the backend needs no quantum library and no quantum
computer. Training and evaluation are in ml/training/train_quantum.py, which checks this simulator against PennyLane.
"""
import json
import os

import numpy as np

CLASS_NAMES = ["LOW", "MEDIUM", "HIGH"]
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model", "quantum_congestion.json")


# ── simulator: a batch of states has shape (rows, 2, 2, ..., 2), qubit 0 first ──────────────────
def _signs(q, n):
    """+1 / -1 for qubit q being 0 / 1, broadcastable over a batch of n-qubit states."""
    return np.array([1.0, -1.0]).reshape([1] + [2 if i == q else 1 for i in range(n)])


def _angle(a, n):
    return np.asarray(a, dtype=float).reshape([-1] + [1] * n)


def _rz(s, a, q, n):
    return s * np.exp(-0.5j * _angle(a, n) * _signs(q, n))


def _ry(s, a, q, n):
    a = np.asarray(a, dtype=float).reshape([-1] + [1] * (n - 1))
    c, d = np.cos(a / 2), np.sin(a / 2)
    s0, s1 = np.take(s, 0, axis=q + 1), np.take(s, 1, axis=q + 1)
    return np.stack([c * s0 - d * s1, d * s0 + c * s1], axis=q + 1)


def _h(s, q):
    s0, s1 = np.take(s, 0, axis=q + 1), np.take(s, 1, axis=q + 1)
    return np.stack([s0 + s1, s0 - s1], axis=q + 1) / np.sqrt(2)


def _zero(rows, n):
    s = np.zeros([rows] + [2] * n, dtype=complex)
    s[(slice(None),) + (0,) * n] = 1
    return s


def feature_state(x):
    """Feature map of the quantum kernel: each row of x (one feature per qubit) becomes a quantum state."""
    x = np.atleast_2d(x)
    n = x.shape[1]
    s = _zero(len(x), n)
    for _ in range(2):
        for i in range(n):
            s = _rz(_h(s, i), x[:, i], i, n)
        for i in range(n - 1):
            s = s * np.exp(-0.5j * _angle(x[:, i] * x[:, i + 1], n) * _signs(i, n) * _signs(i + 1, n))
    return s.reshape(len(x), -1)


def kernel(a, b):
    """Similarity of two sets of states: the chance that one is measured as the other."""
    return np.abs(a @ b.conj().T) ** 2


def qnn_outputs(weights, scales, x):
    """Quantum neural network: average measurement of each qubit, between -1 and 1."""
    x = np.atleast_2d(x)
    n = x.shape[1]
    s = _zero(len(x), n)
    for w, sc in zip(np.asarray(weights), np.asarray(scales)):
        for i in range(n):
            s = _ry(s, sc[i] * x[:, i], i, n)
            s = _rz(_ry(_rz(s, w[i, 0], i, n), w[i, 1], i, n), w[i, 2], i, n)
        for i in range(n):
            j = (i + 1) % n
            s = s * np.where((_signs(i, n) < 0) & (_signs(j, n) < 0), -1.0, 1.0)
    p = np.abs(s) ** 2
    axes = tuple(range(1, n + 1))
    return np.stack([(p * _signs(i, n)).sum(axis=axes) for i in range(n)], axis=1)


# ── trained models ──────────────────────────────────────────────────────────────────────────────
class QuantumCongestionModel:
    def __init__(self, spec):
        self.spec = spec
        self.features = spec["features"]
        p = spec["preprocess"]
        self.mean, self.scale = np.array(p["mean"]), np.array(p["scale"])
        self.pca_mean, self.components = np.array(p["pca_mean"]), np.array(p["components"])
        k = spec["quantum_kernel_svm"]
        self.k_scale, self.coef = k["feature_scale"], np.array(k["dual_coef"])
        self.intercept, self.n_support = np.array(k["intercept"]), k["n_support"]
        self.support_states = feature_state(np.array(k["support_vectors"]) * self.k_scale)
        q = spec["quantum_neural_network"]
        self.q = {n: np.array(q[n]) for n in ("weights", "input_scales", "readout", "bias")}

    @classmethod
    def load(cls, path=MODEL_PATH):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def compress(self, raw):
        """20 telemetry values per row -> one value per qubit."""
        z = (np.atleast_2d(np.asarray(raw, dtype=float)) - self.mean) / self.scale
        return np.clip((z - self.pca_mean) @ self.components.T, -3, 3)

    def svm_classes(self, x):
        """One-vs-one voting, the same rule scikit-learn's SVC uses."""
        K = kernel(feature_state(x * self.k_scale), self.support_states)
        ends = np.cumsum([0] + list(self.n_support))
        part = [slice(ends[i], ends[i + 1]) for i in range(len(self.n_support))]
        votes, pair = np.zeros((len(K), len(part))), 0
        for i in range(len(part)):
            for j in range(i + 1, len(part)):
                d = (K[:, part[i]] @ self.coef[j - 1, part[i]] + K[:, part[j]] @ self.coef[i, part[j]]
                     + self.intercept[pair])
                votes[:, i] += d > 0
                votes[:, j] += d <= 0
                pair += 1
        return votes.argmax(axis=1)

    def qnn_probabilities(self, x):
        z = qnn_outputs(self.q["weights"], self.q["input_scales"], x) @ self.q["readout"] + self.q["bias"]
        z = np.exp(z - z.max(axis=1, keepdims=True))
        return z / z.sum(axis=1, keepdims=True)

    def predict(self, features):
        """Classify one telemetry snapshot given as {feature name: value}. All 20 features are required."""
        x = self.compress([[float(features[f]) for f in self.features]])
        p = self.qnn_probabilities(x)[0]
        return {
            "quantum_kernel_svm": {"prediction": CLASS_NAMES[int(self.svm_classes(x)[0])]},
            "quantum_neural_network": {"prediction": CLASS_NAMES[int(p.argmax())],
                                       "probabilities": {c: round(float(v), 4) for c, v in zip(CLASS_NAMES, p)}},
        }
