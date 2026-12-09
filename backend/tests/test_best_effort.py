"""What happens when no path meets the intent: suggest for new intents, act automatically for live flows."""

import pytest

from backend.intent_engine.repository import IntentRepository
from backend.intent_engine.service import ConflictError, IntentService, PathEngineAdapter, _relaxed

from .conftest import CATEGORIES


class Engine:
    """Two candidates (shortest, detour via R8) whose estimated latency the test sets."""

    def __init__(self, topology):
        self.topo = topology
        self.latency = [4.0, 6.0]
        self.down = {}  # candidate index -> down link ids
        self.applied = []

    def candidates(self, src, dst, max_paths=5):
        return [self.topo.shortest_path(src, dst), self.topo.path_via(src, dst, ["R8"])]

    def evaluate(self, cands, src, dst, util, rate, cur, pred, intent):
        out = [{"id": f"c{i}", "candidate_index": i + 1, "path": p, "path_str": "-".join(p), "hops": len(p) - 1,
                "latency_ms": self.latency[i], "bandwidth_mbps": 1000.0, "utilization_pct": 10.0, "jitter_ms": 0.1,
                "packet_loss_pct": 0.0, "score": float(i), "is_selected": i == 0} for i, p in enumerate(cands)]
        return {"candidate_paths": out, "selected_path": cands[0]}

    def risk(self, paths, demand):
        return [{"down_links": self.down.get(i, []), "bottleneck_utilization_pct": 10.0, "est_latency_ms": 1.0,
                 "risk_penalty": 0.0, "bottleneck_link": "L1"} for i, _ in enumerate(paths)]

    def apply(self, src, dst, path, intent):
        self.applied.append(path)
        return {"status": "FORWARDING_VERIFIED", "verification_details": "ok"}

    def adapter(self, with_risk=False):
        return PathEngineAdapter(candidate_paths=self.candidates, evaluate=self.evaluate,
                                 live_context=lambda: {"is_live": True, "prediction_available": True},
                                 apply=self.apply, path_risk=self.risk if with_risk else None)


class Lab:
    def endpoint(self, router, host=None):
        return {"router": router, "prefixes": [f"10.0.0.{router[1:]}/32"]}


class Deployer:
    def __init__(self):
        self.lab, self.installed = Lab(), {}

    def get(self, intent_id):
        return self.installed.get(intent_id)

    def deploy(self, intent_id, path, src, dst, segment_list=None, reason=""):
        self.installed[intent_id] = {"path": path}
        return {"entries": [], "verification": {"matches_policy": True, "routers": path}, "table": 1, "priority": 1}

    def withdraw(self, intent_id):
        return self.installed.pop(intent_id, None)


@pytest.fixture
def engine(topology):
    return Engine(topology)


def service(topology, engine, deployer=None, with_risk=False):
    return IntentService(IntentRepository(":memory:"), topology, CATEGORIES, engine.adapter(with_risk), deployer)


def new_intent(svc, text="voice from R1 to R7 with latency under 5 ms"):
    return svc.submit(text)["intents"][0].id


def test_new_intent_gets_a_suggestion_not_a_deployment(topology, engine):
    engine.latency = [9.0, 6.42]
    svc = service(topology, engine)
    iid = new_intent(svc)
    rec = svc.compute_path(iid)
    pc = rec.path_computation
    assert pc["status"] == "NO_COMPLIANT_PATH" and pc["selected"] is None
    be = pc["best_effort"]
    assert be["path"] == engine.candidates("R1", "R7")[1]
    assert be["shortfalls"][0]["miss_pct"] == 28.4
    assert be["suggested_constraints"] == {"max_latency_ms": 6.5}
    assert "Closest" in pc["selection"]
    with pytest.raises(ConflictError):
        svc.deploy(iid)                       # a plain deploy still needs a compliant path
    assert engine.applied == []


def test_admin_accepts_the_closest_path(topology, engine):
    engine.latency = [9.0, 6.42]
    svc = service(topology, engine)
    iid = new_intent(svc)
    svc.compute_path(iid)
    rec = svc.deploy(iid, "admin accepted", best_effort=True)
    assert rec.status == "DEGRADED"
    assert rec.deployment["status"] == "DEPLOYED" and rec.deployment["best_effort"]["total_miss_pct"] == 28.4
    assert engine.applied == [engine.candidates("R1", "R7")[1]]
    assert any(e["event"] == "DEPLOYED_BEST_EFFORT" for e in svc.events(iid))


def test_accept_without_suggestion_is_refused(topology, engine):
    svc = service(topology, engine)
    iid = new_intent(svc)
    svc.compute_path(iid)                     # compliant path exists, nothing to accept
    with pytest.raises(ConflictError):
        svc.deploy(iid, best_effort=True)


def test_live_flow_moves_to_closest_path_without_waiting(topology, engine):
    dep = Deployer()
    svc = service(topology, engine, dep)
    iid = new_intent(svc)
    svc.compute_path(iid)
    assert svc.deploy(iid).status == "DEPLOYED"
    shortest, detour = engine.candidates("R1", "R7")

    engine.latency = [9.0, 6.0]               # conditions change: nothing meets 5 ms any more
    ev = svc.reevaluate(iid, reason="SLA violated", trigger="violated")
    assert ev["outcome"] == "REROUTED_BEST_EFFORT" and ev["new_path"] == detour
    assert dep.get(iid)["path"] == detour
    assert svc.get(iid).status == "DEGRADED"
    assert any(e["event"] == "ALERT" for e in svc.events(iid))

    engine.latency = [4.0, 6.0]               # a compliant path is back: return to it automatically
    ev = svc.reevaluate(iid, reason="recovered", trigger="at_risk")
    assert ev["outcome"] == "RECOVERED" and dep.get(iid)["path"] == shortest
    rec = svc.get(iid)
    assert rec.status == "DEPLOYED" and not rec.deployment.get("best_effort")


def test_live_flow_hysteresis_keeps_a_nearly_as_good_path(topology, engine):
    dep = Deployer()
    svc = service(topology, engine, dep)
    iid = new_intent(svc)
    svc.compute_path(iid)
    svc.deploy(iid)
    engine.latency = [6.5, 6.2]               # current misses by 30%, the other by 24%: not worth moving
    ev = svc.reevaluate(iid, trigger="violated")
    assert ev["outcome"] == "DEGRADED" and dep.get(iid)["path"] == engine.candidates("R1", "R7")[0]
    assert svc.get(iid).status == "DEGRADED"


def test_broken_paths_are_never_offered(topology, engine):
    engine.latency = [9.0, 6.0]
    engine.down = {1: ["L9"]}                 # the closer detour has a link down
    svc = service(topology, engine, with_risk=True)
    iid = new_intent(svc)
    be = svc.compute_path(iid).path_computation["best_effort"]
    assert be["path"] == engine.candidates("R1", "R7")[0]


def test_no_usable_path_at_all(topology, engine):
    engine.down = {0: ["L1"], 1: ["L9"]}
    engine.latency = [9.0, 6.0]
    svc = service(topology, engine, with_risk=True)
    iid = new_intent(svc)
    assert svc.compute_path(iid).path_computation["best_effort"] is None


@pytest.mark.parametrize("field,value,expected", [
    ("max_latency_ms", 6.42, 6.5), ("max_jitter_ms", 5.01, 5.5), ("max_utilization_pct", 72.3, 73.0),
    ("max_packet_loss_pct", 0.23, 0.3), ("min_bandwidth_mbps", 640.7, 640.0),
])
def test_relaxed_limits_are_round_and_achievable(field, value, expected):
    assert _relaxed(field, value) == expected
