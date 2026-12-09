"""Deploy plan / rollback (mocked dataplane) and assurance decisions."""

import re

import pytest

from backend.intent_engine.assurance import evaluate_checks, should_reevaluate, worst
from backend.intent_engine.dataplane import (LabModel, PolicyRoutingDeployer, build_plan, parse_traceroute,
                                             routers_of)

LINKS = [  # subset of the enterprise lab (same addressing scheme: 10.1.k.0/31, source = .0)
    ("L4", "R6", "eth2", "R7", "eth1", 4, 1000), ("L7", "R5", "eth2", "R7", "eth2", 7, 1000),
    ("L9", "R8", "eth2", "R9", "eth1", 9, 100), ("L10", "R9", "eth2", "R7", "eth3", 10, 50),
    ("L14", "R5", "eth3", "R6", "eth3", 14, 1000),
]


@pytest.fixture
def lab():
    return LabModel(
        links=[{"id": i, "source": a, "src_intf": ai, "target": b, "tgt_intf": bi, "src_ip": f"10.1.{k}.0",
                "tgt_ip": f"10.1.{k}.1", "capacity_mbps": c} for i, a, ai, b, bi, k, c in LINKS],
        hosts={"br-a-users": {"router": "R9", "subnet": "10.10.11.0/24", "ip": "10.10.11.10", "gateway": "10.10.11.1"},
               "dc-srv-a": {"router": "R6", "subnet": "10.20.1.0/24", "ip": "10.20.1.10", "gateway": "10.20.1.1"}},
        loopbacks={r: f"10.0.0.{r[1:]}" for r in ("R5", "R6", "R7", "R8", "R9")},
    )


class FakeLab:
    """Records commands; keeps per-router ip rules / tables like the kernel would."""

    def __init__(self, trace_out=""):
        self.cmds, self.rules, self.routes, self.trace_out = [], {}, {}, trace_out
        self.guards = {}

    def __call__(self, args, timeout=10):
        node, cmd = args[2].replace("clab-sr-project-", ""), args[3:]
        self.cmds.append((node, cmd))
        if cmd[:3] == ["ip", "rule", "add"] and "iif" in cmd:      # loop guard: ... iif DEV lookup main
            self.guards.setdefault(node, set()).add((int(cmd[-1]), cmd[4], cmd[6], cmd[8]))
        elif cmd[:3] == ["ip", "rule", "del"] and "iif" in cmd:
            self.guards.get(node, set()).discard((int(cmd[-1]), cmd[4], cmd[6], cmd[8]))
        elif cmd[:3] == ["ip", "rule", "add"]:
            self.rules.setdefault(node, set()).add((int(cmd[-1]), cmd[4], cmd[6], int(cmd[8])))
        elif cmd[:3] == ["ip", "rule", "del"]:
            self.rules.get(node, set()).discard((int(cmd[-1]), cmd[4], cmd[6], int(cmd[8])))
        elif cmd[:3] == ["ip", "rule", "show"]:
            lines = [f"{p}:\tfrom {f} to {t} lookup {tb}" for p, f, t, tb in self.rules.get(node, ())]
            lines += [f"{p}:\tfrom {f} to {t} iif {d} lookup main" for p, f, t, d in self.guards.get(node, ())]
            return True, "\n".join(lines), ""
        elif cmd[:3] == ["ip", "route", "replace"]:
            self.routes.setdefault((node, cmd[-1]), set()).add(cmd[3])
        elif cmd[:3] == ["ip", "route", "flush"]:
            self.routes.pop((node, cmd[-1]), None)
        elif cmd[:3] == ["ip", "route", "show"]:
            return True, "\n".join(self.routes.get((node, cmd[-1]), ())), ""
        elif cmd[0] == "traceroute":
            return True, self.trace_out, ""
        return True, "", ""


SRC = {"router": "R9", "host": "br-a-users", "prefixes": ["10.10.11.0/24"], "probe_node": "br-a-users",
       "probe_ip": "10.10.11.10", "probe_src": None}
DST = {"router": "R6", "host": "dc-srv-a", "prefixes": ["10.20.1.0/24"], "probe_node": "dc-srv-a",
       "probe_ip": "10.20.1.10", "probe_src": None}
TRACE_R9_R7_R5_R6 = """traceroute to 10.20.1.10
 1  10.10.11.1  0.01 ms
 2  10.1.10.1  0.01 ms
 3  10.1.7.0  0.01 ms
 4  10.1.14.1  0.01 ms
 5  10.20.1.10  0.01 ms"""


