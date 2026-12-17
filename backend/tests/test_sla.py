"""SLA reporting + root cause (backend/intent_engine/sla.py) and stored assurance samples."""

from backend.intent_engine.assurance import evaluate_checks
from backend.intent_engine.repository import IntentRepository
from backend.intent_engine.sla import root_cause, sla_report

CFG = {"util_violated_pct": 95, "util_at_risk_pct": 70, "latency_risk_ratio": 0.8}
PATH = ["R1", "R2", "R3", "R4"]


def checks_for(risk=None, trace=None, sla=None, constraints=None):
    risk = dict({"down_links": [], "bottleneck_link": "L2", "bottleneck_utilization_pct": 20.0,
                 "bottleneck_capacity_mbps": 100, "bottleneck_mbps": 20, "features": {"x": 1},
                 "congestion_risk": "LOW"}, **(risk or {}))
    trace = trace or {"ok": True, "routers": PATH}
    sla = sla or {"loss_pct": 0.0, "rtt_avg_ms": 3.0}
    return evaluate_checks(PATH, constraints or {"max_latency_ms": 20}, risk, trace, sla, CFG), risk


def test_no_cause_when_all_satisfied():
    checks, risk = checks_for()
    assert root_cause(checks, risk, PATH) is None


def test_down_link_beats_its_symptoms():
    checks, risk = checks_for(risk={"down_links": ["L2"]}, trace={"ok": True, "routers": ["R1", "R2"]},
                              sla={"loss_pct": 100.0, "rtt_avg_ms": None})
    rc = root_cause(checks, risk, PATH)
    assert rc["check"] == "adjacency" and rc["element"] == "L2" and rc["element_type"] == "link"
    assert {"path", "sla"} <= set(rc["contributing"])


def test_path_divergence_names_the_hop():
    checks, risk = checks_for(trace={"ok": True, "routers": ["R1", "R2", "R5", "R4"]})
    rc = root_cause(checks, risk, PATH)
    assert rc["check"] == "path" and rc["element"] == "R2→R3"
    assert "goes to R5, not R3" in rc["reason"]


def test_truncated_trace():
    checks, risk = checks_for(trace={"ok": True, "routers": ["R1", "R2"]}, sla={"loss_pct": 100.0})
    rc = root_cause(checks, risk, PATH)
    assert rc["check"] == "path" and rc["element"] == "R2→R3" and "R3 is not reached" in rc["reason"]


def test_latency_breach_points_at_loaded_bottleneck():
    checks, risk = checks_for(risk={"bottleneck_utilization_pct": 90.0, "bottleneck_link": "L7",
                                    "bottleneck_mbps": 90},
                              sla={"loss_pct": 0.0, "rtt_avg_ms": 40.0})
    rc = root_cause(checks, risk, PATH)
    # utilization is only AT_RISK at 90 %, the SLA breach (VIOLATED) is the more severe check
    assert rc["check"] == "sla" and rc["element"] == "L7" and rc["severity"] == "VIOLATED"


def test_latency_breach_without_loaded_link_is_end_to_end():
    checks, risk = checks_for(sla={"loss_pct": 0.0, "rtt_avg_ms": 40.0})
    rc = root_cause(checks, risk, PATH)
    assert rc["check"] == "sla" and rc["element"] is None and "end-to-end" in rc["reason"]


def test_forecast_only_is_at_risk_on_link():
    fc = {"p_fail": 0.6, "p_degrade": 0.2, "predicted_links": ["L3"], "worst_link": "L3", "horizon_s": 30}
    checks, risk = checks_for(risk={"forecast": fc})
    rc = root_cause(checks, risk, PATH)
    assert rc["check"] == "forecast" and rc["element"] == "L3" and rc["severity"] == "AT_RISK"


def S(t, status, cause=None, **kw):
    return dict({"t": t, "status": status, "root_cause": {"check": cause} if cause else None, "path": PATH}, **kw)


def test_report_time_weighted_compliance_and_mttr():
    # 0-60 s satisfied, 60-90 s violated (3 samples), 90-120 s satisfied: 25 % violated
    samples = [S(t, "SATISFIED") for t in (0, 10, 20, 30, 40, 50)] + \
              [S(t, "VIOLATED", "adjacency") for t in (60, 70, 80)] + \
              [S(t, "SATISFIED") for t in (90, 100, 110)]
    r = sla_report(samples, since=0, until=120, max_gap_sec=30)
    assert r["coverage_pct"] == 100.0
    assert r["compliance_pct"] == 75.0
    assert r["violations"] == 1 and r["mttr_sec"] == 30.0 and not r["open_violation"]
    assert r["episodes"][0]["root_cause"]["check"] == "adjacency"
    assert r["breaches_by_check"] == {"adjacency": 3}
    assert [x["status"] for x in r["timeline"]] == ["SATISFIED", "VIOLATED", "SATISFIED"]


