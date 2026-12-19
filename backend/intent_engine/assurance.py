"""Assurance engine + continuous re-evaluation + workflow status.

Every ``interval`` seconds, for each policy installed by the deployer:

* adjacency   - every hop link UP (interface operstate both ends + link ping)
* path        - traceroute from the source endpoint == the policy path
* sla         - end-to-end ping: latency / loss against the intent's limits
* utilization - measured bottleneck utilisation (and bandwidth headroom)
* ml_risk     - ML congestion class on the path's live feature vector
* forecast    - link health forecaster: a hop predicted to FAIL or DEGRADE within 30 s -> AT_RISK.
                Proactive re-evaluation: when the forecast flags the path ``forecast_cycles`` cycles in a
                row (or once with probability >= ``forecast_urgent_p``), the intent is re-evaluated at once
                instead of waiting for the SLA to break, so traffic moves before the link does
* bgp         - (topologies with BGP) sessions of the path's routers: an eBGP session towards the next
                hop of the path down -> VIOLATED, any other session of those routers down -> AT_RISK
* labels      - (SR-MPLS deployments) the pushed label stack, followed through every router's MPLS
                table (ip -M route), lands on the policy path

Each check is SATISFIED / AT_RISK / VIOLATED; the policy status is the worst. When it is not SATISFIED,
``root_cause`` (sla.py) names the check and the link / hop / router that best explains it. Every cycle is
stored in SQLite (``assurance_samples``, kept ``ASSURANCE_RETENTION_DAYS``), so SLA reports (compliance %,
violation episodes, MTTR, reroutes) survive controller restarts.
"Policy still satisfied?" is Yes for SATISFIED (and for AT_RISK that has not
persisted). Re-evaluation runs when VIOLATED persists for ``violated_cycles``
cycles or AT_RISK for ``at_risk_cycles`` cycles, at most once per
``cooldown_sec`` (hysteresis against flapping); the service then recomputes
with fresh telemetry + ML and redeploys make-before-break, or marks DEGRADED.
"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional

from fastapi import APIRouter, HTTPException

from .schemas import IntentAnalysis
from .sla import root_cause, sla_report
from .sla_risk import SlaRiskModel
from .telemetry import trust

ORDER = {"SATISFIED": 0, "AT_RISK": 1, "VIOLATED": 2, "UNKNOWN": 1}


def worst(states: List[str]) -> str:
    return max(states or ["UNKNOWN"], key=lambda s: ORDER.get(s, 1))


# ----------------------------------------------------------------- decisions
def evaluate_checks(path: List[str], constraints: Dict[str, Any], risk: Dict[str, Any], trace: Dict[str, Any],
                    sla: Dict[str, Any], cfg: Dict[str, float], trace_path: Optional[List[str]] = None,
                    bgp: Optional[Dict[str, Any]] = None, sla_ml: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Pure decision logic for one assurance cycle (unit tested).

    ``trace_path``: the path as traceroute can see it (L2 fabric nodes removed); defaults to ``path``.
    ``bgp``: {"critical_down": [...], "other_down": [...], "established": n, "total": n} or None.
    ``sla_ml``: SlaRiskModel.score() of this intent (SLA breach risk + link anomalies) or None.
    """
    checks = []
    want = trace_path if trace_path is not None else path

    def add(name, state, detail, value=None):
        checks.append({"check": name, "state": state, "detail": detail, "value": value})

    down = risk.get("down_links") or []
    add("adjacency", "VIOLATED" if down else "SATISFIED",
        f"hop link(s) {', '.join(down)} down" if down else f"all {len(path) - 1} hop links up", down)

    got = list(trace.get("routers") or [])
    # A "*" hop is a probe that got no answer (packet loss, ICMP rate limit): missing evidence, not a sign that
    # traffic left the path. Trailing ones are dropped; inner ones match whatever the policy expects there.
    while got and got[-1] == "*":
        got.pop()
    silent = sum(1 for g in got if g == "*")
    if silent and len(got) == len(want) and all(g in ("*", w) for g, w in zip(got, want)):
        got = list(want)
    if not trace.get("ok") and not got:
        add("path", "AT_RISK", f"traceroute failed: {trace.get('error')}", got)
    elif got == want:
        add("path", "SATISFIED", "traceroute follows the policy path " + " → ".join(got)
            + (f" ({silent} hop(s) did not answer)" if silent else ""), got)
    else:
        add("path", "VIOLATED", f"traceroute {' → '.join(got) or '-'} ≠ policy {' → '.join(want)}", got)

    walks = trace.get("label_walks")
    if walks:
        bad = [w for w in walks if not w.get("ok")]
        if bad:
            add("labels", "VIOLATED", "; ".join(w.get("error") or "label walk failed" for w in bad), walks)
        else:
            add("labels", "SATISFIED", "label stack switched along " +
                "; ".join(" → ".join(w["routers"]) for w in walks), walks)

    loss, rtt = sla.get("loss_pct"), sla.get("rtt_avg_ms")
    max_lat, max_loss = constraints.get("max_latency_ms"), constraints.get("max_packet_loss_pct")
    if loss is None or loss >= 100:
        add("sla", "VIOLATED", "destination unreachable (100% loss)", sla)
    elif max_loss is not None and loss > max_loss:
        add("sla", "VIOLATED", f"loss {loss:g}% > {max_loss:g}%", sla)
    elif max_lat is not None and rtt is not None and rtt > max_lat:
        add("sla", "VIOLATED", f"RTT {rtt:g} ms > {max_lat:g} ms", sla)
    elif max_lat is not None and rtt is not None and rtt > cfg["latency_risk_ratio"] * max_lat:
        add("sla", "AT_RISK", f"RTT {rtt:g} ms is over {cfg['latency_risk_ratio']:.0%} of {max_lat:g} ms", sla)
    elif loss > 0:
        add("sla", "AT_RISK", f"{loss:g}% loss", sla)
    else:
        add("sla", "SATISFIED", f"RTT {rtt} ms, loss {loss:g}%" + (f" (limit {max_lat:g} ms)" if max_lat else ""), sla)

    util = risk.get("bottleneck_utilization_pct")
    lim = constraints.get("max_utilization_pct")
    need = constraints.get("min_bandwidth_mbps")
    cap = risk.get("bottleneck_capacity_mbps") or 0.0
    free = cap - (risk.get("bottleneck_mbps") or 0.0)
    if util is None:
        add("utilization", "UNKNOWN", "no counter sample yet", None)
    elif util >= cfg["util_violated_pct"] or (lim is not None and util > lim):
        add("utilization", "VIOLATED", f"{risk.get('bottleneck_link')} at {util:g}%", util)
    elif util >= cfg["util_at_risk_pct"] or (need is not None and free < need):
        add("utilization", "AT_RISK", f"{risk.get('bottleneck_link')} at {util:g}% "
            f"(threshold {cfg['util_at_risk_pct']:g}%, free {free:.1f} Mbps)", util)
    else:
        add("utilization", "SATISFIED", f"bottleneck {risk.get('bottleneck_link')} at {util:g}% of {cap:g} Mbps", util)

    if bgp is not None:
        crit, other = bgp.get("critical_down") or [], bgp.get("other_down") or []
        if crit:
            add("bgp", "VIOLATED", "eBGP/iBGP session on the path down: " + ", ".join(crit), bgp)
        elif other:
            add("bgp", "AT_RISK", "BGP session(s) down on path routers: " + ", ".join(other), bgp)
        else:
            add("bgp", "SATISFIED", f"{bgp.get('established', 0)}/{bgp.get('total', 0)} BGP sessions of the path "
                                    f"routers established", bgp)

    fc = risk.get("forecast")
    if fc and "p_fail" in fc:
        flagged = fc.get("predicted_links") or []
        h = int(fc.get("horizon_s") or 30)
        if flagged:
            add("forecast", "AT_RISK", f"forecaster predicts trouble on {', '.join(flagged)} within {h} s "
                f"(P(fail) {fc['p_fail']:.0%}, P(degrade) {fc['p_degrade']:.0%})", fc)
        else:
            add("forecast", "SATISFIED", f"no failure or degradation predicted within {h} s "
                f"(P(fail) {fc['p_fail']:.0%}, P(degrade) {fc['p_degrade']:.0%}, worst {fc.get('worst_link')})", fc)

    if sla_ml:
        p, th = sla_ml["p_breach"], sla_ml["threshold"]
        why = "; ".join(sla_ml.get("drivers") or [])
        if sla_ml["at_risk"]:
            add("sla_risk", "AT_RISK", f"ML SLA-breach risk {p:.0%} (alert at {th:.0%})" + (f": {why}" if why else ""), sla_ml)
        else:
            add("sla_risk", "SATISFIED", f"ML SLA-breach risk {p:.0%} (alert at {th:.0%})", sla_ml)
        an = sla_ml.get("anomaly")
        if an is not None:
            # Watch only: the detector flags unusual behaviour; it never moves traffic by itself.
            add("anomaly", "SATISFIED", ("unusual telemetry on " + ", ".join(an["links"]) + " (watching)")
                if an["links"] else "telemetry of every hop looks normal", an)

    cong = risk.get("congestion_risk")
    if not risk.get("features"):
        add("ml_risk", "UNKNOWN", "model not available", None)
    elif cong == "HIGH":
        add("ml_risk", "AT_RISK", f"ML predicts HIGH congestion ({risk.get('congestion_confidence')}%)", cong)
    else:
        add("ml_risk", "SATISFIED", f"ML predicts {cong} congestion ({risk.get('congestion_confidence')}%)", cong)
    return checks


