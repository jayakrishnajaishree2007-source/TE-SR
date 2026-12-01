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
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

MECHANISM = "linux-policy-routing"
MECHANISM_NOTE = ("Steered via Linux policy routing on every hop (ip rule + per-policy route table). "
                  "SR segment list computed; MPLS dataplane unavailable in the WSL kernel, so no label stack is pushed.")
PRIO_BASE = 30000      # rule priority = PRIO_BASE - seq (lower number wins -> newer policy wins)
TABLE_BASE = 20000     # route table   = TABLE_BASE + seq
PRIO_RANGE = (20001, 29999)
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
    loopbacks: Dict[str, str]                       # router -> 10.0.0.n
    container_prefix: str = "clab-sr-project-"
    ip_to_node: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._by_pair = {}
        for l in self.links:
            self._by_pair[(l["source"], l["target"])] = (l, "fwd")
            self._by_pair[(l["target"], l["source"])] = (l, "rev")
            self.ip_to_node.setdefault(l["src_ip"], l["source"])
            self.ip_to_node.setdefault(l["tgt_ip"], l["target"])
        for r, ip in self.loopbacks.items():
            self.ip_to_node.setdefault(ip, r)
        for hid, h in self.hosts.items():
            self.ip_to_node.setdefault(h["ip"], hid)
            if h.get("gateway"):
                self.ip_to_node.setdefault(h["gateway"], h["router"])

    @classmethod
    def from_backend(cls, isis_links: List[Dict[str, Any]], hosts: List[Dict[str, Any]], router_ids: List[str]):
        return cls(
            links=[{k: l[k] for k in ("id", "source", "target", "src_intf", "tgt_intf", "src_ip", "tgt_ip", "capacity_mbps")}
                   for l in isis_links],
            hosts={h["id"]: {"router": h["router"], "subnet": h["subnet"], "ip": h["ip"], "gateway": h.get("gateway")}
                   for h in hosts},
            loopbacks={r: f"10.0.0.{int(r[1:])}" for r in router_ids},
        )

    def container(self, node: str) -> str:
        return f"{self.container_prefix}{node}"

    def hop(self, a: str, b: str) -> Tuple[str, str, str]:
        """(link id, outgoing interface on a, next-hop IP on b) for adjacent routers a -> b."""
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
    cmds = [["ip", "route", "replace", r["dst"], "via", r["via"], "dev", r["dev"], "table", t] for r in entry["routes"]]
    cmds += [["ip", "rule", "add", "from", ru["from"], "to", ru["to"], "lookup", t, "priority", p] for ru in entry["rules"]]
    return cmds


def withdraw_commands(entry: Dict[str, Any]) -> List[List[str]]:
    t, p = str(entry["table"]), str(entry["priority"])
    cmds = [["ip", "rule", "del", "from", ru["from"], "to", ru["to"], "lookup", t, "priority", p] for ru in entry["rules"]]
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
        entries = build_plan(self.lab, path, src_ep["prefixes"], dst_ep["prefixes"], table, prio, bidirectional)
        errors = self._apply_entries(entries)                      # make ...
        dep = {
            "key": key, "path": path, "segment_list": segment_list, "table": table, "priority": prio,
            "bidirectional": bidirectional, "src": src_ep, "dst": dst_ep, "entries": entries,
            "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "reason": reason,
            "mechanism": MECHANISM, "mechanism_note": MECHANISM_NOTE, "errors": errors,
            "replaced": {"path": old["path"], "table": old["table"]} if old else None,
        }
        if old:
            self._withdraw_entries(old["entries"])                 # ... before break
        with self._lock:
            self.state["deployments"][key] = dep
            self._save()
        result = dict(dep)
        if verify:
            result["verification"] = self.verify(dep)
        return result

    def verify(self, dep: Dict[str, Any]) -> Dict[str, Any]:
        tr = self.probe_path(dep["src"], dep["dst"])
        tr["matches_policy"] = tr["routers"] == dep["path"]
        return tr

    def withdraw(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            dep = self.state["deployments"].pop(key, None)
            self._save()
        if dep:
            self._withdraw_entries(dep["entries"])
        return dep

    # -------------------------------------------------------------- reconcile
    def _installed_rules(self, router: str) -> List[Tuple[int, str, str, int]]:
        ok, out, _ = self._exec(router, ["ip", "rule", "show"])
        rules = []
        for line in out.splitlines():
            m = re.match(r"^(\d+):\s+from (\S+) to (\S+) lookup (\d+)", line.strip())
            if m:
                rules.append((int(m.group(1)), m.group(2), m.group(3), int(m.group(4))))
        return rules

    def _missing_entries(self, dep: Dict[str, Any]) -> List[Dict[str, Any]]:
        missing = []
        for e in dep["entries"]:
            have = {(p, f, t) for p, f, t, _ in self._installed_rules(e["router"])}
            ok, routes, _ = self._exec(e["router"], ["ip", "route", "show", "table", str(e["table"])])
            need_rules = any((e["priority"], r["from"], r["to"]) not in have for r in e["rules"])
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
        for router in routers:
            for prio, frm, to, table in self._installed_rules(router):
                if PRIO_RANGE[0] <= prio <= PRIO_RANGE[1] and (router, prio, frm, to) not in known:
                    self._exec(router, ["ip", "rule", "del", "from", frm, "to", to, "lookup", str(table),
                                        "priority", str(prio)])
                    self._exec(router, ["ip", "route", "flush", "table", str(table)])
                    report["orphans_removed"].append(f"{router}: {prio} {frm}->{to} table {table}")
        return report
