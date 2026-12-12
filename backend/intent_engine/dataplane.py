"""Route deployment for intent policies.

The lab's WSL kernel has no MPLS, so an SR-MPLS label stack cannot be
programmed. Instead each policy is *steered with Linux policy routing* on
every router along the chosen path:

    ip rule  add from <src prefix> to <dst prefix> lookup <table> priority <prio>
    ip route replace <dst prefix> via <next-hop link IP> dev <link if> table <table>

Only traffic between the intent's endpoints matches the rules; everything
else keeps following IS-IS (main table). The SR segment list is still
computed and recorded with the policy, but forwarding is done by these
per-hop rules. By default the return direction is steered over the same
path (bidirectional), so both directions are symmetric.

What was installed on each router is persisted (``backend/data``) so the
policy can be withdrawn cleanly, re-installed after a backend restart
(:meth:`PolicyRoutingDeployer.reconcile`) and replaced make-before-break
(new rules get a numerically lower priority than the old ones, so they win
as soon as they exist; the old ones are removed afterwards).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

MECHANISM = "linux-policy-routing"
MECHANISM_NOTE = ("Steered via Linux policy routing on every hop (ip rule + per-policy route table). "
                  "SR segment list computed; MPLS dataplane unavailable in the WSL kernel, so no label stack is pushed.")
PRIO_BASE = 30000      # rule priority = PRIO_BASE - seq (lower number wins -> newer policy wins)
TABLE_BASE = 20000     # route table   = TABLE_BASE + seq
PRIO_RANGE = (20001, 29999)
# Loop guard: on every hop, traffic of the policy that comes *back* from the hop's own next hop is handed to
# the IS-IS main table (rule priority = policy priority - GUARD_OFFSET, so it is checked first). Without it,
# a link failure in the middle of a pinned path while the controller is down makes the downstream router
# fall back to IS-IS, which can point back upstream, where the upstream policy sends it down again: a loop.
GUARD_OFFSET = 10000
GUARD_RANGE = (PRIO_RANGE[0] - GUARD_OFFSET, PRIO_RANGE[1] - GUARD_OFFSET)
DEFAULT_STATE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data",
                                  "policy_deployments.json")

Runner = Callable[[List[str], int], Tuple[bool, str, str]]


def default_runner(args: List[str], timeout: int = 10) -> Tuple[bool, str, str]:
    cmd = ["wsl"] + args if sys.platform == "win32" else args
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "", f"timeout after {timeout}s"
    except Exception as exc:  # pragma: no cover
        return False, "", str(exc)
    return res.returncode == 0, res.stdout, res.stderr.strip()


# ------------------------------------------------------------------ lab model
@dataclass
class LabModel:
    """Addressing of the Containerlab lab (built from backend.main constants)."""

    links: List[Dict[str, Any]]                     # id, source, target, src_intf, tgt_intf, src_ip, tgt_ip, capacity_mbps
    hosts: Dict[str, Dict[str, Any]]                # id -> router, subnet, ip
    loopbacks: Dict[str, str]                       # router -> loopback IP
    container_prefix: str = "clab-sr-project-"
    ip_to_node: Dict[str, str] = field(default_factory=dict)
    l2_nodes: Set[str] = field(default_factory=set)  # pure L2 nodes (IXP bridge): in paths, never a hop
    sids: Dict[str, int] = field(default_factory=dict)          # SR node SIDs (routers with SR)
    isis_links: List[Dict[str, Any]] = field(default_factory=list)  # id, source, target, metric (SR compression)
    no_transit: Set[str] = field(default_factory=set)           # IS-IS overload-bit routers

    def __post_init__(self) -> None:
        self._by_pair = {}
        for l in self.links:
            self._by_pair[(l["source"], l["target"])] = (l, "fwd")
            self._by_pair[(l["target"], l["source"])] = (l, "rev")
            if l.get("src_ip"):
                self.ip_to_node.setdefault(l["src_ip"], l["source"])
            if l.get("tgt_ip"):
                self.ip_to_node.setdefault(l["tgt_ip"], l["target"])
        # members of an L2 fabric reach each other directly (one IP hop across the bridge)
        self._l2_pairs: Dict[Tuple[str, str], Tuple[str, str, str]] = {}
        for sw in self.l2_nodes:
            ports = [(l["source"], l["src_intf"], l["src_ip"], l["id"]) for l in self.links
                     if l["target"] == sw and l.get("src_ip")]
            for a, a_if, _a_ip, a_id in ports:
                for b, _b_if, b_ip, b_id in ports:
                    if a != b:
                        self._l2_pairs[(a, b)] = (f"{a_id}+{b_id}", a_if, b_ip)
        for r, ip in self.loopbacks.items():
            self.ip_to_node.setdefault(ip, r)
        for hid, h in self.hosts.items():
            self.ip_to_node.setdefault(h["ip"], hid)
            if h.get("gateway"):
                self.ip_to_node.setdefault(h["gateway"], h["router"])

    @classmethod
    def from_backend(cls, links: List[Dict[str, Any]], hosts: List[Dict[str, Any]], loopbacks: Dict[str, str],
                     l2_nodes: Sequence[str] = (), sids: Optional[Dict[str, int]] = None,
                     no_transit: Sequence[str] = (), container_prefix: str = "clab-sr-project-"):
        """Build from the active topology (backend/topologies): every lab link (IS-IS, eBGP, IXP ports)."""
        return cls(
            links=[{k: l.get(k) for k in ("id", "source", "target", "src_intf", "tgt_intf", "src_ip", "tgt_ip",
                                          "capacity_mbps")} for l in links],
            hosts={h["id"]: {"router": h["router"], "subnet": h["subnet"], "ip": h["ip"], "gateway": h.get("gateway"),
                             "vrf": h.get("vrf")} for h in hosts},
            loopbacks=dict(loopbacks),
            container_prefix=container_prefix,
            l2_nodes=set(l2_nodes),
            sids=dict(sids or {}),
            isis_links=[{"id": l["id"], "source": l["source"], "target": l["target"], "metric": l.get("metric", 10)}
                        for l in links if l.get("isis", True)],
            no_transit=set(no_transit),
        )

    def l3_path(self, path: List[str]) -> List[str]:
        """The path as IP hops (L2 fabric nodes such as the IXP bridge removed)."""
        return [n for n in path if n not in self.l2_nodes]

    def container(self, node: str) -> str:
        return f"{self.container_prefix}{node}"

    def hop(self, a: str, b: str) -> Tuple[str, str, str]:
        """(link id, outgoing interface on a, next-hop IP on b) for adjacent routers a -> b
        (also across an L2 fabric: BR1 -> PEER-A over the IXP bridge)."""
        if (a, b) not in self._by_pair and (a, b) in self._l2_pairs:
            return self._l2_pairs[(a, b)]
        l, d = self._by_pair[(a, b)]
        return (l["id"], l["src_intf"], l["tgt_ip"]) if d == "fwd" else (l["id"], l["tgt_intf"], l["src_ip"])

    def link(self, a: str, b: str) -> Optional[Dict[str, Any]]:
        v = self._by_pair.get((a, b))
        return v[0] if v else None

    def router_prefixes(self, router: str) -> List[str]:
        """Everything that 'lives' behind a router: its host LANs and its loopback."""
        return [h["subnet"] for h in self.hosts.values() if h["router"] == router] + [f"{self.loopbacks[router]}/32"]

    def endpoint(self, router: str, host: Optional[str] = None) -> Dict[str, Any]:
        """Prefixes to steer and where to probe from/to for an intent endpoint."""
        if host and host in self.hosts:
            h = self.hosts[host]
            return {"router": h["router"], "host": host, "prefixes": [h["subnet"]], "probe_node": host,
                    "probe_ip": h["ip"], "probe_src": None}
        lan_host = next((hid for hid, h in self.hosts.items() if h["router"] == router), None)
        return {"router": router, "host": None, "prefixes": self.router_prefixes(router),
                "probe_node": router, "probe_ip": self.loopbacks[router], "probe_src": self.loopbacks[router],
                "lan_host": lan_host}


# ------------------------------------------------------------------- planning
def build_plan(lab: LabModel, path: List[str], src_prefixes: Sequence[str], dst_prefixes: Sequence[str],
               table: int, priority: int, bidirectional: bool = True) -> List[Dict[str, Any]]:
    """Per-router entries that pin traffic src->dst (and back) onto ``path``."""
    entries: List[Dict[str, Any]] = []
    path = lab.l3_path(path)

    def add(router: str, nxt: str, frm: Sequence[str], to: Sequence[str], direction: str) -> None:
        link_id, dev, via = lab.hop(router, nxt)
        entries.append({
            "router": router, "direction": direction, "next_hop_router": nxt, "link": link_id,
            "dev": dev, "via": via, "table": table, "priority": priority,
            "rules": [{"from": s, "to": d} for s in frm for d in to],
            "routes": [{"dst": d, "via": via, "dev": dev} for d in to],
        })

    for i in range(len(path) - 1):
        add(path[i], path[i + 1], src_prefixes, dst_prefixes, "forward")
    if bidirectional:
        for i in range(len(path) - 1, 0, -1):
            add(path[i], path[i - 1], dst_prefixes, src_prefixes, "reverse")
    return entries


def plan_commands(entry: Dict[str, Any]) -> List[List[str]]:
    t, p = str(entry["table"]), str(entry["priority"])
    cmds = [["ip", "route", "replace", r["dst"]] + (["encap", "mpls", "/".join(str(x) for x in r["labels"])]
                                                     if r.get("labels") else [])
            + ["via", r["via"], "dev", r["dev"], "table", t] for r in entry["routes"]]
    cmds += [["ip", "rule", "add", "from", ru["from"], "to", ru["to"], "lookup", t, "priority", p] for ru in entry["rules"]]
    g = str(entry["priority"] - GUARD_OFFSET)
    cmds += [["ip", "rule", "add", "from", ru["from"], "to", ru["to"], "iif", entry["dev"], "lookup", "main",
              "priority", g] for ru in entry["rules"]]
    return cmds


def withdraw_commands(entry: Dict[str, Any]) -> List[List[str]]:
    t, p = str(entry["table"]), str(entry["priority"])
    cmds = [["ip", "rule", "del", "from", ru["from"], "to", ru["to"], "lookup", t, "priority", p] for ru in entry["rules"]]
    g = str(entry["priority"] - GUARD_OFFSET)
    cmds += [["ip", "rule", "del", "from", ru["from"], "to", ru["to"], "iif", entry["dev"], "lookup", "main",
              "priority", g] for ru in entry["rules"]]
    cmds.append(["ip", "route", "flush", "table", t])
    return cmds


def parse_traceroute(text: str, lab: LabModel) -> List[str]:
    """Node names of the hops of a `traceroute -n` output ('*' for no reply)."""
    hops = []
    for line in text.splitlines():
        m = re.match(r"^\s*(\d+)\s+(.*)$", line)
        if not m:
            continue
        ip = next((t for t in m.group(2).split() if re.match(r"^\d+\.\d+\.\d+\.\d+$", t)), None)
        hops.append(lab.ip_to_node.get(ip, ip) if ip else "*")
    return hops


def routers_of(hops: List[str], lab: LabModel) -> List[str]:
    """Router path of a traceroute (host hops dropped, consecutive duplicates merged)."""
    out: List[str] = []
    for h in hops:
        if h in lab.hosts:
            continue
        if not out or out[-1] != h:
            out.append(h)
    return out


# ------------------------------------------------------------------- deployer
class PolicyRoutingDeployer:
    def __init__(self, lab: LabModel, runner: Runner = default_runner, state_path: Optional[str] = None):
        self.lab = lab
        self.run = runner
        self.state_path = state_path or os.environ.get("POLICY_DEPLOY_STATE") or DEFAULT_STATE_PATH
        self._lock = threading.RLock()
        self.state = self._load()

    # ----------------------------------------------------------- persistence
    def _load(self) -> Dict[str, Any]:
        if self.state_path != ":memory:" and os.path.exists(self.state_path):
            try:
                with open(self.state_path) as fh:
                    return json.load(fh)
            except Exception:
                pass
        return {"seq": 0, "deployments": {}}

    def _save(self) -> None:
        if self.state_path == ":memory:":
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.state_path)), exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(self.state, fh, indent=1)
        os.replace(tmp, self.state_path)

    def deployments(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return json.loads(json.dumps(self.state["deployments"]))

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            d = self.state["deployments"].get(key)
            return json.loads(json.dumps(d)) if d else None

    # -------------------------------------------------------------- dataplane
    def _exec(self, node: str, cmd: List[str], timeout: int = 10) -> Tuple[bool, str, str]:
        return self.run(["docker", "exec", self.lab.container(node)] + cmd, timeout)

    def _apply_entries(self, entries: List[Dict[str, Any]]) -> List[str]:
        errors = []

        def one(e):
            errs = []
            for c in plan_commands(e):
                ok, _, err = self._exec(e["router"], c)
                if not ok and "File exists" not in err:
                    errs.append(f"{e['router']}: {' '.join(c)}: {err}")
            return errs

        with ThreadPoolExecutor(max_workers=8) as ex:
            for errs in ex.map(one, entries):
                errors.extend(errs)
        return errors

    def _withdraw_entries(self, entries: List[Dict[str, Any]]) -> None:
        def one(e):
            for c in withdraw_commands(e):
                self._exec(e["router"], c)

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(one, entries))

    def probe_path(self, src_ep: Dict[str, Any], dst_ep: Dict[str, Any]) -> Dict[str, Any]:
        cmd = ["traceroute", "-n", "-q", "1", "-w", "1", "-m", "12"]
        if src_ep.get("probe_src"):
            cmd += ["-s", src_ep["probe_src"]]
        ok, out, err = self._exec(src_ep["probe_node"], cmd + [dst_ep["probe_ip"]], timeout=20)
        hops = parse_traceroute(out, self.lab)
        return {"ok": ok, "hops": hops, "routers": routers_of(hops, self.lab), "raw": out.strip(),
                "error": None if ok else err, "from": src_ep["probe_node"], "to": dst_ep["probe_ip"]}

    def probe_sla(self, src_ep: Dict[str, Any], dst_ep: Dict[str, Any], count: int = 5) -> Dict[str, Any]:
        cmd = ["ping", "-n", "-c", str(count), "-i", "0.2", "-W", "1"]
        if src_ep.get("probe_src"):
            cmd += ["-I", src_ep["probe_src"]]
        ok, out, _ = self._exec(src_ep["probe_node"], cmd + [dst_ep["probe_ip"]], timeout=15)
        loss = re.search(r"([\d.]+)% packet loss", out)
        rtt = re.search(r"= [\d.]+/([\d.]+)/([\d.]+)", out)
        return {"loss_pct": float(loss.group(1)) if loss else 100.0,
                "rtt_avg_ms": float(rtt.group(1)) if rtt else None,
                "rtt_max_ms": float(rtt.group(2)) if rtt else None}

    # ----------------------------------------------------------------- deploy
    def deploy(self, key: str, path: List[str], src_ep: Dict[str, Any], dst_ep: Dict[str, Any],
               segment_list: Optional[List[int]] = None, bidirectional: bool = True,
               reason: str = "deploy", verify: bool = True) -> Dict[str, Any]:
        """Install (or replace, make-before-break) the policy for ``key``. Idempotent for an unchanged path."""
        with self._lock:
            old = self.state["deployments"].get(key)
            if old and old["path"] == path and old["src"]["prefixes"] == src_ep["prefixes"] \
                    and old["dst"]["prefixes"] == dst_ep["prefixes"]:
                missing = self._missing_entries(old)
                if missing:
                    self._apply_entries(missing)
                result = dict(old, idempotent=True, repaired=len(missing))
                if verify:
                    result["verification"] = self.verify(old)
                return result
            self.state["seq"] = (self.state.get("seq", 0) % (PRIO_RANGE[1] - PRIO_RANGE[0])) + 1
            seq = self.state["seq"]
            table, prio = TABLE_BASE + seq, PRIO_BASE - seq
        entries, extra = self._plan(path, src_ep["prefixes"], dst_ep["prefixes"], table, prio, bidirectional, seq)
        errors = self._apply_entries(entries)                      # make ...
        errors += self._after_apply(extra)
        if errors:
            # Partial install (a router unreachable, a command rejected): roll the new entries back so no
            # half-built path is left in the network. The previous policy (if any) was never touched and keeps
            # carrying the traffic; without one, traffic stays on IS-IS.
            partial = {"entries": entries, "sr": extra.get("sr"), "path": path}
            self._withdraw_entries(entries)
            try:
                self._withdraw_extra(partial)
            except Exception:  # pragma: no cover - best effort cleanup
                pass
            return {"key": key, "path": path, "errors": errors, "rolled_back": True, "entries": [],
                    "table": table, "priority": prio, "kept": {"path": old["path"], "table": old["table"]} if old else None,
                    "mechanism_note": extra.get("mechanism_note", MECHANISM_NOTE)}
        dep = {
            "key": key, "path": path, "segment_list": segment_list, "table": table, "priority": prio,
            "bidirectional": bidirectional, "src": src_ep, "dst": dst_ep, "entries": entries,
            "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "reason": reason,
            "mechanism": extra.get("mechanism", MECHANISM), "mechanism_note": extra.get("mechanism_note", MECHANISM_NOTE),
            "sr": extra.get("sr"), "errors": errors,
            "replaced": {"path": old["path"], "table": old["table"]} if old else None,
        }
        if old:
            self._withdraw_entries(old["entries"])                 # ... before break
            self._withdraw_extra(old)
        with self._lock:
            self.state["deployments"][key] = dep
            self._save()
        result = dict(dep)
        if verify:
            result["verification"] = self.verify(dep)
        return result

    def verify(self, dep: Dict[str, Any]) -> Dict[str, Any]:
        tr = self.probe_path(dep["src"], dep["dst"])
        tr["matches_policy"] = tr["routers"] == self.lab.l3_path(dep["path"])
        return tr

    def withdraw(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            dep = self.state["deployments"].pop(key, None)
            self._save()
        if dep:
            self._withdraw_entries(dep["entries"])
            self._withdraw_extra(dep)
        return dep

    # ------------------------------------------------------- mechanism hooks
    def _plan(self, path, src_prefixes, dst_prefixes, table, prio, bidirectional, seq):
        return build_plan(self.lab, path, src_prefixes, dst_prefixes, table, prio, bidirectional), {}

    def _after_apply(self, extra: Dict[str, Any]) -> List[str]:
        return []

    def _withdraw_extra(self, dep: Dict[str, Any]) -> None:
        return None

    def probe_bgp(self, routers: Sequence[str]) -> Dict[str, Any]:
        """BGP session state on ``routers`` (``show bgp summary json``); {} when no router runs bgpd."""
        out: Dict[str, Any] = {}
        for r in routers:
            ok, txt, err = self._exec(r, ["vtysh", "-c", "show bgp ipv4 unicast summary json"], timeout=8)
            if not ok:
                continue
            try:
                peers = (json.loads(txt or "{}").get("peers") or {})
            except Exception:
                continue
            out[r] = {ip: {"state": p.get("state"), "remote_as": p.get("remoteAs"), "description": p.get("desc"),
                           "pfx_rcd": p.get("pfxRcd")} for ip, p in peers.items()}
        return out

    # -------------------------------------------------------------- reconcile
    def _rule_lines(self, router: str) -> List[str]:
        ok, out, _ = self._exec(router, ["ip", "rule", "show"])
        return [l.strip() for l in out.splitlines()]

    def _installed_rules(self, router: str, lines: Optional[List[str]] = None) -> List[Tuple[int, str, str, int]]:
        rules = []
        for line in (lines if lines is not None else self._rule_lines(router)):
            m = re.match(r"^(\d+):\s+from (\S+) to (\S+) lookup (\d+)", line)
            if m:
                rules.append((int(m.group(1)), m.group(2), m.group(3), int(m.group(4))))
        return rules

    def _installed_guards(self, router: str, lines: Optional[List[str]] = None) -> List[Tuple[int, str, str, str]]:
        guards = []
        for line in (lines if lines is not None else self._rule_lines(router)):
            m = re.match(r"^(\d+):\s+from (\S+) to (\S+) iif (\S+) lookup main", line)
            if m and GUARD_RANGE[0] <= int(m.group(1)) <= GUARD_RANGE[1]:
                guards.append((int(m.group(1)), m.group(2), m.group(3), m.group(4)))
        return guards

    def _missing_entries(self, dep: Dict[str, Any]) -> List[Dict[str, Any]]:
        missing = []
        for e in dep["entries"]:
            lines = self._rule_lines(e["router"])
            have = {(p, f, t) for p, f, t, _ in self._installed_rules(e["router"], lines)}
            guards = {(p, f, t, i) for p, f, t, i in self._installed_guards(e["router"], lines)}
            ok, routes, _ = self._exec(e["router"], ["ip", "route", "show", "table", str(e["table"])])
            need_rules = any((e["priority"], r["from"], r["to"]) not in have for r in e["rules"]) or \
                any((e["priority"] - GUARD_OFFSET, r["from"], r["to"], e["dev"]) not in guards for r in e["rules"])
            need_routes = any(r["dst"].split("/")[0] not in routes for r in e["routes"])
            if need_rules or need_routes:
                missing.append(e)
        return missing

    def reconcile(self, routers: Sequence[str]) -> Dict[str, Any]:
        """Re-install recorded policies that are missing and remove orphaned intent rules."""
        report = {"repaired": {}, "orphans_removed": []}
        deps = self.deployments()
        for key, dep in deps.items():
            missing = self._missing_entries(dep)
            if missing:
                self._apply_entries(missing)
                report["repaired"][key] = [e["router"] for e in missing]
        known = {(e["router"], e["priority"], r["from"], r["to"]) for d in deps.values() for e in d["entries"]
                 for r in e["rules"]}
        known_guards = {(e["router"], e["priority"] - GUARD_OFFSET, r["from"], r["to"], e["dev"])
                        for d in deps.values() for e in d["entries"] for r in e["rules"]}
        for router in routers:
            lines = self._rule_lines(router)
            for prio, frm, to, dev in self._installed_guards(router, lines):
                if (router, prio, frm, to, dev) not in known_guards:
                    self._exec(router, ["ip", "rule", "del", "from", frm, "to", to, "iif", dev, "lookup", "main",
                                        "priority", str(prio)])
                    report["orphans_removed"].append(f"{router}: guard {prio} {frm}->{to} iif {dev}")
            for prio, frm, to, table in self._installed_rules(router, lines):
                if PRIO_RANGE[0] <= prio <= PRIO_RANGE[1] and (router, prio, frm, to) not in known:
                    self._exec(router, ["ip", "rule", "del", "from", frm, "to", to, "lookup", str(table),
                                        "priority", str(prio)])
                    self._exec(router, ["ip", "route", "flush", "table", str(table)])
                    report["orphans_removed"].append(f"{router}: {prio} {frm}->{to} table {table}")
        return report


# =========================================================== SR-MPLS mode
SR_MECHANISM = "sr-mpls"
SR_MECHANISM_NOTE = ("SR-MPLS: the headend pushes the computed segment list (node SIDs) for this intent's "
                     "source/destination prefixes (ip rule + 'encap mpls' route in the policy table); the core "
                     "label-switches on the IS-IS SR node SIDs (FRR LFIB). A matching FRR pathd SR-TE policy "
                     "(color, endpoint = egress loopback, explicit segment list) is configured on the headend. "
                     "Hops outside the SR domain (eBGP/IXP) are pinned with policy routing.")
COLOR_BASE = 1000


def _unique_spt(lab: LabModel, src: str, down_links: Sequence[str] = ()) -> Dict[str, Any]:
    """Dijkstra over the IS-IS links from ``src``: dist, #shortest paths (capped at 2) and predecessor."""
    import heapq
    adj: Dict[str, List[Tuple[str, int, str]]] = {}
    for l in lab.isis_links:
        if l["id"] in down_links:
            continue
        adj.setdefault(l["source"], []).append((l["target"], l["metric"], l["id"]))
        adj.setdefault(l["target"], []).append((l["source"], l["metric"], l["id"]))
    dist, count, pred = {src: 0}, {src: 1}, {src: None}
    heap = [(0, src)]
    done = set()
    while heap:
        d, n = heapq.heappop(heap)
        if n in done:
            continue
        done.add(n)
        if n != src and n in lab.no_transit:
            continue                           # overload bit: reachable, never transit
        for nb, m, _ in adj.get(n, []):
            nd = d + m
            if nb not in dist or nd < dist[nb]:
                dist[nb], count[nb], pred[nb] = nd, count[n], n
                heapq.heappush(heap, (nd, nb))
            elif nd == dist[nb]:
                count[nb] = min(2, count[nb] + count[n])
    return {"dist": dist, "count": count, "pred": pred}


