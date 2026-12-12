"""Link health forecaster: features, labels, live history, model use, and proactive steering."""

import os

import pytest

from backend.intent_engine.assurance import default_config, evaluate_checks, should_reevaluate
from backend.intent_engine.forecast import (FEATURES, LinkForecaster, LinkHistory, degraded, label_future,
                                            link_features, link_point, rtt_baseline)
from backend.intent_engine.telemetry import parse_qdisc

MODEL = os.path.join(os.path.dirname(os.path.dirname(__file__)), "intent_engine", "ml", "link_forecast_model.joblib")


def pts(spec, start=0.0, step=3.0, cap=100.0):
    """spec: list of (up, util, loss, rtt) tuples -> history points"""
    return [{"t": start + i * step, "up": u, "util": ut, "loss": lo, "rtt": r, "drops": 0.0, "backlog": 0,
             "errs": 0.0, "cap": cap} for i, (u, ut, lo, r) in enumerate(spec)]


def test_features_capture_trends_and_flaps():
    p = pts([(1.0, 10 + 5 * i, i * 1.0, 0.1) for i in range(10)] + [(0.0, 0, 100, None), (1.0, 60, 9, 0.1)])
    f = link_features(p)
    assert set(f) == set(FEATURES)
    assert f["util_slope"] > 0 and f["loss_slope"] > 0
    assert f["down_transitions"] == 1 and f["up_now"] == 1.0
    assert f["secs_since_down"] == pytest.approx(3.0)
    assert f["loss_nonzero_frac"] > 0.5


def test_features_window_only_looks_back_window():
    p = pts([(1.0, 95, 0, 0.1)] * 5 + [(1.0, 5, 0, 0.1)] * 30)   # old congestion is > 60 s ago
    assert link_features(p)["util_max"] == 5


def test_rtt_baseline_ignores_spikes():
    p = pts([(1.0, 0, 0, 0.1)] * 20 + [(1.0, 0, 0, 30.0)] * 3)
    assert rtt_baseline(p) == pytest.approx(0.1)


def test_labels_look_ahead_horizon():
    p = pts([(1.0, 10, 0, 0.1)] * 15 + [(0.0, 0, 100, None)] * 3 + [(1.0, 10, 0, 0.1)] * 15)
    assert label_future(p, 0, 0.1) == "OK"            # failure is 45 s away (> 30 s horizon)
    assert label_future(p, 10, 0.1) == "FAIL"         # 15 s before the failure
    assert label_future(p, len(p) - 2, 0.1) is None   # future not recorded
    q = pts([(1.0, 50, 0, 0.1)] * 5 + [(1.0, 97, 0, 0.1)] + [(1.0, 50, 0, 0.1)] * 15)
    assert label_future(q, 2, 0.1) == "DEGRADE"
    assert degraded(q[5], 0.1) and not degraded(q[0], 0.1)
    assert degraded({"up": 1.0, "util": 10, "loss": 0, "rtt": 12.0}, 0.1)       # queueing delay
    assert not degraded({"up": 1.0, "util": 10, "loss": 0, "rtt": 0.6}, 0.1)    # 6x but under 5 ms extra


def test_history_keeps_trusted_samples_in_order():
    h = LinkHistory(keep_s=10)
    link = {"state": "UP", "utilization_pct": 5, "rtt_ms": 0.1, "loss_pct": 0, "capacity_mbps": 100}
    h.add({"t": 100.0, "trusted": True, "links": {"L1": link}})
    h.add({"t": 100.0, "trusted": True, "links": {"L1": link}})              # duplicate ignored
    h.add({"t": 105.0, "trusted": False, "links": {"L1": link}})             # untrusted ignored
    h.add({"t": 115.0, "trusted": True, "links": {"L1": dict(link, state="DOWN")}})
    got = h.points("L1")
    assert [p["t"] for p in got] == [115.0]                                   # older than 10 s dropped
    assert got[0]["up"] == 0.0
    assert link_point(1.0, {"state": "UNKNOWN"})["up"] is None


class FakeModel:
    classes_ = ["DEGRADE", "FAIL", "OK"]

    def predict_proba(self, X):
        i = FEATURES.index("loss_mean")
        return [[0.1, 0.8, 0.1] if row[i] > 1 else [0.05, 0.02, 0.93] for row in X]


def forecaster():
    fc = LinkForecaster(model={"model": FakeModel(), "features": FEATURES, "classes": FakeModel.classes_,
                               "thresholds": {"FAIL": 0.5, "DEGRADE": 0.5}, "horizon_s": 30})
    for t in range(0, 30, 3):
        fc.history.add({"t": float(t + 1), "links": {
            "BAD": {"state": "UP", "utilization_pct": 20, "rtt_ms": 0.1, "loss_pct": 4.0, "capacity_mbps": 100},
            "GOOD": {"state": "UP", "utilization_pct": 20, "rtt_ms": 0.1, "loss_pct": 0.0, "capacity_mbps": 100}}})
    return fc


