"""ISP backbone topology (backend/topologies/isp.py): definition, generator, intents, SR-MPLS planning.

Runs without the live lab and without importing backend.main (which loads the TOPOLOGY selected at import).
"""

import collections
import ipaddress
import os
import re
import subprocess
import sys

import pytest

from backend.intent_engine.dataplane import (LabModel, PolicyRoutingDeployer, SrMplsDeployer, build_plan,
                                             build_sr_plan, compress_segments, merge_sr_trace, parse_mpls_route,
                                             plan_commands)
from backend.intent_engine.assurance import evaluate_checks
from backend.intent_engine.parser import IntentParser
from backend.intent_engine.topology import load_enterprise_topology
from backend.topologies import isp as T
from backend.topologies import load

from .conftest import CATEGORIES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L2 = {"IXP"}
RR = {"RR1", "RR2"}


def nodes_meta():
    return [{"id": r, "label": T.ROUTER_ROLES[r]["label"], "role": T.ROUTER_ROLES[r]["label"],
             "role_key": T.ROUTER_ROLES[r]["role"], "site": T.ROUTER_ROLES[r]["site"],
             "group": T.ROUTER_ROLES[r]["group"], "loopback": T.LOOPBACKS.get(r)} for r in T.ROUTER_IDS]


@pytest.fixture(scope="module")
def topo():
    return load_enterprise_topology(nodes_meta(), T.LINKS, [h for h in T.HOSTS if not h.get("vrf")],
                                    T.ROUTER_SIDS, vocabulary=T)


@pytest.fixture(scope="module")
def lab():
    return LabModel.from_backend(T.LINKS, T.HOSTS, T.LOOPBACKS, l2_nodes=L2, sids=T.ROUTER_SIDS, no_transit=RR)


# ---------------------------------------------------------------- definition
def test_loader_selects_topology():
    assert load("isp") is T and load("enterprise").NAME == "enterprise"
    with pytest.raises(ValueError):
        load("nope")


def test_counts_and_roles():
    roles = collections.Counter(T.ROUTER_ROLES[r]["role"] for r in T.ISP_ROUTERS)
    assert roles == {"core-p": 6, "metro-agg": 8, "pe": 4, "border": 2, "route-reflector": 2}
    assert len(T.EXTERNAL) == 4 and len(T.HOSTS) == 11
    assert len([l for l in T.LINKS if l["isis"]]) == 39


def test_redundancy_dual_homing():
    adj = collections.defaultdict(set)
    for l in T.LINKS:
        adj[l["source"]].add(l["target"])
        adj[l["target"]].add(l["source"])
    for r in T.ISP_ROUTERS:
        if T.ROUTER_ROLES[r]["role"] in ("metro-agg", "pe", "border"):
            ps = {n for n in adj[r] if T.ROUTER_ROLES[n]["role"] == "core-p"}
            assert len(ps) == 2, r
            assert {T.ROUTER_ROLES[p]["site"] for p in ps} == {T.ROUTER_ROLES[r]["site"]}, r
    assert adj["CUST-A"] == {"PE1", "PE3"}


def test_addresses_and_interfaces_unique():
    ips, ifs = [], collections.Counter()
    for l in T.LINKS:
        ips += [x for x in (l["src_ip"], l["tgt_ip"]) if x]
        ifs.update([(l["source"], l["src_intf"]), (l["target"], l["tgt_intf"])])
    for h in T.HOSTS:
        ips += [h["ip"], h["gateway"]]
        ifs.update([(h["router"], h["router_intf"])])
    ips += list(T.LOOPBACKS.values())
    assert len(ips) == len(set(ips))
    assert all(c == 1 for c in ifs.values())
    for l in T.LINKS:
        net = ipaddress.ip_network(l["subnet"])
        assert ipaddress.ip_address(l["src_ip"]) in net


def test_capacity_scaled_one_hundredth():
    for l in T.LINKS:
        assert l["capacity_mbps"] * T.SCALE == int(l["capacity"][:-1]) * 1000


def test_sids_match_loopbacks():
    for r, sid in T.ROUTER_SIDS.items():
        assert sid - T.SRGB[0] == int(T.LOOPBACKS[r].rsplit(".", 1)[1])
    assert not RR & set(T.ROUTER_SIDS)


