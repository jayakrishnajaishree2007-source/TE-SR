"""Objective classification, intent category mapping and priority rules.

Confidence is an evidence share, not a model probability. Every objective
collects weighted evidence:

- explicit wording ("lowest latency")            weight 1.0
- a numeric constraint on the matching metric    weight 1.0
- the application's usual needs ("voice")        weight 0.5
- the trained objective model (ml/), only for     weight 0.75
  objectives the rules did not find

The confidence of the chosen category is its share of the total evidence.
When there is no evidence at all, no confidence is reported.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from . import lexicon
from .schemas import (
    Classification,
    Conflict,
    Constraint,
    Entities,
    NormalizedConstraints,
    Objective,
    ObjectiveEvidence,
    Priority,
)

WEIGHT_EXPLICIT = 1.0
WEIGHT_CONSTRAINT = 1.0
WEIGHT_APPLICATION = 0.5
WEIGHT_MODEL = 0.75

# Used when the backend does not pass its INTENTS list (e.g. in unit tests).
DEFAULT_CATEGORIES = [
    {"intent_id": "AVOID_CONGESTION", "name": "Proactive Congestion Avoidance"},
    {"intent_id": "LOW_LATENCY", "name": "Minimize Latency & Hops"},
    {"intent_id": "HIGH_BANDWIDTH", "name": "Maximize Available Bandwidth"},
    {"intent_id": "LOW_PACKET_LOSS", "name": "Zero Packet Loss & High Reliability"},
    {"intent_id": "BALANCED_QOS", "name": "Balanced QoS Optimization"},
]

_NEG_RE = re.compile(r"(?:\b(?:" + "|".join(lexicon.NEGATIONS) + r"))\s+(?:\w+\s+){0,2}$", re.IGNORECASE)

STRICT_SLA_RULES = [
    ("max_latency_ms", 10.0, "latency limit of 10 ms or less"),
    ("max_jitter_ms", 5.0, "jitter limit of 5 ms or less"),
    ("max_packet_loss_pct", 0.1, "packet-loss limit of 0.1% or less"),
]


def _model_probs(text: str) -> Dict[str, float]:
    try:
        from .ml.model import predict
        return predict(text)
    except Exception:  # the model is optional; never let it break parsing
        return {}


def _dismissed(text: str, objective: str) -> bool:
    """True when the request waves the objective's metric away ("ignore packet loss", "throughput is not important")."""
    metric = lexicon.OBJECTIVE_METRIC_WORDS.get(objective)
    if not metric:
        return False
    before = r"\b(?:" + "|".join(lexicon.DISMISS_BEFORE) + r")\s+(?:the\s+|any\s+)?" + metric + r"\b"
    after = r"\b" + metric + r"\s+(?:\w+\s+){0,1}(?:" + "|".join(lexicon.DISMISS_AFTER) + r")"
    return bool(re.search(before, text, re.IGNORECASE) or re.search(after, text, re.IGNORECASE))


def _ml_threshold() -> float:
    from .ml.model import THRESHOLD
    return THRESHOLD


def _negated(text: str, start: int) -> bool:
    return bool(_NEG_RE.search(text[max(0, start - 30):start]))


def detect_explicit_objectives(text: str) -> Tuple[Dict[str, List[str]], List[str]]:
    """Return ({objective: [matched phrases]}, [negated phrases])."""
    found: Dict[str, List[str]] = {}
    negated: List[str] = []
    spans: List[Tuple[int, int, str, str]] = []
    for obj, spec in lexicon.OBJECTIVES.items():
        for pat in spec["patterns"]:
            for m in re.finditer(r"\b(?:" + pat + r")\b", text, re.IGNORECASE):
                spans.append((m.start(), m.end(), obj, m.group(0)))
    # Drop a match inside a longer match ("congestion" inside "avoid congestion").
    spans.sort(key=lambda s: (-(s[1] - s[0]), s[0]))
    kept: List[Tuple[int, int, str, str]] = []
    for s in spans:
        if not any(s[0] >= k[0] and s[1] <= k[1] for k in kept):
            kept.append(s)
    for start, _end, obj, phrase in sorted(kept):
        if _negated(text, start):
            negated.append(phrase)
            continue
        found.setdefault(obj, [])
        if phrase.lower() not in [p.lower() for p in found[obj]]:
            found[obj].append(phrase)
    return found, negated


