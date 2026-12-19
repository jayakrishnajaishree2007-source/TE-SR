from backend.intent_engine.assurance import evaluate_checks

RISK = {"down_links": [], "bottleneck_link": "L1", "bottleneck_utilization_pct": 10.0,
        "bottleneck_capacity_mbps": 1000, "bottleneck_mbps": 100, "features": {"x": 1}, "congestion_risk": "LOW"}
CFG = {"util_violated_pct": 95, "util_at_risk_pct": 70, "latency_risk_ratio": 0.8}
SLA = {"loss_pct": 0.0, "rtt_avg_ms": 1.0}


def path_check(routers):
    checks = evaluate_checks(["R1", "R2", "R3"], {"max_latency_ms": 10}, RISK, {"ok": True, "routers": routers}, SLA, CFG)
    return next(c for c in checks if c["check"] == "path")


def test_unanswered_hops_are_not_a_path_violation():
    assert path_check(["R1", "R2", "R3", "*"])["state"] == "SATISFIED"          # lost probe after the destination
    c = path_check(["R1", "*", "R3"])                                            # a hop that did not answer
    assert c["state"] == "SATISFIED" and "1 hop(s) did not answer" in c["detail"]


def test_a_real_detour_is_still_a_violation():
    assert path_check(["R1", "R4", "R3"])["state"] == "VIOLATED"
    assert path_check(["R1", "R2", "R3", "R4"])["state"] == "VIOLATED"