# ----------------------------------------------------------------- generator
@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """SR-MPLS variant for the checks below; the committed default (IP dataplane) is restored afterwards."""
    gen = [sys.executable, os.path.join(ROOT, "configs", "isp", "gen_isp.py")]
    subprocess.run(gen, check=True, capture_output=True, env=dict(os.environ, SR_MPLS="1"))
    yield os.path.join(ROOT, "configs", "isp")
    subprocess.run(gen, check=True, capture_output=True, env={k: v for k, v in os.environ.items() if k != "SR_MPLS"})


def test_default_ip_dataplane_runs_on_stock_kernel():
    env = {k: v for k, v in os.environ.items() if k != "SR_MPLS"}
    out = subprocess.run([sys.executable, os.path.join(ROOT, "configs", "isp", "gen_isp.py"), "--dataplane", "ip"],
                         check=True, capture_output=True, text=True, env=env).stdout
    assert "dataplane=ip" in out
    with open(os.path.join(ROOT, "configs", "isp", "P1", "frr.conf")) as fh:
        c = fh.read()
    assert " ! segment-routing on" in c and "\n segment-routing on" not in c
    with open(os.path.join(ROOT, T.CLAB_FILE)) as fh:
        assert "net.mpls" not in fh.read()


def read(generated, node):
    with open(os.path.join(generated, node, "frr.conf")) as fh:
        return fh.read()


def test_isis_block_before_interfaces(generated):
    for node in T.ISP_ROUTERS:
        c = read(generated, node)
        assert c.index("router isis CORE") < c.index("interface ")
        assert "segment-routing on" in c


def test_rr_overload_and_clients(generated):
    c = read(generated, "RR1")
    assert "set-overload-bit" in c and "route-reflector-client" in c
    assert c.count("peer-group CLIENTS\n") >= 1
    assert len(re.findall(r"neighbor 10\.255\.0\.\d+ peer-group CLIENTS", c)) == 20


def test_border_policy(generated):
    c = read(generated, "BR1")
    assert "neighbor 172.31.0.1 remote-as 64501" in c and "neighbor 198.18.100.12 remote-as 64512" in c
    assert "set local-preference 150" in c and "set local-preference 100" in c
    assert "neighbor 198.18.100.2 " not in c        # no eBGP to its own AS over the IXP
    assert "isis fast-reroute ti-lfa" in c


def test_customer_prepend_backup(generated):
    c = read(generated, "CUST-A")
    assert "set as-path prepend 64511 64511" in c
    assert re.search(r"neighbor 172\.31\.0\.\d+ route-map PREPEND out", c)


def test_clab_file(generated):
    with open(os.path.join(ROOT, T.CLAB_FILE)) as fh:
        y = fh.read()
    assert "name: sr-project" in y and "quay.io/frrouting/frr:10.5.1" in y
    assert "net.mpls.platform_labels: 1048575" in y and "ip link add br0 type bridge" in y
    assert y.count("    - endpoints:") == len(T.LINKS) + len(T.HOSTS)
    assert "tc qdisc replace dev" in y
    with open(os.path.join(ROOT, "topology.clab.yml")) as fh:
        assert "R10" in fh.read()                  # enterprise topology file left intact


# ------------------------------------------------------------------ intents
def test_transit_rules(topo):
    p = topo.shortest_path("AGG1", "PEER-A")
    assert p[0] == "AGG1" and p[-2:] == ["IXP", "PEER-A"] and p[-3] == "BR1"
    for a, b in [("AGG4", "AGG5"), ("PE1", "PE2"), ("AGG1", "AGG8")]:
        assert not RR & set(topo.shortest_path(a, b))
    # never leave the AS and come back through transit
    p = topo.shortest_path("AGG1", "AGG8", exclude=["P3", "P4"])
    assert not set(p) & set(T.EXTERNAL)


def test_long_haul_is_default_north_south(topo):
    p = topo.shortest_path("AGG1", "AGG8")
    assert set(topo.path_links(p)) & {"C8", "C9"}


