"""Policy Validation: the stage between SR path computation and route deployment.

A route is checked against the predefined network policies and the intent's own constraints, once per
candidate during path computation and once more as a gate right before deployment.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.intent_engine import policy_validation as pv
from backend.intent_engine.api import create_intent_router
from backend.intent_engine.repository import IntentRepository
from backend.intent_engine.service import PolicyRejected

from .test_fallback import TEXT, Deployer, Engine, events, make, paths  # noqa: F401

BW_TEXT = "video from R1 to R7 with at least 600 Mbps bandwidth"


def run(path, topology, **kw):
    return pv.validate_route(path, topology=topology, policy_set=kw.pop("policy_set", pv.default_policy_set()), **kw)


def state(report, rid):
    return next(c for c in report["checks"] if c["id"] == rid)["state"]


def with_params(rid, **params):
    ps = pv.default_policy_set()
    next(r for r in ps["rules"] if r["id"] == rid)["params"].update(params)
    return ps


@pytest.fixture
def engine(topology):
    e = Engine(topology)
    e.latency = [4.0, 4.5, 7.0]       # shortest and the detour via R8 both meet "latency under 5 ms"
    return e


# ------------------------------------------------------------------ rules
def test_good_route_is_approved(topology):
    rep = run(["R1", "R2", "R3", "R6", "R7"], topology)
    assert rep["verdict"] == "APPROVED" and rep["approved"] and not rep["failed"]
    assert state(rep, "max_sid_depth") == "PASS" and "3 label(s)" in next(
        c for c in rep["checks"] if c["id"] == "max_sid_depth")["detail"]


def test_structural_rules_reject_loops_and_fake_links(topology):
    loop = run(["R1", "R2", "R3", "R2", "R4"], topology)
    assert loop["verdict"] == "REJECTED" and state(loop, "loop_free") == "FAIL"
    fake = run(["R1", "R3", "R6"], topology)
    assert state(fake, "topology_links") == "FAIL" and "R1–R3" in fake["failed"][0]


def test_label_stack_and_hop_limits(topology):
    path = ["R1", "R2", "R3", "R6", "R7"]
    assert state(run(path, topology, policy_set=with_params("max_sid_depth", msd=2)), "max_sid_depth") == "FAIL"
    assert state(run(path, topology, policy_set=with_params("max_hops", max_hops=3)), "max_hops") == "FAIL"


def test_intent_routing_rules(topology):
    path = ["R1", "R2", "R3", "R6", "R7"]
    assert state(run(path, topology, excluded=["R3"]), "intent_routing") == "FAIL"
    assert state(run(path, topology, waypoints=["R8"]), "intent_routing") == "FAIL"
    assert state(run(path, topology, excluded_links=["R3-R6"]), "intent_routing") == "FAIL"
    assert state(run(path, topology, excluded=["R4"], waypoints=["R3"]), "intent_routing") == "PASS"


def test_intent_limits_block_but_only_warn_for_best_effort(topology):
    cand = {"latency_ms": 9.0, "jitter_ms": 0.1, "packet_loss_pct": 0.0}
    path = ["R1", "R2", "R3", "R6", "R7"]
    strict = run(path, topology, candidate=cand, constraints={"max_latency_ms": 5})
    assert strict["verdict"] == "REJECTED" and "latency 9 ms > 5 ms" in strict["failed"][0]
    be = run(path, topology, candidate=cand, constraints={"max_latency_ms": 5}, sla_mode="warn")
    assert be["verdict"] == "APPROVED_WITH_WARNINGS" and be["warnings"]


def test_maintenance_window(topology):
    path = ["R1", "R2", "R3", "R6", "R7"]
    ps = with_params("maintenance", routers=["R3"])
    rep = run(path, topology, policy_set=ps)
    assert state(rep, "maintenance") == "FAIL" and "R3" in rep["failed"][0]
    ps = with_params("maintenance", links=["R3-R6"])
    assert state(run(path, topology, policy_set=ps), "maintenance") == "FAIL"
    assert state(run(["R1", "R2", "R4", "R5", "R7"], topology, policy_set=ps), "maintenance") == "PASS"


def test_bandwidth_reservations_across_intents(topology):
    other = [{"intent_id": "a", "name": "backup", "path": ["R1", "R2", "R8"], "mbps": 600}]
    rep = run(["R1", "R2", "R3"], topology, demand_mbps=400, reservations=other)
    assert state(rep, "bandwidth_reservation") == "FAIL" and "backup" in rep["failed"][0]
    ok = run(["R1", "R2", "R3"], topology, demand_mbps=200, reservations=other)
    assert state(ok, "bandwidth_reservation") == "PASS"
    assert state(run(["R2", "R3"], topology, demand_mbps=800, reservations=other), "bandwidth_reservation") == "PASS"
    # a demand larger than the link on its own is the intent's bandwidth limit, not an overbooking
    assert state(run(["R2", "R3"], topology, demand_mbps=5000, reservations=other), "bandwidth_reservation") == "PASS"


def test_ml_risk_warns(topology):
    cand = {"ml_risk": {"congestion_risk": "HIGH", "bottleneck_link": "L3", "forecast": {"p_fail": 0.1}}}
    rep = run(["R1", "R2", "R3"], topology, candidate=cand)
    assert rep["verdict"] == "APPROVED_WITH_WARNINGS" and state(rep, "ml_risk") == "WARN"


def test_operator_edits_and_safety_rules(topology):
    ps = pv.default_policy_set()
    new = pv.update_policy_set(ps, [{"id": "max_stretch", "enforcement": "block", "params": {"max_stretch": 1.5}},
                                    {"id": "maintenance", "params": {"routers": ["r4"], "links": ["R2-R3"]}}],
                               topology, by="noc")
    assert new["version"] == 2 and new["updated_by"] == "noc"
    rules = {r["id"]: r for r in new["rules"]}
    assert rules["max_stretch"]["enforcement"] == "block" and rules["max_stretch"]["params"]["max_stretch"] == 1.5
    assert rules["maintenance"]["params"] == {"routers": ["R4"], "links": ["R2-R3"]}
    with pytest.raises(ValueError):
        pv.update_policy_set(ps, [{"id": "loop_free", "enforcement": "off"}], topology)
    with pytest.raises(ValueError):
        pv.update_policy_set(ps, [{"id": "maintenance", "params": {"links": ["R1-R9"]}}], topology)
    with pytest.raises(ValueError):
        pv.update_policy_set(ps, [{"id": "max_hops", "params": {"max_hops": 0}}], topology)
    off = pv.update_policy_set(ps, [{"id": "ml_risk", "enforcement": "off"}], topology)
    cand = {"ml_risk": {"congestion_risk": "HIGH"}}
    assert state(run(["R1", "R2"], topology, candidate=cand, policy_set=off), "ml_risk") == "SKIP"


# --------------------------------------------------------- service / pipeline
def test_path_computation_skips_routes_that_break_a_policy(topology, engine):
    svc = make(topology, engine)
    svc.update_network_policies([{"id": "maintenance", "params": {"routers": ["R3"]}}], by="noc")
    iid = svc.submit(TEXT)["intents"][0].id
    pc = svc.compute_path(iid).path_computation
    assert pc["selected"]["path"] == paths(engine)[1]             # shortest path crosses R3 (maintenance)
    first = pc["candidates"][0]
    assert first["policy_check"]["verdict"] == "REJECTED" and not first["constraint_check"]["passed"]
    assert any("maintenance" in n for n in pc["notes"]) or any("policy" in n for n in pc["notes"])
    rec = svc.deploy(iid)
    assert rec.status == "DEPLOYED" and rec.policy_validation["verdict"] == "APPROVED"
    assert rec.deployment["policy_validation"]["verdict"] == "APPROVED"
    assert "POLICY_VALIDATED" in events(svc, iid)


def test_gate_blocks_a_route_that_became_invalid_before_deploy(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = svc.submit(TEXT)["intents"][0].id
    svc.compute_path(iid)
    svc.update_network_policies([{"id": "maintenance", "params": {"routers": ["R3"]}}])   # after computation
    with pytest.raises(PolicyRejected) as exc:
        svc.deploy(iid)
    assert "maintenance" in str(exc.value)
    rec = svc.get(iid)
    assert dep.get(iid) is None and rec.status == "PATH_COMPUTED"
    assert rec.policy_validation["verdict"] == "REJECTED"
    assert "POLICY_VALIDATION_FAILED" in events(svc, iid)


def test_maintenance_moves_a_live_flow_off_the_route(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = svc.submit(TEXT)["intents"][0].id
    svc.compute_path(iid)
    svc.deploy(iid)
    assert dep.get(iid)["path"] == paths(engine)[0]
    svc.update_network_policies([{"id": "maintenance", "params": {"routers": ["R3"]}}])
    ev = svc.reevaluate(iid, trigger="manual")
    assert ev["outcome"] == "REROUTED" and dep.get(iid)["path"] == paths(engine)[1]


def test_second_intent_cannot_overbook_a_shared_link(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    a = svc.submit(BW_TEXT)["intents"][0].id
    svc.compute_path(a)
    assert svc.deploy(a).status == "DEPLOYED"
    b = svc.submit(BW_TEXT.replace("video", "backup"))["intents"][0].id
    pc = svc.compute_path(b).path_computation           # every R1→R7 route shares R1–R2 (600 + 600 > 900)
    assert pc["status"] == "NO_COMPLIANT_PATH"
    assert all("Bandwidth reservations" in " ".join(c["policy_check"]["failed"]) for c in pc["candidates"])
    report = svc.validate_route(b, paths(engine)[0])
    assert report["verdict"] == "REJECTED" and state(report, "bandwidth_reservation") == "FAIL"


def test_dry_run_and_api(topology, engine):
    svc = make(topology, engine)
    app = FastAPI()
    app.include_router(create_intent_router(svc))
    client = TestClient(app)
    iid = svc.submit(TEXT)["intents"][0].id
    assert client.post(f"/api/intents/{iid}/validate").status_code == 409          # no path computed yet
    svc.compute_path(iid)
    r = client.post(f"/api/intents/{iid}/validate")
    assert r.status_code == 200 and r.json()["verdict"] == "APPROVED"
    r = client.post(f"/api/intents/{iid}/validate", json={"path": ["R1", "R3", "R6"]})
    assert r.json()["verdict"] == "REJECTED"
    pol = client.get("/api/network-policies").json()
    assert {r["id"] for r in pol["rules"]} >= {"loop_free", "maintenance", "bandwidth_reservation", "ml_risk"}
    r = client.put("/api/network-policies", json={"changes": [{"id": "loop_free", "enforcement": "off"}]})
    assert r.status_code == 422
    r = client.put("/api/network-policies", json={"changes": [{"id": "maintenance", "params": {"routers": ["R3"]}}],
                                                  "by": "noc"})
    assert r.status_code == 200 and r.json()["version"] == 2
    assert client.get("/api/network-policies").json()["version"] == 2
    svc.compute_path(iid)
    assert client.post(f"/api/intents/{iid}/deploy").status_code == 200
    assert client.get(f"/api/intents/{iid}/validation").json()["policy_validation"]["verdict"] == "APPROVED"


def test_policies_survive_a_restart(tmp_path, topology, engine):
    db = str(tmp_path / "intents.db")
    svc = make(topology, engine, repo=IntentRepository(db))
    svc.update_network_policies([{"id": "max_hops", "params": {"max_hops": 6}}])
    svc2 = make(topology, engine, repo=IntentRepository(db))
    hops = next(r for r in svc2.network_policies()["rules"] if r["id"] == "max_hops")
    assert hops["params"]["max_hops"] == 6
