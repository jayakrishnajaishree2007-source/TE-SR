"""Fault injection and real link load on the running lab.

Used by the training campaign (``tools/chaos/campaign.py``) and by the dashboard's what-if demo
(``/api/lab/faults``): make a link lossy, take it down, or push real TCP traffic over it past its shaped
capacity, for a limited time, and undo it afterwards.

* loss        iptables ``-m statistic --mode random`` drop on both ends of the link (a dirty optic)
* down        ``ip link set down`` on one end (both ends lose carrier; BFD/IS-IS notice in ~300 ms)
* congest     iperf3 TCP between the two ends of the link at N% of its shaped (tbf) capacity
"""

from __future__ import annotations

import os
import random
import re
import threading
import time
import subprocess
from typing import Any, Dict, List, Optional

from .dataplane import LabModel, Runner, default_runner


IPERF_IMAGE = os.environ.get("CHAOS_IPERF_IMAGE", "te-sr-host:local")




class LabFaults:
    """Fault injection and link load on the Containerlab lab (iptables loss, link down, iperf3 load)."""

    def __init__(self, lab: LabModel, runner: Runner = default_runner):
        self.lab = lab
        self.run = runner
        self.has_iperf: Dict[str, bool] = {}
        self.sidecars: List[str] = []
        self.lock = threading.Lock()

    def ex(self, node: str, cmd: str, timeout: int = 15):
        return self.run(["docker", "exec", self.lab.container(node), "sh", "-c", cmd], timeout)

    # -------------------------------------------------------------- faults
    def chaos_chain(self, node: str) -> None:
        self.ex(node, "iptables -N CHAOS 2>/dev/null; iptables -C INPUT -j CHAOS 2>/dev/null || iptables -I INPUT -j CHAOS;"
                      " iptables -C FORWARD -j CHAOS 2>/dev/null || iptables -I FORWARD -j CHAOS")

    def _has_iptables(self, node: str) -> bool:
        key = "ipt:" + node
        if key not in self.has_iperf:
            ok, out, _ = self.ex(node, "command -v iptables")
            self.has_iperf[key] = ok and bool(out.strip())
        return self.has_iperf[key]

    def _shaper(self, node: str, intf: str) -> str:
        """The link's original tbf shaper ('rate .. burst .. latency ..'), remembered before netem goes on top."""
        key = f"tbf:{node}:{intf}"
        if key not in self.has_iperf:
            ok, out, _ = self.ex(node, f"tc qdisc show dev {intf}")
            m = re.search(r"tbf \S+ (?:root|parent \S+) .*?rate (\S+) burst (\S+) lat (\S+)", out or "")
            self.has_iperf[key] = f"rate {m.group(1)} burst {m.group(2)} latency {m.group(3)}" if m else ""
        return self.has_iperf[key]

    def set_loss(self, link: Dict[str, Any], pct: float) -> None:
        """Random drop on both ends of the link (each direction loses ``pct``).

        iptables statistic drop on ingress where the router image has iptables; otherwise (FRR images
        without iptables) netem loss on egress, with the link's tbf shaper re-attached under it."""
        for node, intf in ((link["target"], link["tgt_intf"]), (link["source"], link["src_intf"])):
            if self._has_iptables(node):
                self.chaos_chain(node)
                self.ex(node, f"iptables -S CHAOS | grep -- '-i {intf} ' | sed 's/^-A/-D/' | while read r; do iptables $r; done")
                if pct > 0:
                    self.ex(node, f"iptables -A CHAOS -i {intf} -m statistic --mode random --probability {pct / 100.0:.4f} -j DROP")
                continue
            shaper = self._shaper(node, intf)
            if pct > 0:
                cmd = f"tc qdisc replace dev {intf} root handle 1: netem loss {pct:.3f}%"
                if shaper:
                    cmd += f" && (tc qdisc replace dev {intf} parent 1: handle 2: tbf {shaper} 2>/dev/null || true)"
                self.ex(node, cmd)
            else:
                self.ex(node, f"tc qdisc replace dev {intf} root tbf {shaper}" if shaper
                        else f"tc qdisc del dev {intf} root 2>/dev/null; true")

    def set_link(self, link: Dict[str, Any], up: bool) -> None:
        self.ex(link["source"], f"ip link set dev {link['src_intf']} {'up' if up else 'down'}")

    # ------------------------------------------------------------- traffic
    def _iperf_ok(self, node: str) -> bool:
        if node not in self.has_iperf:
            ok, out, _ = self.ex(node, "command -v iperf3")
            self.has_iperf[node] = ok and bool(out.strip())
        return self.has_iperf[node]

    def iperf(self, node: str, args: str, detach: bool = True) -> None:
        """iperf3 inside the router (lab on the PC) or in a sidecar sharing its network namespace (cloud lab)."""
        if self._iperf_ok(node):
            self.run(["docker", "exec"] + (["-d"] if detach else []) + [self.lab.container(node), "sh", "-c", f"iperf3 {args}"])
            return
        name = f"chaos-{node}-{random.randrange(1 << 30):x}"
        with self.lock:
            self.sidecars.append(name)
        self.run(["docker", "run", "-d", "--rm", "--name", name, "--network", f"container:{self.lab.container(node)}",
             IPERF_IMAGE, "sh", "-c", f"iperf3 {args}"], 30)

    def ensure_servers(self, links: List[Dict[str, Any]]) -> None:
        """Two iperf3 servers per link (one for episodes, one for background), on the link's far end:
        an iperf3 server takes one client at a time."""
        self.ports = {}
        by_node: Dict[str, List[int]] = {}
        for i, l in enumerate(links):
            self.ports[l["id"]] = (5400 + 2 * i, 5401 + 2 * i)
            by_node.setdefault(l["target"], []).extend(self.ports[l["id"]])
        for node, ports in sorted(by_node.items()):
            if self._iperf_ok(node):
                for p in ports:
                    self.iperf(node, f"-s -D -p {p}")
            else:   # one sidecar runs all of the node's servers
                self.iperf(node, "-s -p " + " & iperf3 -s -p ".join(str(p) for p in ports) + " & wait")

    def flow(self, link: Dict[str, Any], mbps: float, seconds: float, background: bool = False) -> None:
        """Background: paced UDP. Load episodes: TCP paced at ``mbps`` (2 streams); above the shaped capacity
        TCP keeps the tbf queue full, which is what real congestion looks like (queueing delay, then drops)."""
        port = self.ports[link["id"]][1 if background else 0]
        proto = f"-u -b {max(0.1, mbps):.1f}M -l 1200" if background else f"-P 2 -b {max(0.1, mbps) / 2:.1f}M"
        self.iperf(link["source"], f"-c {link['tgt_ip']} -B {link['src_ip']} -p {port} {proto} "
                                   f"-t {max(1, int(seconds))} >/dev/null 2>&1")

    def cleanup(self, links: List[Dict[str, Any]]) -> None:
        for l in links:
            self.set_loss(l, 0)
            self.set_link(l, True)
        for node in {n for l in links for n in (l["source"], l["target"])}:
            self.ex(node, "iptables -F CHAOS 2>/dev/null; pkill -f 'iperf3 -c' 2>/dev/null; true")
        with self.lock:
            names, self.sidecars = list(self.sidecars), []
        if names:
            subprocess.run(["docker", "rm", "-f"] + names, capture_output=True)

    def stop_flows(self, link: Dict[str, Any]) -> None:
        """Stop the load flows towards this link's far end (episode port only)."""
        port = getattr(self, "ports", {}).get(link["id"], (None,))[0]
        if port is None:
            return
        self.ex(link["source"], f"pkill -f 'iperf3 -c {link['tgt_ip']} .* -p {port} ' 2>/dev/null; true")
        with self.lock:
            names = list(self.sidecars)
        for n in names:
            if n.startswith(f"chaos-{link['source']}-"):
                ok, out, _ = self.run(["docker", "inspect", "-f", "{{.Args}}", n], 10)
                if ok and f"-p {port} " in out:
                    self.run(["docker", "rm", "-f", n], 15)



