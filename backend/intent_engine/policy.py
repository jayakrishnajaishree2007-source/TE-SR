"""Structured network policy generation.

A policy is a JSON document derived from an analysed intent. Its identity is
``policy_id`` (stable for the life of the intent); every change to the
policy content produces a new ``version`` with its own timestamp.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional

from .schemas import IntentAnalysis
from .topology import Topology

POLICY_SCHEMA = "te-sr/intent-policy"
POLICY_SCHEMA_VERSION = "1.0"

# SR policy colour per intent category. A colour identifies the intent of an
# SR policy on the headend (RFC 9256); these values are this project's own
# convention, not a standard assignment.
CATEGORY_COLORS = {
    "LOW_LATENCY": 100,
    "HIGH_BANDWIDTH": 200,
    "LOW_PACKET_LOSS": 300,
    "AVOID_CONGESTION": 400,
    "BALANCED_QOS": 500,
}

# Fields that do not change the meaning of a policy and are left out of the hash.
_VOLATILE = {"policy_id", "version", "created_at", "version_created_at", "content_hash", "previous_version"}


def _router_ref(name: Optional[str], topology: Topology) -> Optional[Dict[str, Any]]:
    if not name:
        return None
    return {"router": name, "node_sid": topology.node_sids.get(name), "in_topology": topology.has_router(name)}


def build_policy(
    *,
    intent_id: str,
    intent_name: str,
    intent_revision: int,
    analysis: IntentAnalysis,
    topology: Topology,
    review: Optional[Dict[str, Any]] = None,
    path_computation: Optional[Dict[str, Any]] = None,
    deployment: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the policy body (without id/version/timestamps)."""
    e, c, v = analysis.entities, analysis.classification, analysis.validation
    total_score = sum(o.score for o in c.objectives) or 1.0
    constraints = {k: val for k, val in analysis.normalized_constraints.model_dump().items() if val is not None}

    sr: Dict[str, Any] = {
        "headend": e.source,
        "endpoint": e.destination,
        "color": CATEGORY_COLORS.get(c.category),
        "optimization_intent": c.category,
        "candidate_path": None,
        "segment_list": None,
        "path_computation_status": "NOT_COMPUTED",
    }
    if path_computation:
        sel = path_computation.get("selected") or {}
        sr.update({
            "candidate_path": sel.get("path"),
            "segment_list": sel.get("segment_list"),
            "path_computation_status": path_computation.get("status"),
            "computed_at": path_computation.get("computed_at"),
            "metrics_basis": "path engine estimates",
        })

    review = review or {}
    return {
        "schema": POLICY_SCHEMA,
        "schema_version": POLICY_SCHEMA_VERSION,
        "intent_id": intent_id,
        "intent_revision": intent_revision,
        "name": intent_name,
        "enforceable": v.is_valid,
        "state": "READY" if v.is_valid else "BLOCKED",
        "source": _router_ref(e.source, topology),
        "destination": _router_ref(e.destination, topology),
        "path_constraints": {
            "waypoints": [_router_ref(w, topology) for w in e.waypoints],
            "exclude_nodes": list(e.excluded),
            "exclude_links": list(getattr(e, "excluded_links", []) or []),
        },
        "endpoints_named_as": [
            {"text": m.raw, "kind": m.entity_kind, "name": m.entity_name, "router": m.router, "role": m.role}
            for m in e.routers if getattr(m, "entity_kind", None)
        ],
        "traffic": {
            "application": e.application.key if e.application else None,
            "label": e.application.label if e.application else None,
            "traffic_class": e.application.traffic_class if e.application else None,
        },
        "intent_category": c.category,
        "objectives": [
            {"objective": o.objective, "weight": round(o.score / total_score, 3), "explicit": o.explicit}
            for o in c.objectives
        ],
        "constraints": constraints,
        "priority": {"level": c.priority.level, "value": c.priority.value, "rule": c.priority.rule},
        "validation": {
            "status": v.status,
            "feasibility": v.feasibility,
            "errors": v.error_count,
            "warnings": v.warning_count,
            "issue_codes": sorted({i.code for i in v.issues if i.severity != "INFO"}),
        },
        "classification": {
            "confidence": c.confidence,
            "evidence_basis": c.evidence_basis,
            "source": c.source,
        },
        "review": {
            "reviewed": bool(review.get("reviewed_at")),
            "reviewer": review.get("reviewer"),
            "reviewed_at": review.get("reviewed_at"),
            "approved": bool(review.get("approved")),
        },
        "sr_policy": sr,
        "deployment": deployment or {"status": "NOT_DEPLOYED"},
        "source_text": analysis.text,
    }


def content_hash(body: Dict[str, Any]) -> str:
    stable = {k: v for k, v in body.items() if k not in _VOLATILE}
    return hashlib.sha256(json.dumps(stable, sort_keys=True, default=str).encode()).hexdigest()[:16]


def stamp(body: Dict[str, Any], policy_id: str, version: int, created_at: str, version_created_at: str) -> Dict[str, Any]:
    """Return a full policy document with identity, version and timestamps first."""
    doc = {
        "policy_id": policy_id,
        "version": version,
        "created_at": created_at,
        "version_created_at": version_created_at,
        "previous_version": version - 1 if version > 1 else None,
    }
    doc.update(body)
    doc["content_hash"] = content_hash(body)
    return doc
