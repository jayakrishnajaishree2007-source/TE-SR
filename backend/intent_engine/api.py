"""FastAPI router for the Intent Translation Module.

Endpoints live under ``/api/intents`` and ``/api/policies``.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .schemas import (
    IntentListResponse,
    IntentParseRequest,
    IntentRecord,
    IntentReviewRequest,
    IntentSubmitRequest,
    IntentUpdateRequest,
    ParseResponse,
    SubmitResponse,
)
from .service import ConflictError, IntentService, NotFoundError


class FallbackRequest(BaseModel):
    steps: List[Dict[str, Any]] = Field(..., description="Ordered steps: primary, relax {constraints}, best_effort, igp")
    approve: bool = False
    approved_by: Optional[str] = None
    decision_timeout_s: Optional[int] = None
    safe_default: Optional[str] = Field(None, description="fallback | igp (what a new intent gets on timeout)")
    recovery_checks: Optional[int] = None


class PolicyRuleChange(BaseModel):
    id: str
    enforcement: Optional[str] = Field(None, description="block | warn | off (safety rules stay as they are)")
    params: Optional[Dict[str, Any]] = None


class NetworkPoliciesUpdate(BaseModel):
    changes: List[PolicyRuleChange]
    by: Optional[str] = None


class ValidateRouteRequest(BaseModel):
    path: Optional[List[str]] = Field(None, description="Route to check; default = the selected route")


class StepChoiceRequest(BaseModel):
    step: Optional[int] = Field(None, description="Ladder index; null = keep on IS-IS / resume automatic")
    by: Optional[str] = None


def create_intent_router(service: IntentService) -> APIRouter:
    router = APIRouter(tags=["Intent Translation"])

    def _guard(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        except sqlite3.Error as exc:
            # Raised as HTTPException so the response still carries CORS headers for the dashboard.
            raise HTTPException(status_code=503, detail=f"Intent storage error: {exc}")

    # ---------------------------------------------------------------- catalog
    @router.get("/api/intents/catalog")
    def intent_catalog():
        return _guard(service.catalog)

    @router.get("/api/intents/stats")
    def intent_stats():
        return _guard(service.stats)

    @router.get("/api/intents/events")
    def intent_events(limit: int = Query(50, ge=1, le=500)):
        return {"events": _guard(service.events, None, limit)}

    # ------------------------------------------------------------------ parse
    @router.post("/api/intents/parse", response_model=ParseResponse)
    def parse_intent(req: IntentParseRequest):
        text = req.resolved_text()
        if not text:
            raise HTTPException(status_code=422, detail="Provide the intent text in 'text'.")
        analyses = _guard(service.parse, text)
        return ParseResponse(input_text=text, request_count=len(analyses), requests=analyses)

    # ------------------------------------------------------------------- CRUD
    @router.post("/api/intents", response_model=SubmitResponse, status_code=201)
    def submit_intent(req: IntentSubmitRequest):
        return _guard(service.submit, req.text.strip(), req.name, req.submitted_by)

    @router.get("/api/intents", response_model=IntentListResponse)
    def list_intents(
        search: Optional[str] = Query(None, max_length=200),
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        validation_status: Optional[str] = None,
        feasibility: Optional[str] = None,
        application: Optional[str] = None,
        source: Optional[str] = None,
        destination: Optional[str] = None,
        sort: str = Query("created_at"),
        order: str = Query("desc", pattern="^(asc|desc)$"),
        limit: int = Query(50, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ):
        return _guard(service.list, search=search, status=status, priority=priority, category=category,
                            validation_status=validation_status, feasibility=feasibility, application=application,
                            source=source, destination=destination, sort=sort, descending=(order == "desc"),
                            limit=limit, offset=offset)

    @router.get("/api/intents/{intent_id}", response_model=IntentRecord)
    def get_intent(intent_id: str):
        return _guard(service.get, intent_id)

    @router.put("/api/intents/{intent_id}", response_model=IntentRecord)
    def update_intent(intent_id: str, req: IntentUpdateRequest):
        if req.text is None and req.name is None:
            raise HTTPException(status_code=422, detail="Provide 'text' and/or 'name' to update.")
        return _guard(service.update, intent_id, req.text, req.name)

    @router.patch("/api/intents/{intent_id}/review", response_model=IntentRecord)
    def review_intent(intent_id: str, req: IntentReviewRequest):
        corrections = req.model_dump(exclude={"reviewer", "notes", "approve"}, exclude_unset=True)
        if "constraints" in corrections and req.constraints is not None:
            corrections["constraints"] = req.constraints.model_dump(exclude_unset=True)
        return _guard(service.review, intent_id, corrections, req.reviewer, req.notes, req.approve)

    @router.delete("/api/intents/{intent_id}", status_code=204)
    def delete_intent(intent_id: str):
        _guard(service.delete, intent_id)
        return Response(status_code=204)

    @router.get("/api/intents/{intent_id}/events")
    def intent_history(intent_id: str, limit: int = Query(100, ge=1, le=500)):
        return {"events": _guard(service.events, intent_id, limit)}

    # --------------------------------------------------------------- policies
    @router.post("/api/intents/{intent_id}/policy")
    def regenerate_policy(intent_id: str):
        return _guard(service.regenerate_policy, intent_id)

    @router.get("/api/intents/{intent_id}/policy")
    def get_intent_policy(intent_id: str, version: Optional[int] = Query(None, ge=1)):
        return _guard(service.get_policy, intent_id, version)

    @router.get("/api/intents/{intent_id}/policy/versions")
    def get_policy_versions(intent_id: str):
        return _guard(service.policy_versions, intent_id)

    @router.get("/api/policies")
    def list_policies(limit: int = Query(100, ge=1, le=500)):
        return {"policies": _guard(service.list_policies, limit)}

    @router.get("/api/policies/{policy_id}")
    def get_policy(policy_id: str, version: Optional[int] = Query(None, ge=1)):
        return _guard(service.policy_by_id, policy_id, version)

    @router.get("/api/policies/{policy_id}/export")
    def export_policy(policy_id: str, version: Optional[int] = Query(None, ge=1)):
        doc = _guard(service.policy_by_id, policy_id, version)
        filename = f"{policy_id}-v{doc['version']}.json"
        return JSONResponse(content=json.loads(json.dumps(doc)),
                            headers={"Content-Disposition": f'attachment; filename="{filename}"'})

    # ------------------------------------------------------ SR integration
    @router.post("/api/intents/{intent_id}/compute-path", response_model=IntentRecord)
    def compute_path(intent_id: str):
        return _guard(service.compute_path, intent_id)

    @router.post("/api/intents/{intent_id}/deploy", response_model=IntentRecord)
    def deploy_intent(intent_id: str, best_effort: bool = Query(False, description=(
            "Accept the closest path when no path meets every constraint (the intent becomes DEGRADED)."))):
        if best_effort:
            return _guard(service.deploy, intent_id, "administrator accepted the closest path", True)
        return _guard(service.deploy, intent_id)

    # ------------------------------------------------ policy validation
    @router.get("/api/network-policies")
    def get_network_policies():
        """Predefined network policies every route is checked against before deployment."""
        return service.network_policies()

    @router.put("/api/network-policies")
    def update_network_policies(req: NetworkPoliciesUpdate):
        return _guard(service.update_network_policies, [c.model_dump(exclude_none=True) for c in req.changes], req.by)

    @router.post("/api/intents/{intent_id}/validate")
    def validate_route(intent_id: str, req: Optional[ValidateRouteRequest] = None):
        """Dry run of Policy Validation for the selected route (or ``path``); nothing is deployed."""
        return _guard(service.validate_route, intent_id, (req.path if req else None))

    @router.get("/api/intents/{intent_id}/validation")
    def last_validation(intent_id: str):
        """The report of the last validation gate run (at the last deploy attempt)."""
        rec = _guard(service.get, intent_id)
        return {"intent_id": intent_id, "policy_validation": rec.policy_validation}

    # ------------------------------------------------- fallback orders
    @router.get("/api/intents/{intent_id}/fallback")
    def get_fallback(intent_id: str):
        return _guard(service.get_fallback, intent_id)

    @router.put("/api/intents/{intent_id}/fallback")
    def set_fallback(intent_id: str, req: FallbackRequest):
        return _guard(service.set_fallback, intent_id, req.steps, req.approve, req.approved_by,
                      req.decision_timeout_s, req.safe_default, req.recovery_checks)

    @router.post("/api/intents/{intent_id}/fallback/override")
    def override_fallback(intent_id: str, req: StepChoiceRequest):
        return _guard(service.override_fallback, intent_id, req.step, req.by)

    @router.post("/api/intents/{intent_id}/decision", response_model=IntentRecord)
    def answer_decision(intent_id: str, req: StepChoiceRequest):
        return _guard(service.answer_decision, intent_id, req.step, req.by)

    return router
