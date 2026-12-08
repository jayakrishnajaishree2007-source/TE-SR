"""Intent parsing pipeline.

``IntentParser.parse`` splits free text into one or more network requests and
runs each through entity extraction, constraint extraction, classification and
validation. ``IntentParser.reanalyze`` re-runs the pipeline with administrator
corrections applied on top of the parsed result.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import lexicon
from .classifier import category_for_objectives, classify
from .constraints import extract_constraints, normalize
from .entities import extract_entities
from .schemas import (
    ApplicationMatch,
    Classification,
    Constraint,
    IntentAnalysis,
    Objective,
    ObjectiveEvidence,
    Priority,
    RouterMention,
)
from .topology import Topology
from .validator import detect_unsupported, validate

PARSER_VERSION = "1.0.0"

_ROUTER_TOKEN = r"(?:(?:router|node)\s+)?(?:R|PE|CE|N|AGG|BR|RR|P)?-?\d{1,3}\b"
_FLOW_START = re.compile(
    r"\b(?:from|between|source)\s+(?:the\s+)?" + _ROUTER_TOKEN
    + r"|\b(?:R|PE|CE|AGG|BR|P)-?\d{1,3}\s*(?:->|→|=>|to)\s*(?:router\s+)?(?:R|PE|CE|AGG|BR|P)-?\d{1,3}\b",
    re.IGNORECASE,
)
_CONJ = re.compile(r",?\s+(?:and(?:\s+also)?|also|then|plus|while|as well as)\s+|,\s*", re.IGNORECASE)
_LIST_MARKER = re.compile(r"^\s*(?:[-*•]|\d+[.)]|\(\d+\)|[a-z][.)])\s+", re.IGNORECASE)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def split_requests(text: str) -> List[str]:
    """Split input into separate network requests.

    - each non-empty line / ';' segment is considered separately;
    - sentences without a flow (no 'from X'/'X to Y') add requirements to the
      neighbouring request instead of starting a new one;
    - one sentence holding two flows is split at the conjunction before the
      second flow.
    """
    chunks: List[str] = []
    for line in re.split(r"[\n;]+", text):
        line = _LIST_MARKER.sub("", line).strip()
        if line:
            chunks.append(line)

    sentences: List[str] = []
    for chunk in chunks:
        sentences.extend(s.strip() for s in _SENTENCE_SPLIT.split(chunk) if s.strip())

    pieces: List[str] = []
    for sentence in sentences:
        pieces.extend(_split_sentence_flows(sentence))

    requests: List[str] = []
    pending_prefix: List[str] = []
    for piece in pieces:
        if _FLOW_START.search(piece):
            requests.append(" ".join(pending_prefix + [piece]).strip())
            pending_prefix = []
        elif requests:
            requests[-1] = f"{requests[-1].rstrip('.')}. {piece}"
        else:
            pending_prefix.append(piece)
    if pending_prefix:
        if requests:
            requests[0] = " ".join(pending_prefix + [requests[0]])
        else:
            requests.append(" ".join(pending_prefix))
    cleaned = [re.sub(r"^(?:and|also|then|plus|additionally)[,\s]+", "", r.strip(), flags=re.IGNORECASE) for r in requests]
    return [r[:1].upper() + r[1:] for r in cleaned if r]


def _split_sentence_flows(sentence: str) -> List[str]:
    starts = [m.start() for m in _FLOW_START.finditer(sentence)]
    if len(starts) < 2:
        return [sentence]
    cut_points = []
    for prev, cur in zip(starts, starts[1:]):
        best = None
        for c in _CONJ.finditer(sentence, prev, cur):
            best = c
        if best is not None:
            # Also move a leading verb ("send backups") with the second flow.
            cut_points.append((best.start(), best.end()))
    if not cut_points:
        return [sentence]
    parts, last = [], 0
    for a, b in cut_points:
        parts.append(sentence[last:a])
        last = b
    parts.append(sentence[last:])
    return [p.strip(" ,.") for p in parts if p.strip(" ,.")]


class IntentParser:
    def __init__(self, topology: Topology, categories: Optional[List[dict]] = None):
        self.topology = topology
        self.categories = categories

    # ------------------------------------------------------------------ public
    def parse(self, text: str) -> List[IntentAnalysis]:
        return [self.analyze(piece) for piece in split_requests(text)] or [self.analyze(text.strip())]

    def analyze(self, text: str) -> IntentAnalysis:
        entities = extract_entities(text, self.topology)
        extraction = extract_constraints(text)
        normalized = normalize(extraction.constraints)
        classification, negated = classify(text, entities, extraction.constraints, normalized, self.categories)
        unsupported = detect_unsupported(text)
        report = validate(text, entities, extraction.constraints, normalized, classification, self.topology,
                          extraction.unresolved, extraction.mismatches, unsupported, negated)
        analysis = IntentAnalysis(
            text=text,
            entities=entities,
            constraints=extraction.constraints,
            normalized_constraints=normalized,
            unsupported_requests=unsupported,
            classification=classification,
            validation=report,
            summary="",
            parser_version=PARSER_VERSION,
        )
        analysis.summary = summarize(analysis)
        # Kept so a later review can re-validate without re-parsing.
        analysis._extras = {"unresolved": extraction.unresolved, "mismatches": extraction.mismatches,
                                        "negated": negated}
        return analysis

    def reanalyze(self, text: str, review: Dict[str, Any]) -> IntentAnalysis:
        """Parse ``text`` again and apply administrator corrections from ``review``."""
        base = self.analyze(text)
        if not review:
            return base
        extras = base._extras
        entities = base.entities.model_copy(deep=True)
        constraints: List[Constraint] = [c.model_copy() for c in base.constraints]
        reviewed: List[str] = []

        def admin_mentions(role: str, names: List[str]) -> None:
            entities.routers = [m for m in entities.routers if m.role != role]
            for n in names:
                canon = self.topology.canonical(n)
                entities.routers.append(RouterMention(raw=n, router=canon or n, role=role, in_topology=canon is not None,
                                                      cue="set by administrator"))

        for role in ("source", "destination"):
            if review.get(role):
                name = review[role]
                admin_mentions(role, [name])
                setattr(entities, role, self.topology.canonical(name) or name)
                setattr(entities, f"{role}_raw", name)
                entities.role_inferred = False
                reviewed.append(role)
        for role, attr in (("waypoint", "waypoints"), ("excluded", "excluded")):
            if review.get(attr) is not None:
                names = review[attr]
                admin_mentions(role, names)
                setattr(entities, attr, [self.topology.canonical(n) or n for n in names])
                reviewed.append(attr)
        if "application" in review and review["application"] is not None:
            key = review["application"]
            if key == "":
                entities.application, entities.applications = None, []
            else:
                if key not in lexicon.APPLICATIONS:
                    raise ValueError(f"Unknown application '{key}'. Valid: {', '.join(lexicon.APPLICATIONS)}")
                spec = lexicon.APPLICATIONS[key]
                entities.application = ApplicationMatch(key=key, label=spec["label"], traffic_class=spec["traffic_class"],
                                                        matched_text="set by administrator")
                entities.applications = [entities.application]
            reviewed.append("application")

        overrides = review.get("constraints") or {}
        cleared = set(review.get("clear_constraints") or [])
        touched = set(overrides) | cleared
        if touched:
            constraints = [c for c in constraints if c.key not in touched]
            for key, value in overrides.items():
                if value is None:
                    continue
                direction, metric, _unit = _split_key(key)
                constraints.append(Constraint(metric=metric, direction=direction, value=float(value),
                                              unit={"ms": "ms", "mbps": "Mbps", "pct": "%"}[_unit],
                                              raw_text=f"{key} = {value} (set by administrator)", raw_value=float(value),
                                              raw_unit=None, comparator="admin", notes=["Set by administrator."]))
            reviewed.append("constraints")
        normalized = normalize(constraints)

        classification, negated = classify(text, entities, constraints, normalized, self.categories)
        overridden: List[str] = []
        if review.get("objectives") is not None:
            objs = review["objectives"]
            bad = [o for o in objs if o not in lexicon.OBJECTIVES]
            if bad:
                raise ValueError(f"Unknown objective(s) {bad}. Valid: {', '.join(lexicon.OBJECTIVES)}")
            classification.objectives = [
                Objective(objective=o, label=lexicon.OBJECTIVES[o]["label"], category=lexicon.OBJECTIVE_TO_CATEGORY[o],
                          score=1.0, explicit=True,
                          evidence=[ObjectiveEvidence(source="admin", text="set by administrator", weight=1.0)])
                for o in objs
            ]
            classification.primary_objective = objs[0] if objs else None
            classification.category = category_for_objectives(objs)
            overridden.append("objectives")
            reviewed.append("objectives")
        if review.get("category"):
            valid = [c["intent_id"] for c in (self.categories or [])] or list(set(lexicon.OBJECTIVE_TO_CATEGORY.values())) + [lexicon.FALLBACK_CATEGORY]
            if review["category"] not in valid:
                raise ValueError(f"Unknown category '{review['category']}'. Valid: {', '.join(valid)}")
            classification.category = review["category"]
            overridden.append("category")
        if overridden:
            names = {c["intent_id"]: c.get("name") for c in (self.categories or [])}
            classification.category_name = names.get(classification.category, classification.category_name)
            classification.secondary_categories = [c for c in classification.secondary_categories if c != classification.category]
            classification.confidence = None
            classification.confidence_method = "Category or objectives set by an administrator; no parser confidence applies."
            classification.evidence_basis = "admin"
        if review.get("priority"):
            lvl = review["priority"]
            classification.priority = Priority(level=lvl, value=lexicon.PRIORITY_LEVELS[lvl], rule="ADMIN_OVERRIDE",
                                               rationale=f"Set to {lvl} by administrator.", explicit=True)
            classification.conflicts = [c for c in classification.conflicts if not all(i.startswith("priority:") for i in c.items)]
            overridden.append("priority")
        if overridden or reviewed:
            classification.source = "admin"
            classification.overridden_fields = sorted(set(overridden + reviewed))

        unsupported = detect_unsupported(text)
        report = validate(text, entities, constraints, normalized, classification, self.topology,
                          extras.get("unresolved", []), extras.get("mismatches", []) if "constraints" not in reviewed else [],
                          unsupported, negated, reviewed_fields=reviewed)
        analysis = IntentAnalysis(
            text=text, entities=entities, constraints=constraints, normalized_constraints=normalized,
            unsupported_requests=unsupported, classification=classification, validation=report, summary="",
            parser_version=PARSER_VERSION,
        )
        analysis.summary = summarize(analysis)
        return analysis


def _split_key(key: str) -> Tuple[str, str, str]:
    direction, rest = key.split("_", 1)
    metric, unit = rest.rsplit("_", 1)
    return direction, metric, unit


_FIELD_LABELS = {
    "max_latency_ms": ("latency", "≤", "ms"),
    "min_bandwidth_mbps": ("bandwidth", "≥", "Mbps"),
    "max_jitter_ms": ("jitter", "≤", "ms"),
    "max_packet_loss_pct": ("packet loss", "≤", "%"),
    "max_utilization_pct": ("link utilisation", "≤", "%"),
}


def summarize(a: IntentAnalysis) -> str:
    e, c, v = a.entities, a.classification, a.validation
    parts = []
    what = e.application.label if e.application else "Traffic"
    route = f"from {e.source or '?'} to {e.destination or '?'}"
    extra = []
    if e.waypoints:
        extra.append(f"via {', '.join(e.waypoints)}")
    if e.excluded:
        extra.append(f"avoiding {', '.join(e.excluded)}")
    parts.append(f"{what} {route}{(' ' + ' and '.join(extra)) if extra else ''}.")
    if c.objectives:
        objs = ", ".join(o.label.lower() for o in c.objectives)
        parts.append(f"Objectives: {objs}; mapped to category {c.category}.")
    else:
        parts.append(f"No objective stated; default category {c.category}.")
    cons = []
    for key, (label, op, unit) in _FIELD_LABELS.items():
        val = getattr(a.normalized_constraints, key)
        if val is not None:
            cons.append(f"{label} {op} {val:g} {unit}")
    if cons:
        parts.append("Constraints: " + ", ".join(cons) + ".")
    parts.append(f"Priority {c.priority.level}.")
    if v.status == "INVALID":
        parts.append(f"Invalid: {v.error_count} error(s) must be fixed before a policy can be enforced.")
    elif v.status == "VALID_WITH_WARNINGS":
        parts.append(f"Valid with {v.warning_count} warning(s); feasibility {v.feasibility.replace('_', ' ').lower()}.")
    else:
        parts.append(f"Valid; feasibility {v.feasibility.replace('_', ' ').lower()}.")
    return " ".join(parts)