def compress_segments(lab: LabModel, path: List[str], down_links: Sequence[str] = ()) -> Optional[List[str]]:
    """Fewest node-SID segments that steer exactly along ``path`` (all routers with SIDs).

    From each node, jump to the farthest node of the path whose IGP shortest path from here is unique
    and is exactly that stretch of the path, in the current topology and in the full one (so the list
    stays on the path when the down links recover). None if some stretch cannot be expressed with node SIDs
    (an adjacency SID would be needed).
    """
    if any(n not in lab.sids for n in path[1:]):
        return None

    def follows(spt, j, i):
        t = path[j]
        if spt["count"].get(t) != 1:
            return False
        walk, n = [t], t
        while spt["pred"].get(n) is not None:
            n = spt["pred"][n]
            walk.append(n)
        return list(reversed(walk)) == path[i:j + 1]

    segs, i = [], 0
    while i < len(path) - 1:
        # A segment must follow the path both now (with the down links) and once they recover: a list
        # compressed only against the degraded IGP would be pulled off the path when a link comes back.
        spts = [_unique_spt(lab, path[i], down_links)]
        if down_links:
            spts.append(_unique_spt(lab, path[i], ()))
        best = None
        for j in range(len(path) - 1, i, -1):
            if all(follows(spt, j, i) for spt in spts):
                best = j
                break
        if best is None:
            return None
        segs.append(path[best])
        i = best
    return segs


