import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ml.inference import quantum_model as qm


@pytest.fixture(scope="module")
def model():
    return qm.QuantumCongestionModel.load()


@pytest.fixture(scope="module")
def client():
    from backend import main
    return TestClient(main.app), main


def _rows(n):
    import os
    d = pd.read_csv(os.path.join(os.path.dirname(qm.MODEL_PATH), "..", "data", "peak_stress_final_test_75000.csv"))
    return d.sample(n, random_state=1)


def test_simulator_matches_hand_worked_circuit():
    # One qubit: RY(x) then no-op rotations gives <Z> = cos(x). The CZ of a qubit with itself is avoided with two.
    x = np.array([[0.3, 1.1]])
    out = qm.qnn_outputs(np.zeros((1, 2, 3)), np.ones((1, 2)), x)
    assert np.allclose(out[:, :2], np.cos(x)) and np.allclose(out[:, 2], np.cos(x).prod())


def test_states_are_normalised_and_self_similar():
    s = qm.feature_state(np.random.default_rng(0).normal(size=(5, 6)))
    k = qm.kernel(s, s)
    assert np.allclose(np.diag(k), 1) and np.allclose(k, k.T) and k.max() <= 1 + 1e-9


def test_saved_models_score_as_recorded(model):
    d = _rows(3000)
    y = d.congestion_level.str.upper().map(qm.CLASS_NAMES.index).to_numpy()
    x = model.compress(d[model.features].to_numpy())
    for pred, name in ((model.svm_classes(x), "quantum_kernel_svm"),
                       (model.qnn_probabilities(x).argmax(1), "quantum_neural_network")):
        assert abs((pred == y).mean() - model.spec[name]["full_test"]["accuracy"]) < 0.02


def test_models_beat_the_first_version(model):
    # The first version (6 PCA inputs, 1,000 rows) scored 92.3% and 91.3% on the same 75,000 test rows.
    assert model.spec["quantum_kernel_svm"]["full_test"]["accuracy"] > 0.9226
    assert model.spec["quantum_neural_network"]["full_test"]["accuracy"] > 0.9125


def test_endpoint_reports_research_results_without_traffic(client):
    c, _ = client
    r = c.get("/api/quantum/compare")
    assert r.status_code == 200
    b = r.json()
    assert b["simulator"] and not b["steers_traffic"] and b["live"] is None
    assert "quantum_kernel_svm" in b["results"]["columns"][-1]["models"]


def test_endpoint_shows_both_answers_but_leaves_live_prediction_alone(client, monkeypatch):
    c, main = client
    row = _rows(1).iloc[0]
    features = {f: float(row[f]) for f in main.FEATURE_ORDER}
    live = main.predict_features_vector(features)
    assert not any("quantum" in k for k in live["models"])
    monkeypatch.setitem(main.active_job, "status", "RUNNING")
    monkeypatch.setitem(main.telemetry_state, "features", features)
    monkeypatch.setitem(main.prediction_state, "current", live)
    b = c.get("/api/quantum/compare").json()["live"]
    assert b["live_model"] == live["prediction"]
    assert b["quantum_kernel_svm"]["prediction"] in qm.CLASS_NAMES
    assert main.prediction_state["current"] is live