def should_reevaluate(history: List[str], now: float, last_reroute: float, cfg: Dict[str, float],
                      forecast_history: Optional[List[float]] = None) -> Optional[str]:
    """'violated' / 'at_risk' / 'predicted' when recent cycles call for re-evaluation, else None (unit tested).

    ``forecast_history``: per cycle, the path's flagged trouble probability (0 when nothing was flagged).
    """
    if now - last_reroute < cfg["cooldown_sec"]:
        return None
    v, a = int(cfg["violated_cycles"]), int(cfg["at_risk_cycles"])
    if len(history) >= v and all(s == "VIOLATED" for s in history[-v:]):
        return "violated"
    fh = forecast_history or []
    f = int(cfg.get("forecast_cycles", 2))
    if fh and (fh[-1] >= cfg.get("forecast_urgent_p", 0.8) or (len(fh) >= f and all(x > 0 for x in fh[-f:]))):
        return "predicted"
    if len(history) >= a and all(s in ("AT_RISK", "VIOLATED") for s in history[-a:]):
        return "at_risk"
    return None


def default_config() -> Dict[str, float]:
    env = os.environ.get
    return {
        "interval_sec": float(env("ASSURANCE_INTERVAL_SEC", 10)),
        "util_at_risk_pct": float(env("ASSURANCE_UTIL_AT_RISK_PCT", 70)),   # demo-tunable
        "util_violated_pct": float(env("ASSURANCE_UTIL_VIOLATED_PCT", 95)),
        "latency_risk_ratio": 0.8,
        "violated_cycles": float(env("ASSURANCE_VIOLATED_CYCLES", 2)),
        "at_risk_cycles": float(env("ASSURANCE_AT_RISK_CYCLES", 3)),
        "cooldown_sec": float(env("ASSURANCE_COOLDOWN_SEC", 45)),
        "forecast_cycles": float(env("ASSURANCE_FORECAST_CYCLES", 2)),
        "forecast_urgent_p": float(env("ASSURANCE_FORECAST_URGENT_P", 0.8)),
        "retention_days": float(env("ASSURANCE_RETENTION_DAYS", 7)),
    }