def test_plan_pins_every_hop_both_directions(lab):
    plan = build_plan(lab, ["R9", "R7", "R5", "R6"], ["10.10.11.0/24"], ["10.20.1.0/24"], 20001, 29999)
    fwd = [(e["router"], e["via"], e["dev"]) for e in plan if e["direction"] == "forward"]
    rev = [(e["router"], e["via"], e["dev"]) for e in plan if e["direction"] == "reverse"]
    assert fwd == [("R9", "10.1.10.1", "eth2"), ("R7", "10.1.7.0", "eth2"), ("R5", "10.1.14.1", "eth3")]
    assert rev == [("R6", "10.1.14.0", "eth3"), ("R5", "10.1.7.1", "eth2"), ("R7", "10.1.10.0", "eth3")]
    assert plan[0]["rules"] == [{"from": "10.10.11.0/24", "to": "10.20.1.0/24"}]


def test_traceroute_parsing_maps_hops_to_routers(lab):
    hops = parse_traceroute(TRACE_R9_R7_R5_R6, lab)
    assert hops == ["R9", "R7", "R5", "R6", "dc-srv-a"]
    assert routers_of(hops, lab) == ["R9", "R7", "R5", "R6"]


def test_deploy_verify_idempotent_and_withdraw(lab):
    fake = FakeLab(TRACE_R9_R7_R5_R6)
    d = PolicyRoutingDeployer(lab, runner=fake, state_path=":memory:")
    res = d.deploy("int-1", ["R9", "R7", "R5", "R6"], SRC, DST, [16009, 16007, 16005, 16006])
    assert res["verification"]["matches_policy"] and not res["errors"]
    assert all(any(p == res["priority"] for p, *_ in fake.rules[r]) for r in ("R9", "R7", "R5", "R6"))
    n = len(fake.cmds)
    again = d.deploy("int-1", ["R9", "R7", "R5", "R6"], SRC, DST)
    assert again["idempotent"] and again["repaired"] == 0
    assert not any(c[1][:3] == ["ip", "rule", "add"] for c in fake.cmds[n:])
    d.withdraw("int-1")
    assert not any(fake.rules.values()) and not fake.routes and d.get("int-1") is None


def test_make_before_break_redeploy(lab):
    fake = FakeLab()
    d = PolicyRoutingDeployer(lab, runner=fake, state_path=":memory:")
    first = d.deploy("int-1", ["R9", "R7", "R5", "R6"], SRC, DST, verify=False)
    second = d.deploy("int-1", ["R9", "R7", "R6"], SRC, DST, verify=False)
    assert second["priority"] < first["priority"] and second["table"] != first["table"]
    adds = [i for i, (_, c) in enumerate(fake.cmds) if c[:3] == ["ip", "rule", "add"] and c[-1] == str(second["priority"])]
    dels = [i for i, (_, c) in enumerate(fake.cmds) if c[:3] == ["ip", "rule", "del"] and c[-1] == str(first["priority"])]
    assert max(adds) < min(dels)          # new rules exist before the old ones go
    assert all(p == second["priority"] for rs in fake.rules.values() for p, *_ in rs)
    assert "R5" not in fake.rules or not fake.rules["R5"]


def test_reconcile_reinstalls_and_removes_orphans(lab):
    fake = FakeLab()
    d = PolicyRoutingDeployer(lab, runner=fake, state_path=":memory:")
    dep = d.deploy("int-1", ["R9", "R7", "R6"], SRC, DST, verify=False)
    fake.rules["R7"].clear()                                   # e.g. container restarted
    fake.rules["R5"] = {(25000, "10.9.9.0/24", "10.8.8.0/24", 25000)}  # stale rule from an old run
    rep = d.reconcile(["R5", "R6", "R7", "R9"])
    assert "R7" in rep["repaired"]["int-1"] and rep["orphans_removed"]
    assert any(p == dep["priority"] for p, *_ in fake.rules["R7"]) and not fake.rules["R5"]


# ------------------------------------------------------------------ assurance
CFG = {"util_at_risk_pct": 70, "util_violated_pct": 95, "latency_risk_ratio": 0.8, "violated_cycles": 2,
       "at_risk_cycles": 3, "cooldown_sec": 45}