def detect_priority_keywords(text: str) -> List[Tuple[str, str]]:
    hits: List[Tuple[int, int, str, str]] = []
    for level, pats in lexicon.PRIORITY_KEYWORDS.items():
        for pat in pats:
            for m in re.finditer(r"\b(?:" + pat + r")\b", text, re.IGNORECASE):
                hits.append((m.start(), m.end(), level, m.group(0)))
    hits.sort(key=lambda h: (-(h[1] - h[0]), h[0]))
    kept: List[Tuple[int, int, str, str]] = []
    for h in hits:
        if not any(h[0] < k[1] and k[0] < h[1] for k in kept):
            kept.append(h)
    result = []
    for start, _e, level, phrase in sorted(kept):
        if level in ("CRITICAL", "HIGH") and _negated(text, start):
            result.append(("LOW", f"not {phrase}"))
        else:
            result.append((level, phrase))
    return result


def assign_priority(text: str, entities: Entities, normalized: NormalizedConstraints) -> Tuple[Priority, List[Conflict]]:
    conflicts: List[Conflict] = []
    explicit = detect_priority_keywords(text)
    levels = lexicon.PRIORITY_LEVELS
    if explicit:
        distinct = sorted({lvl for lvl, _ in explicit}, key=lambda l: levels[l])
        chosen = distinct[0]
        phrases = ", ".join(f"'{p}'" for _, p in explicit)
        if len(distinct) > 1:
            conflicts.append(Conflict(
                type="CONTRADICTION",
                items=[f"priority:{l}" for l in distinct],
                message=f"Priority is stated more than once with different levels ({phrases}). The highest, {chosen}, was used.",
            ))
        return Priority(level=chosen, value=levels[chosen], rule="EXPLICIT_KEYWORD",
                        rationale=f"Stated in the request: {phrases}.", explicit=True), conflicts

    verb = next((m.group(0) for pat in lexicon.PRIORITY_VERBS
                 for m in [re.search(r"\b(?:" + pat + r")\b", text, re.IGNORECASE)] if m and not _negated(text, m.start())), None)
    if verb:
        return Priority(level="HIGH", value=levels["HIGH"], rule="EXPLICIT_KEYWORD",
                        rationale=f"'{verb}' asks for preferential treatment without naming a level; HIGH was used.",
                        explicit=True), conflicts

    level, rule, reasons = "MEDIUM", "DEFAULT", ["No priority wording, application or strict SLA found; default MEDIUM."]
    if entities.application:
        spec = lexicon.APPLICATIONS[entities.application.key]
        level, rule = spec["default_priority"], "APPLICATION_CLASS"
        reasons = [f"{entities.application.label} traffic ({entities.application.traffic_class}) defaults to {level}."]

    strict_hits = [desc for key, limit, desc in STRICT_SLA_RULES
                   if getattr(normalized, key) is not None and getattr(normalized, key) <= limit]
    if strict_hits and levels[level] > levels["HIGH"]:
        reasons.append(f"Raised to HIGH because of a strict SLA ({'; '.join(strict_hits)}).")
        level, rule = "HIGH", "STRICT_SLA"
    elif strict_hits:
        reasons.append(f"Strict SLA present ({'; '.join(strict_hits)}); already at {level} or above.")
    return Priority(level=level, value=levels[level], rule=rule, rationale=" ".join(reasons)), conflicts


