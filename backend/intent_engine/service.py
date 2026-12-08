"""Application service: intent history, policy management and SR integration."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from . import lexicon
from .parser import IntentParser
from .policy import build_policy, content_hash, stamp
from .repository import IntentRepository
from .schemas import IntentAnalysis, IntentRecord, IntentSummary
from .topology import Topology


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    """The intent is in a state that does not allow the operation."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass
class PathEngineAdapter:
    """Hooks into the existing path engine in ``backend/main.py``.

    candidate_paths(src, dst, max_paths) -> list of router lists
    evaluate(candidates, src, dst, util, target_rate, current_cong, predicted_cong, intent) -> dict
    live_context() -> {"is_live", "utilization_pct", "current_congestion", "predicted_congestion", "prediction_available"}
    apply(src, dst, path, intent) -> dict  (the existing /sr-policy/apply result)
    """

    candidate_paths: Callable[..., List[List[str]]]
    evaluate: Callable[..., Dict[str, Any]]
    live_context: Callable[[], Dict[str, Any]]
    apply: Optional[Callable[..., Dict[str, Any]]] = None
    engine_name: str = "backend.main.evaluate_candidate_paths"
    # path_risk(paths, demand_mbps) -> [risk dict per path] from live telemetry + ML (see telemetry.LabTelemetry)
    path_risk: Optional[Callable[..., List[Dict[str, Any]]]] = None


# Live score weights per category: (per 10 IS-IS metric, per % bottleneck utilisation, per ms est. latency)
_LIVE_WEIGHTS = {
    "LOW_LATENCY": (15.0, 0.2, 20.0),
    "HIGH_BANDWIDTH": (5.0, 2.0, 1.0),
    "AVOID_CONGESTION": (8.0, 1.5, 2.0),
    "LOW_PACKET_LOSS": (10.0, 0.5, 2.0),
    "BALANCED_QOS": (10.0, 0.5, 5.0),
}


_METRIC_CHECKS = [
    ("max_latency_ms", "latency_ms", "latency", "ms"),
    ("max_jitter_ms", "jitter_ms", "jitter", "ms"),
    ("max_packet_loss_pct", "packet_loss_pct", "packet loss", "%"),
    ("max_utilization_pct", "utilization_pct", "utilisation", "%"),
]


def _add_shortfall(out: Dict[str, Dict[str, Any]], key: str, label: str, unit: str, value: float, limit: float) -> None:
    """Record how far a candidate misses one limit (keeps the worst miss per limit)."""
    if key.startswith("min_"):
        miss = (limit - value) / limit * 100 if limit else 100.0
    else:
        miss = (value - limit) / limit * 100 if limit else 100.0
    miss = round(max(miss, 0.0), 1)
    if key not in out or miss > out[key]["miss_pct"]:
        out[key] = {"field": key, "label": label, "unit": unit, "value": round(value, 2), "limit": limit,
                    "miss_pct": miss}


def _relaxed(field: str, value: float) -> float:
    """A round limit the path can meet: 6.42 ms -> 6.5 ms, 72.3 % -> 73 %, 640 Mbps available -> 640 Mbps."""
    if field.startswith("min_"):
        return float(math.floor(value))
    if field.endswith("_ms"):
        return math.ceil(value * 2) / 2
    return float(math.ceil(value * 10) / 10) if value < 1 else float(math.ceil(value))


