"""Telemetry -> dataset preparation -> ML risk, per link and per candidate path.

* Telemetry: every router's ``/proc/net/dev`` byte counters and interface
  operstate (one ``docker exec`` per router, in parallel), plus a short ping
  across every IS-IS link (link RTT / loss). Link rate = byte-counter delta
  between two samples, in the busier direction; utilisation = rate / the
  link's nominal capacity from the enterprise topology.
* Dataset preparation: the bottleneck link of a path (highest utilisation) is
  turned into the 20-feature vector the trained models expect with the
  backend's existing ``compute_telemetry_features`` (the same mapping the live
  telemetry sampler uses: measured throughput and utilisation in, the queue /
  latency / loss envelope of the training distribution out).
* ML prediction: the backend's ``predict_features_vector`` (champion gated
  XGBoost+MLP, plus XGBoost / RF / MLP) gives the congestion class.
  Failure risk is a rule on live state, not a model: a hop link down -> HIGH,
  link loss > 0 -> MEDIUM.
"""

from __future__ import annotations

import re
import threading
import os
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Sequence

from .dataplane import LabModel, Runner, default_runner

CONGESTION_PENALTY = {"LOW": 0.0, "MEDIUM": 40.0, "HIGH": 150.0}
FAILURE_PENALTY = {"LOW": 0.0, "MEDIUM": 60.0, "HIGH": 10_000.0}
# Telemetry trust (worst cases: the controller loses contact with the routers, or counters go wrong).
# When fewer than this share of routers can be read, the whole sample is untrusted: an unreachable router
# looks exactly like a dead one, and rerouting every flow because the controller went blind would be harmful.
MIN_READABLE_SHARE = float(os.environ.get("TELEMETRY_MIN_READABLE_SHARE", 0.5))
STALE_AFTER_S = float(os.environ.get("TELEMETRY_STALE_AFTER_S", 60))
MAX_PLAUSIBLE_UTIL_PCT = 120.0   # links are shaped to capacity; far above 100% means a bad counter/capacity