def test_at_risk_still_meets_sla_but_not_strict():
    samples = [S(0, "SATISFIED"), S(10, "AT_RISK", "utilization"), S(20, "SATISFIED")]
    r = sla_report(samples, since=0, until=30, max_gap_sec=30)
    assert r["compliance_pct"] == 100.0 and r["strict_compliance_pct"] == 66.67 and r["violations"] == 0


def test_gaps_are_no_data_not_compliance():
    # controller stopped between 20 s and 100 s
    samples = [S(0, "SATISFIED"), S(10, "SATISFIED"), S(100, "VIOLATED", "sla"), S(110, "SATISFIED")]
    r = sla_report(samples, since=0, until=120, max_gap_sec=30)
    assert r["time_sec"]["SATISFIED"] == 10 + 30 + 10   # 0-10, 10-40 (capped), 110-120
    assert r["time_sec"]["VIOLATED"] == 10
    assert r["coverage_pct"] == round(100 * 60 / 120, 1)
    assert r["compliance_pct"] == round(100 * 50 / 60, 2)


def test_open_violation_and_prior_sample_carries_into_window():
    samples = [S(95, "SATISFIED"), S(105, "VIOLATED", "path"), S(115, "VIOLATED", "path")]
    r = sla_report(samples, since=100, until=120, max_gap_sec=30)
    assert r["samples"] == 2 and r["time_sec"]["SATISFIED"] == 5
    assert r["violations"] == 1 and r["open_violation"] and r["mttr_sec"] is None


def test_reroutes_counted_from_samples():
    samples = [S(0, "VIOLATED", "adjacency"), S(10, "VIOLATED", "adjacency",
                                               reevaluation={"trigger": "violated", "outcome": "REROUTED"}),
               S(20, "SATISFIED", path=["R1", "R5", "R4"]),
               S(30, "AT_RISK", reevaluation={"trigger": "predicted", "outcome": "KEPT"})]
    r = sla_report(samples, since=0, until=40, max_gap_sec=30)
    assert r["reevaluations"] == 2 and r["reroutes"] == 1 and r["distinct_paths"] == 2
    assert r["reevaluations_by_trigger"] == {"predicted": 1, "violated": 1}


def test_empty_window():
    r = sla_report([], since=0, until=60, max_gap_sec=30)
    assert r["compliance_pct"] is None and r["coverage_pct"] == 0.0 and r["violations"] == 0


def test_samples_persist_and_prune(tmp_path):
    db = str(tmp_path / "a.db")
    repo = IntentRepository(db)
    for t, st in ((100, "SATISFIED"), (110, "VIOLATED"), (120, "SATISFIED")):
        repo.add_sample("I-1", {"t": t, "ts": f"T{t}", "status": st, "satisfied": st == "SATISFIED", "path": PATH,
                                "checks": [{"check": "sla", "state": st, "detail": "x", "value": {"big": 1}}],
                                "root_cause": {"check": "sla"} if st != "SATISFIED" else None,
                                "sla": {"rtt_avg_ms": 3.0, "loss_pct": 0.0}})
    repo2 = IntentRepository(db)            # a restarted controller still has the history
    got = repo2.samples("I-1", since=105)
    assert [s["t"] for s in got] == [100, 110, 120]          # prior sample included
    assert got[1]["root_cause"] == {"check": "sla"} and "value" not in got[1]["checks"][0]
    assert repo2.sampled_intents(0) == ["I-1"]
    assert repo2.prune_samples(115) == 2 and [s["t"] for s in repo2.samples("I-1", 0)] == [120]