def test_parse_north_subscribers_to_cdn_avoiding_long_haul(topo):
    parser = IntentParser(topo, CATEGORIES)
    a = parser.parse(T.DEMO_INTENT["text"])[0]
    assert (a.entities.source, a.entities.destination) == ("AGG1", "PEER-A")
    assert set(a.entities.excluded_links) == {"C8", "C9"}
    path = topo.shortest_path("AGG1", "PEER-A", exclude_links=a.entities.excluded_links)
    assert not set(topo.path_links(path)) & {"C8", "C9"}


def test_parse_named_endpoints(topo):
    parser = IntentParser(topo, CATEGORIES)
    a = parser.parse("send south subscribers 2 to transit-a with low latency avoiding P5")[0]
    assert (a.entities.source, a.entities.destination) == ("AGG8", "TRANSIT-A")
    assert "P5" in a.entities.excluded
    a = parser.parse("route central subscribers to CUST-A via the IXP")[0]
    assert a.entities.source == "AGG4"


# ------------------------------------------------------------ SR-MPLS plans
def test_compress_uses_node_sids(lab):
    # AGG1 -> AGG8 has ECMP (via P3/P5 or P4/P6), so the stack pins P5 then AGG8
    assert compress_segments(lab, ["AGG1", "P3", "P5", "AGG8"]) == ["P5", "AGG8"]
    # P1 -> AGG8 is a unique IGP path via P5, so the detour needs only P1 then AGG8
    assert compress_segments(lab, ["AGG1", "P3", "P1", "P5", "AGG8"]) == ["P1", "AGG8"]
    assert compress_segments(lab, ["AGG1", "P3", "BR1"]) == ["P3", "BR1"]


def test_compress_with_a_down_link_stays_on_path_after_it_recovers(lab):
    # Lab regression (Dec 12): with C6 (P1-P5) down, P1 -> AGG6 via P2/P6 was the IGP path, so the list
    # compressed to [P1, AGG6]; when C6 came back, IS-IS pulled the traffic onto P5, off the intent path.
    path = ["AGG4", "P1", "P2", "P6", "AGG6"]
    assert compress_segments(lab, path, ["C6"]) == compress_segments(lab, path) == ["P1", "P2", "AGG6"]


def test_sr_plan_headend_push_and_policy_routing_tail(lab):
    path = ["AGG1", "P3", "BR1", "IXP", "PEER-A"]
    entries, pols = build_sr_plan(lab, path, ["10.100.1.0/24"], ["203.0.113.0/24"], 20001, 29999, seq=1)
    head = [e for e in entries if e["kind"] == "sr-headend"]
    assert [(e["router"], e["direction"], e["labels"]) for e in head] == [
        ("AGG1", "forward", [16031]), ("BR1", "reverse", [16021])]
    pr = [(e["router"], e["direction"], e["via"]) for e in entries if e["kind"] == "policy-routing"]
    assert ("BR1", "forward", "198.18.100.12") in pr and ("PEER-A", "reverse", "198.18.100.1") in pr
    assert not any(e["router"] in ("P3", "IXP") for e in entries)     # core label-switches, bridge is L2
    cmd = plan_commands(head[0])[0]
    assert cmd[:6] == ["ip", "route", "replace", "203.0.113.0/24", "encap", "mpls"] and cmd[6] == "16031"
    assert {p["color"] for p in pols} == {1002, 1003} and pols[0]["endpoint"] == "10.255.0.31"


def test_policy_routing_fallback_crosses_ixp(lab):
    plan = build_plan(lab, ["AGG1", "P3", "BR1", "IXP", "PEER-A"], ["10.100.1.0/24"], ["203.0.113.0/24"], 20001, 29999)
    fwd = [(e["router"], e["next_hop_router"]) for e in plan if e["direction"] == "forward"]
    assert fwd == [("AGG1", "P3"), ("P3", "BR1"), ("BR1", "PEER-A")]


class FakeMpls:
    """Kernel with MPLS: answers platform_labels, ip -M route and traceroute; accepts everything else."""

    def __init__(self, lfib, trace=""):
        self.lfib, self.trace, self.cmds = lfib, trace, []

    def __call__(self, args, timeout=10):
        node, cmd = args[2].replace("clab-sr-project-", ""), args[3:]
        self.cmds.append((node, cmd))
        if cmd[:2] == ["cat", "/proc/sys/net/mpls/platform_labels"]:
            return True, "1048575\n", ""
        if cmd[:3] == ["ip", "-M", "route"]:
            return True, self.lfib.get((node, int(cmd[-1])), ""), ""
        if cmd[0] == "traceroute":
            return True, self.trace, ""
        return True, "", ""