OK_RISK = {"down_links": [], "bottleneck_link": "L10", "bottleneck_mbps": 1.0, "bottleneck_capacity_mbps": 50,
           "bottleneck_utilization_pct": 2.0, "congestion_risk": "LOW", "congestion_confidence": 99, "features": {"x": 1}}
PATH = ["R9", "R7", "R6"]


def states(checks):
    return {c["check"]: c["state"] for c in checks}


def test_all_satisfied():
    c = evaluate_checks(PATH, {"max_latency_ms": 30}, OK_RISK, {"ok": True, "routers": PATH},
                        {"loss_pct": 0, "rtt_avg_ms": 0.4}, CFG)
    assert worst([x["state"] for x in c]) == "SATISFIED"


def test_link_down_and_wrong_path_violate():
    c = states(evaluate_checks(PATH, {}, dict(OK_RISK, down_links=["L10"]), {"ok": True, "routers": ["R9", "R8", "R2"]},
                               {"loss_pct": 0, "rtt_avg_ms": 0.4}, CFG))
    assert c["adjacency"] == "VIOLATED" and c["path"] == "VIOLATED"


def test_congestion_is_at_risk_then_violated():
    hot = dict(OK_RISK, bottleneck_utilization_pct=80.0, congestion_risk="HIGH")
    c = states(evaluate_checks(PATH, {}, hot, {"ok": True, "routers": PATH}, {"loss_pct": 0, "rtt_avg_ms": 1}, CFG))
    assert c["utilization"] == "AT_RISK" and c["ml_risk"] == "AT_RISK"
    c = states(evaluate_checks(PATH, {}, dict(hot, bottleneck_utilization_pct=97.0), {"ok": True, "routers": PATH},
                               {"loss_pct": 0, "rtt_avg_ms": 1}, CFG))
    assert c["utilization"] == "VIOLATED"


def test_sla_limits():
    c = states(evaluate_checks(PATH, {"max_latency_ms": 1}, OK_RISK, {"ok": True, "routers": PATH},
                               {"loss_pct": 0, "rtt_avg_ms": 3.0}, CFG))
    assert c["sla"] == "VIOLATED"
    c = states(evaluate_checks(PATH, {}, OK_RISK, {"ok": True, "routers": PATH}, {"loss_pct": 100, "rtt_avg_ms": None}, CFG))
    assert c["sla"] == "VIOLATED"


def test_reevaluation_hysteresis():
    assert should_reevaluate(["SATISFIED", "VIOLATED"], 100, 0, CFG) is None          # one bad sample is not enough
    assert should_reevaluate(["VIOLATED", "VIOLATED"], 100, 0, CFG) == "violated"
    assert should_reevaluate(["AT_RISK", "AT_RISK"], 100, 0, CFG) is None
    assert should_reevaluate(["AT_RISK", "VIOLATED", "AT_RISK"], 100, 0, CFG) == "at_risk"
    assert should_reevaluate(["VIOLATED", "VIOLATED"], 100, 80, CFG) is None          # cooldown after a reroute


def test_every_hop_gets_a_loop_guard(lab):
    """Worst case: controller down + a link fails mid-path. Traffic bounced back by the next hop goes to IS-IS."""
    fake = FakeLab()
    d = PolicyRoutingDeployer(lab, runner=fake, state_path=":memory:")
    dep = d.deploy("int-1", ["R9", "R7", "R5", "R6"], SRC, DST, verify=False)
    g = dep["priority"] - 10000
    assert (g, "10.10.11.0/24", "10.20.1.0/24", "eth2") in fake.guards["R9"]     # R9 -> R7 leaves on eth2
    assert (g, "10.10.11.0/24", "10.20.1.0/24", "eth3") in fake.guards["R5"]     # R5 -> R6 leaves on eth3
    assert all(any(p == g for p, *_ in fake.guards[r]) for r in ("R9", "R7", "R5", "R6"))
    fake.guards["R7"].clear()                                     # lost guard is repaired by reconcile
    fake.guards["R6"].add((10500, "10.9.9.0/24", "10.8.8.0/24", "eth1"))   # orphan guard is removed
    rep = d.reconcile(["R5", "R6", "R7", "R9"])
    assert "R7" in rep["repaired"]["int-1"] and any("guard" in x for x in rep["orphans_removed"])
    d.withdraw("int-1")
    assert not any(fake.guards.values())
