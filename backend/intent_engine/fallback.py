"""Per-intent fallback orders ("ladders") approved by the administrator ahead of time.

Packets must never wait for a person. When a live flow's intent can no longer be met, the controller walks
down the intent's fallback order on its own, marks the flow DEGRADED, alerts the administrator (who can
override later) and climbs back up as soon as a better step is achievable again.

A ladder is an ordered list of steps:

* ``primary``      - the intent exactly as requested (always step 0)
* ``relax``        - the same intent with some limits replaced, e.g. "any path under 50 ms"
                     (``constraints`` maps a limit to its new value; ``null`` drops the limit)
* ``best_effort``  - the candidate that misses the requested limits by the least (no broken links)
* ``igp``          - withdraw the policy so traffic follows the plain IS-IS shortest path

Until an administrator approves a ladder, live flows use the implicit order ``primary -> best_effort``
(the behaviour chosen on Dec 3: move to the closest path, mark DEGRADED, alert). A *new* intent that
cannot be met never moves traffic on its own: it opens a decision for the administrator with a timeout.
Its traffic keeps flowing on IS-IS meanwhile; on timeout the safe default applies (``fallback`` = first
achievable step of an approved ladder, ``igp`` = leave it on IS-IS).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

STEP_KINDS = ("primary", "relax", "best_effort", "igp")
LIMIT_FIELDS = {
    "max_latency_ms": ("latency", "ms"),
    "min_bandwidth_mbps": ("bandwidth", "Mbps"),
    "max_jitter_ms": ("jitter", "ms"),
    "max_packet_loss_pct": ("packet loss", "%"),
    "max_utilization_pct": ("utilisation", "%"),
}
SAFE_DEFAULTS = ("fallback", "igp")
DEFAULT_DECISION_TIMEOUT_S = 300
MAX_STEPS = 6


def _fmt(v: float) -> str:
    return f"{v:g}"


def describe_limits(c: Dict[str, Any]) -> str:
    parts = []
    for k, (label, unit) in LIMIT_FIELDS.items():
        v = c.get(k)
        if v is None:
            continue
        op = "≥" if k.startswith("min_") else "≤"
        parts.append(f"{label} {op} {_fmt(v)} {unit}")
    return ", ".join(parts)


def default_label(step: Dict[str, Any], base: Dict[str, Any]) -> str:
    kind = step["kind"]
    if kind == "primary":
        d = describe_limits(base)
        return f"As requested ({d})" if d else "As requested"
    if kind == "relax":
        d = describe_limits(effective_constraints(step, base))
        return f"Any path with {d}" if d else "Any working path"
    if kind == "best_effort":
        return "Closest path to the intent (best effort)"
    return "Plain IS-IS shortest path (policy withdrawn)"


def effective_constraints(step: Dict[str, Any], base: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in base.items() if v is not None}
    for k, v in (step.get("constraints") or {}).items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    return out


def _round_limit(field: str, v: float) -> float:
    if field.startswith("min_"):
        return float(math.floor(v))
    if v < 1:
        return math.ceil(v * 10) / 10
    return float(math.ceil(v))


def suggest_steps(base: Dict[str, Any], category: Optional[str] = None) -> List[Dict[str, Any]]:
    """A sensible starting ladder the administrator edits and approves."""
    steps: List[Dict[str, Any]] = [{"kind": "primary"}]
    relaxed: Dict[str, Any] = {}
    for k, v in base.items():
        if v is None or k not in LIMIT_FIELDS:
            continue
        if k == "max_utilization_pct":
            relaxed[k] = min(95.0, _round_limit(k, v * 1.25))
        elif k.startswith("min_"):
            relaxed[k] = _round_limit(k, v * 0.5)
        else:
            relaxed[k] = _round_limit(k, v * 2)
    if not relaxed and category == "LOW_LATENCY":
        relaxed = {"max_latency_ms": 50.0}
    if relaxed:
        steps.append({"kind": "relax", "constraints": relaxed})
    steps += [{"kind": "best_effort"}, {"kind": "igp"}]
    return steps


def normalize_steps(steps: List[Dict[str, Any]], base: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Validate an administrator-supplied ladder. Raises ValueError with a readable message."""
    if not isinstance(steps, list) or not steps:
        raise ValueError("A fallback order needs at least one step.")
    out: List[Dict[str, Any]] = []
    for i, raw in enumerate(steps):
        if not isinstance(raw, dict):
            raise ValueError(f"Step {i + 1} must be an object.")
        kind = raw.get("kind")
        if kind not in STEP_KINDS:
            raise ValueError(f"Step {i + 1}: unknown kind {kind!r} (use one of {', '.join(STEP_KINDS)}).")
        if kind == "primary" and i != 0:
            raise ValueError("'primary' (the intent as requested) can only be the first step.")
        step: Dict[str, Any] = {"kind": kind}
        if kind == "relax":
            cons = raw.get("constraints") or {}
            if not isinstance(cons, dict) or not cons:
                raise ValueError(f"Step {i + 1}: a 'relax' step needs constraints, e.g. {{\"max_latency_ms\": 50}}.")
            clean = {}
            for k, v in cons.items():
                if k not in LIMIT_FIELDS:
                    raise ValueError(f"Step {i + 1}: unknown limit {k!r}.")
                if v is not None:
                    try:
                        v = float(v)
                    except (TypeError, ValueError):
                        raise ValueError(f"Step {i + 1}: {k} must be a number or null.")
                    if v < 0 or (k.endswith("_pct") and v > 100):
                        raise ValueError(f"Step {i + 1}: {k} = {v:g} is out of range.")
                clean[k] = v
            step["constraints"] = clean
        label = (raw.get("label") or "").strip()
        step["label"] = label[:120] or default_label(step, base)
        out.append(step)
    if out[0]["kind"] != "primary":
        out.insert(0, {"kind": "primary", "label": default_label({"kind": "primary"}, base)})
    kinds = [s["kind"] for s in out]
    if kinds.count("igp") > 1 or kinds.count("best_effort") > 1:
        raise ValueError("'best_effort' and 'igp' can each appear once.")
    if "igp" in kinds and kinds.index("igp") != len(kinds) - 1:
        raise ValueError("'igp' (withdraw to IS-IS) must be the last step: nothing below it can be reached.")
    if len(out) > MAX_STEPS:
        raise ValueError(f"At most {MAX_STEPS} steps.")
    return out