def outage_from_ping(text: str, interval_ms: float) -> Dict[str, Any]:
    """Longest run of lost echo replies in a ping log, as milliseconds of data-plane outage."""
    seqs = sorted({int(m) for m in re.findall(r"seq=(\d+)", text or "")})
    sent = int(m.group(1)) if (m := re.search(r"(\d+) packets transmitted", text or "")) else (seqs[-1] + 1 if seqs else 0)
    if not seqs:
        return {"sent": sent, "received": 0, "lost": sent, "longest_gap_ms": None, "ok": False}
    got, longest, run = set(seqs), 0, 0
    for i in range(seqs[0], max(seqs[-1] + 1, sent)):
        run = 0 if i in got else run + 1
        longest = max(longest, run)
    return {"sent": sent, "received": len(seqs), "lost": max(0, sent - len(seqs)),
            "longest_gap_ms": round(longest * interval_ms), "ok": True}


class OutageProbe:
    """Pings host to host every 10 ms in the background, so a demo can show how long packets really stopped
    when a link was cut (the data-plane failover), apart from when the controller later moved the policy."""

    INTERVAL_MS = 10

    def __init__(self, faults: "LabFaults"):
        self.faults = faults
        self.last: Optional[Dict[str, Any]] = None
        self.lock = threading.Lock()

    def start(self, src_router: str, dst_router: str, seconds: float = 20.0) -> Dict[str, Any]:
        lab = self.faults.lab
        src = lab.endpoint(src_router)
        dst = lab.endpoint(dst_router)
        src_node = src.get("lan_host") or src.get("probe_node")
        dst_host = dst.get("lan_host")
        dst_ip = lab.hosts[dst_host]["ip"] if dst_host else dst.get("probe_ip")
        if not src_node or not dst_ip:
            raise ValueError("no probe endpoints for that path")
        count = int(max(1.0, min(seconds, 120.0)) * 1000 / self.INTERVAL_MS)
        rec = {"source": src_node, "destination": dst_ip, "started": time.time(), "seconds": seconds,
               "running": True, "result": None}
        with self.lock:
            self.last = rec

        def work():
            t0 = time.time()
            _ok, out, err = self.faults.ex(src_node, f"ping -i {self.INTERVAL_MS / 1000:.2f} -c {count} {dst_ip}",
                                           timeout=int(seconds) + 30)
            # busybox ping runs a little slower than asked: use the real spacing between echoes
            spacing = max(self.INTERVAL_MS, (time.time() - t0) * 1000 / max(1, count))
            res = outage_from_ping((out or "") + (err or ""), spacing)
            with self.lock:
                rec["result"], rec["running"] = res, False

        threading.Thread(target=work, daemon=True).start()
        return dict(rec)

    def status(self) -> Dict[str, Any]:
        with self.lock:
            return dict(self.last) if self.last else {"running": False, "result": None}