# ------------------------------------------------- engine + API end to end
def test_engine_stores_cycles_and_serves_sla_report(topology):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.intent_engine.assurance import AssuranceEngine, create_workflow_router, default_config

    from .test_fallback import Deployer, Engine, live_intent, make

    engine = Engine(topology)

    class LabView:
        def endpoint(self, router, host=None):
            return {"router": router, "prefixes": [f"10.0.0.{router[1:]}/32"]}

        def l3_path(self, path):
            return path

    class ProbeDeployer(Deployer):
        def __init__(self):
            super().__init__()
            self.lab, self.cut = LabView(), False

        def probe_path(self, src, dst):
            p = self._path
            return {"ok": True, "routers": p[:2] if self.cut else p}

        def probe_sla(self, src, dst):
            return {"loss_pct": 100.0, "rtt_avg_ms": None} if self.cut else {"loss_pct": 0.0, "rtt_avg_ms": 2.0}

    class Tel:
        def __init__(self, dep):
            self.dep = dep

        def sample(self):
            import time
            return {"ts": "now", "t": time.time(), "links": {}, "trusted": True}

        fresh = sample

        def path_risk(self, path, snap, demand=None):
            return {"down_links": ["L1"] if self.dep.cut else [], "bottleneck_link": "L1",
                    "bottleneck_utilization_pct": 10.0, "bottleneck_capacity_mbps": 1000, "bottleneck_mbps": 100,
                    "features": {"x": 1}, "congestion_risk": "LOW"}

    dep = ProbeDeployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    dep._path = dep.get(iid)["path"]
    a = AssuranceEngine(svc, Tel(dep), cfg=dict(default_config(), cooldown_sec=10**9))
    a.run_cycle()
    dep.cut = True
    out = a.run_cycle()
    assert out[iid]["status"] == "VIOLATED"
    assert out[iid]["root_cause"]["check"] == "adjacency" and out[iid]["root_cause"]["element"] == "L1"
    assert any("likely cause: link L1" in e["detail"] for e in svc.events(iid))

    samples = svc.repo.samples(iid, 0)
    assert [s["status"] for s in samples] == ["SATISFIED", "VIOLATED"]

    app = FastAPI()
    app.include_router(create_workflow_router(a))
    c = TestClient(app)
    r = c.get(f"/api/intents/{iid}/sla?window=3600").json()
    assert r["samples"] == 2 and r["violations"] == 1 and r["open_violation"]
    assert r["current"]["root_cause"]["element"] == "L1" and r["deployed"]
    s = c.get("/api/assurance/summary").json()
    assert s["totals"]["intents"] == 1 and s["totals"]["open_violations"] == 1
    assert c.get(f"/api/intents/{iid}/assurance").json()["latest"]["status"] == "VIOLATED"
    assert c.get("/api/intents/nope/sla").status_code == 404


def test_move_effectiveness():
    from backend.intent_engine.sla import effectiveness
    rr = {"trigger": "violated", "outcome": "REROUTED"}
    good = [S(0, "VIOLATED", "adjacency", sla={"rtt_avg_ms": None, "loss_pct": 100.0}),
            S(10, "VIOLATED", "adjacency", reevaluation=rr, sla={"rtt_avg_ms": None, "loss_pct": 100.0}),
            *[S(t, "SATISFIED", sla={"rtt_avg_ms": 4.0, "loss_pct": 0.0}, path=["R1", "R5", "R4"]) for t in (20, 30, 40)]]
    e = effectiveness(good, since=0)
    m = e["moves"][0]
    assert m["verdict"] == "EFFECTIVE" and m["after"]["path"] == ["R1", "R5", "R4"] and m["after"]["rtt_avg_ms"] == 4.0
    assert e["move_effectiveness_pct"] == 100.0 and e["route"]["satisfied_pct"] == 60.0
    assert e["route"]["mean_rtt_ms"] == 4.0 and e["route"]["mean_loss_pct"] == 40.0

    bad = good[:2] + [S(t, "VIOLATED", "sla") for t in (20, 30, 40)]
    assert effectiveness(bad, since=0)["moves"][0]["verdict"] == "NOT_EFFECTIVE"
    assert effectiveness(good[:3], since=0)["moves"][0]["verdict"] == "PENDING"
    kept = [S(0, "AT_RISK", reevaluation={"trigger": "at_risk", "outcome": "KEPT"})]
    assert effectiveness(kept, since=0)["moves"] == []


def test_blind_cycles_are_no_data_with_a_reason(topology):
    from backend.intent_engine.assurance import AssuranceEngine
    from backend.intent_engine.sla import effectiveness

    from .test_fallback import Deployer, Engine, live_intent, make

    engine = Engine(topology)
    svc = make(topology, engine, deployer=Deployer())
    iid = live_intent(svc, engine)

    class Blind:
        def sample(self):
            raise RuntimeError("docker: cannot connect to the Docker daemon")

    AssuranceEngine(svc, Blind()).run_cycle()
    (s,) = svc.repo.samples(iid, 0)
    assert s["status"] == "UNKNOWN" and "controller blind" in s["root_cause"]["reason"]
    r = sla_report([dict(s, t=0)], since=0, until=30, max_gap_sec=30)
    assert r["compliance_pct"] is None and r["coverage_pct"] == 0.0 and r["time_sec"]["UNKNOWN"] == 30
    assert effectiveness([dict(s, t=0)], since=0)["route"]["cycles"] == 0
