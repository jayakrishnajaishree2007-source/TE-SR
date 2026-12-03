"""Validation and conflict detection.

Two questions are kept apart:

1. Is the request *valid*? (well formed, routers exist, values make sense,
   nothing contradicts, the module supports it). Failures are ERRORs and
   make the intent INVALID.
2. Can the network *satisfy* it? (a path exists, the bandwidth fits the
   links). Failures are FEASIBILITY warnings: the request stays valid but is
   marked INFEASIBLE or AT_RISK.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

from . import lexicon
from .schemas import (
    Classification,
    Constraint,
    Entities,
    NormalizedConstraints,
    ValidationCheck,
    ValidationIssue,
    ValidationReport,
)
from .topology import Topology

PERCENT_METRICS = ("packet_loss", "utilization")
BANDWIDTH_RISK_RATIO = 0.8


def detect_unsupported(text: str) -> List[Dict[str, str]]:
    found = []
    for category, pats in lexicon.UNSUPPORTED_OPERATIONS.items():
        for pat in pats:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                found.append({"category": category, "text": m.group(0)})
                break
    return found


def _suggest_router(name: str, topology: Topology) -> Optional[str]:
    m = re.search(r"(\d+)$", name or "")
    if m:
        guess = topology.canonical(f"R{int(m.group(1))}")
        if guess:
            return guess
    return None


class _Report:
    def __init__(self) -> None:
        self.issues: List[ValidationIssue] = []
        self.checks: List[ValidationCheck] = []
        self.feasibility_notes: List[str] = []
        self.infeasible = False
        self.at_risk = False
        self.feasibility_checked = False

    def add(self, code, severity, category, message, field=None, suggestion=None):
        self.issues.append(ValidationIssue(code=code, severity=severity, category=category, field=field,
                                           message=message, suggestion=suggestion))

    def check(self, name: str, passed: bool, detail: str) -> None:
        self.checks.append(ValidationCheck(name=name, passed=passed, detail=detail))


def validate(
    text: str,
    entities: Entities,
    constraints: Sequence[Constraint],
    normalized: NormalizedConstraints,
    classification: Classification,
    topology: Topology,
    unresolved: Sequence[Dict[str, str]] = (),
    mismatches: Sequence[Dict[str, str]] = (),
    unsupported: Sequence[Dict[str, str]] = (),
    negated_phrases: Sequence[str] = (),
    reviewed_fields: Sequence[str] = (),
) -> ValidationReport:
    r = _Report()
    routers_list = ", ".join(topology.routers)
    if topology.hosts:
        routers_list += "; hosts: " + ", ".join(sorted(topology.hosts))
    if topology.site_routers:
        routers_list += "; sites: " + ", ".join(sorted(topology.site_routers))

    # --- recognisable request -------------------------------------------------
    has_content = bool(entities.routers or constraints or classification.objectives or entities.application or mismatches)
    if not has_content and not unsupported:
        r.add("NOT_A_NETWORK_REQUEST", "ERROR", "UNSUPPORTED",
              "No routers, objectives, constraints or application were recognised in this request.",
              suggestion="Describe the flow, e.g. 'Send voice from R1 to R7 with latency under 20 ms'.")

    # --- required fields ------------------------------------------------------
    if not entities.source:
        r.add("MISSING_SOURCE", "ERROR", "MISSING_FIELD", "No source router was found.", field="source",
              suggestion=f"Name the ingress router with 'from <router>'. Routers in the topology: {routers_list}.")
    if not entities.destination:
        r.add("MISSING_DESTINATION", "ERROR", "MISSING_FIELD", "No destination router was found.", field="destination",
              suggestion=f"Name the egress router with 'to <router>'. Routers in the topology: {routers_list}.")
    r.check("Source router identified", bool(entities.source), entities.source or "missing")
    r.check("Destination router identified", bool(entities.destination), entities.destination or "missing")

    # --- routers against topology ----------------------------------------------
    unknown = []
    for men in entities.routers:
        if not men.in_topology and men.router not in unknown:
            unknown.append(men.router)
            hint = _suggest_router(men.router, topology)
            r.add("UNKNOWN_ROUTER", "ERROR", "INVALID_ROUTER",
                  f"'{men.raw}' ({men.role}) is not a router in the topology.", field=men.role,
                  suggestion=(f"Did you mean {hint}? " if hint else "") + f"Valid routers: {routers_list}.")
    r.check("Routers exist in topology", not unknown,
            "all mentioned routers found" if not unknown else f"unknown: {', '.join(unknown)}")

    if entities.source and entities.destination and entities.source == entities.destination:
        r.add("SAME_SOURCE_DESTINATION", "ERROR", "CONTRADICTION",
              f"Source and destination are both {entities.source}.", field="destination",
              suggestion="Pick two different routers.")
    r.check("Source differs from destination",
            not (entities.source and entities.source == entities.destination),
            "ok" if entities.source != entities.destination else f"both {entities.source}")

    sources = sorted({m.router for m in entities.routers if m.role == "source"})
    dests = sorted({m.router for m in entities.routers if m.role == "destination"})
    if len(sources) > 1:
        r.add("MULTIPLE_SOURCES", "WARNING", "AMBIGUOUS",
              f"Several source routers were named ({', '.join(sources)}); {entities.source} was used.",
              field="source", suggestion="Submit one request per flow, or split them onto separate lines.")
    if len(dests) > 1:
        r.add("MULTIPLE_DESTINATIONS", "WARNING", "AMBIGUOUS",
              f"Several destination routers were named ({', '.join(dests)}); {entities.destination} was used.",
              field="destination", suggestion="Submit one request per flow, or split them onto separate lines.")
    if entities.role_inferred and "source" not in reviewed_fields and "destination" not in reviewed_fields:
        r.add("ROLES_INFERRED", "WARNING", "AMBIGUOUS",
              f"Source and destination were assigned from word order ({entities.source} → {entities.destination}), "
              f"not from words like 'from' and 'to'.", field="source",
              suggestion="Confirm the direction, or rephrase as 'from <router> to <router>'.")
    unassigned = [m.raw for m in entities.routers if m.role == "unassigned"]
    if unassigned:
        r.add("UNUSED_ROUTER", "WARNING", "AMBIGUOUS",
              f"Router(s) {', '.join(unassigned)} were mentioned but their role is unclear and they were ignored.",
              suggestion="Use 'via <router>' for a waypoint or 'avoid <router>' to exclude it.")

    for node in entities.excluded:
        if node in (entities.source, entities.destination):
            r.add("EXCLUDED_ENDPOINT", "ERROR", "CONTRADICTION",
                  f"{node} is both an endpoint and a router to avoid.", field="excluded")
        if node in entities.waypoints:
            r.add("WAYPOINT_EXCLUDED", "ERROR", "CONTRADICTION",
                  f"{node} is listed both as a waypoint ('via') and as a router to avoid.", field="waypoints")
    for node in entities.waypoints:
        if node in (entities.source, entities.destination):
            r.add("WAYPOINT_IS_ENDPOINT", "WARNING", "AMBIGUOUS",
                  f"Waypoint {node} is also an endpoint; it adds nothing to the path.", field="waypoints")

    # --- constraints ----------------------------------------------------------
    value_errors = 0
    for c in constraints:
        label = c.metric.replace("_", " ")
        if c.value < 0:
            value_errors += 1
            r.add("NEGATIVE_VALUE", "ERROR", "INVALID_VALUE", f"{label} cannot be negative ('{c.raw_text}').", field=c.key)
            continue
        if c.metric in PERCENT_METRICS and c.value > 100:
            value_errors += 1
            r.add("PERCENT_OUT_OF_RANGE", "ERROR", "INVALID_VALUE",
                  f"{label} of {c.value:g}% is outside 0-100% ('{c.raw_text}').", field=c.key)
            continue
        if c.metric in ("latency", "bandwidth") and c.value == 0 and c.direction == ("max" if c.metric == "latency" else "min"):
            value_errors += 1
            r.add("ZERO_VALUE", "ERROR", "INVALID_VALUE",
                  f"A {label} of 0 {c.unit} is not a meaningful requirement ('{c.raw_text}').", field=c.key)
            continue
        if c.metric == "packet_loss" and c.direction == "max" and c.value == 0:
            r.add("ZERO_LOSS", "WARNING", "FEASIBILITY",
                  "0% packet loss cannot be guaranteed on a packet network; it is treated as 'as low as possible'.",
                  field=c.key)
            r.at_risk = True
        if c.metric in ("latency", "jitter") and c.value > 10_000:
            r.add("IMPLAUSIBLE_VALUE", "WARNING", "INVALID_VALUE",
                  f"{label} limit of {c.value:g} ms is unusually large; check the unit ('{c.raw_text}').", field=c.key)
        if c.unit_assumed:
            r.add("UNIT_ASSUMED", "WARNING", "ASSUMPTION",
                  f"No unit for '{c.raw_text}'; assumed {c.unit}.", field=c.key, suggestion="Add the unit explicitly.")
        if c.direction_inferred:
            r.add("DIRECTION_ASSUMED", "INFO", "ASSUMPTION",
                  f"'{c.raw_text}' has no comparison word; read as a {'maximum' if c.direction == 'max' else 'minimum'}.",
                  field=c.key)
        if c.raw_unit and any("bytes" in n for n in c.notes):
            r.add("BYTES_CONVERTED", "INFO", "ASSUMPTION",
                  f"'{c.raw_text}' was read as bytes per second and converted to {c.value:g} Mbps.", field=c.key)
        if c.metric == "bandwidth" and c.direction == "max":
            r.add("RATE_CAP_UNSUPPORTED", "WARNING", "UNSUPPORTED",
                  f"A bandwidth cap ('{c.raw_text}') needs policing/shaping, which an SR path policy does not do; it is ignored.",
                  field=c.key)
        elif c.metric != "bandwidth" and c.direction == "min" and not any("range" in n for n in c.notes):
            r.add("MINIMUM_UNSUPPORTED", "WARNING", "UNSUPPORTED",
                  f"A minimum {label} ('{c.raw_text}') is not a path requirement; it is ignored.", field=c.key)
        elif c.metric != "bandwidth" and c.direction == "min":
            r.add("RANGE_LOWER_BOUND_IGNORED", "INFO", "ASSUMPTION",
                  f"Only the upper bound of the {label} range is used for path selection.", field=c.key)

    by_key: Dict[str, List[Constraint]] = {}
    for c in constraints:
        by_key.setdefault(c.key, []).append(c)
    for key, items in by_key.items():
        values = sorted({c.value for c in items})
        if len(values) > 1:
            strictest = min(values) if items[0].direction == "max" else max(values)
            r.add("DUPLICATE_CONSTRAINT", "WARNING", "AMBIGUOUS",
                  f"{items[0].metric.replace('_', ' ')} is limited more than once ({', '.join(f'{v:g}' for v in values)} "
                  f"{items[0].unit}); the strictest, {strictest:g} {items[0].unit}, is used.", field=key)

    contradictions = 0
    for metric in lexicon.METRICS:
        mins = [c for c in constraints if c.metric == metric and c.direction == "min"]
        maxs = [c for c in constraints if c.metric == metric and c.direction == "max"]
        if mins and maxs:
            lo, hi = max(c.value for c in mins), min(c.value for c in maxs)
            if lo > hi:
                contradictions += 1
                r.add("CONTRADICTORY_BOUNDS", "ERROR", "CONTRADICTION",
                      f"{metric.replace('_', ' ')} must be at least {lo:g} and at most {hi:g} {mins[0].unit}; no value satisfies both.",
                      field=metric)

    for mm in mismatches:
        value_errors += 1
        r.add("UNIT_MISMATCH", "ERROR", "INVALID_VALUE", mm["message"], field=mm["metric"],
              suggestion=f"Use a {'time unit (ms)' if mm['metric'] in ('latency', 'jitter') else 'rate unit (Mbps/Gbps)' if mm['metric'] == 'bandwidth' else 'percentage'}.")
    for un in unresolved:
        r.add("AMBIGUOUS_VALUE", "WARNING", "AMBIGUOUS", f"'{un['text']}': {un['reason']}",
              suggestion=un.get("suggestion") or "Say which metric it limits, e.g. 'packet loss below 1%' or 'utilisation below 70%'.")
    r.check("Constraint values and units valid", value_errors == 0,
            f"{len(constraints)} constraint(s) checked" if value_errors == 0 else f"{value_errors} invalid value(s)")

    # --- classification conflicts --------------------------------------------
    for cf in classification.conflicts:
        if cf.type == "CONTRADICTION":
            is_priority = all(i.startswith("priority:") for i in cf.items)
            if not is_priority:
                contradictions += 1
            r.add("PRIORITY_CONFLICT" if is_priority else "OBJECTIVE_CONTRADICTION",
                  "WARNING" if is_priority else "ERROR", "CONTRADICTION", cf.message)
        elif cf.type == "MIXED":
            r.add("MIXED_OBJECTIVES", "INFO", "ASSUMPTION", cf.message, field="objectives")
        else:
            r.add("OBJECTIVE_TRADE_OFF", "INFO", "CONTRADICTION",
                  f"Trade-off between {' and '.join(cf.items)}: {cf.message}")
    r.check("No contradictory requirements", contradictions == 0 and not any(
        i.code in ("SAME_SOURCE_DESTINATION", "EXCLUDED_ENDPOINT", "WAYPOINT_EXCLUDED") for i in r.issues),
        "none found" if contradictions == 0 else f"{contradictions} contradiction(s)")

    # --- supported request ----------------------------------------------------
    for u in unsupported:
        r.add("UNSUPPORTED_OPERATION", "ERROR", "UNSUPPORTED",
              f"'{u['text']}' ({u['category'].replace('_', ' ').lower()}) is outside what an SR path policy can do.",
              suggestion="This module turns requests about paths, latency, bandwidth, jitter, loss and utilisation "
                         "into SR policies. Handle this part through device or security configuration.")
    r.check("Request type supported", not unsupported and has_content,
            "path steering request" if not unsupported else ", ".join(u["text"] for u in unsupported))

    if not classification.objectives and "objectives" not in reviewed_fields and has_content:
        r.add("NO_OBJECTIVE", "WARNING", "MISSING_FIELD",
              "No objective or constraint was found; the balanced QoS category is used by default.",
              field="objectives", suggestion="Say what matters, e.g. 'lowest latency' or 'at least 500 Mbps'.")
    r.check("Objective identified", bool(classification.objectives) or "objectives" in reviewed_fields,
            classification.primary_objective or ("set by administrator" if "objectives" in reviewed_fields else "none, default used"))
    for phrase in negated_phrases:
        r.add("NEGATED_OBJECTIVE", "INFO", "ASSUMPTION", f"'{phrase}' is negated in the request and was not used as an objective.")

    # --- feasibility (only for structurally valid requests) --------------------
    errors = [i for i in r.issues if i.severity == "ERROR"]
    if not errors and entities.source and entities.destination:
        _feasibility(r, entities, normalized, topology)

    warnings = [i for i in r.issues if i.severity == "WARNING"]
    infos = [i for i in r.issues if i.severity == "INFO"]
    status = "INVALID" if errors else ("VALID_WITH_WARNINGS" if warnings else "VALID")
    if errors or not r.feasibility_checked:
        feasibility = "NOT_ASSESSED"
        if errors:
            r.feasibility_notes.append("Feasibility is only assessed for valid requests.")
    elif r.infeasible:
        feasibility = "INFEASIBLE"
    elif r.at_risk:
        feasibility = "AT_RISK"
    else:
        feasibility = "FEASIBLE"

    order = {"ERROR": 0, "WARNING": 1, "INFO": 2}
    r.issues.sort(key=lambda i: order[i.severity])
    return ValidationReport(
        status=status,
        is_valid=not errors,
        feasibility=feasibility,
        feasibility_notes=r.feasibility_notes,
        issues=r.issues,
        checks=r.checks,
        error_count=len(errors),
        warning_count=len(warnings),
        info_count=len(infos),
    )


def _feasibility(r: _Report, entities: Entities, normalized: NormalizedConstraints, topology: Topology) -> None:
    src, dst = entities.source, entities.destination
    xl = list(getattr(entities, "excluded_links", []) or [])
    path = (topology.path_via(src, dst, entities.waypoints, entities.excluded, xl)
            if entities.waypoints else topology.shortest_path(src, dst, entities.excluded, xl))
    r.feasibility_checked = True
    if not path:
        r.infeasible = True
        why = []
        if entities.excluded:
            why.append(f"avoiding {', '.join(entities.excluded)}")
        if xl:
            why.append(f"avoiding links {', '.join(xl)}")
        if entities.waypoints:
            why.append(f"via {', '.join(entities.waypoints)}")
        msg = f"No path from {src} to {dst} exists in the topology" + (f" when {' and '.join(why)}." if why else ".")
        r.add("NO_PATH", "WARNING", "FEASIBILITY", msg,
              suggestion="Remove an exclusion or waypoint. The request is valid but this topology cannot carry it.")
        r.check("Path exists in topology", False, msg)
        r.feasibility_notes.append(msg)
        return
    m = topology.path_metric(path)
    basis = f"IS-IS metric {m}" if m is not None else "shortest by hop count"
    links = topology.path_links(path)
    r.check("Path exists in topology", True, " → ".join(path) + f" ({len(path) - 1} hops, {basis}"
            + (f", links {' '.join(links)}" if links else "") + ")")
    if xl:
        r.check("Path avoids excluded links", not topology.uses_links(path, xl), f"avoids {', '.join(xl)}")
    if topology.metric_weighted and not (entities.excluded or entities.waypoints or xl):
        r.feasibility_notes.append(f"Plain IS-IS would already use {' → '.join(path)} (metric {m}).")
    elif topology.metric_weighted:
        igp = topology.shortest_path(src, dst)
        if igp and igp != path:
            r.feasibility_notes.append(
                f"Plain IS-IS uses {' → '.join(igp)} (metric {topology.path_metric(igp)}); honouring the request "
                f"needs an SR policy steering onto {' → '.join(path)} (metric {m}).")

    need = normalized.min_bandwidth_mbps
    if need is not None:
        bottleneck = topology.bottleneck_capacity(path)
        best = topology.max_link_capacity_mbps
        if bottleneck is None or best is None:
            r.feasibility_notes.append("Link capacities are unknown, so the bandwidth requirement was not checked.")
            r.check("Bandwidth within link capacity", True, "not assessed: link capacities unknown")
        elif need > best:
            r.infeasible = True
            msg = (f"{need:g} Mbps is more than any link in the topology can carry (largest link {best:g} Mbps).")
            r.add("BANDWIDTH_EXCEEDS_CAPACITY", "WARNING", "FEASIBILITY", msg,
                  suggestion="The request is valid, but this network cannot satisfy it without more capacity.")
            r.check("Bandwidth within link capacity", False, msg)
            r.feasibility_notes.append(msg)
        elif need > bottleneck:
            r.at_risk = True
            msg = f"{need:g} Mbps exceeds the {bottleneck:g} Mbps bottleneck of the shortest path; another path is needed."
            r.add("BANDWIDTH_EXCEEDS_SHORTEST_PATH", "WARNING", "FEASIBILITY", msg)
            r.check("Bandwidth within link capacity", True, msg)
            r.feasibility_notes.append(msg)
        elif need > BANDWIDTH_RISK_RATIO * bottleneck:
            r.at_risk = True
            msg = (f"{need:g} Mbps is over {BANDWIDTH_RISK_RATIO:.0%} of the {bottleneck:g} Mbps path capacity, "
                   f"leaving little headroom for other traffic.")
            r.add("BANDWIDTH_HEADROOM_LOW", "WARNING", "FEASIBILITY", msg)
            r.check("Bandwidth within link capacity", True, msg)
            r.feasibility_notes.append(msg)
        else:
            r.check("Bandwidth within link capacity", True, f"{need:g} of {bottleneck:g} Mbps on the shortest path")

    if any(getattr(normalized, k) is not None for k in ("max_latency_ms", "max_jitter_ms", "max_packet_loss_pct",
                                                        "max_utilization_pct")):
        r.feasibility_notes.append(
            "Latency, jitter, loss and utilisation limits depend on live conditions; they are checked when the SR "
            "path is computed, against the path engine's estimates.")