# -------------------------------------------------------------------- engine
class AssuranceEngine:
    def __init__(self, service, telemetry, cfg: Optional[Dict[str, float]] = None, routers: Optional[List[str]] = None,
                 bgp_routers: Optional[List[str]] = None, sla_model: Optional[Any] = None):
        self.service = service
        self.deployer = service.deployer
        self.telemetry = telemetry
        self.cfg = cfg or default_config()
        self.routers = routers or []
        self.bgp_routers = set(bgp_routers or [])
        self.history: Dict[str, Deque[Dict[str, Any]]] = {}
        self.reevaluations: Dict[str, Deque[Dict[str, Any]]] = {}
        self.last_reroute: Dict[str, float] = {}
        self.last_snapshot: Optional[Dict[str, Any]] = None
        self.reconcile_report: Optional[Dict[str, Any]] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._busy = threading.Lock()
        self.enabled = os.environ.get("ASSURANCE_ENABLED", "1") != "0"
        self.blind_since: Optional[float] = None
        self._last_prune = 0.0
        self.sla_model = sla_model if sla_model is not None else SlaRiskModel()

    def start(self) -> None:
        if self._thread or not self.enabled:
            return
        self._thread = threading.Thread(target=self._loop, name="assurance", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        try:  # survive backend restarts: re-install recorded policies, drop orphans
            self.reconcile_report = dict(self.deployer.reconcile(self.routers), ts=time.time())
        except Exception as exc:  # pragma: no cover
            self.reconcile_report = {"error": str(exc)}
        while not self._stop.is_set():
            t0 = time.time()
            try:
                self.run_cycle()
            except Exception as exc:  # pragma: no cover - keep the loop alive
                self.last_snapshot = {"error": str(exc), "ts": time.time()}
            self._stop.wait(max(1.0, self.cfg["interval_sec"] - (time.time() - t0)))

    # ------------------------------------------------------------------ cycle
    def run_cycle(self) -> Dict[str, Any]:
        with self._busy:
            try:
                snap = self.telemetry.sample()
            except Exception as exc:  # the controller can't reach the lab at all
                snap = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "t": time.time(), "links": {},
                        "trusted": False, "issues": [f"telemetry collection failed: {exc}"]}
            self.last_snapshot = snap
            results = {}
            tr = trust(snap)
            if not tr["telemetry_trusted"]:
                # Worst case: the controller is blind (lost contact with routers / stale or bogus counters).
                # Do nothing to the network: installed policies keep forwarding on the routers by themselves and
                # IS-IS still reroutes around real failures. Alert once per blind period.
                if not self.blind_since:
                    self.blind_since = time.time()
                    for key in self.deployer.deployments():
                        self.service.repo.add_event(key, snap["ts"], "ALERT",
                                                    "Controller blind: " + "; ".join(tr["telemetry_issues"]) +
                                                    ". Automatic changes paused; last good forwarding state kept.")
                # Record the blind cycle as UNKNOWN: SLA reports show it as "no data" (never as compliant) and say why.
                why = "controller blind: " + "; ".join(tr["telemetry_issues"])
                for key, dep in self.deployer.deployments().items():
                    self._store(key, {"t": time.time(), "ts": snap["ts"], "status": "UNKNOWN", "satisfied": False,
                                      "path": dep.get("path"), "checks": [],
                                      "root_cause": {"check": "telemetry", "state": "UNKNOWN", "element": None,
                                                     "element_type": None, "reason": why, "contributing": [],
                                                     "severity": "UNKNOWN"}})
                return {key: {"skipped": "telemetry untrusted", "issues": tr["telemetry_issues"]}
                        for key in self.deployer.deployments()}
            if self.blind_since:
                for key in self.deployer.deployments():
                    self.service.repo.add_event(key, snap["ts"], "TELEMETRY_RESTORED",
                                                f"Controller can see the network again after "
                                                f"{time.time() - self.blind_since:.0f} s; automatic changes resumed")
                self.blind_since = None
            try:
                results["_fallback"] = self.service.fallback_tick()
            except Exception as exc:  # pragma: no cover
                results["_fallback"] = {"error": str(exc)}
            for key, dep in self.deployer.deployments().items():
                try:
                    results[key] = self.assure(key, dep, snap)
                except Exception as exc:
                    results[key] = {"error": str(exc)}
            return results

    def assure(self, key: str, dep: Dict[str, Any], snap: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        snap = snap or self.telemetry.fresh()
        try:
            rec = self.service._get(key)
        except Exception:
            return {"skipped": "intent not found"}
        analysis = IntentAnalysis(**rec["analysis"])
        constraints = {k: v for k, v in analysis.normalized_constraints.model_dump().items() if v is not None}
        path = dep["path"]
        risk = self.telemetry.path_risk(path, snap, constraints.get("min_bandwidth_mbps"))
        trace = self.deployer.probe_path(dep["src"], dep["dst"])
        sla = self.deployer.probe_sla(dep["src"], dep["dst"])
        l3 = self.deployer.lab.l3_path(path)
        bgp = self.bgp_view(l3) if self.bgp_routers else None
        ml = self.sla_ml(risk, constraints)
        checks = evaluate_checks(path, constraints, risk, trace, sla, self.cfg, trace_path=l3, bgp=bgp, sla_ml=ml)
        status = worst([c["state"] for c in checks if c["state"] != "UNKNOWN"])
        cause = root_cause(checks, risk, l3)
        hist = self.history.setdefault(key, deque(maxlen=120))
        prev = hist[-1]["status"] if hist else None
        now = time.time()
        recent = [h["status"] for h in hist] + [status]
        fc = risk.get("forecast") or {}
        fc_p = max(fc.get("p_fail", 0.0), fc.get("p_degrade", 0.0)) if fc.get("predicted_links") else 0.0
        fc_hist = [h.get("forecast_p", 0.0) for h in hist] + [fc_p]
        trigger = should_reevaluate(recent, now, self.last_reroute.get(key, 0.0), self.cfg, fc_hist)
        satisfied = status == "SATISFIED" or (status == "AT_RISK" and trigger is None)
        entry = {"ts": snap["ts"], "t": now, "status": status, "satisfied": satisfied, "path": path,
                 "checks": checks, "risk": {k: risk.get(k) for k in (
                     "bottleneck_link", "bottleneck_mbps", "bottleneck_utilization_pct", "congestion_risk",
                     "congestion_confidence", "failure_risk", "failure_basis", "down_links", "est_latency_ms")},
                 "forecast": {k: fc.get(k) for k in ("p_fail", "p_degrade", "worst_link", "worst_outlook",
                                                     "predicted_links")} if fc else None,
                 "forecast_p": fc_p,
                 "trace": trace.get("routers"), "sla": sla, "trigger": trigger, "root_cause": cause,
                 "sla_ml": {k: ml.get(k) for k in ("p_breach", "at_risk", "threshold", "drivers", "anomaly")} if ml else None}
        hist.append(entry)
        if status != prev:
            detail = "; ".join(f"{c['check']}: {c['detail']}" for c in checks if c["state"] != "SATISFIED") \
                or "all checks satisfied"
            if cause:
                detail = f"likely cause: {cause['reason']} | {detail}"
            self.service.repo.add_event(key, snap["ts"], f"ASSURANCE_{status}", detail)
        if trigger:
            self.last_reroute[key] = now
            reason = "; ".join(f"{c['check']}: {c['detail']}" for c in checks if c["state"] in ("VIOLATED", "AT_RISK"))
            if trigger == "predicted":
                reason = "proactive (predicted before the SLA broke): " + reason
            try:
                ev = self.service.reevaluate(key, reason=reason, trigger=trigger)
            except Exception as exc:
                ev = {"ts": snap["ts"], "trigger": trigger, "reason": reason, "outcome": "ERROR", "detail": str(exc)}
            self.reevaluations.setdefault(key, deque(maxlen=50)).append(ev)
            entry["reevaluation"] = ev
        self._store(key, entry)
        return entry

    def sla_ml(self, risk: Dict[str, Any], constraints: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """ML SLA-breach risk and link anomalies for one intent (None when the model or link history is missing)."""
        m = self.sla_model
        fc = getattr(self.telemetry, "forecaster", None)
        hist = getattr(fc, "history", None)
        links = [x for x in (risk.get("links") or []) if x]
        if not (m and getattr(m, "available", False) and hist is not None and links):
            return None
        hops_fc = {h["link"]: h.get("p_trouble") for h in ((risk.get("forecast") or {}).get("hops") or [])}
        try:
            return m.score([hist.points(l) for l in links], constraints,
                           [hops_fc.get(l) for l in links] if hops_fc else None, links)
        except Exception as exc:  # pragma: no cover - never break the cycle over the model
            return None

    # ------------------------------------------------------------ SLA history
    def _store(self, key: str, entry: Dict[str, Any]) -> None:
        repo = self.service.repo
        if not hasattr(repo, "add_sample"):
            return
        try:
            repo.add_sample(key, entry)
            now = time.time()
            if now - self._last_prune > 3600:
                self._last_prune = now
                repo.prune_samples(now - self.cfg.get("retention_days", 7) * 86400)
        except Exception:  # pragma: no cover - history is best effort, never break the loop
            pass

    def sla(self, key: str, window_sec: float = 3600.0, until: Optional[float] = None) -> Dict[str, Any]:
        """SLA report for one intent over the last ``window_sec`` seconds (from stored samples)."""
        rec = self.service._get(key)
        until = until or time.time()
        since = until - window_sec
        samples = self.service.repo.samples(key, since, until)
        rep = sla_report(samples, since, until, max_gap_sec=3 * self.cfg["interval_sec"])
        last = samples[-1] if samples else None
        return dict(rep, intent_id=key, name=rec.get("name"), intent_status=rec.get("status"),
                    deployed=bool(self.deployer.get(key)),
                    current={"status": last["status"], "ts": last["ts"], "path": last["path"],
                             "root_cause": last["root_cause"]} if last else None)

    def summary(self, window_sec: float = 3600.0) -> Dict[str, Any]:
        """SLA report of every intent that is deployed or has samples in the window, plus fleet totals."""
        until = time.time()
        keys = list(dict.fromkeys(list(self.deployer.deployments()) +
                                  self.service.repo.sampled_intents(until - window_sec)))
        rows = []
        for k in keys:
            try:
                r = self.sla(k, window_sec, until)
            except Exception:
                continue  # intent deleted since
            r.pop("timeline", None)
            r["episodes"] = r["episodes"][-5:]
            rows.append(r)
        obs = sum(r["observed_sec"] or 0 for r in rows)
        ok = sum((r["time_sec"]["SATISFIED"] or 0) + (r["time_sec"]["AT_RISK"] or 0) for r in rows)
        causes: Dict[str, int] = {}
        for r in rows:
            for c, n in r["breaches_by_check"].items():
                causes[c] = causes.get(c, 0) + n
        mttrs = [r["mttr_sec"] for r in rows if r["mttr_sec"] is not None]
        return {"window_sec": window_sec, "until": until, "intents": rows,
                "totals": {"intents": len(rows), "deployed": sum(1 for r in rows if r["deployed"]),
                           "compliance_pct": round(100.0 * ok / obs, 2) if obs else None,
                           "violations": sum(r["violations"] for r in rows),
                           "open_violations": sum(1 for r in rows if r["open_violation"]),
                           "reroutes": sum(r["reroutes"] for r in rows),
                           "mttr_sec": round(sum(mttrs) / len(mttrs), 1) if mttrs else None,
                           "breaches_by_check": dict(sorted(causes.items(), key=lambda kv: -kv[1]))}}

    def bgp_view(self, l3_path: List[str]) -> Optional[Dict[str, Any]]:
        """Session state of the BGP speakers on the path; a session to the next/previous hop is critical."""
        routers = [r for r in l3_path if r in self.bgp_routers]
        if not routers:
            return None
        state = self.deployer.probe_bgp(routers)
        if not state:
            return None
        ip_to_node = self.deployer.lab.ip_to_node
        crit, other, est, total = [], [], 0, 0
        for i, r in enumerate(l3_path):
            for ip, p in (state.get(r) or {}).items():
                total += 1
                peer = ip_to_node.get(ip, ip)
                if p.get("state") == "Established":
                    est += 1
                    continue
                label = f"{r}↔{peer} ({p.get('state')})"
                neighbours = set(l3_path[max(0, i - 1):i + 2]) - {r}
                (crit if peer in neighbours else other).append(label)
        return {"routers": routers, "established": est, "total": total, "critical_down": crit, "other_down": other}

    def reevaluate_now(self, key: str) -> Dict[str, Any]:
        with self._busy:
            ev = self.service.reevaluate(key, reason="operator requested re-evaluation", trigger="manual")
            self.last_reroute[key] = time.time()
            self.reevaluations.setdefault(key, deque(maxlen=50)).append(ev)
            return ev

    # --------------------------------------------------------------- workflow
    def workflow(self, key: str) -> Dict[str, Any]:
        rec = self.service._get(key)
        a = rec["analysis"]
        pc = rec.get("path_computation") or {}
        dep_rec = rec.get("deployment") or {}
        live = self.deployer.get(key)
        hist = list(self.history.get(key, []))
        last = hist[-1] if hist else None
        sel = pc.get("selected") or {}
        e, v, c = a["entities"], a["validation"], a["classification"]
        snap = self.last_snapshot if self.last_snapshot and "links" in self.last_snapshot else None

        def st(done, active=False, bad=False):
            return "ERROR" if bad else ("DONE" if done else ("ACTIVE" if active else "PENDING"))

        cands = pc.get("candidates") or []
        pv_rep = rec.get("policy_validation")
        stages = [
            {"id": "input", "label": "User Input", "state": "DONE", "ts": rec["created_at"],
             "output": {"text": rec["text"], "submitted_by": rec.get("submitted_by")}},
            {"id": "translation", "label": "Intent Translation", "state": st(True, bad=not v["is_valid"]), "ts": rec["created_at"],
             "output": {"source": e["source"], "destination": e["destination"], "excluded": e["excluded"],
                        "excluded_links": e.get("excluded_links"), "waypoints": e["waypoints"],
                        "named": [{"text": m["raw"], "role": m["role"], "router": m["router"], "kind": m.get("entity_kind")}
                                  for m in e["routers"]],
                        "constraints": {k: x for k, x in a["normalized_constraints"].items() if x is not None},
                        "category": c["category"], "priority": c["priority"]["level"]}},
            {"id": "telemetry", "label": "Telemetry", "state": st(bool(snap)), "ts": snap["ts"] if snap else None,
             "output": {"method": snap.get("method"), "interval_sec": snap.get("interval_sec"),
                        "links": {lid: {k: l.get(k) for k in ("state", "mbps", "utilization_pct", "rtt_ms", "loss_pct", "capacity_mbps")}
                                  for lid, l in snap["links"].items()}} if snap else None},
            {"id": "dataset", "label": "Dataset Preparation", "state": st(bool(sel.get("ml_risk"))),
             "ts": pc.get("computed_at"),
             "output": {"basis": "bottleneck link of the selected path → 20 trained features (compute_telemetry_features)",
                        "bottleneck_link": (sel.get("ml_risk") or {}).get("bottleneck_link"),
                        "features": (sel.get("ml_risk") or {}).get("features")}},
            {"id": "ml", "label": "ML Traffic Prediction", "state": st(bool(pc.get("risk_scored"))), "ts": pc.get("computed_at"),
             "output": [{"path": x["path"], "congestion": (x.get("ml_risk") or {}).get("congestion_risk"),
                         "confidence": (x.get("ml_risk") or {}).get("congestion_confidence"),
                         "failure": (x.get("ml_risk") or {}).get("failure_risk"),
                         "bottleneck": (x.get("ml_risk") or {}).get("bottleneck_link"),
                         "utilization_pct": (x.get("ml_risk") or {}).get("bottleneck_utilization_pct"),
                         "models": (x.get("ml_risk") or {}).get("models"),
                         "forecast": {k: ((x.get("ml_risk") or {}).get("forecast") or {}).get(k)
                                      for k in ("p_fail", "p_degrade", "worst_link", "predicted_links")}}
                        for x in cands]},
            {"id": "path", "label": "SR Path Computation", "state": st(bool(sel), bad=bool(pc) and not sel),
             "ts": pc.get("computed_at"),
             "output": {"status": pc.get("status"), "selected": sel.get("path"), "segment_list": sel.get("segment_list"),
                        "selection": pc.get("selection"), "igp_path": (pc.get("igp_path") or {}).get("path"),
                        "candidates": [{"path": x["path"], "links": x.get("links"), "isis_metric": x.get("isis_metric"),
                                        "live_score": x.get("live_score"), "passed": x["constraint_check"]["passed"],
                                        "violations": x["constraint_check"]["violations"],
                                        "selected": x["path"] == sel.get("path")} for x in cands]}},
            {"id": "validation", "label": "Policy Validation",
             "state": st(v["is_valid"] and bool(pv_rep and pv_rep["approved"]), active=v["is_valid"] and bool(sel),
                         bad=not v["is_valid"] or bool(pv_rep and not pv_rep["approved"])),
             "ts": (pv_rep or {}).get("validated_at") or rec["updated_at"],
             "output": {"status": v["status"], "feasibility": v["feasibility"],
                        "issues": [f"{i['severity']} {i['code']}: {i['message']}" for i in v["issues"]],
                        "policy_id": rec.get("policy_id"), "policy_version": rec.get("policy_version"),
                        # Route check against the predefined network policies + the intent's constraints
                        "route": ({k: pv_rep.get(k) for k in ("verdict", "summary", "path", "failed", "warnings",
                                                               "policy_set_version", "validated_at", "checks")}
                                  if pv_rep else None)}},
            {"id": "deployment", "label": "Route Deployment",
             "state": st(bool(live), bad=dep_rec.get("status") == "FAILED"), "ts": dep_rec.get("attempted_at"),
             "output": {"status": dep_rec.get("status"), "label": dep_rec.get("engine_status_label"),
                        "path": dep_rec.get("path"), "table": dep_rec.get("table"),
                        "entries": dep_rec.get("entries"), "verification": dep_rec.get("verification"),
                        "mechanism_note": dep_rec.get("mechanism_note"), "live": bool(live)}},
            {"id": "assurance", "label": "Assurance Engine", "state": st(bool(last), active=bool(live)),
             "ts": last["ts"] if last else None, "output": last},
            {"id": "decision", "label": "Policy still satisfied?",
             "state": "DONE" if last and last["satisfied"] else ("ERROR" if last else "PENDING"),
             "ts": last["ts"] if last else None,
             "output": {"answer": None if not last else ("YES" if last["satisfied"] else "NO"),
                        "status": last["status"] if last else None}},
            {"id": "reevaluation", "label": "Continuous Re-evaluation",
             "state": "DONE" if self.reevaluations.get(key) else "PENDING",
             "ts": (self.reevaluations.get(key) or [{}])[-1].get("ts") if self.reevaluations.get(key) else None,
             "output": list(self.reevaluations.get(key, []))},
        ]
        final = bool(live and last and last["satisfied"])
        return {"intent_id": key, "status": rec["status"], "name": rec["name"], "stages": stages,
                "final": {"state": "OPTIMIZED_AND_VALIDATED" if final else ("DEGRADED" if rec["status"] == "DEGRADED" else None),
                          "path": live["path"] if live else None},
                "assurance_config": self.cfg, "assurance_running": bool(self._thread and self._thread.is_alive()),
                "history": [{k: h[k] for k in ("ts", "status", "satisfied", "path", "trigger")} for h in hist[-40:]]}


def create_workflow_router(engine: AssuranceEngine) -> APIRouter:
    router = APIRouter(tags=["Intent Workflow"])

    def guard(fn, *a):
        from .service import ConflictError, NotFoundError
        try:
            return fn(*a)
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @router.get("/api/intents/{intent_id}/workflow")
    def intent_workflow(intent_id: str):
        return guard(engine.workflow, intent_id)

    @router.get("/api/intents/{intent_id}/assurance")
    def intent_assurance(intent_id: str, limit: int = 60):
        guard(engine.service._get, intent_id)
        hist = list(engine.history.get(intent_id, []))
        return {"intent_id": intent_id, "latest": hist[-1] if hist else None, "history": hist[-limit:],
                "reevaluations": list(engine.reevaluations.get(intent_id, [])),
                "events": [x for x in engine.service.repo.events(intent_id, 200)
                           if x["event"].startswith(("ASSURANCE_", "REEVALUATED_", "DEPLOY", "WITHDRAWN"))]}

    @router.get("/api/intents/{intent_id}/sla")
    def intent_sla(intent_id: str, window: float = 3600):
        """SLA report: compliance %, violation episodes with root cause, MTTR, reroutes (window in seconds)."""
        return guard(engine.sla, intent_id, max(60.0, min(window, 30 * 86400.0)))

    @router.get("/api/assurance/model")
    def assurance_model():
        """The assurance engine's ML: SLA breach risk + anomaly detector, with its evaluation."""
        m = engine.sla_model
        return m.info() if m is not None else {"available": False}

    @router.get("/api/assurance/summary")
    def assurance_summary(window: float = 3600):
        return engine.summary(max(60.0, min(window, 30 * 86400.0)))

    @router.post("/api/intents/{intent_id}/reevaluate")
    def intent_reevaluate(intent_id: str):
        return guard(engine.reevaluate_now, intent_id)

    @router.post("/api/intents/{intent_id}/assure")
    def intent_assure_now(intent_id: str):
        dep = engine.deployer.get(intent_id)
        if not dep:
            raise HTTPException(status_code=409, detail="Intent is not deployed")
        with engine._busy:
            return engine.assure(intent_id, dep, engine.telemetry.fresh())

    @router.post("/api/intents/{intent_id}/withdraw")
    def intent_withdraw(intent_id: str):
        r = guard(engine.service.withdraw, intent_id)
        engine.history.pop(intent_id, None)
        return r

    @router.get("/api/workflow/deployments")
    def workflow_deployments():
        out = []
        for k, d in engine.deployer.deployments().items():
            h = engine.history.get(k)
            lab = engine.deployer.lab
            hop_links = [(lab.link(a, b) or {}).get("id") for a, b in zip(d["path"], d["path"][1:])]
            out.append({"intent_id": k, "path": d["path"], "links": [x for x in hop_links if x], "table": d["table"], "installed_at": d["installed_at"],
                        "status": h[-1]["status"] if h else None, "src": d["src"]["prefixes"], "dst": d["dst"]["prefixes"],
                        "mechanism": d.get("mechanism"), "mechanism_note": d.get("mechanism_note"),
                        "sr_policies": [{k2: p.get(k2) for k2 in ("headend", "egress", "endpoint", "color", "labels",
                                                                    "pushed", "segments", "direction", "pathd_configured")}
                                        for p in ((d.get("sr") or {}).get("policies") or [])]})
        dp = engine.deployer.dataplane_status() if hasattr(engine.deployer, "dataplane_status") else \
            {"mode": "linux-policy-routing", "mpls_kernel": False}
        return {"deployments": out, "reconcile": engine.reconcile_report, "config": engine.cfg, "dataplane": dp}

    @router.get("/api/workflow/telemetry")
    def workflow_telemetry():
        return engine.last_snapshot or {}

    @router.get("/api/forecast/links")
    async def forecast_links():
        """Every link's predicted outlook for the next 30 s (link health forecaster)."""
        # The prediction takes ~0.2 s. As a plain sync endpoint it queued behind telemetry and assurance work
        # in FastAPI's shared thread pool (10-14 s on the lab PC); run it on the loop's own executor instead,
        # so it neither waits for that pool nor blocks the event loop.
        fc = getattr(engine.telemetry, "forecaster", None)
        if fc is None:
            return {"model": {"available": False, "error": "forecaster not configured"}, "links": {}}
        import asyncio
        preds = (await asyncio.get_running_loop().run_in_executor(None, fc.predict_all)) if fc.available else {}
        for v in preds.values():
            f = v.pop("features", None) or {}
            v["now"] = {"utilization_pct": round(f.get("util_now", 0.0), 1), "loss_pct": round(f.get("loss_now", 0.0), 1),
                        "rtt_x_baseline": round(f.get("rtt_ratio_now", 1.0), 1),
                        "queue_kb": round(f.get("backlog_kb_now", 0.0), 1)}
        return {"model": {k: v for k, v in fc.info().items() if k != "training"}, "links": preds,
                "ts": (engine.last_snapshot or {}).get("ts")}

    @router.get("/api/forecast/model")
    def forecast_model():
        fc = getattr(engine.telemetry, "forecaster", None)
        return fc.info() if fc is not None else {"available": False}

    return router
