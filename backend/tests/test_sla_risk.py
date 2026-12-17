"""Assurance ML: SLA breach risk model + anomaly detector (backend/intent_engine/sla_risk*.py)."""

import json
import os

import pytest

from backend.intent_engine.assurance import evaluate_checks
from backend.intent_engine.sla import root_cause
from backend.intent_engine.sla_risk import (PATH_FEATURES, SlaRiskModel, explain, path_features, path_loss_pct,
                                            path_state)
from backend.intent_engine.forecast import link_features


def pt(t, up=1.0, util=10.0, rtt=0.2, loss=0.0, cap=1000.0):
    return {"t": t, "up": up, "util": util, "rtt": rtt, "loss": loss, "drops": 0.0, "backlog": 0, "errs": 0.0, "cap": cap}


def test_path_state_rules():
    ok = [pt(0), pt(0)]
    assert path_state(ok, {}) == "OK"
    assert path_state([pt(0), pt(0, up=0.0)], {}) == "VIOLATED"
    assert path_state([pt(0, rtt=3.0), pt(0, rtt=3.0)], {"max_latency_ms": 5}) == "VIOLATED"
    assert path_state([pt(0, loss=1.0)], {"max_packet_loss_pct": 0.5}) == "VIOLATED"
    assert path_state([pt(0, loss=1.0)], {}) == "OK"
    assert path_state([pt(0, util=96.0)], {}) == "VIOLATED"
    assert path_state([pt(0, util=75.0)], {"max_utilization_pct": 70}) == "VIOLATED"
    assert round(path_loss_pct([10.0, 10.0]), 2) == 19.0


def test_path_features_headroom():
    hops = [[pt(t, util=50 + t, rtt=2.0) for t in range(0, 60, 5)], [pt(t) for t in range(0, 60, 5)]]
    f = path_features([link_features(h) for h in hops], [h[-1] for h in hops],
                      {"max_latency_ms": 5.0, "min_bandwidth_mbps": 100.0}, [0.1, 0.3])
    assert set(PATH_FEATURES) <= set(f)
    assert f["hops"] == 2 and f["path_rtt_ms"] == pytest.approx(2.2)
    assert f["lat_used_frac"] == pytest.approx(0.44) and f["has_latency_limit"] == 1.0
    assert f["fc_p_trouble_max"] == 0.3 and f["fc_p_trouble_path"] == pytest.approx(1 - 0.9 * 0.7)
    assert f["max_util_slope"] > 0


def test_explain_names_the_drivers():
    f = {"lat_used_frac": 0.9, "max_util_now": 85.0, "max_util_slope": 1.0, "fc_p_trouble_max": 0.6}
    d = explain(f)
    assert d[0].startswith("path delay uses 90%") and any("busiest hop at 85%" in x for x in d)


class FakeModel:
    def __init__(self, p):
        self.p = p

    def predict_proba(self, X):
        return [[1 - self.p, self.p] for _ in X]


class FakeIso:
    def score_samples(self, X):
        return [-0.9 if row[0] >= 1.0 else -0.3 for row in X]  # first anomaly feature: util_now


def bundle(p):
    from backend.intent_engine.sla_risk import ANOMALY_FEATURES
    return {"model": FakeModel(p), "features": PATH_FEATURES, "threshold": 0.4, "anomaly_model": FakeIso(),
            "anomaly_features": ANOMALY_FEATURES, "anomaly_threshold": -0.6}