class LabTelemetry:
    def __init__(self, lab: LabModel, routers: Sequence[str], runner: Runner = default_runner,
                 feature_fn: Optional[Callable[..., Dict[str, float]]] = None,
                 predict_fn: Optional[Callable[[Dict[str, float]], Dict[str, Any]]] = None,
                 ping_links: bool = True):
        self.lab = lab
        self.routers = list(routers)
        self.run = runner
        self.feature_fn = feature_fn
        self.predict_fn = predict_fn
        self.ping_links = ping_links
        self._lock = threading.Lock()
        self._prev: Optional[Dict[str, Any]] = None
        self.latest: Optional[Dict[str, Any]] = None
        self._prev_path_mbps: Dict[str, float] = {}

    # ---------------------------------------------------------------- collect
    def _read_router(self, router: str) -> Dict[str, Any]:
        script = "cat /proc/net/dev; for i in /sys/class/net/eth*; do echo STATE $(basename $i) $(cat $i/operstate); done"
        ok, out, err = self.run(["docker", "exec", self.lab.container(router), "sh", "-c", script], 10)
        counters, states = {}, {}
        for line in out.splitlines():
            if line.startswith("STATE "):
                _, name, st = (line.split() + ["", "", ""])[:3]
                states[name] = st
            elif ":" in line:
                name, data = line.split(":", 1)
                parts = data.split()
                if len(parts) >= 10:
                    counters[name.strip().split("@")[0]] = (int(parts[0]), int(parts[8]))
        return {"ok": ok and bool(counters), "counters": counters, "states": states, "error": None if ok else err}

    def _ping_link(self, link: Dict[str, Any]) -> Dict[str, Any]:
        if not link.get("tgt_ip"):      # port into an L2 fabric (IXP bridge): state from operstate only
            return {"loss_pct": 0.0, "rtt_ms": None}
        ok, out, _ = self.run(["docker", "exec", self.lab.container(link["source"]), "ping", "-c", "3", "-i", "0.2",
                               "-W", "1", link["tgt_ip"]], 8)
        loss = re.search(r"([\d.]+)% packet loss", out)
        rtt = re.search(r"= [\d.]+/([\d.]+)/", out)
        return {"loss_pct": float(loss.group(1)) if loss else 100.0, "rtt_ms": float(rtt.group(1)) if rtt else None}

    def sample(self) -> Dict[str, Any]:
        """Take a sample; link rates are computed against the previous sample."""
        t = time.time()
        with ThreadPoolExecutor(max_workers=len(self.routers) + len(self.lab.links)) as ex:
            reads = dict(zip(self.routers, ex.map(self._read_router, self.routers)))
            pings = dict(zip([l["id"] for l in self.lab.links], ex.map(self._ping_link, self.lab.links))) \
                if self.ping_links else {}
        with self._lock:
            prev = self._prev
            links = {}
            anomalies: List[str] = []
            for l in self.lab.links:
                a, b = reads.get(l["source"], {}), reads.get(l["target"], {})
                st_a = a.get("states", {}).get(l["src_intf"], "unknown")
                st_b = b.get("states", {}).get(l["tgt_intf"], "unknown")
                ca = a.get("counters", {}).get(l["src_intf"])
                cb = b.get("counters", {}).get(l["tgt_intf"])
                mbps_ab = mbps_ba = None
                if prev and ca and cb:
                    dt = max(0.2, t - prev["t"])
                    pa = prev["raw"].get(l["source"], {}).get(l["src_intf"])
                    pb = prev["raw"].get(l["target"], {}).get(l["tgt_intf"])
                    if pa:
                        mbps_ab = max(0, ca[1] - pa[1]) * 8 / dt / 1e6
                    if pb:
                        mbps_ba = max(0, cb[1] - pb[1]) * 8 / dt / 1e6
                rate = max([x for x in (mbps_ab, mbps_ba) if x is not None], default=None)
                cap = float(l.get("capacity_mbps") or 1000.0)
                if rate is not None and 100.0 * rate / cap > MAX_PLAUSIBLE_UTIL_PCT:
                    anomalies.append(f"{l['id']} reads {100.0 * rate / cap:.0f}% of capacity (ignored)")
                    rate = None
                ping = pings.get(l["id"], {})
                up = st_a == "up" and st_b == "up" and (not self.ping_links or ping.get("loss_pct", 0) < 100)
                blind = not a.get("ok") and not b.get("ok")   # neither end readable: we don't know
                links[l["id"]] = {
                    "id": l["id"], "a": l["source"], "b": l["target"],
                    "state": "UP" if up else ("UNKNOWN" if blind else "DOWN"),
                    "operstate": {l["source"]: st_a, l["target"]: st_b},
                    "mbps": round(rate, 3) if rate is not None else None,
                    "mbps_by_dir": {f"{l['source']}->{l['target']}": None if mbps_ab is None else round(mbps_ab, 3),
                                    f"{l['target']}->{l['source']}": None if mbps_ba is None else round(mbps_ba, 3)},
                    "capacity_mbps": cap,
                    "utilization_pct": round(100.0 * rate / cap, 2) if rate is not None else None,
                    "rtt_ms": ping.get("rtt_ms"), "loss_pct": ping.get("loss_pct"),
                }
            raw = {r: v.get("counters", {}) for r, v in reads.items()}
            readable = sum(1 for v in reads.values() if v.get("ok"))
            share = readable / len(reads) if reads else 0.0
            issues = []
            if share < MIN_READABLE_SHARE:
                issues.append(f"only {readable}/{len(reads)} routers readable (controller lost contact?)")
            self._prev = {"t": t, "raw": raw}
            snap = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), "t": t,
                    "interval_sec": round(t - prev["t"], 1) if prev else None, "links": links,
                    "router_errors": {r: v["error"] for r, v in reads.items() if not v["ok"]},
                    "readable_share": round(share, 2), "anomalies": anomalies,
                    "trusted": not issues, "issues": issues,
                    "method": "/proc/net/dev tx byte deltas + /sys operstate + 3x ping per link"}
            self.latest = snap
            return snap

    def fresh(self, max_age: float = 15.0) -> Dict[str, Any]:
        """A sample with rates no older than ``max_age`` seconds (takes two samples if needed)."""
        if not self.latest or time.time() - self.latest["t"] > max_age or self.latest.get("interval_sec") is None:
            self.sample()
            time.sleep(1.0)
            return self.sample()
        return self.latest

    # ------------------------------------------------------------ path risk
    def path_view(self, path: List[str], snap: Dict[str, Any]) -> Dict[str, Any]:
        hops = []
        for a, b in zip(path, path[1:]):
            l = self.lab.link(a, b)
            hops.append(snap["links"].get(l["id"]) if l else {"id": None, "state": "DOWN"})
        down = [h["id"] for h in hops if h.get("state") not in ("UP", "UNKNOWN")]
        unknown = [h["id"] for h in hops if h.get("state") == "UNKNOWN"]
        lossy = [h["id"] for h in hops if (h.get("loss_pct") or 0) > 0 and h.get("state") == "UP"]
        util_hops = [h for h in hops if h.get("utilization_pct") is not None]
        bott = max(util_hops, key=lambda h: h["utilization_pct"]) if util_hops else None
        rtts = [h["rtt_ms"] for h in hops if h.get("rtt_ms") is not None]
        return {"links": [h.get("id") for h in hops], "down_links": down, "unknown_links": unknown, "lossy_links": lossy,
                "bottleneck": bott, "est_latency_ms": round(sum(rtts) / 2, 3) if rtts else None,
                "hops": hops}

    def path_risk(self, path: List[str], snap: Optional[Dict[str, Any]] = None,
                  demand_mbps: Optional[float] = None) -> Dict[str, Any]:
        snap = snap or self.fresh()
        view = self.path_view(path, snap)
        bott = view["bottleneck"] or {}
        mbps = float(bott.get("mbps") or 0.0)
        cap = float(bott.get("capacity_mbps") or 1000.0)
        key = "-".join(path)
        prev = self._prev_path_mbps.get(key)
        self._prev_path_mbps[key] = mbps
        features, ml = None, None
        if self.feature_fn:
            features = self.feature_fn(target_rate_mbps=max(mbps, demand_mbps or 0.0), measured_mbps=max(0.001, mbps),
                                       bandwidth_mbps=cap, prev_rate=prev if prev and prev > 1.0 else None,
                                       duration_sec=float(snap.get("interval_sec") or 10.0))
            if self.predict_fn:
                try:
                    ml = self.predict_fn(features)
                except Exception as exc:  # pragma: no cover
                    ml = {"error": str(exc)}
        congestion = (ml or {}).get("prediction") or "LOW"
        failure = "HIGH" if view["down_links"] else ("MEDIUM" if view["lossy_links"] or view["unknown_links"] else "LOW")
        return {
            "path": path, "links": view["links"], "down_links": view["down_links"], "unknown_links": view["unknown_links"],
            "lossy_links": view["lossy_links"],
            "bottleneck_link": bott.get("id"), "bottleneck_mbps": round(mbps, 3), "bottleneck_capacity_mbps": cap,
            "bottleneck_utilization_pct": bott.get("utilization_pct"), "est_latency_ms": view["est_latency_ms"],
            "features": features,
            "congestion_risk": congestion, "congestion_confidence": (ml or {}).get("confidence"),
            "congestion_probabilities": (ml or {}).get("probabilities"),
            "models": {k: v.get("prediction") for k, v in ((ml or {}).get("models") or {}).items()},
            "failure_risk": failure,
            "risk_penalty": CONGESTION_PENALTY.get(congestion, 0.0) + FAILURE_PENALTY[failure],
            "telemetry_ts": snap["ts"],
            **trust(snap),
        }


def trust(snap: Optional[Dict[str, Any]], now: Optional[float] = None) -> Dict[str, Any]:
    """Whether a telemetry sample can be acted on: enough routers readable and recent enough."""
    if not snap:
        return {"telemetry_trusted": False, "telemetry_issues": ["no telemetry sample"]}
    issues = list(snap.get("issues") or [])
    if snap.get("trusted") is False and not issues:
        issues.append("sample marked untrusted")
    age = (now or time.time()) - float(snap.get("t") or 0)
    if snap.get("t") and age > STALE_AFTER_S:
        issues.append(f"sample is {age:.0f} s old (stale)")
    return {"telemetry_trusted": not issues, "telemetry_issues": issues}