def classify(
    text: str,
    entities: Entities,
    constraints: Sequence[Constraint],
    normalized: NormalizedConstraints,
    categories: Optional[List[dict]] = None,
) -> Tuple[Classification, List[str]]:
    """Classify a single request. Returns (classification, negated objective phrases)."""
    categories = categories or DEFAULT_CATEGORIES
    cat_names = {c["intent_id"]: c.get("name") for c in categories}

    evidence: Dict[str, List[ObjectiveEvidence]] = {}
    explicit, negated = detect_explicit_objectives(text)
    for obj, phrases in explicit.items():
        for p in phrases:
            evidence.setdefault(obj, []).append(ObjectiveEvidence(source="explicit", text=p, weight=WEIGHT_EXPLICIT))

    seen_metrics = set()
    for c in constraints:
        obj = lexicon.CONSTRAINT_TO_OBJECTIVE[c.metric]
        # Only limits in the "better" direction imply the objective.
        if (c.metric == "bandwidth") != (c.direction == "min"):
            continue
        if (c.metric, c.direction) in seen_metrics:
            continue
        seen_metrics.add((c.metric, c.direction))
        evidence.setdefault(obj, []).append(ObjectiveEvidence(source="constraint", text=c.raw_text, weight=WEIGHT_CONSTRAINT))

    # Trained model: catches paraphrases the lexicon does not list ("every packet must arrive").
    # It never doubles up on what the rules already found.
    # Only for requests that name a router, endpoint or application (not "what's the weather like"),
    # and never for an objective the rules saw negated ("we don't care about low latency").
    negated_objs = {o for ph in negated for o, spec in lexicon.OBJECTIVES.items()
                    if any(re.fullmatch(pat, ph, re.IGNORECASE) for pat in spec["patterns"])}
    probs = _model_probs(text) if (entities.routers or entities.application) else {}
    for obj, p in probs.items():
        if p >= _ml_threshold() and obj not in evidence and obj not in negated_objs and not _dismissed(text, obj):
            evidence[obj] = [ObjectiveEvidence(source="model", text=f"trained model, {p:.0%} confident",
                                               weight=WEIGHT_MODEL)]

    if entities.application:
        spec = lexicon.APPLICATIONS[entities.application.key]
        for obj in spec["implied_objectives"]:
            evidence.setdefault(obj, []).append(ObjectiveEvidence(
                source="application", text=f"{entities.application.label} ({entities.application.matched_text})",
                weight=WEIGHT_APPLICATION))

    objectives: List[Objective] = []
    for obj, evs in evidence.items():
        objectives.append(Objective(
            objective=obj,
            label=lexicon.OBJECTIVES[obj]["label"],
            category=lexicon.OBJECTIVE_TO_CATEGORY[obj],
            score=round(sum(e.weight for e in evs), 2),
            explicit=any(e.source in ("explicit", "constraint", "model") for e in evs),
            evidence=evs,
        ))
    first_pos = {o: min((text.lower().find(e.text.lower()) % 10_000 for e in objectives_ev), default=10_000)
                 for o, objectives_ev in evidence.items()}
    objectives.sort(key=lambda o: (-o.score, not o.explicit, first_pos.get(o.objective, 10_000)))

    priority, prio_conflicts = assign_priority(text, entities, normalized)
    conflicts = list(prio_conflicts) + detect_objective_conflicts(objectives, constraints)

    if not objectives:
        return Classification(
            objectives=[], primary_objective=None, category=lexicon.FALLBACK_CATEGORY,
            category_name=cat_names.get(lexicon.FALLBACK_CATEGORY), secondary_categories=[], confidence=None,
            confidence_method="No objective wording, constraints or known application were found, so no confidence "
                              "is calculated. The balanced category is used as a default.",
            conflicts=conflicts, priority=priority,
        ), negated

    cat_scores: Dict[str, float] = {}
    cat_direct: Dict[str, bool] = {}
    for o in objectives:
        cat_scores[o.category] = cat_scores.get(o.category, 0.0) + o.score
        cat_direct[o.category] = cat_direct.get(o.category, False) or o.explicit
    total = sum(cat_scores.values())
    ranked = sorted(cat_scores, key=lambda c: (-cat_scores[c], not cat_direct[c],
                                               min(first_pos.get(o.objective, 10_000) for o in objectives if o.category == c)))
    top = ranked[0]
    share = cat_scores[top] / total
    direct_categories = [c for c in ranked if cat_direct[c]]

    tied_direct = (len(ranked) >= 2 and cat_direct[ranked[0]] and cat_direct[ranked[1]]
                   and abs(cat_scores[ranked[0]] - cat_scores[ranked[1]]) < 1e-9)
    if tied_direct:
        # "low latency and high bandwidth": two goals carry equal weight. Picking either one would silently drop the
        # other, so the balanced category (which scores latency, bandwidth, jitter and loss together) is used.
        category = lexicon.FALLBACK_CATEGORY
        confidence = None
        tied = [c for c in ranked if cat_direct[c] and abs(cat_scores[c] - cat_scores[top]) < 1e-9]
        method = (f"The request gives equal weight to {' and '.join(tied)} ({cat_scores[top]:g} evidence points each), "
                  f"so the balanced category was chosen by rule to optimise for all of them; every stated "
                  f"constraint is still enforced at path computation.")
        secondary = tied
        conflicts.append(Conflict(
            type="MIXED", items=tied,
            message=(f"Equal-weight goals ({', '.join(tied)}) were combined into {lexicon.FALLBACK_CATEGORY} instead of "
                     f"keeping only one. An administrator can pick a single category in review.")))
    elif len(direct_categories) >= 3 and share < 0.45:
        category = lexicon.FALLBACK_CATEGORY
        confidence = None
        method = (f"{len(direct_categories)} categories have direct evidence and none holds a clear majority "
                  f"(top share {share:.0%}), so the balanced category was chosen by rule; no single-category "
                  f"confidence applies.")
        secondary = direct_categories
    else:
        category = top
        confidence = round(share, 3)
        method = (f"Evidence share: {cat_scores[top]:g} of {total:g} evidence points support {top} "
                  f"(explicit wording and constraints weigh {WEIGHT_EXPLICIT:g}, the trained model "
                  f"{WEIGHT_MODEL:g}, application defaults {WEIGHT_APPLICATION:g}).")
        if not cat_direct[top]:
            method += " The request states no objective directly; this rests only on the application's usual needs."
        secondary = [c for c in ranked[1:]]
    basis = "direct" if any(o.explicit for o in objectives) else "application_defaults_only"

    return Classification(
        objectives=objectives,
        primary_objective=objectives[0].objective,
        category=category,
        category_name=cat_names.get(category),
        secondary_categories=secondary,
        confidence=confidence,
        confidence_method=method,
        evidence_basis=basis,
        conflicts=conflicts,
        priority=priority,
    ), negated