def implicit_ladder(base: Dict[str, Any]) -> Dict[str, Any]:
    steps = [{"kind": "primary"}, {"kind": "best_effort"}]
    for s in steps:
        s["label"] = default_label(s, base)
    return {"steps": steps, "approved": False, "implicit": True, "decision_timeout_s": DEFAULT_DECISION_TIMEOUT_S,
            "safe_default": "igp", "recovery_checks": 1}


# ------------------------------------------------------------- evaluation
def _cand_value(cand: Dict[str, Any], field: str) -> Optional[float]:
    risk = cand.get("ml_risk") or {}
    if field == "max_latency_ms":
        return cand.get("latency_ms")
    if field == "max_jitter_ms":
        return cand.get("jitter_ms")
    if field == "max_packet_loss_pct":
        return cand.get("packet_loss_pct")
    if field == "max_utilization_pct":
        vals = [v for v in (cand.get("utilization_pct"), risk.get("bottleneck_utilization_pct")) if v is not None]
        return max(vals) if vals else None
    if field == "min_bandwidth_mbps":
        util = cand.get("utilization_pct") or 0.0
        vals = [(cand.get("bandwidth_mbps") or 0.0) * (1 - util / 100.0)]
        if cand.get("measured_free_mbps") is not None:
            vals.append(cand["measured_free_mbps"])
        if risk.get("bottleneck_capacity_mbps"):
            vals.append(risk["bottleneck_capacity_mbps"])
        return min(vals)
    return None


def candidate_meets(cand: Dict[str, Any], limits: Dict[str, Any]) -> List[str]:
    """Violations of ``limits`` by one evaluated candidate (empty list = it meets them)."""
    out = list(cand.get("hard_violations") or [])
    for k, limit in limits.items():
        if limit is None or k not in LIMIT_FIELDS:
            continue
        v = _cand_value(cand, k)
        if v is None:
            continue
        label, unit = LIMIT_FIELDS[k]
        if k.startswith("min_") and v < limit:
            out.append(f"{label} {v:g} {unit} < {limit:g} {unit}")
        elif not k.startswith("min_") and v > limit:
            out.append(f"{label} {v:g} {unit} > {limit:g} {unit}")
    return out


def _rank(c: Dict[str, Any]):
    return (c.get("live_score") if c.get("live_score") is not None else c.get("score", 0.0))


def step_choice(step: Dict[str, Any], pc: Dict[str, Any], base: Dict[str, Any],
                exclude: Optional[List[List[str]]] = None) -> Optional[Dict[str, Any]]:
    """The path this step would use given a path computation, or None if the step is not achievable now.

    ``exclude``: paths that must not be used (e.g. their install just failed).
    """
    kind = step["kind"]
    exclude = exclude or []
    cands = [c for c in (pc.get("candidates") or []) if c.get("path") not in exclude]
    if kind == "primary":
        sel = pc.get("selected")
        return dict(sel, kind="primary") if sel and sel.get("path") not in exclude else None
    if kind == "relax":
        limits = effective_constraints(step, base)
        ok = [c for c in cands if not candidate_meets(c, limits)]
        if not ok:
            return None
        best = min(ok, key=_rank)
        return {"kind": "relax", "path": best["path"], "segment_list": best.get("segment_list"),
                "candidate_index": best.get("candidate_index"), "limits": limits,
                "shortfalls": best.get("shortfalls") or [], "total_miss_pct": best.get("total_miss_pct", 0.0)}
    if kind == "best_effort":
        be = pc.get("best_effort")
        if be and be.get("path") not in exclude:
            return dict(be, kind="best_effort")
        usable = [c for c in cands if not c.get("hard_violations")]
        if not usable:
            return None
        best = min(usable, key=lambda c: (c.get("total_miss_pct", 0.0), _rank(c)))
        return {"kind": "best_effort", "path": best["path"], "segment_list": best.get("segment_list"),
                "candidate_index": best.get("candidate_index"), "shortfalls": best.get("shortfalls") or [],
                "total_miss_pct": best.get("total_miss_pct", 0.0), "suggested_constraints": {}}
    if kind == "igp":
        igp = pc.get("igp_path") or {}
        return {"kind": "igp", "path": igp.get("path") or [], "segment_list": None, "withdraw": True}
    return None


def evaluate_ladder(ladder: Dict[str, Any], pc: Dict[str, Any], base: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for i, step in enumerate(ladder["steps"]):
        ch = step_choice(step, pc, base) if pc else None
        out.append({"index": i, "kind": step["kind"], "label": step["label"], "achievable": ch is not None,
                    "path": (ch or {}).get("path")})
    return out