def test_score_and_checks_and_root_cause():
    m = SlaRiskModel(bundle=bundle(0.7))
    hops = [[pt(t, util=80.0) for t in range(0, 30, 5)], [pt(t, util=0.5) for t in range(0, 30, 5)]]
    r = m.score(hops, {"max_latency_ms": 10.0}, None, ["L1", "L2"])
    assert r["at_risk"] and r["p_breach"] == 0.7 and r["anomaly"]["links"] == ["L1"]
    risk = {"down_links": [], "bottleneck_link": "L1", "bottleneck_utilization_pct": 40.0,
            "bottleneck_capacity_mbps": 1000, "bottleneck_mbps": 400, "features": {"x": 1}, "congestion_risk": "LOW"}
    checks = evaluate_checks(["R1", "R2", "R3"], {"max_latency_ms": 10}, risk, {"ok": True, "routers": ["R1", "R2", "R3"]},
                             {"loss_pct": 0.0, "rtt_avg_ms": 1.0}, {"util_violated_pct": 95, "util_at_risk_pct": 70,
                                                                     "latency_risk_ratio": 0.8}, sla_ml=r)
    by = {c["check"]: c for c in checks}
    assert by["sla_risk"]["state"] == "AT_RISK" and "70%" in by["sla_risk"]["detail"]
    assert by["anomaly"]["state"] == "SATISFIED" and "L1" in by["anomaly"]["detail"]   # watch only
    rc = root_cause(checks, risk, ["R1", "R2", "R3"])
    assert rc["check"] == "sla_risk" and rc["element"] == "L1" and "drifting" in rc["reason"]

    low = SlaRiskModel(bundle=bundle(0.05)).score(hops, {}, None, ["L1", "L2"])
    assert not low["at_risk"] and low["drivers"] == []


def test_missing_model_is_off(tmp_path):
    m = SlaRiskModel(model_path=str(tmp_path / "none.joblib"))
    assert not m.available and m.score([[pt(0)]], {}) is None and m.info()["error"]


def test_shipped_model_loads_and_scores():
    m = SlaRiskModel()
    if not m.available:
        pytest.skip("sla_risk_model.joblib not present")
    hops = [[pt(t, util=min(99, 40 + 2 * t), rtt=0.2 + 0.1 * t) for t in range(0, 60, 4)] for _ in range(3)]
    calm = [[pt(t) for t in range(0, 60, 4)] for _ in range(3)]
    hot = m.score(hops, {"max_latency_ms": 10.0})
    cool = m.score(calm, {"max_latency_ms": 10.0})
    assert 0 <= cool["p_breach"] <= 1 and 0 <= hot["p_breach"] <= 1
    assert hot["p_breach"] > cool["p_breach"]
    info = m.info()
    assert info["metrics"]["risk"]["model"]["pr_auc"] is not None


def test_training_smoke(tmp_path):
    """Tiny synthetic campaign: a congestion ramp on one link of a 3-link chain, trained end to end."""
    from backend.intent_engine import sla_risk_train as T

    run = tmp_path / "run-x"
    run.mkdir()
    links = [{"id": i, "source": a, "target": b} for i, a, b in (("A", "R1", "R2"), ("B", "R2", "R3"), ("C", "R1", "R3"))]
    with open(run / "telemetry.jsonl", "w") as fh:
        for k in range(600):
            t = 1000.0 + 4 * k
            ramp = (k % 100)
            util = 20 + ramp if ramp < 80 else 99.0
            fh.write(json.dumps({"t": t, "trusted": True, "links": {
                "A": {"state": "UP", "capacity_mbps": 1000, "utilization_pct": util, "rtt_ms": 0.2, "loss_pct": 0.0},
                "B": {"state": "UP", "capacity_mbps": 1000, "utilization_pct": 10.0, "rtt_ms": 0.2, "loss_pct": 0.0},
                "C": {"state": "UP", "capacity_mbps": 1000, "utilization_pct": 10.0, "rtt_ms": 0.2, "loss_pct": 0.0},
            }}) + "\n")
    (run / "events.jsonl").write_text(json.dumps({"t": 1400.0, "event": "start", "link": "A", "kind": "congestion_ramp"}) + "\n")
    paths = T.candidate_paths(links, {"A", "B", "C"}, 3, seed=1)
    assert paths and all(len(l) == len(r) - 1 for r, l in paths)

    import backend.topologies.isp as isp
    old = isp.LINKS
    isp.LINKS = links
    os.environ["LINK_FORECAST"] = "0"
    try:
        out = str(tmp_path / "m.joblib")
        b = T.train([str(run)], out, str(tmp_path / "r.md"), n_pairs=3, n_intents=6)
    finally:
        isp.LINKS = old
        os.environ.pop("LINK_FORECAST")
    assert os.path.exists(out) and (tmp_path / "r.md").read_text().startswith("# Assurance engine ML")
    assert b["training"]["positives"]["train"] > 0
    m = SlaRiskModel(model_path=out)
    assert m.available and m.info()["anomaly_algorithm"].startswith("IsolationForest")