def _closest(candidates: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    soft = [c for c in candidates if not c.get("hard_violations") and c.get("shortfalls")]
    if not soft:
        return None
    best = min(soft, key=lambda c: (c["total_miss_pct"], c.get("live_score") if c.get("live_score") is not None
                                    else c.get("score", 0)))
    return {
        "path": best["path"], "segment_list": best.get("segment_list"),
        "candidate_index": best.get("candidate_index"), "shortfalls": best["shortfalls"],
        "total_miss_pct": best["total_miss_pct"],
        "suggested_constraints": {x["field"]: _relaxed(x["field"], x["value"]) for x in best["shortfalls"]},
    }


class IntentService:
    def __init__(self, repo: IntentRepository, topology: Topology, categories: Optional[List[dict]] = None,
                 path_engine: Optional[PathEngineAdapter] = None, deployer: Any = None):
        self.repo = repo
        self.topology = topology
        self.categories = categories
        self.parser = IntentParser(topology, categories)
        self.path_engine = path_engine
        self.deployer = deployer  # dataplane.PolicyRoutingDeployer (real per-hop steering) or None

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _status_for(analysis: IntentAnalysis, review: Optional[Dict[str, Any]]) -> str:
        v = analysis.validation
        if not v.is_valid:
            return "INVALID"
        if v.warning_count and not (review or {}).get("approved"):
            return "NEEDS_REVIEW"
        return "VALIDATED"

    def _default_name(self, a: IntentAnalysis) -> str:
        label = a.entities.application.label if a.entities.application else (a.classification.category_name or a.classification.category)
        return f"{a.entities.source or '?'} → {a.entities.destination or '?'} · {label}"

    @staticmethod
    def _denorm(a: IntentAnalysis) -> Dict[str, Any]:
        return {
            "source": a.entities.source,
            "destination": a.entities.destination,
            "application": a.entities.application.key if a.entities.application else None,
            "category": a.classification.category,
            "priority": a.classification.priority.level,
            "validation_status": a.validation.status,
            "feasibility": a.validation.feasibility,
            "confidence": a.classification.confidence,
        }

    def _get(self, intent_id: str) -> Dict[str, Any]:
        rec = self.repo.get_intent(intent_id)
        if not rec:
            raise NotFoundError(f"Intent {intent_id} not found")
        return rec

    def _write_policy(self, rec: Dict[str, Any], analysis: IntentAnalysis, *, reason: str) -> Dict[str, Any]:
        """Create a new policy version if the content changed. Returns the current policy document."""
        body = build_policy(
            intent_id=rec["id"], intent_name=rec["name"], intent_revision=rec["revision"], analysis=analysis,
            topology=self.topology, review=rec.get("review"), path_computation=rec.get("path_computation"),
            deployment=rec.get("deployment"),
        )
        policy_id = rec.get("policy_id") or f"pol-{uuid.uuid4().hex[:12]}"
        latest = self.repo.get_policy(policy_id) if rec.get("policy_id") else None
        h = content_hash(body)
        if latest and latest.get("content_hash") == h:
            return latest
        version = (latest["version"] + 1) if latest else 1
        ts = now_iso()
        doc = stamp(body, policy_id, version, latest["created_at"] if latest else ts, ts)
        self.repo.insert_policy(policy_id, version, rec["id"], ts, h, doc)
        self.repo.update_intent(rec["id"], {"policy_id": policy_id, "policy_version": version})
        rec["policy_id"], rec["policy_version"] = policy_id, version
        self.repo.add_event(rec["id"], ts, "POLICY_VERSION", f"{policy_id} v{version}: {reason}")
        return doc

    def _record(self, rec: Dict[str, Any]) -> IntentRecord:
        return IntentRecord(
            id=rec["id"], batch_id=rec["batch_id"], name=rec["name"], text=rec["text"], status=rec["status"],
            revision=rec["revision"], created_at=rec["created_at"], updated_at=rec["updated_at"],
            submitted_by=rec.get("submitted_by"), analysis=IntentAnalysis(**rec["analysis"]), review=rec.get("review"),
            policy_id=rec.get("policy_id"), policy_version=rec.get("policy_version"),
            path_computation=rec.get("path_computation"), deployment=rec.get("deployment"),
        )

    # ------------------------------------------------------------------- parse
    def parse(self, text: str) -> List[IntentAnalysis]:
        return self.parser.parse(text)

    # ------------------------------------------------------------------ create
    def submit(self, text: str, name: Optional[str] = None, submitted_by: Optional[str] = None) -> Dict[str, Any]:
        analyses = self.parser.parse(text)
        batch_id = f"sub-{uuid.uuid4().hex[:10]}"
        records = []
        for idx, a in enumerate(analyses):
            ts = now_iso()
            intent_id = f"int-{uuid.uuid4().hex[:12]}"
            rec_name = (f"{name} ({idx + 1})" if name and len(analyses) > 1 else name) or self._default_name(a)
            rec = {
                "id": intent_id, "batch_id": batch_id, "name": rec_name, "text": a.text,
                "status": self._status_for(a, None), "revision": 1, "created_at": ts, "updated_at": ts,
                "submitted_by": submitted_by, "analysis": a.model_dump(), "review": None, "policy_id": None,
                "policy_version": None, "path_computation": None, "deployment": None, **self._denorm(a),
            }
            self.repo.insert_intent(rec)
            self.repo.add_event(intent_id, ts, "SUBMITTED",
                                f"Part {idx + 1} of {len(analyses)} in {batch_id}" if len(analyses) > 1 else "Submitted")
            self.repo.add_event(intent_id, ts, "VALIDATED",
                                f"{a.validation.status}, feasibility {a.validation.feasibility}, "
                                f"{a.validation.error_count} error(s), {a.validation.warning_count} warning(s)")
            self._write_policy(rec, a, reason="generated on submission")
            records.append(self._record(self._get(intent_id)))
        return {"batch_id": batch_id, "request_count": len(records), "intents": records}

    # -------------------------------------------------------------------- read
    def get(self, intent_id: str) -> IntentRecord:
        return self._record(self._get(intent_id))

    def list(self, *, search=None, status=None, priority=None, category=None, validation_status=None,
             feasibility=None, application=None, source=None, destination=None, sort="created_at",
             descending=True, limit=50, offset=0) -> Dict[str, Any]:
        total, rows = self.repo.list_intents(
            search=search,
            filters={"status": status, "priority": priority, "category": category,
                     "validation_status": validation_status, "feasibility": feasibility,
                     "application": application, "source": source, "destination": destination},
            sort=sort, descending=descending, limit=limit, offset=offset)
        items = []
        for r in rows:
            v = r["analysis"]["validation"]
            items.append(IntentSummary(
                id=r["id"], batch_id=r["batch_id"], name=r["name"], text=r["text"], status=r["status"],
                revision=r["revision"], created_at=r["created_at"], updated_at=r["updated_at"], source=r["source"],
                destination=r["destination"], application=r["application"], category=r["category"],
                priority=r["priority"], validation_status=r["validation_status"], feasibility=r["feasibility"],
                error_count=v["error_count"], warning_count=v["warning_count"], confidence=r["confidence"],
                policy_id=r["policy_id"], policy_version=r["policy_version"], reviewed=bool(r.get("review")),
            ))
        return {"total": total, "items": items}

    def stats(self) -> Dict[str, Any]:
        return self.repo.stats()

    def events(self, intent_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        if intent_id:
            self._get(intent_id)
        return self.repo.events(intent_id, limit)

    # ------------------------------------------------------------------ update
    def update(self, intent_id: str, text: Optional[str] = None, name: Optional[str] = None) -> IntentRecord:
        rec = self._get(intent_id)
        ts = now_iso()
        fields: Dict[str, Any] = {"updated_at": ts}
        if name is not None and name.strip():
            fields["name"] = name.strip()
            rec["name"] = name.strip()
        if text is not None and text.strip() and text.strip() != rec["text"]:
            analysis = self.parser.analyze(text.strip())
            rec.update({"text": text.strip(), "revision": rec["revision"] + 1, "analysis": analysis.model_dump(),
                        "review": None, "path_computation": None, "deployment": None})
            rec["status"] = self._status_for(analysis, None)
            fields.update({"text": rec["text"], "revision": rec["revision"], "analysis": rec["analysis"], "review": None,
                           "path_computation": None, "deployment": None, "status": rec["status"], **self._denorm(analysis)})
            self.repo.update_intent(intent_id, fields)
            self.repo.add_event(intent_id, ts, "EDITED",
                                f"Text changed (revision {rec['revision']}); earlier review, path computation and deployment cleared")
            self._write_policy(rec, analysis, reason=f"intent text edited (revision {rec['revision']})")
        else:
            self.repo.update_intent(intent_id, fields)
            if "name" in fields:
                self.repo.add_event(intent_id, ts, "RENAMED", rec["name"])
                self._write_policy(rec, IntentAnalysis(**rec["analysis"]), reason="intent renamed")
        return self.get(intent_id)

    def review(self, intent_id: str, corrections: Dict[str, Any], reviewer: Optional[str], notes: Optional[str],
               approve: bool) -> IntentRecord:
        rec = self._get(intent_id)
        merged = dict((rec.get("review") or {}).get("corrections") or {})
        for k, v in corrections.items():
            if k == "constraints" and v is not None:
                merged["constraints"] = {**(merged.get("constraints") or {}), **v}
            elif k == "clear_constraints":
                if v:
                    merged["clear_constraints"] = sorted(set(merged.get("clear_constraints") or []) | set(v))
            elif v is not None:
                merged[k] = v
        analysis = self.parser.reanalyze(rec["text"], merged)  # raises ValueError on unknown values
        ts = now_iso()
        review = {
            "corrections": merged,
            "reviewer": reviewer or (rec.get("review") or {}).get("reviewer") or "administrator",
            "reviewed_at": ts,
            "notes": notes if notes is not None else (rec.get("review") or {}).get("notes"),
            "approved": bool(approve and analysis.validation.is_valid),
        }
        old_hash_input = rec.get("analysis")
        rec.update({"analysis": analysis.model_dump(), "review": review})
        policy_relevant_change = old_hash_input != rec["analysis"]
        if policy_relevant_change:
            rec["path_computation"], rec["deployment"] = None, None
        rec["status"] = self._status_for(analysis, review)
        self.repo.update_intent(intent_id, {
            "analysis": rec["analysis"], "review": review, "status": rec["status"], "updated_at": ts,
            "path_computation": rec["path_computation"], "deployment": rec["deployment"], **self._denorm(analysis)})
        changed = ", ".join(sorted(k for k, v in corrections.items() if v not in (None, [], {}))) or "no field changes"
        self.repo.add_event(intent_id, ts, "REVIEWED",
                            f"By {review['reviewer']}: {changed}" + ("; approved" if review["approved"] else ""))
        self._write_policy(rec, analysis, reason=f"administrator review ({changed})")
        return self.get(intent_id)

    BEST_EFFORT_MARGIN = 10.0  # points of total miss % a closer best-effort path must gain before moving live traffic
    REROUTE_MARGIN = 20.0  # live-score improvement needed to move a still-compliant policy (hysteresis)
    # A measured bottleneck at/above this utilisation makes a candidate non-compliant (same default as the
    # assurance engine's VIOLATED threshold; env ASSURANCE_UTIL_VIOLATED_PCT).
    SATURATED_UTIL_PCT = float(__import__("os").environ.get("ASSURANCE_UTIL_VIOLATED_PCT", 95))

    def reevaluate(self, intent_id: str, reason: str = "manual re-evaluation", trigger: str = "manual") -> Dict[str, Any]:
        """Recompute with fresh telemetry + ML, re-validate and redeploy make-before-break if a better path exists."""
        dep = self.deployer.get(intent_id) if self.deployer else None
        old_path = dep["path"] if dep else None
        self.compute_path(intent_id)
        rec = self._get(intent_id)
        pc = rec["path_computation"]
        sel = pc.get("selected")
        cur = next((c for c in pc.get("candidates", []) if old_path and c.get("path") == old_path), None)
        cur_ok = bool(cur and cur["constraint_check"]["passed"])
        be = pc.get("best_effort")
        if not sel and dep and be:
            # Traffic is flowing and no path meets the intent: do not wait for an administrator. Move it now to the
            # path that misses by the least (make-before-break), mark it DEGRADED and log it; a later
            # re-evaluation moves it back as soon as a compliant path exists.
            cur_miss = cur.get("total_miss_pct") if cur and not cur.get("hard_violations") else None
            if be["path"] == old_path:
                outcome = "DEGRADED"
                detail = (f"No path meets every constraint; the current path {' → '.join(old_path)} is already the "
                          f"closest (misses by {be['total_miss_pct']:g}%).")
            elif cur_miss is not None and cur_miss - be["total_miss_pct"] < self.BEST_EFFORT_MARGIN:
                outcome = "DEGRADED"
                detail = (f"No path meets every constraint; {' → '.join(be['path'])} is closer by less than "
                          f"{self.BEST_EFFORT_MARGIN:g} points, so the current path is kept (hysteresis).")
            else:
                self.deploy(intent_id, reason=f"automatic best effort ({trigger}): {reason}", best_effort=True)
                new = self._get(intent_id).get("deployment") or {}
                ok = new.get("status") == "DEPLOYED"
                outcome = "REROUTED_BEST_EFFORT" if ok else "REROUTE_FAILED"
                why = ("current path broken: " + "; ".join(cur["hard_violations"]) if cur and cur.get("hard_violations")
                       else f"current path misses by {cur_miss:g}%" if cur_miss is not None else "current path not usable")
                detail = (f"No path meets every constraint. {' → '.join(old_path)} ⇒ {' → '.join(be['path'])} "
                          f"(closest, misses by {be['total_miss_pct']:g}%; {why}). Administrator alerted.")
        elif not sel:
            outcome = "DEGRADED"
            detail = ("No candidate meets every constraint and none is usable as best effort; keeping the current "
                      "path." if dep else
                      (f"Not deployed; no compliant path. Closest: {' → '.join(be['path'])} "
                       f"(misses by {be['total_miss_pct']:g}%), waiting for an administrator to accept it."
                       if be else "Not deployed; no compliant or usable path."))
        elif not dep:
            outcome = "COMPUTED"
            detail = f"Not deployed; best path now {' → '.join(sel['path'])}."
        elif sel["path"] == old_path:
            outcome = "KEPT"
            detail = f"Current path {' → '.join(old_path)} is still the best compliant path."
        elif cur_ok and trigger != "violated" and (cur.get("live_score", 0) - (sel.get("live_score") or 0)) < self.REROUTE_MARGIN:
            outcome = "KEPT"
            detail = (f"Current path is still compliant; {' → '.join(sel['path'])} is better by less than "
                      f"{self.REROUTE_MARGIN:g} score points (hysteresis).")
        else:
            self.deploy(intent_id, reason=f"re-evaluation ({trigger}): {reason}")
            new = self._get(intent_id).get("deployment") or {}
            outcome = "REROUTED" if new.get("status") == "DEPLOYED" else "REROUTE_FAILED"
            detail = (f"{' → '.join(old_path)} ⇒ {' → '.join(sel['path'])} (make-before-break); "
                      f"current path {'compliant' if cur_ok else 'non-compliant: ' + '; '.join((cur or {}).get('constraint_check', {}).get('violations', ['not a candidate']))}")
        ts = now_iso()
        if outcome == "DEGRADED" and dep:
            self.repo.update_intent(intent_id, {"status": "DEGRADED", "updated_at": ts})
        if outcome in ("REROUTED_BEST_EFFORT", "DEGRADED") and dep:
            self.repo.add_event(intent_id, ts, "ALERT", f"Intent not met: {detail}")
        self.repo.add_event(intent_id, ts, f"REEVALUATED_{outcome}", f"[{trigger}] {reason} → {detail}")
        return {"ts": ts, "trigger": trigger, "reason": reason, "outcome": outcome, "detail": detail,
                "old_path": old_path,
                "new_path": sel["path"] if sel else (be["path"] if outcome == "REROUTED_BEST_EFFORT" else None),
                "best_effort": be if not sel else None,
                "selected_live_score": sel.get("live_score") if sel else None,
                "current_live_score": cur.get("live_score") if cur else None}

    def withdraw(self, intent_id: str, reason: str = "operator withdraw") -> IntentRecord:
        rec = self._get(intent_id)
        dep = self.deployer.withdraw(intent_id) if self.deployer else None
        ts = now_iso()
        deployment = dict(rec.get("deployment") or {}, status="WITHDRAWN", withdrawn_at=ts, withdraw_reason=reason)
        status = "WITHDRAWN" if dep or (rec.get("deployment") or {}).get("status") == "DEPLOYED" else rec["status"]
        self.repo.update_intent(intent_id, {"deployment": deployment, "status": status, "updated_at": ts})
        self.repo.add_event(intent_id, ts, "WITHDRAWN",
                            (f"Removed policy routing from {len(dep['entries'])} router entries (table {dep['table']}); "
                             "traffic follows IS-IS again") if dep else "Nothing was installed")
        return self.get(intent_id)

    def delete(self, intent_id: str) -> None:
        self._get(intent_id)
        if self.deployer and self.deployer.get(intent_id):
            self.deployer.withdraw(intent_id)
        self.repo.delete_intent(intent_id)
        self.repo.add_event(intent_id, now_iso(), "DELETED", "Intent and its policy versions deleted")

    # ---------------------------------------------------------------- policies
    def regenerate_policy(self, intent_id: str) -> Dict[str, Any]:
        rec = self._get(intent_id)
        analysis = self.parser.reanalyze(rec["text"], (rec.get("review") or {}).get("corrections") or {})
        if analysis.model_dump() != rec["analysis"]:
            rec["analysis"] = analysis.model_dump()
            rec["status"] = self._status_for(analysis, rec.get("review"))
            rec["path_computation"], rec["deployment"] = None, None
            self.repo.update_intent(intent_id, {"analysis": rec["analysis"], "status": rec["status"],
                                                "path_computation": None, "deployment": None,
                                                "updated_at": now_iso(), **self._denorm(analysis)})
        return self._write_policy(rec, analysis, reason="regenerated on request")

    def get_policy(self, intent_id: str, version: Optional[int] = None) -> Dict[str, Any]:
        rec = self._get(intent_id)
        if not rec.get("policy_id"):
            raise NotFoundError(f"Intent {intent_id} has no policy")
        doc = self.repo.get_policy(rec["policy_id"], version)
        if not doc:
            raise NotFoundError(f"Policy {rec['policy_id']} version {version} not found")
        return doc

    def policy_by_id(self, policy_id: str, version: Optional[int] = None) -> Dict[str, Any]:
        doc = self.repo.get_policy(policy_id, version)
        if not doc:
            raise NotFoundError(f"Policy {policy_id}" + (f" version {version}" if version else "") + " not found")
        return doc

    def policy_versions(self, intent_id: str) -> Dict[str, Any]:
        rec = self._get(intent_id)
        if not rec.get("policy_id"):
            return {"policy_id": None, "versions": []}
        return {"policy_id": rec["policy_id"], "versions": self.repo.policy_versions(rec["policy_id"])}

    def list_policies(self, limit: int = 100) -> List[Dict[str, Any]]:
        return self.repo.list_latest_policies(limit)

    # ------------------------------------------------------- SR path computation
    def compute_path(self, intent_id: str) -> IntentRecord:
        if not self.path_engine:
            raise ConflictError("The Segment Routing path engine is not connected to the intent service.")
        rec = self._get(intent_id)
        analysis = IntentAnalysis(**rec["analysis"])
        if not analysis.validation.is_valid:
            raise ConflictError("The intent is invalid; fix its validation errors before computing a path.")
        result = self._run_path_engine(analysis)
        ts = result["computed_at"]
        live = bool(self.deployer and self.deployer.get(intent_id))
        # A policy that is installed in the network stays installed (and DEPLOYED) until it is redeployed or
        # withdrawn; a recomputation only refreshes the candidate evaluation.
        deployment = rec.get("deployment") if live else None
        rec["path_computation"], rec["deployment"] = result, deployment
        if live:
            rec["status"] = "DEGRADED" if (deployment or {}).get("best_effort") else "DEPLOYED"
        else:
            rec["status"] = "PATH_COMPUTED" if result["status"] == "COMPLIANT_PATH_FOUND" else self._status_for(analysis, rec.get("review"))
        self.repo.update_intent(intent_id, {"path_computation": result, "deployment": deployment, "status": rec["status"],
                                            "updated_at": ts})
        sel = result.get("selected") or {}
        be = result.get("best_effort") or {}
        self.repo.add_event(intent_id, ts, "PATH_COMPUTED",
                            f"{result['status']}: " + (" → ".join(sel.get("path", [])) or "no compliant candidate"
                                                      + (f"; closest {' → '.join(be['path'])} misses by "
                                                         f"{be['total_miss_pct']:g}%" if be else "")))
        self._write_policy(rec, analysis, reason="SR path computed")
        return self.get(intent_id)

    def _run_path_engine(self, a: IntentAnalysis) -> Dict[str, Any]:
        e, n = a.entities, a.normalized_constraints
        src, dst = e.source, e.destination
        ctx = self.path_engine.live_context() or {}
        raw = self.path_engine.candidate_paths(src, dst, max_paths=20) or []
        notes: List[str] = []
        xl = list(getattr(e, "excluded_links", []) or [])
        filtered = [p for p in raw if not (set(p[1:-1]) & set(e.excluded)) and all(w in p for w in e.waypoints)
                    and not self.topology.uses_links(p, xl)]
        if xl and len(filtered) < len(raw):
            notes.append(f"Candidates using excluded links {', '.join(xl)} were removed.")
        if not filtered:
            fallback = (self.topology.path_via(src, dst, e.waypoints, e.excluded, xl) if e.waypoints
                        else self.topology.shortest_path(src, dst, e.excluded, xl))
            if fallback:
                filtered = [fallback]
                notes.append("No engine candidate met the waypoint/exclusion rules; the shortest compliant topology path was evaluated instead.")
        filtered = filtered[:8]
        util = float(ctx.get("utilization_pct") or 0.0)
        cur_c = ctx.get("current_congestion") or "LOW"
        pred_c = ctx.get("predicted_congestion") or "LOW"
        category = a.classification.category
        evaluation = self.path_engine.evaluate(filtered, src, dst, util, n.min_bandwidth_mbps or 0.0, cur_c, pred_c,
                                               category) if filtered else {"candidate_paths": [], "selected_path": []}

        candidates = []
        for cand in evaluation.get("candidate_paths", []):
            violations = []
            shortfalls: Dict[str, Dict[str, Any]] = {}
            for key, field_name, label, unit in _METRIC_CHECKS:
                limit = getattr(n, key)
                val = cand.get(field_name)
                if limit is not None and val is not None and val > limit:
                    violations.append(f"{label} {val:g} {unit} > {limit:g} {unit}")
                    _add_shortfall(shortfalls, key, label, unit, val, limit)
            if n.min_bandwidth_mbps is not None:
                avail = (cand.get("bandwidth_mbps") or 0.0) * (1 - (cand.get("utilization_pct") or 0.0) / 100.0)
                cand["available_bandwidth_mbps"] = round(avail, 1)
                if avail < n.min_bandwidth_mbps:
                    violations.append(f"available bandwidth {avail:g} Mbps < {n.min_bandwidth_mbps:g} Mbps")
                    _add_shortfall(shortfalls, "min_bandwidth_mbps", "available bandwidth", "Mbps", avail,
                                   n.min_bandwidth_mbps)
            cand["_shortfalls"] = shortfalls
            cand["hard_violations"] = []
            cand["segment_list"] = [self.topology.node_sids[r] for r in cand.get("path", []) if r in self.topology.node_sids]
            cand["links"] = self.topology.path_links(cand.get("path", []))
            cand["isis_metric"] = self.topology.path_metric(cand.get("path", []))
            cand["constraint_check"] = {"passed": not violations, "violations": violations}
            candidates.append(cand)

        # Live telemetry + ML risk per candidate (penalises congested / failing paths, excludes broken ones).
        risk_used = False
        if self.path_engine.path_risk and candidates:
            try:
                risks = self.path_engine.path_risk([c["path"] for c in candidates], n.min_bandwidth_mbps)
            except Exception as exc:
                risks = None
                notes.append(f"Live telemetry/ML risk unavailable: {exc}")
            if risks:
                risk_used = True
                w_metric, w_util, w_lat = _LIVE_WEIGHTS.get(category, _LIVE_WEIGHTS["BALANCED_QOS"])
                for cand, risk in zip(candidates, risks):
                    cand["ml_risk"] = risk
                    util = risk.get("bottleneck_utilization_pct") or 0.0
                    lat = risk.get("est_latency_ms") or 0.0
                    cand["live_score"] = round((cand.get("isis_metric") or 0) / 10.0 * w_metric + util * w_util
                                               + lat * w_lat + risk.get("risk_penalty", 0.0), 2)
                    v = cand["constraint_check"]["violations"]
                    if risk.get("down_links"):
                        msg = f"link(s) {', '.join(risk['down_links'])} down"
                        v.append(msg)
                        cand["hard_violations"].append(msg)
                    if util >= self.SATURATED_UTIL_PCT:
                        msg = (f"bottleneck {risk.get('bottleneck_link')} saturated "
                               f"({util:g}% ≥ {self.SATURATED_UTIL_PCT:g}%)")
                        v.append(msg)
                        cand["hard_violations"].append(msg)
                    lim = n.max_utilization_pct
                    if lim is not None and util > lim:
                        v.append(f"measured utilisation {util:g}% > {lim:g}%")
                        _add_shortfall(cand["_shortfalls"], "max_utilization_pct", "utilisation", "%", util, lim)
                    if n.min_bandwidth_mbps is not None:
                        cap = risk.get("bottleneck_capacity_mbps") or 0.0
                        free = cap - (risk.get("bottleneck_mbps") or 0.0)
                        cand["measured_free_mbps"] = round(free, 1)
                        if cap and n.min_bandwidth_mbps > cap:
                            v.append(f"bottleneck capacity {cap:g} Mbps < {n.min_bandwidth_mbps:g} Mbps")
                            _add_shortfall(cand["_shortfalls"], "min_bandwidth_mbps", "bottleneck capacity", "Mbps",
                                           cap, n.min_bandwidth_mbps)
                    cand["constraint_check"]["passed"] = not v
                notes.append("Candidates were scored with live link telemetry and the ML congestion model "
                             f"(telemetry {risks[0].get('telemetry_ts')}).")

        engine_sel = next((c for c in candidates if c.get("is_selected")), None)
        compliant = [c for c in candidates if c["constraint_check"]["passed"]]
        if risk_used and compliant:
            selected = min(compliant, key=lambda c: (c["live_score"], 0 if c is engine_sel else 1))
            how = ("Lowest live score (IS-IS metric + measured utilisation + estimated latency + ML congestion/"
                   "failure risk) among candidates that meet every constraint.")
        elif engine_sel and engine_sel["constraint_check"]["passed"]:
            selected, how = engine_sel, "Path engine's own selection meets every constraint."
        elif compliant:
            selected = min(compliant, key=lambda c: c.get("score", 0))
            how = ("The path engine's selection breaks a constraint; the best-scoring candidate that meets all "
                   "constraints was chosen.")
        else:
            selected, how = None, "No candidate meets every constraint."
        for c in candidates:
            sf = list(c.pop("_shortfalls", {}).values())
            c["shortfalls"] = sf
            c["total_miss_pct"] = round(sum(x["miss_pct"] for x in sf), 1)
        best_effort = None if selected else _closest(candidates)
        if best_effort:
            how += (f" Closest: {' → '.join(best_effort['path'])}, which misses by "
                    + "; ".join(f"{x['label']} {x['value']:g} vs {x['limit']:g} {x['unit']} ({x['miss_pct']:g}%)"
                                for x in best_effort["shortfalls"]) + ".")
        if not ctx.get("is_live"):
            notes.append("Live telemetry is not running, so the engine used its idle defaults "
                         f"(utilisation {util:g}%, congestion {cur_c}/{pred_c}).")
        if not ctx.get("prediction_available"):
            notes.append("No live ML congestion prediction was available for this computation.")
        notes.append("Latency, jitter, loss and utilisation figures are the existing path engine's model estimates "
                     "(hop count and utilisation), not measurements.")
        igp = self.topology.shortest_path(src, dst) if self.topology.metric_weighted else []
        return {
            "computed_at": now_iso(),
            "engine": self.path_engine.engine_name,
            "engine_intent": category,
            "inputs": {
                "telemetry_live": bool(ctx.get("is_live")),
                "utilization_pct": util,
                "current_congestion": cur_c,
                "predicted_congestion": pred_c,
                "prediction_available": bool(ctx.get("prediction_available")),
                "min_bandwidth_mbps": n.min_bandwidth_mbps,
            },
            "status": "COMPLIANT_PATH_FOUND" if selected else "NO_COMPLIANT_PATH",
            "selection": how,
            "selected": {"path": selected["path"], "segment_list": selected["segment_list"],
                         "candidate_index": selected.get("candidate_index"), "score": selected.get("score"),
                         "live_score": selected.get("live_score"), "ml_risk": selected.get("ml_risk")} if selected else None,
            # Closest candidate when none is compliant: no hard violation (down/saturated link, excluded node),
            # smallest total miss on the soft limits. A new intent deploys it only when an administrator accepts;
            # a live flow is moved onto it automatically by reevaluate().
            "best_effort": best_effort,
            "risk_scored": risk_used,
            "engine_selected_path": engine_sel.get("path") if engine_sel else None,
            # What plain IS-IS forwards today (metric-shortest over the same topology), for comparison.
            "igp_path": {"path": igp, "isis_metric": self.topology.path_metric(igp),
                         "links": self.topology.path_links(igp)} if igp else None,
            "differs_from_igp": bool(selected and igp and selected["path"] != igp),
            "excluded_links": xl,
            "early_warning_active": evaluation.get("early_warning_active"),
            "reroute_reason": evaluation.get("reroute_reason"),
            "candidates": candidates,
            "notes": notes,
        }

    # -------------------------------------------------------------- deployment
    def endpoints(self, analysis: IntentAnalysis) -> Dict[str, Dict[str, Any]]:
        """Dataplane endpoints (prefixes to steer, probe node/IP) for the intent's source and destination."""
        e = analysis.entities
        out = {}
        for role, router in (("source", e.source), ("destination", e.destination)):
            m = next((x for x in e.routers if x.role == role), None)
            host = m.entity_name if m is not None and m.entity_kind == "host" else None
            out[role] = self.deployer.lab.endpoint(router, host)
        return out

    def _deploy_dataplane(self, rec: Dict[str, Any], analysis: IntentAnalysis, path: List[str],
                          segment_list: Optional[List[int]], reason: str) -> Dict[str, Any]:
        ts = now_iso()
        eps = self.endpoints(analysis)
        try:
            res = self.deployer.deploy(rec["id"], path, eps["source"], eps["destination"], segment_list, reason=reason)
            error = "; ".join(res.get("errors") or []) or None
        except Exception as exc:
            res, error = {}, str(exc)
        ver = res.get("verification") or {}
        ok = not error and bool(res)
        return {
            "status": "DEPLOYED" if ok else "FAILED",
            "attempted_at": ts,
            "engine": "policy-routing deployer (backend/intent_engine/dataplane.py)",
            "engine_status": ("FORWARDING_VERIFIED" if ver.get("matches_policy") else "INSTALLED_UNVERIFIED") if ok else "FAILED",
            "engine_status_label": ("steered via policy routing (SR labels computed, MPLS dataplane unavailable)"
                                    if ok else "deployment failed"),
            "path": path,
            "segment_list": segment_list,
            "table": res.get("table"), "rule_priority": res.get("priority"),
            "bidirectional": res.get("bidirectional"),
            "steered_prefixes": {"source": eps["source"]["prefixes"], "destination": eps["destination"]["prefixes"]},
            "entries": [{"router": x["router"], "direction": x["direction"], "next_hop": x["next_hop_router"],
                         "link": x["link"], "dev": x["dev"], "via": x["via"], "table": x["table"],
                         "rules": [f"from {r['from']} to {r['to']} lookup {x['table']} prio {x['priority']}" for r in x["rules"]],
                         "routes": [f"{r['dst']} via {r['via']} dev {r['dev']} table {x['table']}" for r in x["routes"]]}
                        for x in res.get("entries", [])],
            "verification": {"traceroute_routers": ver.get("routers"), "matches_policy": ver.get("matches_policy"),
                             "from": ver.get("from"), "to": ver.get("to"), "raw": ver.get("raw")} if ver else None,
            "idempotent": bool(res.get("idempotent")),
            "replaced": res.get("replaced"),
            "reason": reason,
            "error": error,
            "mechanism_note": res.get("mechanism_note") or "policy routing",
        }

    def deploy(self, intent_id: str, reason: str = "operator deploy", best_effort: bool = False) -> IntentRecord:
        """Install the selected path, or with ``best_effort`` the closest non-compliant one (status DEGRADED)."""
        rec = self._get(intent_id)
        pc = rec.get("path_computation")
        if best_effort:
            if not pc or not pc.get("best_effort") or rec["status"] == "INVALID":
                raise ConflictError("There is no closest-path suggestion to accept; compute the SR path first.")
            choice = pc["best_effort"]
        else:
            if rec["status"] not in ("PATH_COMPUTED", "DEPLOY_FAILED", "DEPLOYED", "WITHDRAWN", "DEGRADED") or not pc or not pc.get("selected"):
                raise ConflictError("Compute a compliant SR path for this intent before deploying it.")
            choice = pc["selected"]
        analysis = IntentAnalysis(**rec["analysis"])
        path = choice["path"]
        ok_status = "DEGRADED" if best_effort else "DEPLOYED"
        be_info = ({"shortfalls": choice["shortfalls"], "total_miss_pct": choice["total_miss_pct"],
                    "suggested_constraints": choice.get("suggested_constraints"), "accepted_reason": reason}
                   if best_effort else None)
        if self.deployer:
            deployment = self._deploy_dataplane(rec, analysis, path, choice.get("segment_list"), reason)
            deployed = deployment["status"] == "DEPLOYED"
            deployment["best_effort"] = be_info
            ts = deployment["attempted_at"]
            rec["deployment"] = deployment
            rec["status"] = ok_status if deployed else "DEPLOY_FAILED"
            self.repo.update_intent(intent_id, {"deployment": deployment, "status": rec["status"], "updated_at": ts})
            v = deployment.get("verification") or {}
            detail = (f"{' → '.join(path)} via policy routing ({len(deployment['entries'])} router entries); "
                      f"traceroute {' → '.join(v.get('traceroute_routers') or [])} "
                      f"{'matches' if v.get('matches_policy') else 'DOES NOT match'} the policy path"
                      if deployed else deployment["error"])
            if deployed and best_effort:
                detail = f"BEST EFFORT (misses by {choice['total_miss_pct']:g}%): " + detail
            self.repo.add_event(intent_id, ts, ("DEPLOYED_BEST_EFFORT" if best_effort else "DEPLOYED") if deployed
                                else "DEPLOY_FAILED", detail)
            self._write_policy(rec, analysis, reason="deployment " + ("installed" if deployed else "failed")
                               + (" (best effort)" if best_effort and deployed else ""))
            return self.get(intent_id)
        if not self.path_engine or not self.path_engine.apply:
            raise ConflictError("No SR policy apply engine is connected.")
        ts = now_iso()
        try:
            result = self.path_engine.apply(analysis.entities.source, analysis.entities.destination, path,
                                            analysis.classification.category) or {}
            engine_status = result.get("status")
            error = result.get("error_message")
        except Exception as exc:  # the existing engine raises HTTPException on bad input
            result, engine_status, error = {}, "FAILED", getattr(exc, "detail", None) or str(exc)
        deployed = engine_status == "FORWARDING_VERIFIED"
        deployment = {
            "status": "DEPLOYED" if deployed else "FAILED",
            "attempted_at": ts,
            "engine": "POST /sr-policy/apply (existing)",
            "engine_status": engine_status,
            "engine_status_label": result.get("status_label"),
            "path": path,
            "verification": result.get("verification_details") if deployed else None,
            "error": None if deployed else (error or "The SR apply engine did not report verified forwarding."),
            "mechanism_note": "The existing apply engine installs the next hop on the headend with 'ip route replace' "
                              "and verifies it with 'ip route get'; it does not program an SR-MPLS/SRv6 label stack.",
            "best_effort": be_info,
        }
        rec["deployment"] = deployment
        rec["status"] = ok_status if deployed else "DEPLOY_FAILED"
        self.repo.update_intent(intent_id, {"deployment": deployment, "status": rec["status"], "updated_at": ts})
        self.repo.add_event(intent_id, ts, ("DEPLOYED_BEST_EFFORT" if best_effort else "DEPLOYED") if deployed
                            else "DEPLOY_FAILED",
                            (f"BEST EFFORT (misses by {choice['total_miss_pct']:g}%): " if best_effort and deployed else "")
                            + (deployment["verification"] or deployment["error"] or ""))
        self._write_policy(rec, analysis, reason="deployment " + ("verified" if deployed else "failed")
                           + (" (best effort)" if best_effort and deployed else ""))
        return self.get(intent_id)

    # ------------------------------------------------------------------ catalog
    def catalog(self) -> Dict[str, Any]:
        return {
            "categories": self.categories,
            "objectives": [{"id": k, "label": v["label"], "category": lexicon.OBJECTIVE_TO_CATEGORY[k]}
                           for k, v in lexicon.OBJECTIVES.items()],
            "applications": [{"id": k, "label": v["label"], "traffic_class": v["traffic_class"],
                              "default_priority": v["default_priority"]} for k, v in lexicon.APPLICATIONS.items()],
            "priorities": list(lexicon.PRIORITY_LEVELS),
            "constraint_fields": [
                {"key": "max_latency_ms", "label": "Max latency", "unit": "ms"},
                {"key": "min_bandwidth_mbps", "label": "Min bandwidth", "unit": "Mbps"},
                {"key": "max_jitter_ms", "label": "Max jitter", "unit": "ms"},
                {"key": "max_packet_loss_pct", "label": "Max packet loss", "unit": "%"},
                {"key": "max_utilization_pct", "label": "Max link utilisation", "unit": "%"},
            ],
            "topology": self.topology.to_dict(),
            "path_engine_connected": self.path_engine is not None,
            "deploy_available": bool(self.path_engine and self.path_engine.apply),
        }
