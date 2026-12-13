"""Per-intent fallback orders and the worst cases around them.

Each test names the worst case it covers (see docs/worst-case-scenarios.md).
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.intent_engine import fallback
from backend.intent_engine.api import create_intent_router
from backend.intent_engine.assurance import AssuranceEngine
from backend.intent_engine.dataplane import PolicyRoutingDeployer
from backend.intent_engine.repository import IntentRepository
from backend.intent_engine.service import ConflictError, IntentService, PathEngineAdapter
from backend.intent_engine.telemetry import trust

from .conftest import CATEGORIES
from .test_workflow import DST, SRC, FakeLab, lab  # noqa: F401  (lab fixture)

TEXT = "voice from R1 to R7 with latency under 5 ms"
LADDER = [{"kind": "primary"}, {"kind": "relax", "constraints": {"max_latency_ms": 8}}, {"kind": "best_effort"},
          {"kind": "igp"}]


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


class Engine:
    """Three candidates R1→R7: shortest, via R8, via R4. Tests set latency, down links and telemetry trust."""

    def __init__(self, topo):
        self.topo = topo
        self.latency = [4.0, 6.0, 7.0]
        self.down = {}
        self.penalty = {}   # candidate index -> forecast/ML risk penalty
        self.trusted = True

    def candidates(self, src, dst, max_paths=5):
        return [self.topo.shortest_path(src, dst), self.topo.path_via(src, dst, ["R8"]),
                self.topo.path_via(src, dst, ["R4"])]

    def evaluate(self, cands, src, dst, util, rate, cur, pred, intent):
        return {"candidate_paths": [
            {"id": f"c{i}", "candidate_index": i + 1, "path": p, "latency_ms": self.latency[i], "bandwidth_mbps": 1000.0,
             "utilization_pct": 10.0, "jitter_ms": 0.1, "packet_loss_pct": 0.0, "score": float(i), "is_selected": i == 0}
            for i, p in enumerate(cands)], "selected_path": cands[0]}

    def risk(self, paths, demand):
        extra = {} if self.trusted else {"telemetry_trusted": False,
                                         "telemetry_issues": ["only 3/22 routers readable (controller lost contact?)"]}
        return [dict({"down_links": self.down.get(i, []), "bottleneck_utilization_pct": 10.0, "est_latency_ms": 1.0,
                      "risk_penalty": self.penalty.get(i, 0.0), "bottleneck_link": "L1"}, **extra) for i, _ in enumerate(paths)]

    def adapter(self):
        return PathEngineAdapter(candidate_paths=self.candidates, evaluate=self.evaluate,
                                 live_context=lambda: {"is_live": True, "prediction_available": True},
                                 path_risk=self.risk)

    def all_down(self):
        self.down = {0: ["L1"], 1: ["L8"], 2: ["L5"]}


class Lab:
    def endpoint(self, router, host=None):
        return {"router": router, "prefixes": [f"10.0.0.{router[1:]}/32"]}


class Deployer:
    """In-memory deployer; ``fail`` = paths whose install fails (and is rolled back, like the real one)."""

    def __init__(self):
        self.lab, self.installed, self.fail, self.installs = Lab(), {}, [], 0

    def get(self, key):
        return self.installed.get(key)

    def deployments(self):
        return dict(self.installed)

    def deploy(self, key, path, src, dst, segment_list=None, reason=""):
        if path in self.fail:
            return {"errors": [f"{path[1]}: ip rule add: Operation not permitted"], "rolled_back": True, "entries": []}
        self.installs += 1
        self.installed[key] = {"path": path, "src": src, "dst": dst}
        return {"entries": [], "verification": {"matches_policy": True, "routers": path}, "table": 1, "priority": 1}

    def withdraw(self, key):
        return self.installed.pop(key, None)


@pytest.fixture
def engine(topology):
    return Engine(topology)


def make(topology, engine, repo=None, deployer=None):
    svc = IntentService(repo or IntentRepository(":memory:"), topology, CATEGORIES, engine.adapter(),
                        deployer if deployer is not None else Deployer())
    svc.clock = Clock()
    return svc


def live_intent(svc, engine, ladder=LADDER, approve=True, **kw):
    iid = svc.submit(TEXT)["intents"][0].id
    if ladder:
        svc.set_fallback(iid, ladder, approve=approve, approved_by="noc", **kw)
    svc.compute_path(iid)
    assert svc.deploy(iid).status == "DEPLOYED"
    return iid


def paths(engine):
    return engine.candidates("R1", "R7")


def events(svc, iid):
    return [e["event"] for e in svc.events(iid)]


# ------------------------------------------------------------ ladder model
def test_suggested_ladder_and_validation():
    base = {"max_latency_ms": 5.0}
    steps = fallback.normalize_steps(fallback.suggest_steps(base, "LOW_LATENCY"), base)
    assert [s["kind"] for s in steps] == ["primary", "relax", "best_effort", "igp"]
    assert steps[1]["constraints"] == {"max_latency_ms": 10.0} and "latency ≤ 10 ms" in steps[1]["label"]
    assert fallback.suggest_steps({}, "LOW_LATENCY")[1]["constraints"] == {"max_latency_ms": 50.0}
    with pytest.raises(ValueError):
        fallback.normalize_steps([{"kind": "primary"}, {"kind": "igp"}, {"kind": "best_effort"}], base)
    with pytest.raises(ValueError):
        fallback.normalize_steps([{"kind": "relax", "constraints": {"max_speed": 1}}], base)
    # primary is added when missing
    assert fallback.normalize_steps([{"kind": "best_effort"}], base)[0]["kind"] == "primary"


def test_unapproved_draft_is_not_in_force(topology, engine):
    svc = make(topology, engine)
    iid = live_intent(svc, engine, approve=False)
    fb = svc.get_fallback(iid)
    assert not fb["approved"] and fb["in_force"]["implicit"]
    engine.latency = [9.0, 6.0, 7.0]                  # the relax step would fit, but the draft isn't approved
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "REROUTED_BEST_EFFORT"


# ----------------------------------------------- worst case: admin absent
def test_live_flow_steps_down_the_approved_order_without_asking(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.latency = [9.0, 6.0, 7.5]                  # 5 ms impossible; "any path under 8 ms" works via R8
    ev = svc.reevaluate(iid, reason="SLA violated", trigger="violated")
    assert ev["outcome"] == "FELL_BACK" and ev["fallback_step"] == 1 and dep.get(iid)["path"] == paths(engine)[1]
    rec = svc.get(iid)
    assert rec.status == "DEGRADED" and rec.deployment["fallback"]["step"] == 1
    assert "ALERT" in events(svc, iid) and "DECISION_REQUESTED" not in events(svc, iid)

    engine.latency = [9.0, 8.5, 9.5]                  # step 2 fails too: closest path (best effort) is the
    ev = svc.reevaluate(iid, trigger="violated")      # path already in use, so nothing moves
    assert ev["outcome"] == "DEGRADED" and ev["fallback_step"] == 2
    assert dep.get(iid)["path"] == paths(engine)[1]  # same path, now running as step 3
    assert svc.get(iid).fallback["state"]["active_step"] == 2


def test_climbs_back_up_when_a_better_step_returns(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.latency = [9.0, 9.0, 8.6]
    assert svc.reevaluate(iid, trigger="violated")["fallback_step"] == 2      # best effort via R4
    engine.latency = [9.0, 7.0, 8.6]                                          # "under 8 ms" achievable again
    ev = svc.reevaluate(iid, trigger="at_risk")
    assert ev["outcome"] == "STEPPED_UP" and ev["fallback_step"] == 1 and dep.get(iid)["path"] == paths(engine)[1]
    engine.latency = [4.0, 7.0, 8.6]
    ev = svc.reevaluate(iid, trigger="at_risk")
    assert ev["outcome"] == "RECOVERED" and dep.get(iid)["path"] == paths(engine)[0]
    rec = svc.get(iid)
    assert rec.status == "DEPLOYED" and not rec.deployment.get("fallback")


def test_recovery_needs_the_configured_confirmations(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine, recovery_checks=2)
    engine.latency = [9.0, 6.0, 7.5]
    svc.reevaluate(iid, trigger="violated")
    engine.latency = [4.0, 6.0, 7.5]
    ev = svc.reevaluate(iid, trigger="at_risk")
    assert ev["outcome"] == "DEGRADED" and "1/2 confirmations" in ev["detail"]
    assert dep.get(iid)["path"] == paths(engine)[1]
    assert svc.reevaluate(iid, trigger="at_risk")["outcome"] == "RECOVERED"


def test_admin_override_pins_a_step_and_can_resume(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.latency = [9.0, 6.0, 7.5]
    svc.reevaluate(iid, trigger="violated")
    svc.override_fallback(iid, 2, by="alice")                  # admin pins step 3 (closest path)
    assert svc.get(iid).deployment["fallback"]["step"] == 2
    engine.latency = [4.0, 6.0, 7.5]                           # primary works again, but the step is pinned
    ev = svc.reevaluate(iid, trigger="at_risk")
    assert ev["outcome"] != "RECOVERED" and svc.get(iid).fallback["state"]["pinned"] == 2
    res = svc.override_fallback(iid, None, by="alice")         # resume automatic
    assert res["reevaluation"]["outcome"] == "RECOVERED" and dep.get(iid)["path"] == paths(engine)[0]
    with pytest.raises(ConflictError):
        engine.all_down()
        svc.override_fallback(iid, 1)                          # not achievable now


# ------------------------------------- new intents: ask, with a timeout
def new_unmeetable(svc, engine, ladder=LADDER, approve=True, timeout=60):
    engine.latency = [9.0, 6.0, 7.5]
    iid = svc.submit(TEXT)["intents"][0].id
    if ladder:
        svc.set_fallback(iid, ladder, approve=approve, decision_timeout_s=timeout)
    svc.compute_path(iid)
    return iid


def test_new_intent_asks_and_nothing_moves_until_answered(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = new_unmeetable(svc, engine)
    pend = svc.get(iid).fallback["pending"]
    assert pend["status"] == "OPEN" and pend["timeout_s"] == 60
    assert [o["achievable"] for o in pend["options"]] == [True, True, True]
    assert dep.installed == {}                                   # traffic stays on IS-IS meanwhile
    rec = svc.answer_decision(iid, 1, by="bob")
    assert rec.status == "DEGRADED" and dep.get(iid)["path"] == paths(engine)[1]
    assert rec.fallback["pending"]["status"] == "ANSWERED"
    with pytest.raises(ConflictError):
        svc.answer_decision(iid, 1)


def test_unanswered_decision_times_out_to_the_approved_safe_default(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = new_unmeetable(svc, engine, timeout=60)
    svc.clock.t += 30
    assert svc.fallback_tick() == [] and dep.installed == {}
    svc.clock.t += 31
    out = svc.fallback_tick()
    assert out[0]["outcome"] == "DECISION_TIMED_OUT" and out[0]["step"] == 1
    assert dep.get(iid)["path"] == paths(engine)[1] and svc.get(iid).status == "DEGRADED"
    assert svc.get(iid).fallback["pending"]["status"] == "TIMED_OUT"


def test_timeout_without_an_approved_order_leaves_traffic_on_isis(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = new_unmeetable(svc, engine, ladder=None)
    pend = svc.get(iid).fallback["pending"]
    assert pend["safe_default"] == "igp" and pend["timeout_s"] == fallback.DEFAULT_DECISION_TIMEOUT_S
    svc.clock.t += fallback.DEFAULT_DECISION_TIMEOUT_S + 1
    out = svc.fallback_tick()
    assert out[0]["action"] == "stay on IS-IS" and dep.installed == {}


def test_decision_is_withdrawn_when_a_compliant_path_appears(topology, engine):
    svc = make(topology, engine)
    iid = new_unmeetable(svc, engine)
    engine.latency = [4.0, 6.0, 7.5]
    svc.compute_path(iid)
    assert svc.get(iid).fallback["pending"]["status"] == "RESOLVED"


def test_decision_deadline_survives_a_controller_restart(topology, engine, tmp_path):
    db = str(tmp_path / "intents.db")
    svc = make(topology, engine, repo=IntentRepository(db))
    iid = new_unmeetable(svc, engine, timeout=60)
    t = svc.clock.t
    del svc                                                      # backend crashes
    dep = Deployer()
    svc2 = make(topology, engine, repo=IntentRepository(db), deployer=dep)
    svc2.clock.t = t + 61                                        # comes back after the deadline
    assert svc2.fallback_tick()[0]["outcome"] == "DECISION_TIMED_OUT"
    assert dep.get(iid)["path"] == paths(engine)[1]


# ------------------------------- worst case: multiple failures, no path
def test_every_path_broken_withdraws_to_isis_instead_of_blackholing(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine, ladder=None)                  # even without an approved order
    engine.all_down()
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "WITHDRAWN_TO_IGP" and dep.get(iid) is None
    rec = svc.get(iid)
    assert rec.status == "DEGRADED" and rec.deployment["status"] == "IGP_FALLBACK"
    # links come back: the periodic check (no assurance samples while withdrawn) restores the policy
    engine.down = {}
    svc.clock.t += svc.IGP_RECHECK_S + 1
    out = svc.fallback_tick()
    assert out[0]["outcome"] == "RECOVERED" and dep.get(iid)["path"] == paths(engine)[0]
    assert svc.get(iid).status == "DEPLOYED"


def test_two_failures_at_once_skip_to_the_first_working_step(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.down = {0: ["L1"], 1: ["L8"]}                         # primary and the R8 detour fail together
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "FELL_BACK" and ev["fallback_step"] == 1 and dep.get(iid)["path"] == paths(engine)[2]


def test_igp_step_in_the_order(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine, ladder=[{"kind": "primary"}, {"kind": "igp"}])
    engine.latency = [9.0, 9.0, 9.0]
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "FELL_BACK_IGP" and dep.get(iid) is None
    assert svc.reevaluate(iid, trigger="fallback_tick")["outcome"] == "DEGRADED"   # stays, no churn


# ---------------------------- worst case: controller blind / bad telemetry
def test_untrusted_telemetry_freezes_the_last_good_state(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.trusted = False
    engine.all_down()                                            # what a blind controller would "see"
    n = dep.installs
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "FROZEN" and dep.installs == n and dep.get(iid)["path"] == paths(engine)[0]
    assert svc.get(iid).path_computation["telemetry_trusted"] is False


def test_telemetry_trust_rules():
    assert trust(None)["telemetry_trusted"] is False
    assert trust({"t": 100.0, "trusted": True}, now=110)["telemetry_trusted"]
    assert "stale" in trust({"t": 100.0, "trusted": True}, now=1000)["telemetry_issues"][0]
    assert trust({"t": 100.0, "trusted": False, "issues": ["only 2/22 routers readable"]}, now=101)["telemetry_issues"]


def test_unreadable_routers_make_links_unknown_not_down(lab):  # noqa: F811
    from backend.intent_engine.telemetry import LabTelemetry

    def runner(args, timeout=10):
        return False, "", "Error response from daemon: connection refused"

    t = LabTelemetry(lab, ["R5", "R6", "R7", "R8", "R9"], runner=runner, ping_links=False)
    snap = t.sample()
    assert snap["trusted"] is False and "routers readable" in snap["issues"][0]
    assert {l["state"] for l in snap["links"].values()} == {"UNKNOWN"}
    risk = t.path_risk(["R9", "R7", "R6"], snap)
    assert risk["down_links"] == [] and risk["telemetry_trusted"] is False


def test_implausible_counters_are_ignored(lab):  # noqa: F811
    from backend.intent_engine.telemetry import LabTelemetry

    tx = {"n": 0}

    def runner(args, timeout=10):
        tx["n"] += 10**12                                        # absurd byte jump: a bad counter
        dev = "\n".join(f"eth{i}: 0 0 0 0 0 0 0 0 {tx['n']} 0 0 0 0 0 0 0" for i in range(1, 4))
        st = "\n".join(f"STATE eth{i} up" for i in range(1, 4))
        return True, dev + "\n" + st, ""

    t = LabTelemetry(lab, ["R5", "R6", "R7", "R8", "R9"], runner=runner, ping_links=False)
    t.sample()
    snap = t.sample()
    assert snap["anomalies"] and all(l["utilization_pct"] is None for l in snap["links"].values())


def test_assurance_does_nothing_while_blind(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)

    class BlindTelemetry:
        def sample(self):
            raise RuntimeError("docker: cannot connect to the Docker daemon")

    a = AssuranceEngine(svc, BlindTelemetry())
    out = a.run_cycle()
    assert out[iid]["skipped"] == "telemetry untrusted" and dep.get(iid)["path"] == paths(engine)[0]
    assert any("Controller blind" in e["detail"] for e in svc.events(iid))


# --------------------------------------- worst case: partial deployment
def test_partial_install_is_rolled_back_and_old_path_kept(lab):  # noqa: F811
    fake = FakeLab()
    d = PolicyRoutingDeployer(lab, runner=fake, state_path=":memory:")
    old = d.deploy("int-1", ["R9", "R7", "R6"], SRC, DST, verify=False)
    before = {r: set(v) for r, v in fake.rules.items()}

    def flaky(args, timeout=10):
        if args[2].endswith("R5") and args[3:6] == ["ip", "rule", "add"]:
            return False, "", "RTNETLINK answers: Operation not permitted"
        return fake(args, timeout)

    d.run = flaky
    res = d.deploy("int-1", ["R9", "R7", "R5", "R6"], SRC, DST, verify=False)
    assert res["rolled_back"] and res["errors"] and res["kept"]["path"] == ["R9", "R7", "R6"]
    assert d.get("int-1")["path"] == ["R9", "R7", "R6"]
    assert {r: set(v) for r, v in fake.rules.items() if v} == {r: v for r, v in before.items() if v}
    assert all(t == str(old["table"]) for (_, t) in fake.routes)


def test_failed_fallback_install_tries_the_next_step(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine, ladder=[{"kind": "primary"}, {"kind": "relax", "constraints": {"max_latency_ms": 6.5}},
                                           {"kind": "relax", "constraints": {"max_latency_ms": 8}}, {"kind": "igp"}])
    engine.latency = [9.0, 6.0, 7.5]
    dep.fail = [paths(engine)[1]]                                # installing step 2 (via R8) fails ...
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "FELL_BACK" and ev["fallback_step"] == 2      # ... so step 3 (via R4) is used
    assert dep.get(iid)["path"] == paths(engine)[2] and "DEPLOY_ROLLED_BACK" in events(svc, iid)


@pytest.mark.parametrize("ladder,outcome", [(None, "WITHDRAWN_TO_IGP"), (LADDER, "FELL_BACK_IGP")])
def test_failed_install_on_a_broken_path_ends_on_isis(topology, engine, ladder, outcome):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine, ladder=ladder)
    engine.down = {0: ["L1"]}
    dep.fail = [paths(engine)[1], paths(engine)[2]]              # every alternative install fails
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == outcome and dep.get(iid) is None


def test_rolled_back_deploy_keeps_the_previous_record(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    engine.latency = [9.0, 6.0, 7.5]
    dep.fail = [paths(engine)[1], paths(engine)[2]]
    ev = svc.reevaluate(iid, trigger="violated")
    rec = svc.get(iid)
    assert dep.get(iid)["path"] == paths(engine)[0]
    assert rec.deployment["status"] == "DEPLOYED" and rec.deployment["last_failed_attempt"]
    assert ev["outcome"] == "REROUTE_FAILED"


# --------------------------------------------------- worst case: flapping
def test_flap_dampening_holds_voluntary_moves_but_not_forced_ones(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    bad, good = [9.0, 6.0, 7.5], [4.0, 6.0, 7.5]
    for lat in (bad, good, bad):                                 # 3 automatic moves in a few minutes
        engine.latency = lat
        svc.clock.t += 60
        svc.reevaluate(iid, trigger="violated")
    assert svc.get(iid).fallback["state"]["hold_down_until"] > svc.clock.t
    assert any("Flap dampening" in e["detail"] for e in svc.events(iid))
    engine.latency = good                                         # voluntary step-up: held down
    svc.clock.t += 60
    ev = svc.reevaluate(iid, trigger="at_risk")
    assert ev["outcome"] == "DEGRADED" and "flap dampening" in ev["detail"]
    engine.down = {1: ["L8"]}                                     # forced: the current path breaks
    engine.latency = bad
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "FELL_BACK" and dep.get(iid)["path"] == paths(engine)[2]
    svc.clock.t += svc.HOLD_DOWN_S + 1                            # hold-down over: recovery allowed again
    engine.down, engine.latency = {}, good
    assert svc.reevaluate(iid, trigger="at_risk")["outcome"] == "RECOVERED"


# ------------------------------------------------------------------- API
def test_fallback_api_roundtrip(topology, engine):
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    app = FastAPI()
    app.include_router(create_intent_router(svc))
    c = TestClient(app)
    iid = c.post("/api/intents", json={"text": TEXT}).json()["intents"][0]["id"]
    g = c.get(f"/api/intents/{iid}/fallback").json()
    assert g["is_suggestion"] and g["in_force"]["implicit"]
    r = c.put(f"/api/intents/{iid}/fallback", json={"steps": LADDER, "approve": True, "approved_by": "noc",
                                                     "decision_timeout_s": 120})
    assert r.status_code == 200 and r.json()["approved"] and not r.json()["in_force"]["implicit"]
    assert c.put(f"/api/intents/{iid}/fallback", json={"steps": [{"kind": "nope"}]}).status_code == 422
    engine.latency = [9.0, 6.0, 7.5]
    c.post(f"/api/intents/{iid}/compute-path")
    assert c.get(f"/api/intents/{iid}").json()["fallback"]["pending"]["status"] == "OPEN"
    r = c.post(f"/api/intents/{iid}/decision", json={"step": 1, "by": "noc"})
    assert r.status_code == 200 and r.json()["status"] == "DEGRADED"
    r = c.post(f"/api/intents/{iid}/fallback/override", json={"step": 2})
    assert r.status_code == 200 and r.json()["override"] == 2


def test_predicted_failure_is_not_held_by_flap_dampening(topology, engine):
    """A path the forecaster expects to fail must be left at once, even during flap hold-down (live demo bug:
    the proactive reroute was held back by dampening and only happened once the link really failed)."""
    dep = Deployer()
    svc = make(topology, engine, deployer=dep)
    iid = live_intent(svc, engine)
    old = dep.get(iid)["path"]
    svc._set_state(iid, hold_down_until=svc.clock.t + svc.HOLD_DOWN_S)     # rehearsals engaged dampening
    engine.latency = [4.9, 3.0, 4.8]                                        # current still compliant, another better
    engine.penalty = {0: 40.0}                                              # ... and the forecaster flags the current one
    assert svc.reevaluate(iid, trigger="at_risk")["outcome"] == "KEPT"     # voluntary: held
    ev = svc.reevaluate(iid, trigger="predicted")
    assert ev["outcome"] == "REROUTED" and dep.get(iid)["path"] != old, ev["detail"]
