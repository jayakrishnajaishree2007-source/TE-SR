"""Pydantic schemas for the Intent Translation Module."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, PrivateAttr, field_validator

Severity = Literal["ERROR", "WARNING", "INFO"]
RouterRole = Literal["source", "destination", "waypoint", "excluded", "unassigned"]
Direction = Literal["max", "min"]
Metric = Literal["latency", "jitter", "bandwidth", "packet_loss", "utilization"]
PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
ValidationStatus = Literal["VALID", "VALID_WITH_WARNINGS", "INVALID"]
Feasibility = Literal["FEASIBLE", "AT_RISK", "INFEASIBLE", "NOT_ASSESSED"]

# Lifecycle of a stored intent.
IntentStatus = Literal[
    "INVALID",           # parsed, but validation errors; policy is not enforceable
    "NEEDS_REVIEW",      # valid with warnings, ambiguity or conflicts an admin should look at
    "VALIDATED",         # valid, policy generated
    "PATH_COMPUTED",     # SR path computation ran for the current policy version
    "DEPLOY_FAILED",     # handed to the SR apply engine, which reported failure
    "DEPLOYED",          # SR apply engine reported verified forwarding
]


# ----------------------------------------------------------------- entities
class RouterMention(BaseModel):
    raw: str
    router: Optional[str] = Field(None, description="Canonical topology name, or null if not in the topology")
    role: RouterRole = "unassigned"
    in_topology: bool = False
    cue: Optional[str] = Field(None, description="Phrase that decided the role, e.g. 'from'")
    start: int = 0
    end: int = 0
    entity_kind: Optional[str] = Field(None, description="'host', 'site', 'role' or 'loopback' when named by alias")
    entity_name: Optional[str] = Field(None, description="Host id / site / role the alias resolved to")


class ApplicationMatch(BaseModel):
    key: str
    label: str
    traffic_class: str
    matched_text: str


class Entities(BaseModel):
    source: Optional[str] = None
    destination: Optional[str] = None
    source_raw: Optional[str] = None
    destination_raw: Optional[str] = None
    waypoints: List[str] = []
    excluded: List[str] = []
    excluded_links: List[str] = Field([], description="Link ids to avoid, e.g. the VPN backups L10/L12")
    routers: List[RouterMention] = []
    application: Optional[ApplicationMatch] = None
    applications: List[ApplicationMatch] = []
    role_inferred: bool = Field(False, description="True when source/destination were assigned by word order, not by a cue")


# -------------------------------------------------------------- constraints
class Constraint(BaseModel):
    metric: Metric
    direction: Direction
    value: float = Field(..., description="Value in the canonical unit")
    unit: str
    raw_text: str
    raw_value: float
    raw_unit: Optional[str] = None
    comparator: Optional[str] = None
    strict: bool = Field(False, description="True for '<' / '>' (strictly less/greater)")
    direction_inferred: bool = False
    unit_assumed: bool = False
    notes: List[str] = []

    @property
    def key(self) -> str:
        return normalized_key(self.metric, self.direction)


def normalized_key(metric: str, direction: str) -> str:
    unit = {"latency": "ms", "jitter": "ms", "bandwidth": "mbps", "packet_loss": "pct", "utilization": "pct"}[metric]
    return f"{direction}_{metric}_{unit}"


class NormalizedConstraints(BaseModel):
    max_latency_ms: Optional[float] = None
    min_bandwidth_mbps: Optional[float] = None
    max_jitter_ms: Optional[float] = None
    max_packet_loss_pct: Optional[float] = None
    max_utilization_pct: Optional[float] = None


# ----------------------------------------------------------- classification
class ObjectiveEvidence(BaseModel):
    source: Literal["explicit", "constraint", "application", "admin", "model"]
    text: str
    weight: float


class Objective(BaseModel):
    objective: str
    label: str
    category: str
    score: float
    explicit: bool
    evidence: List[ObjectiveEvidence] = []


class Conflict(BaseModel):
    type: Literal["TRADE_OFF", "CONTRADICTION", "MIXED"]
    items: List[str]
    message: str


class Priority(BaseModel):
    level: PriorityLevel
    value: int
    rule: str
    rationale: str
    explicit: bool = False


class Classification(BaseModel):
    objectives: List[Objective] = []
    primary_objective: Optional[str] = None
    category: str
    category_name: Optional[str] = None
    secondary_categories: List[str] = []
    confidence: Optional[float] = Field(
        None, description="Share of objective evidence supporting the chosen category (0-1). Null when there is no evidence."
    )
    confidence_method: str = ""
    evidence_basis: Literal["direct", "application_defaults_only", "none", "admin"] = "none"
    conflicts: List[Conflict] = []
    priority: Priority
    source: Literal["parser", "admin"] = "parser"
    overridden_fields: List[str] = []


# --------------------------------------------------------------- validation
class ValidationIssue(BaseModel):
    code: str
    severity: Severity
    category: Literal[
        "MISSING_FIELD", "INVALID_ROUTER", "INVALID_VALUE", "CONTRADICTION", "UNSUPPORTED",
        "AMBIGUOUS", "FEASIBILITY", "ASSUMPTION",
    ]
    field: Optional[str] = None
    message: str
    suggestion: Optional[str] = None


class ValidationCheck(BaseModel):
    name: str
    passed: bool
    detail: str


class ValidationReport(BaseModel):
    status: ValidationStatus
    is_valid: bool
    feasibility: Feasibility
    feasibility_notes: List[str] = []
    issues: List[ValidationIssue] = []
    checks: List[ValidationCheck] = []
    error_count: int = 0
    warning_count: int = 0
    info_count: int = 0


# ----------------------------------------------------------------- analysis
class IntentAnalysis(BaseModel):
    text: str
    entities: Entities
    constraints: List[Constraint] = []
    normalized_constraints: NormalizedConstraints
    unsupported_requests: List[Dict[str, str]] = []
    classification: Classification
    validation: ValidationReport
    summary: str
    parser_version: str
    # Extraction leftovers (unresolved values, unit mismatches, negated phrases) kept for re-validation.
    _extras: Dict[str, Any] = PrivateAttr(default_factory=dict)


class ParseResponse(BaseModel):
    input_text: str
    request_count: int
    requests: List[IntentAnalysis]


# ------------------------------------------------------------- API payloads
class IntentSubmitRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    name: Optional[str] = Field(None, max_length=120)
    submitted_by: Optional[str] = Field(None, max_length=80)

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Intent text must not be blank")
        return v


class IntentParseRequest(BaseModel):
    text: Optional[str] = Field(None, max_length=4000)
    prompt: Optional[str] = Field(None, max_length=4000, description="Alias of text, kept for the old copilot page")

    def resolved_text(self) -> str:
        return (self.text if self.text is not None else self.prompt or "").strip()


class IntentUpdateRequest(BaseModel):
    text: Optional[str] = Field(None, min_length=1, max_length=4000)
    name: Optional[str] = Field(None, max_length=120)


class ConstraintOverride(BaseModel):
    max_latency_ms: Optional[float] = None
    min_bandwidth_mbps: Optional[float] = None
    max_jitter_ms: Optional[float] = None
    max_packet_loss_pct: Optional[float] = None
    max_utilization_pct: Optional[float] = None


class IntentReviewRequest(BaseModel):
    """Administrator corrections. Only fields that are set are applied."""

    source: Optional[str] = None
    destination: Optional[str] = None
    waypoints: Optional[List[str]] = None
    excluded: Optional[List[str]] = None
    application: Optional[str] = None
    objectives: Optional[List[str]] = None
    category: Optional[str] = None
    priority: Optional[PriorityLevel] = None
    constraints: Optional[ConstraintOverride] = Field(
        None, description="Replace these normalised constraints; send null for a field to remove it"
    )
    clear_constraints: List[str] = Field(default_factory=list, description="Normalised constraint keys to remove")
    reviewer: Optional[str] = Field(None, max_length=80)
    notes: Optional[str] = Field(None, max_length=1000)
    approve: bool = Field(False, description="Mark warnings as reviewed so the intent can move to VALIDATED")


class IntentRecord(BaseModel):
    id: str
    batch_id: str
    name: str
    text: str
    status: str
    revision: int
    created_at: str
    updated_at: str
    submitted_by: Optional[str] = None
    analysis: IntentAnalysis
    review: Optional[Dict[str, Any]] = None
    policy_id: Optional[str] = None
    policy_version: Optional[int] = None
    path_computation: Optional[Dict[str, Any]] = None
    deployment: Optional[Dict[str, Any]] = None
    # Fallback order (approved ladder or draft), its live state and any open administrator decision.
    fallback: Optional[Dict[str, Any]] = None
    # Last route policy validation (predefined network policies + the intent's constraints), see
    # policy_validation.py: verdict APPROVED / APPROVED_WITH_WARNINGS / REJECTED with every check.
    policy_validation: Optional[Dict[str, Any]] = None


class IntentSummary(BaseModel):
    id: str
    batch_id: str
    name: str
    text: str
    status: str
    revision: int
    created_at: str
    updated_at: str
    source: Optional[str]
    destination: Optional[str]
    application: Optional[str]
    category: str
    priority: str
    validation_status: str
    feasibility: str
    error_count: int
    warning_count: int
    confidence: Optional[float]
    policy_id: Optional[str]
    policy_version: Optional[int]
    reviewed: bool


class IntentListResponse(BaseModel):
    total: int
    items: List[IntentSummary]


class SubmitResponse(BaseModel):
    batch_id: str
    request_count: int
    intents: List[IntentRecord]