def test_forecaster_flags_and_combines_path():
    fc = forecaster()
    assert fc.predict_link("BAD")["outlook"] == "FAIL_PREDICTED"
    assert fc.predict_link("GOOD")["outlook"] == "HEALTHY"
    path = fc.path_forecast(["GOOD", "BAD", None, "MISSING"])
    assert path["predicted_links"] == ["BAD"] and path["worst_link"] == "BAD"
    assert path["p_fail"] == pytest.approx(1 - (1 - 0.8) * (1 - 0.02), abs=1e-3)
    assert fc.path_forecast(["GOOD"])["predicted_links"] == []


def test_forecaster_off_without_model(tmp_path):
    fc = LinkForecaster(model_path=str(tmp_path / "missing.joblib"))
    assert not fc.available and fc.error
    assert fc.path_forecast(["X"]) is None and fc.predict_all() == {}


def test_forecast_check_and_proactive_trigger():
    cfg = default_config()
    risk = {"down_links": [], "bottleneck_utilization_pct": 20, "bottleneck_capacity_mbps": 100, "bottleneck_mbps": 20,
            "features": {"x": 1}, "congestion_risk": "LOW",
            "forecast": {"p_fail": 0.7, "p_degrade": 0.1, "predicted_links": ["C4"], "worst_link": "C4", "horizon_s": 30}}
    trace = {"ok": True, "routers": ["A", "B"]}
    sla = {"loss_pct": 0.0, "rtt_avg_ms": 1.0}
    checks = {c["check"]: c for c in evaluate_checks(["A", "B"], {}, risk, trace, sla, cfg)}
    assert checks["forecast"]["state"] == "AT_RISK" and "C4" in checks["forecast"]["detail"]
    ok = dict(risk, forecast=dict(risk["forecast"], predicted_links=[]))
    assert {c["check"]: c for c in evaluate_checks(["A", "B"], {}, ok, trace, sla, cfg)}["forecast"]["state"] == "SATISFIED"
    # proactive: two flagged cycles in a row, or one very confident one; cooldown still applies
    assert should_reevaluate(["SATISFIED", "AT_RISK"], 100, 0, cfg, [0.0, 0.6]) is None
    assert should_reevaluate(["AT_RISK", "AT_RISK"], 100, 0, cfg, [0.6, 0.6]) == "predicted"
    assert should_reevaluate(["SATISFIED", "AT_RISK"], 100, 0, cfg, [0.0, 0.9]) == "predicted"
    assert should_reevaluate(["AT_RISK", "AT_RISK"], 100, 80, cfg, [0.6, 0.9]) is None
    assert should_reevaluate(["VIOLATED", "VIOLATED"], 100, 0, cfg, [0.9, 0.9]) == "violated"


def test_path_risk_penalises_predicted_links():
    from backend.intent_engine.dataplane import LabModel
    from backend.intent_engine.telemetry import LabTelemetry
    lab = LabModel(links=[{"id": "BAD", "source": "A", "target": "B", "src_intf": "eth1", "tgt_intf": "eth1",
                           "src_ip": "10.0.0.0", "tgt_ip": "10.0.0.1", "capacity_mbps": 100},
                          {"id": "GOOD", "source": "A", "target": "C", "src_intf": "eth2", "tgt_intf": "eth1",
                           "src_ip": "10.0.0.2", "tgt_ip": "10.0.0.3", "capacity_mbps": 100}],
                   hosts={}, loopbacks={})
    tel = LabTelemetry(lab, ["A", "B", "C"], runner=lambda a, t: (False, "", "x"), forecaster=forecaster())
    snap = {"t": 1e12, "ts": "now", "links": {
        "BAD": {"id": "BAD", "state": "UP", "utilization_pct": 20, "mbps": 20, "capacity_mbps": 100},
        "GOOD": {"id": "GOOD", "state": "UP", "utilization_pct": 20, "mbps": 20, "capacity_mbps": 100}}}
    bad, good = tel.path_risk(["A", "B"], snap), tel.path_risk(["A", "C"], snap)
    assert bad["failure_risk"] == "MEDIUM" and bad["failure_basis"] == "forecast"
    assert good["failure_risk"] == "LOW"
    assert bad["risk_penalty"] > good["risk_penalty"] + 100