def test_sr_deploy_verifies_label_walk(lab):
    path = ["AGG1", "P3", "P5", "AGG8"]
    p3_p5 = next(l for l in T.LINKS if l["id"] == "C8")
    p5_agg8 = next(l for l in T.LINKS if (l["source"], l["target"]) == ("AGG8", "P5"))
    lfib = {("P3", 16005): f"16005 via inet {p3_p5['tgt_ip']} dev {p3_p5['src_intf']} proto isis",
            ("P5", 16028): f"16028 via inet {p5_agg8['src_ip']} dev {p5_agg8['tgt_intf']} proto isis"}
    trace = " 1  10.100.1.1  0.1 ms\n 2  10.100.8.1  0.2 ms\n 3  10.100.8.10  0.2 ms"
    fake = FakeMpls(lfib, trace)
    d = SrMplsDeployer(lab, runner=fake, state_path=":memory:")
    src = lab.endpoint("AGG1", "sub-n1")
    dst = lab.endpoint("AGG8", "sub-s2")
    res = d.deploy("int-1", path, src, dst, [16005, 16028])
    assert res["mechanism"] == "sr-mpls"
    assert res["verification"]["label_walks"][0]["routers"] == path
    assert res["verification"]["routers"] == path and res["verification"]["matches_policy"]
    assert any(c[:4] == ["vtysh", "-c", "configure terminal", "-c"] and "policy color 1002 endpoint 10.255.0.28" in c
               for _, c in fake.cmds)
    d.withdraw("int-1")
    assert any("no policy color 1002 endpoint 10.255.0.28" in c for _, c in fake.cmds)


def test_mpls_route_parser_and_trace_merge():
    hops = parse_mpls_route("16005 as to 16005 via inet 10.0.0.9 dev eth4 proto isis")
    assert hops == [{"out_labels": [16005], "via": "10.0.0.9", "dev": "eth4"}]
    assert parse_mpls_route("16028 via inet 10.0.1.29 dev eth7 proto isis")[0]["out_labels"] == []
    assert merge_sr_trace(["AGG1", "AGG8"], ["AGG1", "P3", "P5", "AGG8"]) == ["AGG1", "P3", "P5", "AGG8"]
    assert merge_sr_trace(["AGG1", "*", "AGG8"], ["AGG1", "P3", "AGG8"]) == ["AGG1", "P3", "AGG8"]


def test_falls_back_to_policy_routing_without_mpls(lab):
    class NoMpls(FakeMpls):
        def __call__(self, args, timeout=10):
            if args[3:5] == ["cat", "/proc/sys/net/mpls/platform_labels"]:
                return False, "", "No such file or directory"
            return super().__call__(args, timeout)

    d = SrMplsDeployer(lab, runner=NoMpls({}), state_path=":memory:")
    res = d.deploy("int-1", ["AGG1", "P3", "P5", "AGG8"], lab.endpoint("AGG1", "sub-n1"),
                   lab.endpoint("AGG8", "sub-s2"), verify=False)
    assert res["mechanism"] == "linux-policy-routing" and len(res["entries"]) == 6


def test_assurance_ixp_path_and_bgp_checks():
    cfg = {"util_at_risk_pct": 70, "util_violated_pct": 95, "latency_risk_ratio": 0.8}
    risk = {"down_links": [], "bottleneck_link": "I1", "bottleneck_mbps": 1.0, "bottleneck_capacity_mbps": 100,
            "bottleneck_utilization_pct": 1.0, "congestion_risk": "LOW", "congestion_confidence": 99, "features": {"x": 1}}
    path = ["AGG1", "P3", "BR1", "IXP", "PEER-A"]
    l3 = [n for n in path if n != "IXP"]
    c = {x["check"]: x["state"] for x in evaluate_checks(
        path, {}, risk, {"ok": True, "routers": l3}, {"loss_pct": 0, "rtt_avg_ms": 0.5}, cfg, trace_path=l3,
        bgp={"critical_down": ["BR1↔PEER-A (Idle)"], "other_down": [], "established": 3, "total": 4})}
    assert c["path"] == "SATISFIED" and c["bgp"] == "VIOLATED"