def detect_objective_conflicts(objectives: List[Objective], constraints: Sequence[Constraint]) -> List[Conflict]:
    conflicts: List[Conflict] = []
    direct = {o.objective for o in objectives if o.explicit}
    for a, b, why in lexicon.OBJECTIVE_TRADE_OFFS:
        if a in direct and b in direct:
            conflicts.append(Conflict(type="TRADE_OFF", items=[a, b], message=why))
    explicit_only = {o.objective for o in objectives if any(e.source == "explicit" for e in o.evidence)}
    if "MAXIMIZE_BANDWIDTH" in explicit_only:
        caps = [c for c in constraints if c.metric == "bandwidth" and c.direction == "max"]
        for c in caps:
            conflicts.append(Conflict(
                type="CONTRADICTION", items=["MAXIMIZE_BANDWIDTH", f"max_bandwidth={c.value:g} Mbps"],
                message=f"The request asks to maximise bandwidth but also caps it ('{c.raw_text}')."))
    return conflicts


def category_for_objectives(objectives: List[str]) -> str:
    cats = []
    for o in objectives:
        c = lexicon.OBJECTIVE_TO_CATEGORY.get(o)
        if c and c not in cats:
            cats.append(c)
    if not cats:
        return lexicon.FALLBACK_CATEGORY
    return cats[0] if len(cats) < 3 else lexicon.FALLBACK_CATEGORY
