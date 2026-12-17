"""Policy Validation: check a computed SR route against predefined policies and constraints.

This is the stage between *Segment Routing Path Computation* and *Route Deployment* in the
architecture: the path engine proposes a route, and before anything is installed in the network the
route is checked against

* the network's own **predefined policies** (operator rules that hold for every intent: loop-free,
  label-stack depth, hop limit, maintenance windows, route-reflector transit, bandwidth reservations,
  path stretch, ML risk), and
* the **intent's own constraints** (latency, jitter, loss, bandwidth, utilisation, excluded routers or
  links, waypoints).

Every rule gives PASS, WARN, FAIL or SKIP (not applicable / no data). A rule's ``enforcement`` says
what a failure means: ``block`` (the route is REJECTED and not deployed), ``warn`` (deployed, the
failure is recorded as a warning) or ``off``. The verdict is APPROVED, APPROVED_WITH_WARNINGS or
REJECTED.

The same rules run twice: once per candidate during path computation (so the engine only selects
routes that will pass), and once more as a gate right before deployment, with the network state at
that moment (another intent may have reserved bandwidth in between).
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

ENFORCEMENTS = ("block", "warn", "off")

# Rules marked ``fixed`` are safety rules: their enforcement cannot be relaxed, only their parameters
# (if any) changed. The others are operator policy and can be set to block / warn / off.
DEFAULT_RULES: List[Dict[str, Any]] = [
    {"id": "loop_free", "label": "Route is loop-free", "group": "structure", "enforcement": "block", "fixed": True,
     "description": "No router appears twice on the route (a loop would black-hole or duplicate traffic)."},
    {"id": "topology_links", "label": "Every hop is a real link", "group": "structure", "enforcement": "block",
     "fixed": True, "description": "Each consecutive pair of routers is directly connected in the topology."},
    {"id": "max_sid_depth", "label": "SR label stack fits the routers (MSD)", "group": "segment routing",
     "enforcement": "block", "fixed": True, "params": {"msd": 10},
     "description": "Labels pushed at the headend do not exceed the Maximum SID Depth the routers support."},
    {"id": "intent_routing", "label": "Intent's routing rules", "group": "intent", "enforcement": "block",
     "fixed": True, "description": "Excluded routers and links are avoided, and every required waypoint is visited."},
    {"id": "intent_sla", "label": "Intent's performance limits", "group": "intent", "enforcement": "block",
     "fixed": True, "description": "Latency, jitter, loss, bandwidth and utilisation limits of the intent (or of the "
                                   "fallback step in use). An accepted best-effort route records misses as warnings."},
    {"id": "link_health", "label": "No down or saturated link", "group": "network", "enforcement": "block",
     "fixed": True, "description": "Live telemetry shows every link on the route up and below saturation."},
    {"id": "maintenance", "label": "Avoid routers/links in maintenance", "group": "operator",
     "enforcement": "block", "params": {"routers": [], "links": []},
     "description": "Routes must not cross routers or links an operator has put in a maintenance window."},
    {"id": "no_transit", "label": "Route reflectors carry no transit traffic", "group": "operator",
     "enforcement": "block",
     "description": "Route reflectors (IS-IS overload bit) are never used as a transit hop."},
    {"id": "max_hops", "label": "Hop-count limit", "group": "operator", "enforcement": "block",
     "params": {"max_hops": 10}, "description": "A route may not have more hops than this."},
    {"id": "bandwidth_reservation", "label": "Bandwidth reservations fit the links", "group": "operator",
     "enforcement": "block", "params": {"reservable_pct": 90},
     "description": "Bandwidth promised to this intent plus every other deployed intent on a shared link stays "
                    "within the reservable share of that link's capacity."},
    {"id": "max_stretch", "label": "Route is not much longer than IS-IS", "group": "operator",
     "enforcement": "warn", "params": {"max_stretch": 2.0},
     "description": "IS-IS metric of the route is at most this multiple of the IS-IS shortest path."},
    {"id": "ml_risk", "label": "ML sees no high risk on the route", "group": "prediction", "enforcement": "warn",
     "params": {"max_failure_probability": 0.5},
     "description": "The congestion model does not predict HIGH congestion and the link forecaster does not expect "
                    "a link on the route to fail."},
]

# Rules that only look at the network (used per candidate during path computation; the intent's own
# limits are already checked there by the path engine).
NETWORK_RULES = {"loop_free", "topology_links", "max_sid_depth", "maintenance", "no_transit", "max_hops",
                 "bandwidth_reservation", "max_stretch", "ml_risk"}

_LIMITS = (  # (constraint field, candidate field, label, unit, is_minimum)
    ("max_latency_ms", "latency_ms", "latency", "ms", False),
    ("max_jitter_ms", "jitter_ms", "jitter", "ms", False),
    ("max_packet_loss_pct", "packet_loss_pct", "packet loss", "%", False),
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def default_policy_set() -> Dict[str, Any]:
    return {"version": 1, "updated_at": None, "updated_by": None, "rules": copy.deepcopy(DEFAULT_RULES)}


def merge_policy_set(stored: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Stored operator settings on top of the defaults (new default rules appear automatically)."""
    out = default_policy_set()
    if not stored:
        return out
    by_id = {r["id"]: r for r in stored.get("rules") or []}
    for r in out["rules"]:
        s = by_id.get(r["id"])
        if not s:
            continue
        if not r.get("fixed") and s.get("enforcement") in ENFORCEMENTS:
            r["enforcement"] = s["enforcement"]
        if r.get("params") and isinstance(s.get("params"), dict):
            r["params"].update({k: v for k, v in s["params"].items() if k in r["params"]})
    for k in ("version", "updated_at", "updated_by"):
        if stored.get(k) is not None:
            out[k] = stored[k]
    return out


