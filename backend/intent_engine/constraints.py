"""Numerical constraint extraction and normalisation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import lexicon
from .schemas import Constraint, NormalizedConstraints
from .units import (
    CANONICAL_UNIT,
    QUANTITY_RE,
    UNIT_RE,
    parse_number,
    parse_unit,
    replace_number_words,
    round_value,
    unit_matches_metric,
)


def _alt(patterns: List[str]) -> str:
    return "|".join(sorted(patterns, key=len, reverse=True))


_METRIC_RES = {m: re.compile(r"\b(?:" + _alt(p) + r")\b", re.IGNORECASE) for m, p in lexicon.METRICS.items()}
_CMP_MAX = re.compile(r"(?:^|(?<=[^\w]))(?:" + _alt(lexicon.COMPARATORS_MAX) + r")(?=\s|\d|$)", re.IGNORECASE)
_CMP_MIN = re.compile(r"(?:^|(?<=[^\w]))(?:" + _alt(lexicon.COMPARATORS_MIN) + r")(?=\s|\d|$)", re.IGNORECASE)
_CMP_EQ = re.compile(r"(?:^|(?<=[^\w]))(?:" + _alt(lexicon.COMPARATORS_EQ) + r")(?=\s|\d|$)", re.IGNORECASE)
_NEGATION_BEFORE = re.compile(r"(?:\bnot|\bnever|n't)\s*(?:be\s+|go\s+|get\s+|rise\s+|fall\s+|drop\s+)?$", re.IGNORECASE)
_STRICT_WORDS = re.compile(r"^(?:<|>|under|below|less than|lower than|over|above|more than|greater than|higher than|"
                           r"beneath|smaller than|shorter than|bigger than|larger than|exceed\w*)$", re.IGNORECASE)
_POST_MAX = re.compile(r"^\s*(?:or (?:less|lower|below|under|fewer)|max(?:imum)?\b|at most|tops\b|or smaller)", re.IGNORECASE)
_POST_MIN = re.compile(r"^\s*(?:or (?:more|higher|above|greater)|min(?:imum)?\b|at least|or faster)", re.IGNORECASE)
_POST_BETTER = re.compile(r"^\s*or better", re.IGNORECASE)
_RANGE_RE = re.compile(
    r"(?:between|from)\s+(?P<a>\d+(?:\.\d+)?)\s*(?P<ua>" + UNIT_RE + r")?\s*(?:and|to|-)\s*(?P<b>\d+(?:\.\d+)?)\s*(?P<ub>" + UNIT_RE + r")(?![A-Za-z])"
    r"|(?P<a2>\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(?P<b2>\d+(?:\.\d+)?)\s*(?P<ub2>" + UNIT_RE + r")(?![A-Za-z])",
    re.IGNORECASE,
)
# Clause separators: punctuation (not decimal points) and coordinating words.
_CLAUSE_SPLIT = re.compile(r"[;,!?]|\.(?=\s|$)|\s(?:and|but|while|plus|also|whereas|with)\s", re.IGNORECASE)
_PRIORITY_NUM = re.compile(r"\b(?:priority|p|level|class|tier|cos|dscp|vlan|eth|port)\s*$", re.IGNORECASE)


@dataclass
class ExtractionResult:
    constraints: List[Constraint] = field(default_factory=list)
    unresolved: List[Dict[str, str]] = field(default_factory=list)
    mismatches: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class _MetricSpan:
    metric: str
    start: int
    end: int
    text: str


def _metric_spans(text: str) -> List[_MetricSpan]:
    spans = []
    for metric, regex in _METRIC_RES.items():
        for m in regex.finditer(text):
            spans.append(_MetricSpan(metric, m.start(), m.end(), m.group(0)))
    # Longest match wins where spans overlap ("loss rate" beats "rate").
    spans.sort(key=lambda s: (-(s.end - s.start), s.start))
    kept: List[_MetricSpan] = []
    for s in spans:
        if not any(s.start < k.end and k.start < s.end for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda s: s.start)


def _clause_bounds(text: str) -> List[Tuple[int, int]]:
    bounds, start = [], 0
    for m in _CLAUSE_SPLIT.finditer(text):
        bounds.append((start, m.start()))
        start = m.end()
    bounds.append((start, len(text)))
    return bounds


def _clause_of(bounds: List[Tuple[int, int]], pos: int) -> Tuple[int, int]:
    for a, b in bounds:
        if a <= pos < b or (pos == b and a < b):
            return a, b
    return 0, 0


def _find_comparator(segment: str) -> Optional[Tuple[str, str]]:
    """Return (direction, phrase) for the comparator closest to the end of segment."""
    best = None
    for direction, regex in (("max", _CMP_MAX), ("min", _CMP_MIN), ("eq", _CMP_EQ)):
        for m in regex.finditer(segment):
            # Only comparators near the quantity count: at most a few words between.
            gap = segment[m.end():]
            if len(gap.strip().split()) > 3:
                continue
            cand = (m.end(), m.end() - m.start(), direction, m.group(0), m.start())
            if best is None or cand[:2] > best[:2]:
                best = cand
    if not best:
        return None
    _, _, direction, phrase, start = best
    if direction in ("max", "min") and not re.match(r"(?:not|no|never|don|does)", phrase, re.IGNORECASE):
        if _NEGATION_BEFORE.search(segment[:start]):
            direction = "min" if direction == "max" else "max"
            phrase = f"not {phrase}"
    return direction, phrase


def _make_constraint(metric: str, direction: str, raw_value: float, unit_raw: Optional[str], raw_text: str,
                     comparator: Optional[str], direction_inferred: bool, extra_notes: List[str] = None) -> Constraint:
    notes = list(extra_notes or [])
    parsed = parse_unit(unit_raw)
    unit_assumed = parsed is None
    factor = parsed[1] if parsed else 1.0
    if parsed and parsed[0] == "rate_bytes":
        notes.append(f"Converted from bytes per second ({unit_raw}) to bits: x8.")
    if unit_assumed:
        notes.append(f"No unit given; assumed {CANONICAL_UNIT[metric]}.")
    value = round_value(raw_value * factor)
    if parsed and factor != 1.0 and parsed[0] != "rate_bytes":
        notes.append(f"Converted {raw_value:g} {unit_raw} to {value:g} {CANONICAL_UNIT[metric]}.")
    strict = bool(comparator and _STRICT_WORDS.match(comparator.replace("not ", "", 1)))
    return Constraint(
        metric=metric,
        direction=direction,
        value=value,
        unit=CANONICAL_UNIT[metric],
        raw_text=raw_text.strip(),
        raw_value=raw_value,
        raw_unit=unit_raw,
        comparator=comparator,
        strict=strict,
        direction_inferred=direction_inferred,
        unit_assumed=unit_assumed,
        notes=notes,
    )


def _pick_metric(spans: List[_MetricSpan], clause: Tuple[int, int], q_start: int, q_end: int,
                 dimension: Optional[str]) -> Tuple[Optional[_MetricSpan], bool]:
    """Pick the metric for a quantity. Returns (span, mismatch)."""
    in_clause = [s for s in spans if clause[0] <= s.start < clause[1]]
    compatible = [s for s in in_clause if unit_matches_metric(dimension, s.metric)]

    def dist(s: _MetricSpan) -> int:
        return q_start - s.end if s.end <= q_start else s.start - q_end

    if compatible:
        return min(compatible, key=dist), False
    if in_clause and dimension is not None:
        nearest = min(in_clause, key=dist)
        if dist(nearest) <= 25:
            return nearest, True
    return None, False


def extract_constraints(text: str) -> ExtractionResult:
    result = ExtractionResult()
    work = replace_number_words(text)
    spans = _metric_spans(work)
    bounds = _clause_bounds(work)
    consumed: List[Tuple[int, int]] = []

    # 1) Ranges: "latency between 10 and 20 ms", "5-10 ms jitter".
    for m in _RANGE_RE.finditer(work):
        a = m.group("a") or m.group("a2")
        b = m.group("b") or m.group("b2")
        unit = m.group("ub") or m.group("ub2")
        parsed = parse_unit(unit)
        clause = _clause_of(bounds, m.start())
        metric_span, mismatch = _pick_metric(spans, clause, m.start(), m.end(), parsed[0] if parsed else None)
        if metric_span is None or mismatch:
            continue
        lo, hi = sorted((parse_number(a), parse_number(b)))
        raw = work[m.start():m.end()]
        result.constraints.append(_make_constraint(metric_span.metric, "min", lo, unit, raw, "between", False,
                                                   ["Lower bound of a range."]))
        result.constraints.append(_make_constraint(metric_span.metric, "max", hi, unit, raw, "between", False,
                                                   ["Upper bound of a range."]))
        consumed.append((m.start(), m.end()))

    # 2) Single quantities.
    for q in QUANTITY_RE.finditer(work):
        if any(a <= q.start() < b for a, b in consumed):
            continue
        before = work[max(0, q.start() - 12):q.start()]
        if _PRIORITY_NUM.search(before):
            continue
        unit_raw = q.group("unit")
        parsed = parse_unit(unit_raw)
        dimension = parsed[0] if parsed else None
        clause = _clause_of(bounds, q.start())
        metric_span, mismatch = _pick_metric(spans, clause, q.start(), q.end(), dimension)
        raw_value = parse_number(q.group("num"))

        if mismatch and metric_span is not None:
            result.mismatches.append({
                "text": work[min(metric_span.start, q.start()):max(metric_span.end, q.end())].strip(),
                "metric": metric_span.metric,
                "unit": unit_raw or "",
                "message": f"'{q.group(0).strip()}' is not a valid unit for {metric_span.metric.replace('_', ' ')}.",
            })
            continue

        notes: List[str] = []
        if metric_span is None:
            if dimension is None:
                # A bare number is not a constraint, but "keep it under 30" clearly tries to set a limit:
                # flag it instead of silently dropping it.
                near = work[max(clause[0], q.start() - 25):q.start()]
                cmp_bare = _find_comparator(near)
                if cmp_bare and cmp_bare[0] in ("max", "min") and not re.search(r"[A-Za-z]-?$", near):
                    result.unresolved.append({
                        "text": f"{cmp_bare[1]} {q.group(0).strip()}",
                        "reason": "A limit was given without saying what it limits or its unit.",
                        "suggestion": "Name the metric and unit, e.g. 'latency under 30 ms', 'at least 30 Mbps' "
                                      "or 'utilisation below 30%'.",
                    })
                continue
            if dimension in ("rate", "rate_bytes"):
                metric = "bandwidth"
            elif dimension == "time":
                metric = "latency"
            else:
                result.unresolved.append({
                    "text": q.group(0).strip(),
                    "reason": "A percentage was given without saying whether it is packet loss or link utilisation.",
                })
                continue
            notes.append(f"Metric inferred from the unit ({unit_raw}).")
            metric_text = None
        else:
            metric = metric_span.metric
            metric_text = metric_span.text
            if dimension is None:
                distance = q.start() - metric_span.end if metric_span.end <= q.start() else metric_span.start - q.end()
                if distance > 25:
                    continue

        seg_start = max(clause[0], q.start() - 40)
        cmp_found = _find_comparator(work[seg_start:q.start()])
        after = work[q.end():q.end() + 20]
        direction_inferred = False
        comparator = None
        if _POST_MAX.match(after):
            direction, comparator = "max", _POST_MAX.match(after).group(0).strip()
        elif _POST_MIN.match(after):
            direction, comparator = "min", _POST_MIN.match(after).group(0).strip()
        elif _POST_BETTER.match(after):
            direction, comparator = lexicon.DEFAULT_DIRECTION[metric], "or better"
        elif cmp_found and cmp_found[0] in ("max", "min"):
            direction, comparator = cmp_found
        else:
            direction = lexicon.DEFAULT_DIRECTION[metric]
            direction_inferred = True
            comparator = cmp_found[1] if cmp_found else None
            notes.append(f"No comparison word; treated as a {'maximum' if direction == 'max' else 'minimum'}.")

        raw_start = min(q.start(), metric_span.start) if metric_span else q.start()
        raw_end = max(q.end(), metric_span.end) if metric_span else q.end()
        if seg_start < raw_start and comparator and comparator in work[seg_start:raw_start + 1]:
            raw_start = seg_start + work[seg_start:q.start()].lower().rfind(comparator.replace("not ", "").lower())
        raw = work[max(0, raw_start):raw_end]
        if metric_text is None:
            raw = (f"{comparator} " if comparator and not direction_inferred else "") + q.group(0).strip()
        result.constraints.append(_make_constraint(metric, direction, raw_value, unit_raw, raw, comparator,
                                                   direction_inferred, notes))
    return result


def normalize(constraints: List[Constraint]) -> NormalizedConstraints:
    """Collapse constraints to the five policy fields, keeping the strictest value."""
    out: Dict[str, float] = {}
    for c in constraints:
        key = c.key
        if key not in NormalizedConstraints.model_fields:
            continue
        if key not in out:
            out[key] = c.value
        elif c.direction == "max":
            out[key] = min(out[key], c.value)
        else:
            out[key] = max(out[key], c.value)
    return NormalizedConstraints(**out)
