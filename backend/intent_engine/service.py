"""Application service: intent history, policy management and SR integration."""

from __future__ import annotations

import math
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from . import fallback, lexicon
from . import policy_validation as pv
from .parser import IntentParser
from .policy import build_policy, content_hash, stamp
from .repository import IntentRepository
from .schemas import IntentAnalysis, IntentRecord, IntentSummary
from .topology import Topology


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    """The intent is in a state that does not allow the operation."""


class PolicyRejected(ConflictError):
    """Route policy validation rejected the route, so nothing was installed. ``report`` holds every check."""

    def __init__(self, message: str, report: Dict[str, Any]):
        super().__init__(message)
        self.report = report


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
        self.clock: Callable[[], float] = time.time  # injectable for tests (decision timeouts, flap dampening)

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
            fallback=rec.get("fallback"), policy_validation=rec.get("policy_validation"),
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
    SATURATED_UTIL_PCT = float(os.environ.get("ASSURANCE_UTIL_VIOLATED_PCT", 95))
    # Flap dampening: after FLAP_MAX_MOVES automatic path changes within FLAP_WINDOW_S, voluntary moves
    # (stepping back up, moving to a slightly better path) are held down for HOLD_DOWN_S. Forced moves (the
    # current path is broken) are never held down: packets must keep flowing.
    FLAP_MAX_MOVES = int(os.environ.get("FALLBACK_FLAP_MAX_MOVES", 3))
    FLAP_WINDOW_S = float(os.environ.get("FALLBACK_FLAP_WINDOW_S", 600))
    HOLD_DOWN_S = float(os.environ.get("FALLBACK_HOLD_DOWN_S", 300))
    # Minimum time on a fallback step before stepping back up (the assurance cool-down already adds 45 s).
    STEP_UP_DWELL_S = float(os.environ.get("FALLBACK_STEP_UP_DWELL_S", 0))
    IGP_RECHECK_S = float(os.environ.get("FALLBACK_IGP_RECHECK_S", 45))

    # ------------------------------------------------------------- fallback
    def _base_constraints(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        n = IntentAnalysis(**rec["analysis"]).normalized_constraints.model_dump()
        return {k: v for k, v in n.items() if v is not None}

    def _ladder(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        """The fallback order automation follows: the approved one, else primary -> best effort."""
        fb = rec.get("fallback") or {}
        if fb.get("approved") and fb.get("steps"):
            return fb
        lad = fallback.implicit_ladder(self._base_constraints(rec))
        return lad

    def _fb_save(self, intent_id: str, fb: Dict[str, Any]) -> None:
        self.repo.update_intent(intent_id, {"fallback": fb})

    @staticmethod
    def _fb_state(rec: Dict[str, Any]) -> Dict[str, Any]:
        return dict((rec.get("fallback") or {}).get("state") or {})

    def _on_igp(self, rec: Dict[str, Any]) -> bool:
        return bool(self._fb_state(rec).get("on_igp"))

    def _is_live(self, rec: Dict[str, Any]) -> bool:
        return bool((self.deployer and self.deployer.get(rec["id"])) or self._on_igp(rec))

    def _set_state(self, intent_id: str, **changes: Any) -> Dict[str, Any]:
        rec = self._get(intent_id)
        fb = dict(rec.get("fallback") or {})
        st = dict(fb.get("state") or {})
        st.update(changes)
        fb["state"] = st
        self._fb_save(intent_id, fb)
        return st

    def _record_move(self, intent_id: str, forced: bool) -> Optional[str]:
        """Count an automatic path change; returns an alert text when flap dampening engages."""
        now = self.clock()
        st = self._fb_state(self._get(intent_id))
        moves = [t for t in st.get("moves", []) if now - t < self.FLAP_WINDOW_S] + [now]
        alert = None
        if len(moves) >= self.FLAP_MAX_MOVES and not st.get("hold_down_until", 0) > now:
            st["hold_down_until"] = now + self.HOLD_DOWN_S
            alert = (f"Flap dampening: {len(moves)} automatic path changes in {self.FLAP_WINDOW_S / 60:g} min; "
                     f"voluntary moves held down for {self.HOLD_DOWN_S / 60:g} min (broken paths still move).")
        self._set_state(intent_id, moves=moves, **({"hold_down_until": st["hold_down_until"]} if alert else {}))
        return alert

    def _held_down(self, rec: Dict[str, Any]) -> bool:
        return self._fb_state(rec).get("hold_down_until", 0) > self.clock()

    def _go_igp(self, intent_id: str, step_index: int, label: str, reason: str) -> bool:
        """Withdraw the policy so traffic follows IS-IS (which reconverges by itself around failures)."""
        rec = self._get(intent_id)
        if self.deployer and self.deployer.get(intent_id):
            self.deployer.withdraw(intent_id)
        ts = now_iso()
        deployment = dict(rec.get("deployment") or {}, status="IGP_FALLBACK", withdrawn_at=ts,
                          withdraw_reason=reason, fallback={"step": step_index, "kind": "igp", "label": label})
        self.repo.update_intent(intent_id, {"deployment": deployment, "status": "DEGRADED", "updated_at": ts})
        self._set_state(intent_id, on_igp=True, active_step=step_index, step_kind="igp", label=label,
                        since=self.clock(), recovery_streak=0, last_igp_check=self.clock())
        return True

    def _apply_step(self, intent_id: str, step_index: int, step: Dict[str, Any], choice: Dict[str, Any],
                    reason: str) -> bool:
        """Install ``choice`` as fallback step ``step_index``. True when traffic now uses it."""
        if step["kind"] == "igp":
            return self._go_igp(intent_id, step_index, step["label"], reason)
        info = {"step": step_index, "kind": step["kind"], "label": step["label"]}
        self._try_deploy(intent_id, reason=reason, choice=choice, fallback_info=info)
        return self._installed(intent_id, choice["path"])

    def _try_deploy(self, intent_id: str, **kw: Any) -> Optional[IntentRecord]:
        """deploy() for automatic moves: a route rejected by policy validation is simply not installed
        (the rejection is recorded on the intent), so the caller carries on as for a failed install."""
        try:
            return self.deploy(intent_id, **kw)
        except PolicyRejected:
            return None

    def _installed(self, intent_id: str, path: List[str]) -> bool:
        """True when ``path`` is what the network now carries for the intent (a rolled-back install is not)."""
        if self.deployer:
            dep = self.deployer.get(intent_id)
            return bool(dep and dep.get("path") == path)
        d = self._get(intent_id).get("deployment") or {}
        return d.get("status") == "DEPLOYED" and d.get("path") == path

    def reevaluate(self, intent_id: str, reason: str = "manual re-evaluation", trigger: str = "manual") -> Dict[str, Any]:
        """Recompute with fresh telemetry + ML, re-validate and redeploy make-before-break if a better path exists.

        Live flows never wait for a person: when the intent can't be met the controller walks the intent's
        fallback order (see fallback.py), and climbs back up when a better step is achievable again.
        """
        rec0 = self._get(intent_id)
        dep = self.deployer.get(intent_id) if self.deployer else None
        on_igp = self._on_igp(rec0) and not dep
        old_path = dep["path"] if dep else None
        st0 = self._fb_state(rec0)
        cur_step = int(st0.get("active_step") or 0) if (dep or on_igp) else None
        self.compute_path(intent_id)
        rec = self._get(intent_id)
        pc = rec["path_computation"]
        sel = pc.get("selected")
        be = pc.get("best_effort")
        if (dep or on_igp) and pc.get("telemetry_trusted") is False:
            # The controller can't see the network reliably (most routers unreadable, stale or implausible
            # counters). Acting on bad data is worse than not acting: keep the last good forwarding state.
            outcome = "FROZEN"
            detail = ("Telemetry is not trustworthy (" + "; ".join(pc.get("telemetry_issues") or ["unknown"]) +
                      "); keeping the last good forwarding state. IS-IS still reroutes around failures on its own.")
            return self._finish(intent_id, outcome, detail, reason, trigger, old_path, None, None, None, None,
                                alert=True)
        if (dep or on_igp) and (not sel or (cur_step or 0) > 0 or on_igp):
            return self._walk_ladder(intent_id, rec, pc, dep, old_path, cur_step or 0, on_igp, reason, trigger)
        cur = next((c for c in pc.get("candidates", []) if old_path and c.get("path") == old_path), None)
        cur_ok = bool(cur and cur["constraint_check"]["passed"])
        if not sel:
            outcome = "DEGRADED" if dep else "NOT_DEPLOYED"
            detail = ((f"Not deployed; no compliant path. Closest: {' → '.join(be['path'])} "
                       f"(misses by {be['total_miss_pct']:g}%), waiting for an administrator decision "
                       "(traffic follows IS-IS meanwhile).")
                      if be else "Not deployed; no compliant or usable path (traffic follows IS-IS).")
        elif not dep:
            outcome = "COMPUTED"
            detail = f"Not deployed; best path now {' → '.join(sel['path'])}."
        elif sel["path"] == old_path:
            outcome = "KEPT"
            detail = f"Current path {' → '.join(old_path)} is still the best compliant path."
        elif cur_ok and trigger not in ("violated", "predicted") and (cur.get("live_score", 0) - (sel.get("live_score") or 0)) < self.REROUTE_MARGIN:
            outcome = "KEPT"
            detail = (f"Current path is still compliant; {' → '.join(sel['path'])} is better by less than "
                      f"{self.REROUTE_MARGIN:g} score points (hysteresis).")
        elif cur_ok and self._held_down(rec) and trigger != "predicted":
            # A path the forecaster expects to fail is about to break, so moving off it is not a voluntary
            # move: flap dampening must not hold it there (that would turn a proactive reroute into a reactive one).
            outcome = "KEPT"
            detail = "Current path is still compliant and flap dampening is active, so it is kept."
        else:
            forced = not cur_ok
            rejected = self._try_deploy(intent_id, reason=f"re-evaluation ({trigger}): {reason}") is None
            ok = self._installed(intent_id, sel["path"])
            outcome = "REROUTED" if ok else "REROUTE_FAILED"
            detail = (f"{' → '.join(old_path)} ⇒ {' → '.join(sel['path'])} (make-before-break); "
                      f"current path {'compliant' if cur_ok else 'non-compliant: ' + '; '.join((cur or {}).get('constraint_check', {}).get('violations', ['not a candidate']))}")
            if not ok and rejected:
                detail += (f". Policy validation rejected the new route ("
                           + "; ".join((self._get(intent_id).get("policy_validation") or {}).get("failed") or [])
                           + f"); traffic stays on {' → '.join(old_path)}.")
            elif not ok:
                detail += f". Install failed and was rolled back; traffic stays on {' → '.join(old_path)}."
            else:
                flap = self._record_move(intent_id, forced)
                if flap:
                    self.repo.add_event(intent_id, now_iso(), "ALERT", flap)
        return self._finish(intent_id, outcome, detail, reason, trigger, old_path,
                            sel["path"] if sel else None, None if sel else be,
                            sel.get("live_score") if sel else None, cur.get("live_score") if cur else None,
                            alert=outcome in ("DEGRADED", "REROUTE_FAILED") and bool(dep))

    def _finish(self, intent_id, outcome, detail, reason, trigger, old_path, new_path, best_effort, sel_score,
                cur_score, alert=False, step=None) -> Dict[str, Any]:
        ts = now_iso()
        rec = self._get(intent_id)
        if outcome == "DEGRADED" and self._is_live(rec) and rec["status"] != "DEGRADED":
            self.repo.update_intent(intent_id, {"status": "DEGRADED", "updated_at": ts})
        if alert:
            self.repo.add_event(intent_id, ts, "ALERT", f"Intent not met: {detail}")
        self.repo.add_event(intent_id, ts, f"REEVALUATED_{outcome}", f"[{trigger}] {reason} → {detail}")
        out = {"ts": ts, "trigger": trigger, "reason": reason, "outcome": outcome, "detail": detail,
               "old_path": old_path, "new_path": new_path, "best_effort": best_effort,
               "selected_live_score": sel_score, "current_live_score": cur_score}
        if step is not None:
            out["fallback_step"] = step
        return out

    def _walk_ladder(self, intent_id, rec, pc, dep, old_path, cur_step, on_igp, reason, trigger) -> Dict[str, Any]:
        ladder = self._ladder(rec)
        steps = ladder["steps"]
        base = self._base_constraints(rec)
        st = self._fb_state(rec)
        choices = [fallback.step_choice(s, pc, base) for s in steps]
        cands = pc.get("candidates") or []
        cur = next((c for c in cands if old_path and c.get("path") == old_path), None)
        cur_broken = bool(on_igp is False and dep and (cur is None or cur.get("hard_violations")))
        held = self._held_down(rec)
        pinned = st.get("pinned")
        if pinned is not None and pinned < len(steps) and choices[pinned]:
            target, why = pinned, "pinned by an administrator"
        else:
            target = next((i for i, c in enumerate(choices) if c), None)
            why = "highest achievable step" + (" (the pinned step is no longer achievable)" if pinned is not None else "")
        label = lambda i: f"step {i + 1} '{steps[i]['label']}'"
        old_txt = " → ".join(old_path) if old_path else "IS-IS"
        cur_score = cur.get("live_score") if cur else None

        def done(outcome, detail, new_path=None, alert=True, step=None):
            return self._finish(intent_id, outcome, detail, reason, trigger, old_path, new_path,
                                pc.get("best_effort"), None, cur_score, alert=alert, step=step)

        if target is None:
            if cur_broken or on_igp:
                # Worst case: several failures at once and no candidate works. A policy pinned to a broken path
                # black-holes traffic, so withdraw it: IS-IS reconverges around the failures without the controller.
                if not on_igp:
                    self._go_igp(intent_id, len(steps), "Emergency: plain IS-IS (no step achievable)",
                                 "emergency withdraw: every candidate path is broken")
                return done("WITHDRAWN_TO_IGP" if not on_igp else "DEGRADED",
                            "No fallback step is achievable and the current path is broken (" +
                            "; ".join((cur or {}).get("hard_violations") or ["not a candidate"]) +
                            "). Policy withdrawn: traffic follows IS-IS, which reroutes around failures by itself."
                            if not on_igp else "Still no achievable step; traffic stays on IS-IS.", step=len(steps))
            return done("DEGRADED", f"No fallback step is achievable; keeping {old_txt} (still usable).",
                        step=cur_step)

        ch = choices[target]
        step = steps[target]
        live_step = len(steps) if on_igp and st.get("step_kind") == "igp" and cur_step >= len(steps) else cur_step
        if target == 0:
            # The intent can be met again: go back to it (after recovery_checks consecutive confirmations).
            need = int(ladder.get("recovery_checks") or 1)
            streak = int(st.get("recovery_streak") or 0) + 1
            dwell_ok = self.clock() - float(st.get("since") or 0) >= self.STEP_UP_DWELL_S
            if pinned is None and (streak < need or not dwell_ok or (held and not cur_broken)):
                self._set_state(intent_id, recovery_streak=streak)
                why_wait = (f"{streak}/{need} confirmations" if streak < need else
                            "flap dampening active" if held else f"minimum {self.STEP_UP_DWELL_S:g} s on the step")
                return done("DEGRADED", f"The intent is achievable again via {' → '.join(ch['path'])}; waiting "
                                        f"before moving back ({why_wait}).", alert=False, step=cur_step)
            self._try_deploy(intent_id, reason=f"recovered ({trigger}): {reason}")
            ok = self._installed(intent_id, ch["path"])
            if ok:
                self._record_move(intent_id, forced=cur_broken)
                return done("RECOVERED", f"{old_txt} ⇒ {' → '.join(ch['path'])}: the intent is met again "
                                         f"(was on {label(live_step) if live_step < len(steps) else 'emergency IS-IS'}).",
                            new_path=ch["path"], alert=False, step=0)
            return done("REROUTE_FAILED", f"Moving back to {' → '.join(ch['path'])} failed and was rolled back; "
                                          f"traffic stays on {old_txt}.", step=cur_step)

        self._set_state(intent_id, recovery_streak=0)
        moving_up = target < live_step
        keep = False
        if not on_igp and old_path and not cur_broken:
            if ch["path"] == old_path:
                keep = True
            elif target == live_step and step["kind"] == "relax" and cur is not None and \
                    not fallback.candidate_meets(cur, fallback.effective_constraints(step, base)):
                keep = True   # still satisfies the step it is on
            elif step["kind"] == "best_effort" and cur is not None and target >= live_step:
                cur_miss = cur.get("total_miss_pct") or 0.0
                keep = cur_miss - (ch.get("total_miss_pct") or 0.0) < self.BEST_EFFORT_MARGIN
            if not keep and held and (moving_up or target == live_step):
                keep = True   # voluntary move during flap hold-down
        elif on_igp and step["kind"] == "igp":
            keep = True
        if keep:
            if target != live_step or step["kind"] == "igp":
                info = {"step": target, "kind": step["kind"], "label": step["label"]}
                if not on_igp:
                    d = dict(self._get(intent_id).get("deployment") or {}, fallback=info)
                    if step["kind"] == "best_effort":
                        d["best_effort"] = {"shortfalls": ch.get("shortfalls"), "total_miss_pct": ch.get("total_miss_pct"),
                                            "suggested_constraints": ch.get("suggested_constraints")}
                    self.repo.update_intent(intent_id, {"deployment": d, "status": "DEGRADED"})
                self._set_state(intent_id, active_step=target, step_kind=step["kind"], label=step["label"],
                                since=self.clock())
            extra = (f" The closer path {' → '.join(ch['path'])} gains less than {self.BEST_EFFORT_MARGIN:g} points "
                     "(hysteresis)." if ch["path"] != old_path and step["kind"] == "best_effort" else
                     " Flap dampening is active." if held and ch["path"] != old_path else "")
            return done("DEGRADED", f"Intent not met; running {label(target)} on {old_txt} ({why}).{extra}",
                        step=target)

        # Move (down because the current step failed, or up because a better step is achievable again).
        tried = []
        # After a failed install, try the next steps down; withdrawing to IS-IS is only a substitute when the
        # current path is broken (otherwise a still-working path beats a withdraw caused by install trouble).
        later = [j for j in range(target + 1, len(steps)) if choices[j] and (steps[j]["kind"] != "igp" or cur_broken)]
        failed_paths: List[List[str]] = []
        for i in [target] + later:
            if failed_paths and steps[i]["kind"] != "igp":
                choices[i] = fallback.step_choice(steps[i], pc, base, exclude=failed_paths)
                if not choices[i]:
                    continue
            ok = self._apply_step(intent_id, i, steps[i], choices[i],
                                  f"automatic fallback ({trigger}) to {label(i)}: {reason}")
            if not ok and steps[i]["kind"] != "igp":
                failed_paths.append(choices[i]["path"])
            if ok:
                flap = self._record_move(intent_id, forced=cur_broken)
                if flap:
                    self.repo.add_event(intent_id, now_iso(), "ALERT", flap)
                new_path = choices[i]["path"] if steps[i]["kind"] != "igp" else None
                if i > live_step or not moving_up:
                    outcome = "REROUTED_BEST_EFFORT" if steps[i]["kind"] == "best_effort" else (
                        "FELL_BACK_IGP" if steps[i]["kind"] == "igp" else "FELL_BACK")
                else:
                    outcome = "STEPPED_UP"
                failed = f" (install of {', '.join(tried)} failed and was rolled back)" if tried else ""
                why_cur = ("current path broken: " + "; ".join(cur["hard_violations"]) if cur and cur.get("hard_violations")
                           else "current path no longer satisfies its step" if not moving_up else "a better step is achievable again")
                detail = (f"{old_txt} ⇒ {' → '.join(new_path) if new_path else 'IS-IS (policy withdrawn)'} on "
                          f"{label(i)}{failed}; {why_cur}. Administrator alerted; they can override this step.")
                return done(outcome, detail, new_path=new_path, step=i)
            tried.append(label(i))
        if cur_broken:
            self._go_igp(intent_id, len(steps), "Emergency: plain IS-IS (installs failed)",
                         "emergency withdraw: every fallback install failed and the current path is broken")
            return done("WITHDRAWN_TO_IGP", f"Installing {', '.join(tried)} failed and {old_txt} is broken; policy "
                                            "withdrawn so IS-IS carries the traffic.", step=len(steps))
        return done("REROUTE_FAILED", f"Installing {', '.join(tried)} failed (rolled back); traffic stays on {old_txt}.",
                    step=cur_step)

    def withdraw(self, intent_id: str, reason: str = "operator withdraw") -> IntentRecord:
        rec = self._get(intent_id)
        dep = self.deployer.withdraw(intent_id) if self.deployer else None
        ts = now_iso()
        deployment = dict(rec.get("deployment") or {}, status="WITHDRAWN", withdrawn_at=ts, withdraw_reason=reason)
        status = "WITHDRAWN" if dep or (rec.get("deployment") or {}).get("status") == "DEPLOYED" else rec["status"]
        if self._on_igp(rec):
            status = "WITHDRAWN"
        self.repo.update_intent(intent_id, {"deployment": deployment, "status": status, "updated_at": ts})
        if rec.get("fallback"):
            self._set_state(intent_id, on_igp=False, active_step=0, pinned=None, recovery_streak=0)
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
        result = self._run_path_engine(analysis, intent_id)
        ts = result["computed_at"]
        live = self._is_live(rec)
        # A policy that is installed in the network stays installed (and DEPLOYED) until it is redeployed or
        # withdrawn; a recomputation only refreshes the candidate evaluation.
        deployment = rec.get("deployment") if live else None
        rec["path_computation"], rec["deployment"] = result, deployment
        if live:
            d = deployment or {}
            rec["status"] = ("DEGRADED" if d.get("best_effort") or (d.get("fallback") or {}).get("step")
                             or self._on_igp(rec) else "DEPLOYED")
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
        if not live:
            self._sync_decision(intent_id)
        return self.get(intent_id)

    def _run_path_engine(self, a: IntentAnalysis, intent_id: Optional[str] = None) -> Dict[str, Any]:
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
        telemetry_issues: List[str] = []
        if self.path_engine.path_risk and candidates:
            try:
                risks = self.path_engine.path_risk([c["path"] for c in candidates], n.min_bandwidth_mbps)
            except Exception as exc:
                risks = None
                notes.append(f"Live telemetry/ML risk unavailable: {exc}")
            untrusted = [r for r in (risks or []) if r.get("telemetry_trusted") is False]
            if untrusted:
                telemetry_issues = sorted({x for r in untrusted for x in (r.get("telemetry_issues") or [])})
                notes.append("Telemetry is not trustworthy (" + "; ".join(telemetry_issues) + "); link state and "
                             "utilisation from it were ignored for this computation.")
                risks = None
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

        # Predefined network policies per candidate (Policy Validation, see policy_validation.py): a route that a
        # blocking policy rejects is never selected, offered as best effort or used by a fallback step.
        igp = self.topology.shortest_path(src, dst) if self.topology.metric_weighted else []
        pset = self.network_policies()
        others = self._reservations(intent_id)
        for cand in candidates:
            rep_ = pv.validate_route(cand.get("path", []), topology=self.topology, policy_set=pset, candidate=cand,
                                     demand_mbps=n.min_bandwidth_mbps, reservations=others,
                                     igp_path=igp or self.topology.shortest_path(src, dst), only=pv.NETWORK_RULES)
            cand["policy_check"] = {"verdict": rep_["verdict"], "failed": rep_["failed"], "warnings": rep_["warnings"]}
            for msg in rep_["failed"]:
                cand["constraint_check"]["violations"].append(f"policy: {msg}")
                cand["hard_violations"].append(f"policy: {msg}")
                cand["constraint_check"]["passed"] = False
        if any(c["policy_check"]["failed"] for c in candidates):
            notes.append(f"{sum(1 for c in candidates if c['policy_check']['failed'])} candidate(s) break a predefined "
                         f"network policy (policy set v{pset.get('version')}) and were not considered.")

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
            # False when the controller could not read the network reliably; live flows then keep their last
            # good forwarding state instead of acting on bad data (see reevaluate()).
            "telemetry_trusted": not telemetry_issues,
            "telemetry_issues": telemetry_issues,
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
        sr = res.get("mechanism") == "sr-mpls"
        return {
            "status": "DEPLOYED" if ok else "FAILED",
            "attempted_at": ts,
            "engine": ("SR-MPLS deployer (backend/intent_engine/dataplane.py)" if sr
                       else "policy-routing deployer (backend/intent_engine/dataplane.py)"),
            "mechanism": res.get("mechanism"),
            "engine_status": ("FORWARDING_VERIFIED" if ver.get("matches_policy") else "INSTALLED_UNVERIFIED") if ok else "FAILED",
            "engine_status_label": (("SR-MPLS label stack pushed at the headend" if sr else
                                     "steered via policy routing (SR labels computed, MPLS dataplane unavailable)")
                                    if ok else "deployment failed"),
            "path": path,
            "segment_list": segment_list,
            "table": res.get("table"), "rule_priority": res.get("priority"),
            "bidirectional": res.get("bidirectional"),
            "steered_prefixes": {"source": eps["source"]["prefixes"], "destination": eps["destination"]["prefixes"]},
            "entries": [{"router": x["router"], "direction": x["direction"], "next_hop": x["next_hop_router"],
                         "kind": x.get("kind", "policy-routing"), "labels": x.get("labels"),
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

    def deploy(self, intent_id: str, reason: str = "operator deploy", best_effort: bool = False,
               choice: Optional[Dict[str, Any]] = None, fallback_info: Optional[Dict[str, Any]] = None) -> IntentRecord:
        """Install the selected path, or with ``best_effort`` the closest non-compliant one (status DEGRADED).

        ``choice`` + ``fallback_info`` install the path of a fallback step (used by the controller and by
        administrator decisions/overrides). A failed install is rolled back by the deployer; if a policy was
        already carrying traffic it stays in place and the intent keeps its previous state.
        """
        rec = self._get(intent_id)
        pc = rec.get("path_computation")
        if choice is not None:
            if fallback_info and fallback_info.get("kind") == "best_effort":
                best_effort = True
        elif best_effort:
            if not pc or not pc.get("best_effort") or rec["status"] == "INVALID":
                raise ConflictError("There is no closest-path suggestion to accept; compute the SR path first.")
            choice = pc["best_effort"]
        else:
            if rec["status"] not in ("PATH_COMPUTED", "DEPLOY_FAILED", "DEPLOYED", "WITHDRAWN", "DEGRADED") or not pc or not pc.get("selected"):
                raise ConflictError("Compute a compliant SR path for this intent before deploying it.")
            choice = pc["selected"]
        analysis = IntentAnalysis(**rec["analysis"])
        path = choice["path"]
        # Policy Validation gate: check the route against the predefined policies and the intent's constraints
        # with the network state of this moment, before anything is installed.
        if choice.get("limits"):          # a relax step: its own (relaxed) limits are the ones to meet
            limits, sla_mode = choice["limits"], "block"
        else:
            limits, sla_mode = self._base_constraints(rec), ("warn" if best_effort else "block")
        report = self._validate(rec, analysis, path, limits, sla_mode, pc)
        report["context"] = {"reason": reason, "mode": "best_effort" if best_effort else (
            (fallback_info or {}).get("kind") or "primary")}
        self.repo.update_intent(intent_id, {"policy_validation": report})
        self.repo.add_event(intent_id, report["validated_at"], "POLICY_VALIDATED" if report["approved"]
                            else "POLICY_VALIDATION_FAILED",
                            f"{' → '.join(path)}: {report['summary']}"
                            + (" " + "; ".join(report["failed"] or report["warnings"]) if not report["verdict"] == "APPROVED" else ""))
        if not report["approved"]:
            raise PolicyRejected(f"Policy validation rejected {' → '.join(path)}: " + "; ".join(report["failed"]),
                                 report)
        if fallback_info is None and best_effort:
            lad = self._ladder(rec)["steps"]
            idx = next((i for i, s in enumerate(lad) if s["kind"] == "best_effort"), 1)
            fallback_info = {"step": idx, "kind": "best_effort", "label": lad[idx]["label"] if idx < len(lad)
                             else "Closest path to the intent (best effort)"}
        degraded = bool(best_effort or (fallback_info and fallback_info.get("step")))
        ok_status = "DEGRADED" if degraded else "DEPLOYED"
        be_info = ({"shortfalls": choice.get("shortfalls") or [], "total_miss_pct": choice.get("total_miss_pct", 0.0),
                    "suggested_constraints": choice.get("suggested_constraints"), "accepted_reason": reason}
                   if best_effort else None)
        if self.deployer:
            prev_live = self.deployer.get(intent_id)
            prev_rec = {"deployment": rec.get("deployment"), "status": rec["status"]}
            deployment = self._deploy_dataplane(rec, analysis, path, choice.get("segment_list"), reason)
            deployed = deployment["status"] == "DEPLOYED"
            deployment["best_effort"] = be_info
            deployment["fallback"] = fallback_info if degraded else None
            deployment["policy_validation"] = {k: report[k] for k in ("verdict", "summary", "warnings", "validated_at",
                                                                      "policy_set_version")}
            ts = deployment["attempted_at"]
            if not deployed and prev_live:
                # Rolled back by the deployer: the previous policy still carries the traffic. Keep its record.
                self.repo.add_event(intent_id, ts, "DEPLOY_ROLLED_BACK",
                                    f"Installing {' → '.join(path)} failed ({deployment['error']}); rolled back, "
                                    f"traffic stays on {' → '.join(prev_live['path'])}")
                prev_dep = dict(prev_rec["deployment"] or {}, last_failed_attempt={
                    "path": path, "at": ts, "error": deployment["error"]})
                self.repo.update_intent(intent_id, {"deployment": prev_dep, "updated_at": ts})
                return self.get(intent_id)
            rec["deployment"] = deployment
            rec["status"] = ok_status if deployed else "DEPLOY_FAILED"
            self.repo.update_intent(intent_id, {"deployment": deployment, "status": rec["status"], "updated_at": ts})
            if deployed:
                fi = fallback_info if degraded else None
                self._set_state(intent_id, on_igp=False, active_step=(fi or {}).get("step", 0),
                                step_kind=(fi or {}).get("kind", "primary"),
                                label=(fi or {}).get("label"), since=self.clock(), recovery_streak=0)
            v = deployment.get("verification") or {}
            how = ("SR-MPLS, labels " + ", ".join("/".join(str(x) for x in e["labels"]) + f" at {e['router']}"
                                                  for e in deployment["entries"] if e.get("labels"))
                   if deployment.get("mechanism") == "sr-mpls" else "policy routing")
            detail = (f"{' → '.join(path)} via {how} ({len(deployment['entries'])} router entries); "
                      f"traceroute {' → '.join(v.get('traceroute_routers') or [])} "
                      f"{'matches' if v.get('matches_policy') else 'DOES NOT match'} the policy path"
                      if deployed else deployment["error"])
            if deployed and best_effort:
                detail = f"BEST EFFORT (misses by {choice.get('total_miss_pct', 0.0):g}%): " + detail
            elif deployed and degraded:
                detail = f"FALLBACK step {fallback_info['step'] + 1} '{fallback_info['label']}': " + detail
            self.repo.add_event(intent_id, ts, ("DEPLOYED_BEST_EFFORT" if best_effort else "DEPLOYED_FALLBACK"
                                                if degraded else "DEPLOYED") if deployed else "DEPLOY_FAILED", detail)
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
            "fallback": fallback_info if degraded else None,
            "policy_validation": {k: report[k] for k in ("verdict", "summary", "warnings", "validated_at",
                                                         "policy_set_version")},
        }
        rec["deployment"] = deployment
        rec["status"] = ok_status if deployed else "DEPLOY_FAILED"
        self.repo.update_intent(intent_id, {"deployment": deployment, "status": rec["status"], "updated_at": ts})
        self.repo.add_event(intent_id, ts, ("DEPLOYED_BEST_EFFORT" if best_effort else "DEPLOYED") if deployed
                            else "DEPLOY_FAILED",
                            (f"BEST EFFORT (misses by {choice.get('total_miss_pct', 0.0):g}%): " if best_effort and deployed else "")
                            + (deployment["verification"] or deployment["error"] or ""))
        self._write_policy(rec, analysis, reason="deployment " + ("verified" if deployed else "failed")
                           + (" (best effort)" if best_effort and deployed else ""))
        return self.get(intent_id)

    # ------------------------------------------------------ policy validation
    POLICY_SETTING_KEY = "network_policies"

    def network_policies(self) -> Dict[str, Any]:
        """The predefined network policies in force (defaults + the operator's stored edits)."""
        return pv.merge_policy_set(self.repo.get_setting(self.POLICY_SETTING_KEY))

    def update_network_policies(self, changes: List[Dict[str, Any]], by: Optional[str] = None) -> Dict[str, Any]:
        new = pv.update_policy_set(self.network_policies(), changes, self.topology, by)
        self.repo.set_setting(self.POLICY_SETTING_KEY, new, new["updated_at"])
        summary = "; ".join(f"{c['id']}" + (f" → {c['enforcement']}" if c.get("enforcement") else "")
                            + (f" {c['params']}" if c.get("params") else "") for c in changes)
        self.repo.add_event("network", new["updated_at"], "NETWORK_POLICIES_UPDATED",
                            f"v{new['version']} by {by or 'operator'}: {summary}")
        return new

    def _reservations(self, exclude_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Bandwidth promised to every other intent that carries traffic: [{intent_id, name, path, mbps}]."""
        out = []
        _, rows = self.repo.list_intents(limit=1000)
        for r in rows:
            if r["id"] == exclude_id:
                continue
            d = r.get("deployment") or {}
            if self.deployer:
                path = (self.deployer.get(r["id"]) or {}).get("path")
            else:
                path = d.get("path") if r["status"] in ("DEPLOYED", "DEGRADED") and d.get("status") == "DEPLOYED" else None
            mbps = ((r.get("analysis") or {}).get("normalized_constraints") or {}).get("min_bandwidth_mbps")
            if path and mbps:
                out.append({"intent_id": r["id"], "name": r["name"], "path": path, "mbps": mbps})
        return out

    def _validate(self, rec: Dict[str, Any], analysis: IntentAnalysis, path: List[str], limits: Dict[str, Any],
                  sla_mode: str, pc: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        e = analysis.entities
        cands = (pc or {}).get("candidates") or []
        cand = next((c for c in cands if c.get("path") == path), None)
        igp = ((pc or {}).get("igp_path") or {}).get("path") or self.topology.shortest_path(e.source, e.destination)
        return pv.validate_route(path, topology=self.topology, policy_set=self.network_policies(), candidate=cand,
                                 constraints=limits, excluded=e.excluded,
                                 excluded_links=list(getattr(e, "excluded_links", []) or []), waypoints=e.waypoints,
                                 demand_mbps=analysis.normalized_constraints.min_bandwidth_mbps,
                                 reservations=self._reservations(rec["id"]), igp_path=igp, sla_mode=sla_mode)

    def validate_route(self, intent_id: str, path: Optional[List[str]] = None) -> Dict[str, Any]:
        """Dry run of the Policy Validation stage: validate the selected route (or ``path``) without deploying."""
        rec = self._get(intent_id)
        analysis = IntentAnalysis(**rec["analysis"])
        if not analysis.validation.is_valid:
            raise ConflictError("The intent is invalid; fix its validation errors first.")
        pc = rec.get("path_computation") or {}
        if path:
            path = [self.topology.canonical(r) or r for r in path]
        else:
            sel = pc.get("selected") or pc.get("best_effort")
            if not sel:
                raise ConflictError("Compute the SR path first, or pass a path to validate.")
            path = sel["path"]
        best_effort = not pc.get("selected") or (pc.get("selected") or {}).get("path") != path
        report = self._validate(rec, analysis, path, self._base_constraints(rec), "warn" if best_effort and
                                (pc.get("best_effort") or {}).get("path") == path else "block", pc)
        report["context"] = {"reason": "dry run", "mode": "dry_run"}
        return report

    # ----------------------------------------------------- fallback API
    def get_fallback(self, intent_id: str) -> Dict[str, Any]:
        rec = self._get(intent_id)
        analysis = IntentAnalysis(**rec["analysis"])
        base = self._base_constraints(rec)
        fb = rec.get("fallback") or {}
        suggested = fallback.normalize_steps(fallback.suggest_steps(base, analysis.classification.category), base)
        in_force = self._ladder(rec)
        draft = fb if fb.get("steps") else None
        pc = rec.get("path_computation")
        return {
            "intent_id": intent_id,
            "approved": bool(fb.get("approved")),
            "approved_by": fb.get("approved_by"), "approved_at": fb.get("approved_at"),
            "steps": (draft or {}).get("steps") or suggested,
            "is_suggestion": not draft,
            "in_force": {"steps": in_force["steps"], "implicit": bool(in_force.get("implicit"))},
            "decision_timeout_s": fb.get("decision_timeout_s", fallback.DEFAULT_DECISION_TIMEOUT_S),
            "safe_default": fb.get("safe_default", "fallback" if fb.get("approved") else "igp"),
            "recovery_checks": fb.get("recovery_checks", 1),
            "evaluation": fallback.evaluate_ladder(in_force, pc, base) if pc else [],
            "state": fb.get("state") or {},
            "pending": fb.get("pending"),
            "hold_down_active": self._held_down(rec),
            "live": self._is_live(rec),
        }

    def set_fallback(self, intent_id: str, steps: List[Dict[str, Any]], approve: bool = False,
                     approved_by: Optional[str] = None, decision_timeout_s: Optional[int] = None,
                     safe_default: Optional[str] = None, recovery_checks: Optional[int] = None) -> Dict[str, Any]:
        rec = self._get(intent_id)
        base = self._base_constraints(rec)
        clean = fallback.normalize_steps(steps, base)
        fb = dict(rec.get("fallback") or {})
        if safe_default is not None and safe_default not in fallback.SAFE_DEFAULTS:
            raise ValueError(f"safe_default must be one of {', '.join(fallback.SAFE_DEFAULTS)}")
        if decision_timeout_s is not None and not (10 <= int(decision_timeout_s) <= 86400):
            raise ValueError("decision_timeout_s must be between 10 seconds and 24 hours")
        if recovery_checks is not None and not (1 <= int(recovery_checks) <= 10):
            raise ValueError("recovery_checks must be between 1 and 10")
        changed = clean != fb.get("steps")
        ts = now_iso()
        fb.update({"steps": clean,
                   "decision_timeout_s": int(decision_timeout_s if decision_timeout_s is not None
                                             else fb.get("decision_timeout_s", fallback.DEFAULT_DECISION_TIMEOUT_S)),
                   "safe_default": safe_default or fb.get("safe_default") or "fallback",
                   "recovery_checks": int(recovery_checks or fb.get("recovery_checks") or 1)})
        if approve:
            fb.update({"approved": True, "approved_by": approved_by or "administrator", "approved_at": ts})
        elif changed:
            fb.update({"approved": False, "approved_by": None, "approved_at": None})
        self._fb_save(intent_id, fb)
        summary = " → ".join(f"{i + 1}. {s['label']}" for i, s in enumerate(clean))
        self.repo.add_event(intent_id, ts, "FALLBACK_APPROVED" if approve else "FALLBACK_SAVED",
                            (f"By {fb['approved_by']}: " if approve else "Draft (not in force until approved): ")
                            + summary + f"; new-intent timeout {fb['decision_timeout_s']} s → {fb['safe_default']}")
        return self.get_fallback(intent_id)

    def override_fallback(self, intent_id: str, step: Optional[int], by: Optional[str] = None) -> Dict[str, Any]:
        """Administrator override of a live flow: pin a step (``None`` resumes automatic fallback)."""
        rec = self._get(intent_id)
        if not self._is_live(rec):
            raise ConflictError("The intent is not carrying traffic; deploy it or answer its open decision instead.")
        who = by or "administrator"
        if step is None:
            self._set_state(intent_id, pinned=None, pinned_by=None)
            self.repo.add_event(intent_id, now_iso(), "FALLBACK_OVERRIDE", f"{who} resumed automatic fallback")
            ev = self.reevaluate(intent_id, reason=f"{who} resumed automatic fallback", trigger="manual")
            return {"override": None, "reevaluation": ev, "fallback": self.get_fallback(intent_id)}
        self.compute_path(intent_id)
        rec = self._get(intent_id)
        ladder = self._ladder(rec)
        if not 0 <= step < len(ladder["steps"]):
            raise ValueError(f"step must be between 0 and {len(ladder['steps']) - 1}")
        s = ladder["steps"][step]
        ch = fallback.step_choice(s, rec["path_computation"], self._base_constraints(rec))
        if not ch:
            raise ConflictError(f"Step {step + 1} '{s['label']}' is not achievable right now.")
        reason = f"administrator override by {who}: step {step + 1} '{s['label']}'"
        if step == 0:
            self.deploy(intent_id, reason=reason)
            ok = self._installed(intent_id, ch["path"])
        else:
            ok = self._apply_step(intent_id, step, s, ch, reason)
        if not ok:
            raise ConflictError(f"Installing step {step + 1} failed (rolled back); nothing changed.")
        self._set_state(intent_id, pinned=step, pinned_by=who)
        self.repo.add_event(intent_id, now_iso(), "FALLBACK_OVERRIDE",
                            f"{who} pinned step {step + 1} '{s['label']}' ({' → '.join(ch['path']) or 'IS-IS'}); "
                            "automatic moves pause until resumed, except when this step stops working")
        return {"override": step, "fallback": self.get_fallback(intent_id)}

    # New intents that can't be met: ask the administrator, with a timeout and a safe default.
    def _sync_decision(self, intent_id: str) -> None:
        rec = self._get(intent_id)
        pc = rec.get("path_computation") or {}
        fb = dict(rec.get("fallback") or {})
        pend = fb.get("pending")
        ts = now_iso()
        if pc.get("status") == "COMPLIANT_PATH_FOUND":
            if pend and pend.get("status") == "OPEN":
                fb["pending"] = dict(pend, status="RESOLVED", closed_at=ts,
                                     resolution="a compliant path became available")
                self._fb_save(intent_id, fb)
                self.repo.add_event(intent_id, ts, "DECISION_CLOSED", "A compliant path is available again; "
                                                                      "the open question was withdrawn")
            return
        if pc.get("status") != "NO_COMPLIANT_PATH":
            return
        ladder = self._ladder(rec)
        base = self._base_constraints(rec)
        options = [o for o in fallback.evaluate_ladder(ladder, pc, base) if o["index"] > 0]
        if pend and pend.get("status") == "OPEN":
            fb["pending"] = dict(pend, options=options)
            self._fb_save(intent_id, fb)
            return
        timeout = int(fb.get("decision_timeout_s") or fallback.DEFAULT_DECISION_TIMEOUT_S)
        safe = fb.get("safe_default", "fallback") if fb.get("approved") else "igp"
        now = self.clock()
        fb["pending"] = {"status": "OPEN", "opened_at": ts, "opened_epoch": now, "deadline_epoch": now + timeout,
                         "deadline": datetime.fromtimestamp(now + timeout, timezone.utc).isoformat(timespec="seconds")
                         .replace("+00:00", "Z"),
                         "timeout_s": timeout, "safe_default": safe, "options": options,
                         "question": "No path meets this new intent. Pick a fallback step, or keep it on IS-IS."}
        self._fb_save(intent_id, fb)
        self.repo.add_event(intent_id, ts, "DECISION_REQUESTED",
                            f"No compliant path; administrator asked to choose (timeout {timeout} s, then "
                            + ("first achievable approved fallback step" if safe == "fallback" else
                               "stay on IS-IS") + "). Traffic follows IS-IS meanwhile; nothing is blocked.")

    def answer_decision(self, intent_id: str, step: Optional[int], by: Optional[str] = None) -> IntentRecord:
        rec = self._get(intent_id)
        fb = dict(rec.get("fallback") or {})
        pend = fb.get("pending")
        if not pend or pend.get("status") != "OPEN":
            raise ConflictError("There is no open decision for this intent.")
        who = by or "administrator"
        ts = now_iso()
        if step is None:
            fb["pending"] = dict(pend, status="ANSWERED", closed_at=ts, answered_by=who, choice=None,
                                 resolution="keep on IS-IS")
            self._fb_save(intent_id, fb)
            self.repo.add_event(intent_id, ts, "DECISION_ANSWERED", f"{who}: keep the traffic on IS-IS")
            return self.get(intent_id)
        ladder = self._ladder(rec)
        if not 1 <= step < len(ladder["steps"]):
            raise ValueError(f"step must be between 1 and {len(ladder['steps']) - 1}")
        s = ladder["steps"][step]
        ch = fallback.step_choice(s, rec.get("path_computation") or {}, self._base_constraints(rec))
        if not ch:
            raise ConflictError(f"Step {step + 1} '{s['label']}' is not achievable right now; recompute the path.")
        ok = self._apply_step(intent_id, step, s, ch, f"administrator decision by {who}: step {step + 1}")
        fb = dict(self._get(intent_id).get("fallback") or {})
        fb["pending"] = dict(pend, status="ANSWERED", closed_at=ts, answered_by=who, choice=step,
                             resolution=f"step {step + 1} '{s['label']}'" + ("" if ok else " (install failed)"))
        self._fb_save(intent_id, fb)
        self.repo.add_event(intent_id, ts, "DECISION_ANSWERED",
                            f"{who}: step {step + 1} '{s['label']}'" + ("" if ok else " - install failed"))
        return self.get(intent_id)

    def fallback_tick(self) -> List[Dict[str, Any]]:
        """Periodic housekeeping (assurance loop): decision timeouts and recovery checks for IS-IS fallbacks.

        Deadlines are stored in the database, so a backend restart does not lose or extend them.
        """
        out = []
        now = self.clock()
        for rec in self.repo.intents_with_fallback():
            fb = rec.get("fallback") or {}
            pend = fb.get("pending") or {}
            try:
                if pend.get("status") == "OPEN" and now >= float(pend.get("deadline_epoch") or 0):
                    out.append(self._timeout_decision(rec))
                elif (fb.get("state") or {}).get("on_igp") and \
                        now - float((fb.get("state") or {}).get("last_igp_check") or 0) >= self.IGP_RECHECK_S:
                    self._set_state(rec["id"], last_igp_check=now)
                    out.append(self.reevaluate(rec["id"], reason="periodic check while on IS-IS fallback",
                                               trigger="fallback_tick"))
            except Exception as exc:  # keep the loop alive; report it on the intent
                self.repo.add_event(rec["id"], now_iso(), "FALLBACK_ERROR", str(exc))
        return out

    def _timeout_decision(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        intent_id = rec["id"]
        fb = dict(rec.get("fallback") or {})
        pend = dict(fb["pending"])
        ts = now_iso()
        action, applied = "stay on IS-IS", None
        if pend.get("safe_default") == "fallback" and fb.get("approved"):
            if self.path_engine:
                try:
                    self.compute_path(intent_id)
                except ConflictError:
                    pass
            rec = self._get(intent_id)
            pc = rec.get("path_computation") or {}
            ladder = self._ladder(rec)
            base = self._base_constraints(rec)
            if pc.get("selected"):
                action = "a compliant path appeared; nothing to fall back to"
            else:
                for i, s in enumerate(ladder["steps"]):
                    if i == 0 or s["kind"] == "igp":
                        continue
                    ch = fallback.step_choice(s, pc, base)
                    if ch and self._apply_step(intent_id, i, s, ch, "decision timed out: approved safe default"):
                        action, applied = f"applied approved step {i + 1} '{s['label']}'", i
                        break
        fb = dict(self._get(intent_id).get("fallback") or {})
        fb["pending"] = dict(pend, status="TIMED_OUT", closed_at=ts, resolution=action, choice=applied)
        self._fb_save(intent_id, fb)
        self.repo.add_event(intent_id, ts, "ALERT", f"No administrator answer within {pend.get('timeout_s')} s; "
                                                    f"safe default: {action}.")
        return {"intent_id": intent_id, "outcome": "DECISION_TIMED_OUT", "action": action, "step": applied}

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