def _num(v: Any, name: str, lo: float, hi: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")
    if not lo <= f <= hi:
        raise ValueError(f"{name} must be between {lo:g} and {hi:g}")
    return f


def update_policy_set(current: Dict[str, Any], changes: List[Dict[str, Any]], topology: Any,
                      by: Optional[str] = None) -> Dict[str, Any]:
    """Apply operator edits ``[{id, enforcement?, params?}]``; raises ValueError on a bad edit."""
    out = copy.deepcopy(current)
    rules = {r["id"]: r for r in out["rules"]}
    for ch in changes:
        r = rules.get(ch.get("id"))
        if not r:
            raise ValueError(f"Unknown policy rule {ch.get('id')!r}")
        enf = ch.get("enforcement")
        if enf is not None:
            if enf not in ENFORCEMENTS:
                raise ValueError(f"enforcement must be one of {', '.join(ENFORCEMENTS)}")
            if r.get("fixed") and enf != r["enforcement"]:
                raise ValueError(f"'{r['label']}' is a safety rule; its enforcement cannot be changed")
            r["enforcement"] = enf
        for k, v in (ch.get("params") or {}).items():
            if k not in (r.get("params") or {}):
                raise ValueError(f"Rule {r['id']} has no parameter {k!r}")
            if k == "msd":
                v = int(_num(v, "MSD", 1, 30))
            elif k == "max_hops":
                v = int(_num(v, "max hops", 1, 64))
            elif k == "reservable_pct":
                v = _num(v, "reservable %", 1, 100)
            elif k == "max_stretch":
                v = _num(v, "max stretch", 1, 10)
            elif k == "max_failure_probability":
                v = _num(v, "failure probability", 0, 1)
            elif k == "routers":
                v = _routers(v, topology)
            elif k == "links":
                v = _links(v, topology)
            r["params"][k] = v
    out["version"] = int(current.get("version") or 1) + 1
    out["updated_at"], out["updated_by"] = now_iso(), by
    return out


def _routers(v: Any, topology: Any) -> List[str]:
    if not isinstance(v, list):
        raise ValueError("routers must be a list")
    out = []
    for name in v:
        c = topology.canonical(str(name)) if topology is not None else str(name)
        if not c:
            raise ValueError(f"Unknown router {name!r}")
        out.append(c)
    return sorted(set(out))


def _links(v: Any, topology: Any) -> List[str]:
    """Link ids (e.g. L7) or router pairs ("R2-R3"), normalised to a pair key when there is no id."""
    if not isinstance(v, list):
        raise ValueError("links must be a list")
    out = []
    for item in v:
        s = str(item).strip()
        if "-" in s:
            a, b = (x.strip() for x in s.split("-", 1))
            ca, cb = topology.canonical(a), topology.canonical(b)
            if not ca or not cb or cb not in topology.neighbors(ca):
                raise ValueError(f"{s!r} is not a link in the topology")
            out.append(topology.link_id(ca, cb) or link_key(ca, cb))
        else:
            out.append(s)
    return sorted(set(out))


def link_key(a: str, b: str) -> str:
    return "-".join(sorted((a, b)))


def hop_ids(path: List[str], topology: Any) -> List[Tuple[str, str, str]]:
    """[(a, b, id)] per hop; id = topology link id, or "A-B" when the topology has none."""
    return [(a, b, topology.link_id(a, b) or link_key(a, b)) for a, b in zip(path, path[1:])]


def label_depth(path: List[str], sids: Dict[str, int]) -> int:
    """Labels the headend pushes for a strict SR path (adjacent first segment is implicit null)."""
    return max(0, len([r for r in path[1:] if r in sids]) - 1)


# --------------------------------------------------------------------- the checks
def validate_route(
    path: List[str],
    *,
    topology: Any,
    policy_set: Dict[str, Any],
    candidate: Optional[Dict[str, Any]] = None,
    constraints: Optional[Dict[str, Any]] = None,
    excluded: Iterable[str] = (),
    excluded_links: Iterable[str] = (),
    waypoints: Iterable[str] = (),
    demand_mbps: Optional[float] = None,
    reservations: Optional[List[Dict[str, Any]]] = None,
    igp_path: Optional[List[str]] = None,
    sla_mode: str = "block",
    only: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Validate one route. ``sla_mode`` = enforcement of the intent's limits (``warn`` for best effort).

    ``reservations``: other deployed intents ``[{intent_id, name, path, mbps}]`` (this intent excluded).
    ``only``: run just these rule ids (the rest are left out of the report).
    """
    cand = candidate or {}
    risk = cand.get("ml_risk") or {}
    constraints = {k: v for k, v in (constraints or {}).items() if v is not None}
    sids = getattr(topology, "node_sids", {}) or {}
    wanted = set(only) if only is not None else None
    checks: List[Dict[str, Any]] = []
    hops = hop_ids(path, topology)

    for rule in policy_set["rules"]:
        rid = rule["id"]
        if wanted is not None and rid not in wanted:
            continue
        enf = sla_mode if rid == "intent_sla" else rule["enforcement"]
        p = rule.get("params") or {}
        state, detail, value = "PASS", "", None

        if enf == "off":
            state, detail = "SKIP", "rule switched off by the operator"
        elif rid == "loop_free":
            dup = sorted({r for r in path if path.count(r) > 1})
            state, detail = ("FAIL", f"{', '.join(dup)} appear(s) more than once") if dup else \
                ("PASS", f"{len(path)} distinct routers")
        elif rid == "topology_links":
            bad = [f"{a}–{b}" for a, b in zip(path, path[1:]) if b not in topology.neighbors(a)]
            if len(path) < 2:
                state, detail = "FAIL", "route has fewer than two routers"
            elif bad:
                state, detail = "FAIL", "not connected: " + ", ".join(bad)
            else:
                state, detail = "PASS", f"{len(path) - 1} hops, all connected"
        elif rid == "max_sid_depth":
            if not sids:
                state, detail = "SKIP", "topology has no SR node SIDs"
            else:
                d, msd = label_depth(path, sids), int(p.get("msd", 10))
                value = d
                outside = [r for r in path[1:] if r not in sids]
                state = "FAIL" if d > msd else "PASS"
                detail = f"{d} label(s) pushed, MSD {msd}" + (
                    f"; {', '.join(outside)} outside the SR domain (pinned with policy routing)" if outside else "")
        elif rid == "intent_routing":
            bad = []
            used = [r for r in path[1:-1] if r in set(excluded)]
            if used:
                bad.append("uses excluded router(s) " + ", ".join(used))
            xl = set(excluded_links)
            used_l = [i for _, _, i in hops if i in xl]
            if used_l:
                bad.append("uses excluded link(s) " + ", ".join(used_l))
            missed = [w for w in waypoints if w not in path]
            if missed:
                bad.append("misses waypoint(s) " + ", ".join(missed))
            if not (list(excluded) or xl or list(waypoints)):
                state, detail = "PASS", "intent names no exclusions or waypoints"
            else:
                state, detail = ("FAIL", "; ".join(bad)) if bad else ("PASS", "exclusions avoided, waypoints visited")
        elif rid == "intent_sla":
            state, detail = _sla(cand, constraints, demand_mbps)
        elif rid == "link_health":
            hv = [h for h in cand.get("hard_violations") or [] if not str(h).startswith("policy: ")]
            down = risk.get("down_links") or []
            if not risk and not hv:
                state, detail = "SKIP", "no live link telemetry for this route"
            elif hv or down:
                state, detail = "FAIL", "; ".join(hv or [f"link(s) {', '.join(down)} down"])
            else:
                u = risk.get("bottleneck_utilization_pct")
                state, detail = "PASS", "all links up" + (f"; busiest {risk.get('bottleneck_link')} at {u:g}%"
                                                         if u is not None else "")
        elif rid == "maintenance":
            mr, ml = set(p.get("routers") or []), set(p.get("links") or [])
            if not mr and not ml:
                state, detail = "PASS", "no maintenance window set"
            else:
                hit_r = [r for r in path if r in mr]
                hit_l = [i for _, _, i in hops if i in ml]
                bad = (["router(s) " + ", ".join(hit_r)] if hit_r else []) + (
                    ["link(s) " + ", ".join(hit_l)] if hit_l else [])
                state, detail = ("FAIL", "crosses maintenance " + " and ".join(bad)) if bad else \
                    ("PASS", "avoids every router and link in maintenance")
        elif rid == "no_transit":
            rr = set(getattr(topology, "no_transit", set()) or set())
            if not rr:
                state, detail = "SKIP", "topology has no route reflectors"
            else:
                hit = [r for r in path[1:-1] if r in rr]
                state, detail = ("FAIL", f"transits route reflector(s) {', '.join(hit)}") if hit else \
                    ("PASS", "no route reflector used as transit")
        elif rid == "max_hops":
            n, lim = len(path) - 1, int(p.get("max_hops", 10))
            value = n
            state, detail = ("FAIL" if n > lim else "PASS"), f"{n} hops, limit {lim}"
        elif rid == "bandwidth_reservation":
            state, detail, value = _reservations(path, hops, topology, demand_mbps, reservations or [],
                                                 float(p.get("reservable_pct", 90)))
        elif rid == "max_stretch":
            m, base = topology.path_metric(path), topology.path_metric(igp_path or [])
            if not m or not base:
                state, detail = "SKIP", "no IS-IS metrics to compare"
            else:
                s, lim = m / base, float(p.get("max_stretch", 2.0))
                value = round(s, 2)
                state = "FAIL" if s > lim else "PASS"
                detail = f"IS-IS metric {m} vs shortest {base} ({s:.2f}×, limit {lim:g}×)"
        elif rid == "ml_risk":
            if not risk:
                state, detail = "SKIP", "no ML prediction for this route"
            else:
                cong = risk.get("congestion_risk")
                fc = risk.get("forecast") or {}
                pf = fc.get("p_fail")
                lim = float(p.get("max_failure_probability", 0.5))
                bad = []
                if str(cong).upper() == "HIGH":
                    bad.append(f"HIGH congestion predicted on {risk.get('bottleneck_link')}")
                if pf is not None and pf > lim:
                    bad.append(f"link {fc.get('worst_link')} failure probability {pf:.0%} > {lim:.0%}")
                state = "FAIL" if bad else "PASS"
                detail = "; ".join(bad) if bad else (f"congestion {cong or 'n/a'}"
                                                    + (f", failure probability {pf:.0%}" if pf is not None else ""))
        else:  # pragma: no cover - unknown stored rule
            state, detail = "SKIP", "unknown rule"

        if state == "FAIL" and enf == "warn":
            state = "WARN"
        checks.append({"id": rid, "label": rule["label"], "group": rule.get("group"), "enforcement": enf,
                       "state": state, "detail": detail, "value": value})

    failed = [c for c in checks if c["state"] == "FAIL"]
    warned = [c for c in checks if c["state"] == "WARN"]
    verdict = "REJECTED" if failed else ("APPROVED_WITH_WARNINGS" if warned else "APPROVED")
    return {
        "verdict": verdict,
        "approved": not failed,
        "path": list(path),
        "validated_at": now_iso(),
        "policy_set_version": policy_set.get("version"),
        "summary": _summary(verdict, failed, warned, checks),
        "failed": [f"{c['label']}: {c['detail']}" for c in failed],
        "warnings": [f"{c['label']}: {c['detail']}" for c in warned],
        "checks": checks,
    }


def _summary(verdict: str, failed, warned, checks) -> str:
    ran = len([c for c in checks if c["state"] != "SKIP"])
    if verdict == "REJECTED":
        return f"Rejected: {len(failed)} of {ran} policies fail."
    if verdict == "APPROVED_WITH_WARNINGS":
        return f"Approved with {len(warned)} warning(s); {ran} policies checked."
    return f"Approved: all {ran} applicable policies pass."


def _sla(cand: Dict[str, Any], c: Dict[str, Any], demand: Optional[float]) -> Tuple[str, str]:
    if not c and not demand:
        return "PASS", "intent sets no performance limits"
    if not cand:
        return "SKIP", "no path-engine estimates for this route"
    risk = cand.get("ml_risk") or {}
    misses, oks = [], []
    for key, field, label, unit, _ in _LIMITS:
        lim, v = c.get(key), cand.get(field)
        if lim is None or v is None:
            continue
        (misses if v > lim else oks).append(f"{label} {v:g} {unit} {'>' if v > lim else '≤'} {lim:g} {unit}")
    lim = c.get("max_utilization_pct")
    if lim is not None:
        vals = [x for x in (cand.get("utilization_pct"), risk.get("bottleneck_utilization_pct")) if x is not None]
        if vals:
            v = max(vals)
            (misses if v > lim else oks).append(f"utilisation {v:g}% {'>' if v > lim else '≤'} {lim:g}%")
    bw = c.get("min_bandwidth_mbps") or demand
    if bw:
        # Same basis as the path engine: estimated free bandwidth, and the bottleneck link's capacity.
        v = cand.get("available_bandwidth_mbps")
        if v is not None:
            (misses if v < bw else oks).append(f"free bandwidth {v:g} Mbps {'<' if v < bw else '≥'} {bw:g} Mbps")
        cap = risk.get("bottleneck_capacity_mbps")
        if cap:
            (misses if cap < bw else oks).append(f"bottleneck capacity {cap:g} Mbps {'<' if cap < bw else '≥'} "
                                                 f"{bw:g} Mbps")
    if misses:
        return "FAIL", "; ".join(misses)
    if not oks:
        return "SKIP", "no estimate for the limited metrics"
    return "PASS", "; ".join(oks)


def _reservations(path, hops, topology, demand, others, pct) -> Tuple[str, str, Any]:
    if not demand:
        return "PASS", "intent reserves no bandwidth", None
    worst = None
    for a, b, lid in hops:
        cap = topology.capacity(a, b)
        if not cap:
            continue
        sharing = [o for o in others if o.get("mbps") and lid in {i for _, _, i in hop_ids(o["path"], topology)}]
        used = sum(o["mbps"] for o in sharing)
        limit = cap * pct / 100.0
        load = used + demand
        row = {"link": lid, "capacity_mbps": cap, "reserved_by_others_mbps": used, "this_mbps": demand,
               "limit_mbps": round(limit, 1), "shared_with": [o.get("name") or o.get("intent_id") for o in sharing]}
        if worst is None or load / limit > (worst["reserved_by_others_mbps"] + demand) / worst["limit_mbps"]:
            worst = row
        # Only overbooking by *other* intents breaks this policy. A demand bigger than the link on its own is
        # the intent's own bandwidth limit (intent_sla), which may still be accepted as best effort.
        if used and load > limit:
            return ("FAIL", f"{lid}: {demand:g} Mbps + {used:g} Mbps already reserved"
                    + (f" by {', '.join(row['shared_with'])}" if sharing else "")
                    + f" > {limit:g} Mbps ({pct:g}% of {cap:g})", row)
    if worst is None:
        return "SKIP", "link capacities unknown", None
    if not worst["reserved_by_others_mbps"]:
        return "PASS", "no other deployed intent reserves bandwidth on this route", worst
    return ("PASS", f"busiest link {worst['link']}: {worst['reserved_by_others_mbps'] + demand:g} of "
            f"{worst['limit_mbps']:g} Mbps reservable", worst)
