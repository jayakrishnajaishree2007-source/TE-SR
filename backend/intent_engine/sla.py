"""SLA reporting and root-cause localisation for the assurance engine.

Pure functions (no I/O), unit tested in backend/tests/test_sla.py.

* :func:`root_cause` - for one assurance cycle, names the check, the element (link, hop, router, BGP session)
  and a plain-language reason that best explains why the intent is not SATISFIED.
* :func:`sla_report` - over a time window of stored assurance samples, the time-weighted SLA compliance,
  violation episodes (start, end, duration, cause), MTTR, reroutes and per-check breach counts.

Each sample is taken to describe the network from its own time until the next sample, capped at
``max_gap_sec`` (normally 3 assurance intervals). Time past that cap, and time before the first sample in the
window, counts as *no data*: it is reported as coverage and never as compliant, so a stopped controller cannot
inflate the compliance figure.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

# Check order for root cause: the first breached check in this list is the cause. A link that is down explains
# a broken path, which explains a failed ping, which explains an ML warning, never the other way round.
CAUSE_ORDER = ["adjacency", "labels", "path", "bgp", "sla", "utilization", "forecast", "sla_risk", "ml_risk"]
_RANK = {"VIOLATED": 2, "AT_RISK": 1}
# Re-evaluation outcomes (service.reevaluate) that moved traffic to another path.
MOVE_OUTCOMES = {"REROUTED", "REROUTED_BEST_EFFORT", "FELL_BACK", "FELL_BACK_IGP", "STEPPED_UP"}


def _first_divergence(want: List[str], got: List[str]) -> Optional[Dict[str, Any]]:
    """First hop where the traced path leaves the policy path."""
    for i, (w, g) in enumerate(zip(want, got)):
        if w != g:
            return {"hop": i, "after": want[i - 1] if i else None, "expected": w, "seen": g}
    if len(got) < len(want):
        return {"hop": len(got), "after": got[-1] if got else None, "expected": want[len(got)], "seen": None}
    if len(got) > len(want):
        return {"hop": len(want), "after": want[-1] if want else None, "expected": None, "seen": got[len(want)]}
    return None


def root_cause(checks: List[Dict[str, Any]], risk: Optional[Dict[str, Any]] = None,
               policy_path: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """The most likely cause of a non-SATISFIED cycle, or None when every check is satisfied.

    Returns ``{"check", "state", "element", "element_type", "reason", "contributing"}``. ``element`` is the
    link id, router or session the operator should look at (None when the evidence is end-to-end only).
    """
    risk = risk or {}
    bad = [c for c in checks if c.get("state") in _RANK]
    if not bad:
        return None
    worst_state = max(_RANK[c["state"]] for c in bad)
    # Prefer the most severe state, then the most fundamental check.
    bad.sort(key=lambda c: (-_RANK[c["state"]],
                            CAUSE_ORDER.index(c["check"]) if c["check"] in CAUSE_ORDER else len(CAUSE_ORDER)))
    top = bad[0]
    chk, val = top["check"], top.get("value")
    element, etype, reason = None, None, top.get("detail") or ""

    if chk == "adjacency":
        down = list(val or risk.get("down_links") or [])
        element, etype = (", ".join(down) or None), "link"
        reason = f"link {element} on the policy path is down" if len(down) == 1 else \
            f"links {element} on the policy path are down"
    elif chk == "labels":
        etype = "router"
        for w in val or []:
            if not w.get("ok"):
                routers = w.get("routers") or []
                element = routers[-1] if routers else None
                break
        reason = f"MPLS label stack stops switching at {element}" if element else (top.get("detail") or "")
    elif chk == "path":
        got = list(val or [])
        want = list(policy_path or [])
        d = _first_divergence(want, got) if want and got else None
        if d:
            etype = "hop"
            if d["seen"] and d["expected"]:
                element = f"{d['after']}→{d['expected']}" if d["after"] else d["expected"]
                reason = f"traffic leaves the policy path after {d['after']}: goes to {d['seen']}, not {d['expected']}"
            elif d["expected"]:
                element = f"{d['after']}→{d['expected']}" if d["after"] else d["expected"]
                reason = f"traceroute stops after {d['after'] or 'the source'}; {d['expected']} is not reached"
            else:
                element = d["seen"]
                reason = f"traceroute continues past the destination to {d['seen']}"
        else:
            reason = top.get("detail") or "forwarding path could not be verified"
    elif chk == "bgp":
        crit = (val or {}).get("critical_down") or (val or {}).get("other_down") or []
        element, etype = (crit[0] if crit else None), "bgp_session"
        reason = f"BGP session {element} is not established" if element else reason
    elif chk == "sla":
        # End-to-end symptom: point at the most stressed link of the path when the counters back it up.
        bl, util = risk.get("bottleneck_link"), risk.get("bottleneck_utilization_pct")
        if bl and util is not None and util >= 70:
            element, etype = bl, "link"
            reason = f"{top.get('detail')}; most likely the loaded bottleneck {bl} ({util:g}% used)"
        else:
            reason = f"{top.get('detail')} (end-to-end; no single link explains it)"
    elif chk == "utilization":
        element, etype = risk.get("bottleneck_link"), "link"
        util = val if isinstance(val, (int, float)) else risk.get("bottleneck_utilization_pct")
        reason = f"bottleneck link {element} is {util:g}% used" if element and util is not None else reason
    elif chk == "forecast":
        fc = val or risk.get("forecast") or {}
        links = fc.get("predicted_links") or []
        element, etype = (links[0] if links else fc.get("worst_link")), "link"
        reason = f"forecaster sees trouble building on {', '.join(links) or element}"
    elif chk == "sla_risk":
        an = (val or {}).get("anomaly") or {}
        fc = risk.get("forecast") or {}
        element = (an.get("links") or [None])[0] or fc.get("worst_link") or risk.get("bottleneck_link")
        etype = "link" if element else None
        drivers = (val or {}).get("drivers") or []
        reason = "ML sees the SLA drifting towards a breach" + (f": {'; '.join(drivers)}" if drivers else "")
    elif chk == "ml_risk":
        element, etype = risk.get("bottleneck_link"), "link"
        reason = f"ML congestion model flags the path (bottleneck {element})" if element else reason

    return {"check": chk, "state": top["state"], "element": element, "element_type": etype, "reason": reason,
            "contributing": [c["check"] for c in bad[1:]], "severity": "VIOLATED" if worst_state == 2 else "AT_RISK"}


_STATE_RANK = {"SATISFIED": 0, "AT_RISK": 1, "VIOLATED": 2}


def _mean(xs: List[Optional[float]]) -> Optional[float]:
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None


def effectiveness(samples: List[Dict[str, Any]], since: float, settle: int = 3) -> Dict[str, Any]:
    """How effective the deployed routes were, and whether each automatic move helped.

    *Route*: mean end-to-end RTT / loss measured on the path in the window, and the share of cycles where the
    answer to "policy still satisfied?" was yes.
    *Moves*: for every re-evaluation that moved traffic, the state and RTT of the cycle that triggered it
    against the next ``settle`` cycles on the new path. A move is EFFECTIVE when every one of those cycles is
    better than the triggering one (or SATISFIED), NOT_EFFECTIVE when any is as bad or worse, PENDING while
    fewer than ``settle`` cycles exist after it.
    """
    pts = [x for x in sorted(samples, key=lambda x: x["t"])]
    win = [x for x in pts if x["t"] >= since and x.get("status") != "UNKNOWN"]   # blind cycles: no data
    rtts = [(x.get("sla") or {}).get("rtt_avg_ms") for x in win]
    losses = [(x.get("sla") or {}).get("loss_pct") for x in win]
    yes = sum(1 for x in win if x.get("satisfied", x.get("status") == "SATISFIED"))
    moves = []
    for i, x in enumerate(pts):
        ev = x.get("reevaluation")
        if x["t"] < since or not ev or ev.get("outcome") not in MOVE_OUTCOMES:
            continue
        after = pts[i + 1:i + 1 + settle]
        b = _STATE_RANK.get(x.get("status"), 1)
        ranks = [_STATE_RANK.get(a.get("status"), 1) for a in after]
        if len(after) < settle:
            verdict = "PENDING"
        elif all(r == 0 or r < b for r in ranks):
            verdict = "EFFECTIVE"
        else:
            verdict = "NOT_EFFECTIVE"
        moves.append({"t": x["t"], "ts": x.get("ts"), "trigger": ev.get("trigger"), "outcome": ev.get("outcome"),
                      "before": {"status": x.get("status"), "path": x.get("path"),
                                 "rtt_avg_ms": (x.get("sla") or {}).get("rtt_avg_ms"),
                                 "loss_pct": (x.get("sla") or {}).get("loss_pct"),
                                 "cause": (x.get("root_cause") or {}).get("reason")},
                      "after": {"status": after[-1].get("status") if after else None,
                                "statuses": [a.get("status") for a in after],
                                "path": after[0].get("path") if after else None,
                                "rtt_avg_ms": _mean([(a.get("sla") or {}).get("rtt_avg_ms") for a in after]),
                                "loss_pct": _mean([(a.get("sla") or {}).get("loss_pct") for a in after])},
                      "verdict": verdict})
    judged = [m for m in moves if m["verdict"] != "PENDING"]
    good = sum(1 for m in judged if m["verdict"] == "EFFECTIVE")
    return {"route": {"cycles": len(win), "satisfied_cycles": yes,
                      "satisfied_pct": round(100.0 * yes / len(win), 1) if win else None,
                      "mean_rtt_ms": _mean(rtts), "mean_loss_pct": _mean(losses)},
            "moves": moves[-50:], "moves_judged": len(judged), "moves_effective": good,
            "move_effectiveness_pct": round(100.0 * good / len(judged), 1) if judged else None}


def _fmt(sec: Optional[float]) -> Optional[float]:
    return None if sec is None else round(sec, 1)


def sla_report(samples: List[Dict[str, Any]], since: float, until: float, max_gap_sec: float) -> Dict[str, Any]:
    """Time-weighted SLA report over ``[since, until]``.

    ``samples``: ``{"t", "status", "root_cause", "trigger", "path"}`` sorted by ``t``. A sample just before
    ``since`` may be included: it carries its state into the window (up to ``max_gap_sec``).
    A sample may carry ``"reevaluation": {"trigger", "outcome"}`` when that cycle re-evaluated the intent.
    """
    span = max(0.0, until - since)
    dur = {"SATISFIED": 0.0, "AT_RISK": 0.0, "VIOLATED": 0.0, "UNKNOWN": 0.0}
    breaches: Dict[str, int] = {}
    episodes: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    timeline: List[Dict[str, Any]] = []
    paths = set()
    reevals: List[Dict[str, Any]] = []

    pts = sorted(samples, key=lambda s: s["t"])
    for i, s in enumerate(pts):
        start = max(s["t"], since)
        nxt = pts[i + 1]["t"] if i + 1 < len(pts) else until
        end = min(nxt, s["t"] + max_gap_sec, until)
        st = s.get("status") or "UNKNOWN"
        st = st if st in dur else "UNKNOWN"
        if end > start:
            dur[st] += end - start
            if timeline and timeline[-1]["status"] == st and abs(timeline[-1]["end"] - start) < 1e-6:
                timeline[-1]["end"] = end
            else:
                timeline.append({"status": st, "start": start, "end": end})
        if s["t"] >= since:
            if s.get("path"):
                paths.add(tuple(s["path"]))
            if s.get("reevaluation"):
                reevals.append(s["reevaluation"])
            rc = s.get("root_cause")
            if st in ("VIOLATED", "AT_RISK") and rc:
                breaches[rc["check"]] = breaches.get(rc["check"], 0) + 1
        # Violation episodes: a run of VIOLATED samples. A gap in the data ends the episode at the last known time.
        if st == "VIOLATED" and s["t"] >= since - max_gap_sec:
            if cur and s["t"] - cur["_last"] <= max_gap_sec:
                cur["_last"] = s["t"]
                cur["end"] = end
            else:
                if cur:
                    episodes.append(cur)
                cur = {"start": start, "end": end, "_last": s["t"], "resolved": False,
                       "root_cause": s.get("root_cause"), "samples": 0}
            cur["samples"] += 1
        elif cur:
            cur["resolved"] = st != "UNKNOWN" and s["t"] - cur["_last"] <= max_gap_sec
            cur["end"] = s["t"] if cur["resolved"] else cur["end"]
            episodes.append(cur)
            cur = None
    if cur:
        episodes.append(cur)

    observed = dur["SATISFIED"] + dur["AT_RISK"] + dur["VIOLATED"]
    for e in episodes:
        e.pop("_last", None)
        e["duration_sec"] = _fmt(e["end"] - e["start"])
    resolved = [e["duration_sec"] for e in episodes if e["resolved"]]
    ok_time = dur["SATISFIED"] + dur["AT_RISK"]  # AT_RISK still meets the SLA; it is a warning
    moved = [r for r in reevals if r.get("outcome") in MOVE_OUTCOMES]
    return {
        "window": {"since": since, "until": until, "span_sec": _fmt(span)},
        "samples": sum(1 for s in pts if s["t"] >= since),
        "observed_sec": _fmt(observed),
        "coverage_pct": round(100.0 * observed / span, 1) if span else 0.0,
        "compliance_pct": round(100.0 * ok_time / observed, 2) if observed else None,
        "strict_compliance_pct": round(100.0 * dur["SATISFIED"] / observed, 2) if observed else None,
        "time_sec": {k: _fmt(v) for k, v in dur.items()},
        "violations": len(episodes),
        "open_violation": bool(episodes and not episodes[-1]["resolved"] and episodes[-1]["end"] >= until - max_gap_sec),
        "mttr_sec": _fmt(sum(resolved) / len(resolved)) if resolved else None,
        "longest_violation_sec": _fmt(max((e["duration_sec"] for e in episodes), default=None)),
        "episodes": episodes[-50:],
        "breaches_by_check": dict(sorted(breaches.items(), key=lambda kv: -kv[1])),
        "reevaluations": len(reevals),
        "reevaluations_by_trigger": {t: sum(1 for r in reevals if r.get("trigger") == t)
                                     for t in sorted({r.get("trigger") for r in reevals if r.get("trigger")})},
        "reroutes": len(moved),
        "distinct_paths": len(paths),
        "timeline": timeline[-500:],
        "effectiveness": effectiveness(pts, since),
    }