class FaultController:
    """Timed what-if faults for the dashboard demo: one active fault per link, undone when it expires."""

    KINDS = ("loss", "down", "congest")
    MAX_SECONDS = 600

    def __init__(self, faults: LabFaults, links: List[Dict[str, Any]]):
        self.faults = faults
        self.links = {l["id"]: l for l in links if l.get("src_ip") and l.get("tgt_ip")}
        self.active: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._servers = False

    def list(self) -> Dict[str, Any]:
        now = time.time()
        with self._lock:
            return {"active": [dict(v, remaining_s=round(max(0.0, v["until"] - now), 1)) for v in self.active.values()],
                    "links": sorted(self.links)}

    def start(self, link_id: str, kind: str, level: float = 0.0, seconds: float = 60.0) -> Dict[str, Any]:
        if link_id not in self.links:
            raise ValueError(f"unknown lab link {link_id!r}")
        if kind not in self.KINDS:
            raise ValueError(f"kind must be one of {self.KINDS}")
        seconds = max(5.0, min(float(seconds), self.MAX_SECONDS))
        l = self.links[link_id]
        self.clear(link_id)
        if kind == "loss":
            level = max(0.1, min(float(level or 5.0), 100.0))
            self.faults.set_loss(l, level)
        elif kind == "down":
            self.faults.set_link(l, False)
        else:
            level = max(10.0, min(float(level or 110.0), 200.0))
            if not self._servers:
                self.faults.ensure_servers(list(self.links.values()))
                self._servers = True
            self.faults.flow(l, l["capacity_mbps"] * level / 100.0, seconds)
        rec = {"link": link_id, "kind": kind, "level": level, "seconds": seconds, "started": time.time(),
               "until": time.time() + seconds, "a": l["source"], "b": l["target"], "capacity_mbps": l["capacity_mbps"]}
        timer = threading.Timer(seconds, self._expire, args=(link_id, rec["started"]))
        timer.daemon = True
        with self._lock:
            self.active[link_id] = rec
        timer.start()
        return rec

    def _expire(self, link_id: str, started: float) -> None:
        with self._lock:
            cur = self.active.get(link_id)
        if cur and cur["started"] == started:
            self.clear(link_id)

    def clear(self, link_id: Optional[str] = None) -> Dict[str, Any]:
        ids = [link_id] if link_id else list(self.active)
        cleared = []
        for lid in ids:
            with self._lock:
                rec = self.active.pop(lid, None)
            if not rec:
                continue
            l = self.links[lid]
            if rec["kind"] == "loss":
                self.faults.set_loss(l, 0)
            elif rec["kind"] == "down":
                self.faults.set_link(l, True)
            else:
                self.faults.stop_flows(l)
            cleared.append(lid)
        return {"cleared": cleared}


try:
    from pydantic import BaseModel

    class FaultRequest(BaseModel):
        """Body of POST /api/lab/faults. Module level: with ``from __future__ import annotations`` FastAPI
        resolves the annotation by name in the module globals, and a class local to the router factory
        would be taken for a query parameter (422 ``query.req``)."""
        link: str
        kind: str               # loss | down | congest
        level: float = 0.0      # loss %, or load as % of the link's shaped capacity
        seconds: float = 60.0
except ImportError:  # pragma: no cover - the engine works without the API layer
    FaultRequest = None  # type: ignore


def create_fault_router(ctrl: FaultController):
    from fastapi import APIRouter, HTTPException

    router = APIRouter(tags=["Lab what-if faults"])

    @router.get("/api/lab/faults")
    def list_faults():
        return ctrl.list()

    @router.post("/api/lab/faults")
    def start_fault(req: FaultRequest):
        try:
            return ctrl.start(req.link, req.kind, req.level, req.seconds)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.delete("/api/lab/faults")
    def clear_all():
        return ctrl.clear()

    @router.delete("/api/lab/faults/{link_id}")
    def clear_one(link_id: str):
        return ctrl.clear(link_id)

    probe = OutageProbe(ctrl.faults)

    @router.post("/api/lab/outage-probe")
    def start_probe(src: str, dst: str, seconds: float = 20.0):
        try:
            return probe.start(src, dst, seconds)
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @router.get("/api/lab/outage-probe")
    def probe_status():
        return probe.status()

    return router