def _sr_run(lab: LabModel, path: List[str]) -> Tuple[int, int]:
    """(start, end) indices of the first maximal stretch of routers that are in the SR domain."""
    idx = [i for i, n in enumerate(path) if n in lab.sids]
    if not idx:
        return -1, -1
    s = e = idx[0]
    while e + 1 < len(path) and path[e + 1] in lab.sids:
        e += 1
    return s, e


def build_sr_plan(lab: LabModel, path: List[str], src_prefixes: Sequence[str], dst_prefixes: Sequence[str],
                  table: int, priority: int, bidirectional: bool = True, seq: int = 0,
                  down_links: Sequence[str] = ()) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Entries (headend label push + policy routing outside the SR domain) and the SR policies."""
    entries: List[Dict[str, Any]] = []
    policies: List[Dict[str, Any]] = []
    path = lab.l3_path(path)

    def pr(router, nxt, frm, to, direction):
        link_id, dev, via = lab.hop(router, nxt)
        entries.append({"router": router, "direction": direction, "next_hop_router": nxt, "link": link_id,
                        "dev": dev, "via": via, "table": table, "priority": priority, "kind": "policy-routing",
                        "rules": [{"from": s, "to": d} for s in frm for d in to],
                        "routes": [{"dst": d, "via": via, "dev": dev} for d in to]})

    def one_direction(p, frm, to, direction):
        s_i, e_i = _sr_run(lab, p)
        if s_i < 0 or e_i - s_i < 1:
            for i in range(len(p) - 1):
                pr(p[i], p[i + 1], frm, to, direction)
            return
        for i in range(0, s_i):                               # lead (outside the SR domain)
            pr(p[i], p[i + 1], frm, to, direction)
        run = p[s_i:e_i + 1]
        segs = compress_segments(lab, run, down_links)
        if segs is None:                                      # not expressible with node SIDs
            for i in range(s_i, e_i):
                pr(p[i], p[i + 1], frm, to, direction)
        else:
            head, nxt = run[0], run[1]
            labels = [lab.sids[x] for x in segs]
            push = labels[1:] if segs[0] == nxt else labels   # adjacent first segment: implicit null
            link_id, dev, via = lab.hop(head, nxt)
            entries.append({"router": head, "direction": direction, "next_hop_router": nxt, "link": link_id,
                            "dev": dev, "via": via, "table": table, "priority": priority, "kind": "sr-headend",
                            "labels": push, "segments": segs, "sr_run": run,
                            "rules": [{"from": s, "to": d} for s in frm for d in to],
                            "routes": [{"dst": d, "via": via, "dev": dev, "labels": push} for d in to]})
            policies.append({"headend": head, "endpoint": lab.loopbacks.get(run[-1]), "egress": run[-1],
                             "color": COLOR_BASE + 2 * seq + (0 if direction == "forward" else 1),
                             "name": f"intent-{seq}-{direction[:3]}", "segment_list": f"INTENT{seq}{direction[0].upper()}",
                             "labels": labels, "segments": segs, "pushed": push, "direction": direction})
        for i in range(e_i, len(p) - 1):                      # tail (eBGP / IXP / external)
            pr(p[i], p[i + 1], frm, to, direction)

    one_direction(path, src_prefixes, dst_prefixes, "forward")
    if bidirectional:
        one_direction(list(reversed(path)), dst_prefixes, src_prefixes, "reverse")
    return entries, policies


def pathd_commands(pol: Dict[str, Any]) -> List[str]:
    cmd = ["vtysh", "-c", "configure terminal", "-c", "segment-routing", "-c", "traffic-eng",
           "-c", f"segment-list {pol['segment_list']}"]
    for i, lbl in enumerate(pol["labels"], start=1):
        cmd += ["-c", f"index {i * 10} mpls label {lbl}"]
    cmd += ["-c", "exit", "-c", f"policy color {pol['color']} endpoint {pol['endpoint']}", "-c", f"name {pol['name']}",
            "-c", f"candidate-path preference 100 name EXPLICIT explicit segment-list {pol['segment_list']}", "-c", "end"]
    return cmd


def pathd_withdraw_commands(pol: Dict[str, Any]) -> List[str]:
    return ["vtysh", "-c", "configure terminal", "-c", "segment-routing", "-c", "traffic-eng",
            "-c", f"no policy color {pol['color']} endpoint {pol['endpoint']}",
            "-c", f"no segment-list {pol['segment_list']}", "-c", "end"]


def parse_mpls_route(text: str) -> List[Dict[str, Any]]:
    """Nexthops of ``ip -M route show <label>``: [{out_labels: [...], via, dev}] (empty out_labels = pop)."""
    hops = []
    for m in re.finditer(r"(?:as to (\S+) )?via inet (\d+\.\d+\.\d+\.\d+) dev (\S+)", text):
        out = [int(x) for x in m.group(1).split("/")] if m.group(1) and m.group(1)[0].isdigit() else []
        hops.append({"out_labels": out, "via": m.group(2), "dev": m.group(3)})
    return hops


class SrMplsDeployer(PolicyRoutingDeployer):
    """SR-MPLS when the routers' kernel forwards MPLS, per-hop policy routing otherwise (checked at runtime)."""

    def __init__(self, lab: LabModel, runner: Runner = default_runner, state_path: Optional[str] = None,
                 down_links: Optional[Callable[[], Sequence[str]]] = None):
        super().__init__(lab, runner, state_path)
        self.down_links = down_links or (lambda: ())
        self._mpls_cache: Tuple[float, Optional[bool]] = (0.0, None)

    def mpls_available(self) -> bool:
        t, v = self._mpls_cache
        if v is not None and time.time() - t < 60:
            return v
        probe = next(iter(self.lab.sids), None)
        ok = False
        if probe:
            good, out, _ = self._exec(probe, ["cat", "/proc/sys/net/mpls/platform_labels"], timeout=5)
            ok = good and out.strip().isdigit() and int(out.strip()) > 0
        self._mpls_cache = (time.time(), ok)
        return ok

    def dataplane_status(self) -> Dict[str, Any]:
        on = self.mpls_available()
        return {"mode": SR_MECHANISM if on else MECHANISM, "mpls_kernel": on,
                "detail": "net.mpls.platform_labels > 0 on the SR routers" if on else
                          "no MPLS forwarding in the kernel (CONFIG_MPLS_ROUTING) - per-hop policy routing"}

    def _plan(self, path, src_prefixes, dst_prefixes, table, prio, bidirectional, seq):
        if not self.mpls_available():
            return super()._plan(path, src_prefixes, dst_prefixes, table, prio, bidirectional, seq)
        entries, policies = build_sr_plan(self.lab, path, src_prefixes, dst_prefixes, table, prio, bidirectional,
                                          seq, list(self.down_links() or ()))
        if not policies:   # nothing could be expressed as SR: plain policy routing
            return entries, {}
        return entries, {"mechanism": SR_MECHANISM, "mechanism_note": SR_MECHANISM_NOTE,
                         "sr": {"policies": policies}}

    def _after_apply(self, extra: Dict[str, Any]) -> List[str]:
        errors = []
        for pol in (extra.get("sr") or {}).get("policies", []):
            ok, out, err = self._exec(pol["headend"], pathd_commands(pol), timeout=10)
            pol["pathd_configured"] = ok and "%" not in (out or "")
            if not pol["pathd_configured"]:
                errors.append(f"{pol['headend']}: pathd policy {pol['color']}: {(err or out).strip()}")
            ok, out, _ = self._exec(pol["headend"], ["vtysh", "-c", f"show sr-te policy detail"], timeout=8)
            pol["pathd_state"] = (out or "").strip()[-1500:]
        return errors

    def _withdraw_extra(self, dep: Dict[str, Any]) -> None:
        for pol in (dep.get("sr") or {}).get("policies", []):
            self._exec(pol["headend"], pathd_withdraw_commands(pol), timeout=10)

    def lfib_walk(self, head: str, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Follow the pushed label stack through each router's MPLS table (``ip -M route``)."""
        visited, stack = [head], list(entry.get("labels") or [])
        cur = self.lab.ip_to_node.get(entry["via"], entry["next_hop_router"])
        visited.append(cur)
        steps = []
        for _ in range(16):
            if not stack:
                break
            ok, out, err = self._exec(cur, ["ip", "-M", "route", "show", str(stack[0])], timeout=5)
            hops = parse_mpls_route(out)
            if not hops:
                return {"ok": False, "routers": visited, "steps": steps,
                        "error": f"{cur}: no MPLS route for label {stack[0]} ({(err or out).strip()})"}
            h = hops[0]
            steps.append({"router": cur, "in_label": stack[0], "out_labels": h["out_labels"], "via": h["via"],
                          "dev": h["dev"], "ecmp": len(hops) > 1})
            stack = h["out_labels"] + stack[1:]
            cur = self.lab.ip_to_node.get(h["via"], h["via"])
            visited.append(cur)
        return {"ok": True, "routers": visited, "steps": steps, "error": None}

    def verify(self, dep: Dict[str, Any]) -> Dict[str, Any]:
        tr = self.probe_path(dep["src"], dep["dst"])
        if dep.get("mechanism") == SR_MECHANISM:
            walks = []
            for e in dep["entries"]:
                if e.get("kind") == "sr-headend" and e["direction"] == "forward":
                    w = self.lfib_walk(e["router"], e)
                    walks.append(dict(w, headend=e["router"], expected=e.get("sr_run")))
                    tr["routers"] = merge_sr_trace(tr["routers"], w["routers"])
            tr["label_walks"] = walks
            tr["labels_ok"] = all(w["ok"] and w["routers"] == w["expected"] for w in walks)
        tr["matches_policy"] = tr["routers"] == self.lab.l3_path(dep["path"]) and tr.get("labels_ok", True)
        return tr

    def probe_path(self, src_ep: Dict[str, Any], dst_ep: Dict[str, Any]) -> Dict[str, Any]:
        tr = super().probe_path(src_ep, dst_ep)
        # assurance calls probe_path directly: fill in the label-switched core of an SR deployment
        for dep in self.deployments().values():
            if dep.get("mechanism") == SR_MECHANISM and dep["src"] == src_ep and dep["dst"] == dst_ep:
                for e in dep["entries"]:
                    if e.get("kind") == "sr-headend" and e["direction"] == "forward":
                        w = self.lfib_walk(e["router"], e)
                        tr["routers"] = merge_sr_trace(tr["routers"], w["routers"])
                        tr.setdefault("label_walks", []).append(w)
        return tr


def merge_sr_trace(trace_routers: List[str], walk: List[str]) -> List[str]:
    """Insert the label-switched hops (invisible to traceroute with ip_ttl_propagate=0) into a trace."""
    if len(walk) < 2 or walk[0] not in trace_routers:
        return trace_routers
    k = trace_routers.index(walk[0])
    rest = [r for r in trace_routers[k + 1:]]
    while rest and rest[0] == "*":
        rest.pop(0)
    if rest and rest[0] == walk[-1]:
        return trace_routers[:k] + walk + rest[1:]
    return trace_routers