def test_parse_qdisc():
    text = """qdisc noqueue 0: dev lo root refcnt 2
 Sent 0 bytes 0 pkt (dropped 0, overlimits 0 requeues 0)
 backlog 0b 0p requeues 0
qdisc tbf 8001: dev eth1 root refcnt 5 rate 100Mbit burst 50000b lat 50ms
 Sent 165264 bytes 1341 pkt (dropped 17, overlimits 3 requeues 0)
 backlog 12Kb 9p requeues 0
"""
    q = parse_qdisc(text)
    assert q["eth1"] == {"drops": 17, "backlog": 12000}
    assert q["lo"]["drops"] == 0


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained model not present")
def test_shipped_model_loads_and_separates_obvious_cases():
    fc = LinkForecaster(model_path=MODEL)
    assert fc.available, fc.error
    calm = pts([(1.0, 10, 0, 0.1)] * 20)
    sick = pts([(1.0, 10, 0, 0.1)] * 8 + [(1.0, 10, x, 0.1) for x in (2, 3, 5, 8, 10, 12)] +
               [(0.0, 0, 100, None), (1.0, 10, 12, 0.1)] + [(1.0, 10, 12, 0.1)] * 4)
    hot = pts([(1.0, u, 0, r) for u, r in [(30, .1), (40, .1), (55, .2), (65, .3), (75, .8), (82, 2), (88, 4),
                                            (92, 8), (95, 12), (97, 14)]], cap=100)
    p_calm = fc.predict_points(calm)
    assert p_calm["p_trouble"] < 0.3
    assert fc.predict_points(sick)["p_trouble"] > p_calm["p_trouble"] + 0.3
    assert fc.predict_points(hot)["p_trouble"] > p_calm["p_trouble"] + 0.3


def _faults(has_iptables):
    from backend.intent_engine.dataplane import LabModel
    from backend.intent_engine.faults import FaultController, LabFaults
    cmds = []

    def runner(args, timeout):
        cmd = args[-1]
        cmds.append((args[2], cmd))
        if cmd == "command -v iptables":
            return (has_iptables, "/sbin/iptables" if has_iptables else "", "")
        if cmd.startswith("tc qdisc show"):
            return (True, "qdisc tbf 8001: root refcnt 5 rate 100Mbit burst 50000b lat 50ms\n", "")
        return (True, "", "")
    lab = LabModel(links=[{"id": "L1", "source": "A", "target": "B", "src_intf": "eth1", "tgt_intf": "eth2",
                           "src_ip": "10.0.0.0", "tgt_ip": "10.0.0.1", "capacity_mbps": 100}], hosts={}, loopbacks={})
    f = LabFaults(lab, runner=runner)
    return f, FaultController(f, lab.links), cmds


def test_loss_uses_netem_when_router_has_no_iptables():
    f, ctrl, cmds = _faults(False)
    ctrl.start("L1", "loss", 5, 30)
    sets = [c for _, c in cmds if "netem" in c]
    assert len(sets) == 2 and all("netem loss 5.000%" in c and "tbf rate 100Mbit burst 50000b latency 50ms" in c
                                  for c in sets)
    assert ctrl.list()["active"][0]["kind"] == "loss"
    ctrl.clear("L1")
    assert [c for _, c in cmds][-1] == "tc qdisc replace dev eth1 root tbf rate 100Mbit burst 50000b latency 50ms"
    assert ctrl.list()["active"] == []


def test_loss_uses_iptables_when_available_and_rejects_bad_requests():
    f, ctrl, cmds = _faults(True)
    ctrl.start("L1", "loss", 2, 30)
    assert any("--probability 0.0200 -j DROP" in c for _, c in cmds)
    ctrl.start("L1", "down", 0, 30)                    # replaces the loss fault on the same link
    assert any(c.endswith("--probability 0.0200 -j DROP") is False and "sed 's/^-A/-D/'" in c for _, c in cmds)
    assert cmds[-1] == ("clab-sr-project-A", "ip link set dev eth1 down")
    ctrl.clear()
    assert cmds[-1] == ("clab-sr-project-A", "ip link set dev eth1 up")
    with pytest.raises(ValueError):
        ctrl.start("NOPE", "loss")
    with pytest.raises(ValueError):
        ctrl.start("L1", "explode")


def test_fault_api_takes_a_json_body():
    # Lab regression (Dec 12): the request model was local to the router factory, so with postponed
    # annotations FastAPI read ``req`` as a query parameter and every POST failed with 422.
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.intent_engine.faults import create_fault_router
    f, ctrl, cmds = _faults(False)
    app = FastAPI()
    app.include_router(create_fault_router(ctrl))
    c = TestClient(app)
    r = c.post("/api/lab/faults", json={"link": "L1", "kind": "loss", "level": 3, "seconds": 20})
    assert r.status_code == 200, r.text
    assert c.get("/api/lab/faults").json()["active"][0]["link"] == "L1"
    assert c.post("/api/lab/faults", json={"link": "L1", "kind": "explode"}).status_code == 400
    assert c.delete("/api/lab/faults").status_code == 200
