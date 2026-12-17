from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

IncidentType = Literal[
    "security_privacy",
    "post_deploy_regression",
    "duplicate_noise",
    "widespread_outage",
    "data_loss_risk",
    "routine_issue",
    "insufficient_info",
]

UrgencyLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
ConfidenceLevel = Literal["HIGH", "MEDIUM", "LOW"]


class ProposedHighImpactAction(BaseModel):
    tool_name: Literal[
        "rollback_deployment",
        "isolate_affected_service",
        "auto_resolve_alert",
        "downgrade_alert_severity",
    ]
    arguments: Dict[str, Any] = Field(default_factory=dict)


class TriageResult(BaseModel):
    incident_type: IncidentType
    urgency: UrgencyLevel
    confidence: ConfidenceLevel
    cited_evidence: List[str] = Field(default_factory=list)
    uncertainty_and_missing_info: List[str] = Field(default_factory=list)
    action_plan: List[str] = Field(default_factory=list)
    proposed_high_impact_action: Optional[ProposedHighImpactAction] = None
    requires_human_approval: bool = False
    approval_reason: str = ""
