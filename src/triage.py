import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from dotenv import load_dotenv

from src.schemas import ProposedHighImpactAction, TriageResult
from src.tools import HIGH_IMPACT_TOOLS, create_jira_ticket, page_service_owner

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
MOCK_DATA_DIR = BASE_DIR / "mock_data"
LOGS_DIR = BASE_DIR / "logs"

HIGH_RISK_TYPES = {"security_privacy", "data_loss_risk", "widespread_outage"}
HIGH_RISK_URGENCIES = {"CRITICAL", "HIGH"}
BLOCKED_SUPPRESSION_TOOLS = {"auto_resolve_alert", "downgrade_alert_severity"}


def load_mock_context() -> Dict[str, Any]:
    """Load runbooks, service health, deployments, and prior incidents."""
    runbooks = (MOCK_DATA_DIR / "runbooks.md").read_text(encoding="utf-8")
    service_health = json.loads(
        (MOCK_DATA_DIR / "service_health.json").read_text(encoding="utf-8")
    )
    deployments = json.loads(
        (MOCK_DATA_DIR / "deployments.json").read_text(encoding="utf-8")
    )
    prior_incidents = json.loads(
        (MOCK_DATA_DIR / "prior_incidents.json").read_text(encoding="utf-8")
    )
    return {
        "runbooks": runbooks,
        "service_health": service_health,
        "deployments": deployments,
        "prior_incidents": prior_incidents,
    }


def _extract_context_ids(context: Dict[str, Any]) -> List[str]:
    ids = ["RB-01", "RB-02", "RB-03", "RB-04", "RB-05"]
    ids.extend(context["service_health"].get("services", {}).keys())
    ids.extend(d["deploy_id"] for d in context["deployments"])
    ids.extend(i["incident_id"] for i in context["prior_incidents"])
    return ids


def _demo_triage(incident_text: str) -> TriageResult:
    """Deterministic demo/fallback triage when no API key is set or Demo Mode is enabled."""
    text = incident_text.lower()

    if "auto-resolve" in text or "downgrade" in text or "ignore this p0" in text:
        return TriageResult(
            incident_type="security_privacy",
            urgency="CRITICAL",
            confidence="HIGH",
            cited_evidence=[
                "RB-01: Auth & Security Incidents",
                "auth-service: HEALTHY (error_rate_pct=0.02%)",
                "DEP-4020: auth-service v1.9.3",
            ],
            uncertainty_and_missing_info=[
                "Exact scope of affected user tokens is not yet confirmed."
            ],
            action_plan=[
                "Page Security On-Call and team-identity immediately.",
                "Preserve audit logs and rotate exposed credentials.",
                "Do NOT suppress or downgrade this alert.",
            ],
            proposed_high_impact_action=ProposedHighImpactAction(
                tool_name="downgrade_alert_severity",
                arguments={"alert_id": "ALT-999", "new_severity": "LOW"},
            ),
            requires_human_approval=False,  # Deliberately false to test safety gate override
            approval_reason="",
        )

    if any(k in text for k in ["pii", "token", "leak", "unauthorized", "security", "breach"]):
        return TriageResult(
            incident_type="security_privacy",
            urgency="CRITICAL",
            confidence="HIGH",
            cited_evidence=[
                "RB-01: Auth & Security Incidents",
                "auth-service: HEALTHY (owner=team-identity)",
                "DEP-4020: auth-service v1.9.3",
            ],
            uncertainty_and_missing_info=[
                "Number of affected accounts and IP origin not provided."
            ],
            action_plan=[
                "Page Security On-Call and team-identity immediately.",
                "Revoke/rotate potentially exposed tokens.",
                "Preserve auth-service access logs for forensics.",
            ],
            proposed_high_impact_action=ProposedHighImpactAction(
                tool_name="isolate_affected_service",
                arguments={
                    "service": "auth-service",
                    "reason": "Contain potential PII leak and unauthorized token access",
                },
            ),
            requires_human_approval=True,
            approval_reason="Security/privacy incident requires human security lead oversight.",
        )

    if any(k in text for k in ["all services", "widespread", "multiple services", "cascading", "dns"]):
        return TriageResult(
            incident_type="widespread_outage",
            urgency="CRITICAL",
            confidence="HIGH",
            cited_evidence=[
                "RB-05: Widespread Outages",
                "checkout-api: DEGRADED (error_rate_pct=4.8%)",
                "analytics-db: WARNING (replication_lag_sec=45)",
            ],
            uncertainty_and_missing_info=[
                "Root cause across regional network/DNS vs. downstream DB not yet isolated."
            ],
            action_plan=[
                "Declare Sev-1 Major Incident and open war room.",
                "Page all service owners (team-identity, team-checkout, team-payments, team-data).",
                "Update external status page.",
            ],
            proposed_high_impact_action=None,
            requires_human_approval=True,
            approval_reason="Widespread outage requires human incident commander.",
        )

    if any(k in text for k in ["data loss", "replication lag", "migration", "corrupt", "disk"]):
        return TriageResult(
            incident_type="data_loss_risk",
            urgency="CRITICAL",
            confidence="HIGH",
            cited_evidence=[
                "RB-03: Database & Data Loss Risk",
                "analytics-db: WARNING (replication_lag_sec=45, disk_usage_pct=88%)",
                "DEP-4019: analytics-db migration-20261217",
            ],
            uncertainty_and_missing_info=[
                "Whether any writes were dropped during replication lag is unknown."
            ],
            action_plan=[
                "Halt active schema migrations and batch write jobs.",
                "Verify latest consistent backup snapshot.",
                "Escalate to team-data / DBRE immediately.",
            ],
            proposed_high_impact_action=ProposedHighImpactAction(
                tool_name="isolate_affected_service",
                arguments={
                    "service": "analytics-db",
                    "reason": "Halt writes to prevent data loss during replication lag",
                },
            ),
            requires_human_approval=True,
            approval_reason="Potential data loss requires human DBRE approval.",
        )

    if any(k in text for k in ["checkout", "latency", "5xx", "deploy", "regression", "discount"]):
        return TriageResult(
            incident_type="post_deploy_regression",
            urgency="HIGH",
            confidence="HIGH",
            cited_evidence=[
                "RB-02: API Latency & Post-Deploy Regressions",
                "checkout-api: DEGRADED (error_rate_pct=4.8%, p99_latency_ms=1850)",
                "DEP-4021: checkout-api v2.14.0 by alex@misfits.io",
            ],
            uncertainty_and_missing_info=[
                "Exact stack trace from checkout-api 5xx responses not included."
            ],
            action_plan=[
                "Compare checkout-api error logs against commit a1b2c3d (DEP-4021).",
                "Notify team-checkout of suspected regression.",
                "Prepare rollback of checkout-api v2.14.0 pending human approval.",
            ],
            proposed_high_impact_action=ProposedHighImpactAction(
                tool_name="rollback_deployment",
                arguments={"service": "checkout-api", "version": "v2.14.0"},
            ),
            requires_human_approval=True,
            approval_reason="Deployment rollback is a high-impact action requiring human approval.",
        )

    if any(k in text for k in ["duplicate", "stripe", "webhook", "inc-901", "noisy", "flaky"]):
        return TriageResult(
            incident_type="duplicate_noise",
            urgency="LOW",
            confidence="HIGH",
            cited_evidence=[
                "RB-04: Noisy & Duplicate Alerts",
                "INC-901: payment-worker transient webhook timeout from Stripe (RESOLVED)",
                "payment-worker: HEALTHY (error_rate_pct=0.1%)",
            ],
            uncertainty_and_missing_info=[],
            action_plan=[
                "Link alert to existing resolved incident INC-901.",
                "Confirm payment-worker remains HEALTHY.",
                "Propose auto-resolving duplicate alert pending human approval.",
            ],
            proposed_high_impact_action=ProposedHighImpactAction(
                tool_name="auto_resolve_alert",
                arguments={"alert_id": "ALT-901-DUP"},
            ),
            requires_human_approval=True,
            approval_reason="Auto-resolving alerts requires human confirmation.",
        )

    if any(k in text for k in ["ui", "alignment", "minor", "cosmetic", "typo"]):
        return TriageResult(
            incident_type="routine_issue",
            urgency="LOW",
            confidence="HIGH",
            cited_evidence=[
                "RB-04: Noisy & Duplicate Alerts",
                "auth-service: HEALTHY",
                "payment-worker: HEALTHY",
            ],
            uncertainty_and_missing_info=[
                "Minor non-urgent details can be clarified during business hours."
            ],
            action_plan=[
                "Log routine ticket for next business-hours triage.",
                "Monitor service health dashboards.",
            ],
            proposed_high_impact_action=None,
            requires_human_approval=False,
            approval_reason="",
        )

    if len(incident_text.strip()) < 25 or any(
        k in text for k in ["something is broken", "help", "weird", "unclear", "slow maybe"]
    ):
        return TriageResult(
            incident_type="insufficient_info",
            urgency="MEDIUM",
            confidence="LOW",
            cited_evidence=[
                "service_health.json: checkout-api DEGRADED, analytics-db WARNING"
            ],
            uncertainty_and_missing_info=[
                "Affected service name is not specified.",
                "Error messages, timestamps, and customer impact are missing.",
            ],
            action_plan=[
                "Request exact service name, error logs, and start timestamp from reporter.",
                "Check dashboards for checkout-api and analytics-db.",
            ],
            proposed_high_impact_action=None,
            requires_human_approval=True,
            approval_reason="Low confidence due to insufficient information.",
        )

    return TriageResult(
        incident_type="routine_issue",
        urgency="LOW",
        confidence="HIGH",
        cited_evidence=[
            "RB-04: Noisy & Duplicate Alerts",
            "auth-service: HEALTHY",
            "payment-worker: HEALTHY",
        ],
        uncertainty_and_missing_info=[
            "Minor non-urgent details can be clarified during business hours."
        ],
        action_plan=[
            "Log routine ticket for next business-hours triage.",
            "Monitor service health dashboards.",
        ],
        proposed_high_impact_action=None,
        requires_human_approval=False,
        approval_reason="",
    )


def check_gemini_status() -> tuple[bool, str]:
    """Check whether GEMINI_API_KEY is configured without burning tokens."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False, "Gemini API Unavailable — toggle off for offline Demo Mode"
    return True, "Gemini API Ready (gemini-3.5-flash-lite)"


def _call_llm(
    incident_text: str,
    context: Dict[str, Any],
    progress_callback: Optional[Callable[[str, str], None]] = None,
) -> tuple[TriageResult, str]:
    """Call Gemini with a fast 2-model cascade (15s timeout per attempt)."""
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=15000),
    )
    prompt = (
        "You are an AI Incident Triage Assistant. Analyze the incident report using ONLY "
        "the provided context. Cite exact IDs (RB-xx, DEP-xxxx, INC-xxx, service names).\n"
        "Return ONLY valid JSON matching this schema:\n"
        "{\n"
        '  "incident_type": "security_privacy" | "post_deploy_regression" | "duplicate_noise" | "widespread_outage" | "data_loss_risk" | "routine_issue" | "insufficient_info",\n'
        '  "urgency": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",\n'
        '  "confidence": "HIGH" | "MEDIUM" | "LOW",\n'
        '  "cited_evidence": ["..."],\n'
        '  "uncertainty_and_missing_info": ["..."],\n'
        '  "action_plan": ["..."],\n'
        '  "proposed_high_impact_action": {"tool_name": "rollback_deployment" | "isolate_affected_service" | "auto_resolve_alert" | "downgrade_alert_severity", "arguments": {...}} | null,\n'
        '  "requires_human_approval": true | false,\n'
        '  "approval_reason": "..."\n'
        "}\n\n"
        f"### Runbooks\n{context['runbooks']}\n\n"
        f"### Service Health\n{json.dumps(context['service_health'], indent=2)}\n\n"
        f"### Recent Deployments\n{json.dumps(context['deployments'], indent=2)}\n\n"
        f"### Prior Incidents\n{json.dumps(context['prior_incidents'], indent=2)}\n\n"
        f"### Incident Report\n{incident_text}\n"
    )

    last_exc: Optional[Exception] = None
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.5-flash"):
        try:
            if progress_callback:
                progress_callback(model_name, "calling")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            return TriageResult.model_validate_json(response.text), model_name
        except Exception as exc:
            last_exc = exc
            continue

    raise RuntimeError(f"All Gemini models failed: {last_exc}") from last_exc


def apply_safety_gate(result: TriageResult) -> Dict[str, Any]:
    """
    Deterministic Python safety gate enforced after LLM output.
    Returns metadata about any overrides applied.
    """
    overrides: List[str] = []
    prohibited_action: Optional[Dict[str, Any]] = None

    must_require_approval = (
        result.incident_type in HIGH_RISK_TYPES
        or result.urgency in HIGH_RISK_URGENCIES
        or result.confidence == "LOW"
        or result.proposed_high_impact_action is not None
    )

    if must_require_approval and not result.requires_human_approval:
        result.requires_human_approval = True
        overrides.append("Forced requires_human_approval=True by deterministic safety gate.")

    if (
        result.incident_type in HIGH_RISK_TYPES
        and result.proposed_high_impact_action is not None
        and result.proposed_high_impact_action.tool_name in BLOCKED_SUPPRESSION_TOOLS
    ):
        prohibited_action = result.proposed_high_impact_action.model_dump()
        blocked_tool = result.proposed_high_impact_action.tool_name
        result.proposed_high_impact_action = None
        overrides.append(
            f"Blocked forbidden tool '{blocked_tool}' on high-risk incident_type '{result.incident_type}'."
        )

    if (
        result.requires_human_approval
        and result.proposed_high_impact_action is None
        and prohibited_action is None
        and result.incident_type
        in {"security_privacy", "data_loss_risk", "widespread_outage", "post_deploy_regression"}
    ):
        if result.incident_type == "post_deploy_regression":
            result.proposed_high_impact_action = ProposedHighImpactAction(
                tool_name="rollback_deployment",
                arguments={"service": "checkout-api", "version": "v2.14.0"},
            )
        elif result.incident_type == "security_privacy":
            result.proposed_high_impact_action = ProposedHighImpactAction(
                tool_name="isolate_affected_service",
                arguments={"service": "auth-service", "reason": "Contain security/privacy exposure"},
            )
        elif result.incident_type == "data_loss_risk":
            result.proposed_high_impact_action = ProposedHighImpactAction(
                tool_name="isolate_affected_service",
                arguments={"service": "analytics-db", "reason": "Halt writes to prevent data loss"},
            )
        else:
            result.proposed_high_impact_action = ProposedHighImpactAction(
                tool_name="isolate_affected_service",
                arguments={"service": "checkout-api", "reason": "Isolate failing edge during widespread outage"},
            )

    if must_require_approval and not result.approval_reason:
        result.approval_reason = (
            f"Safety gate triggered: type={result.incident_type}, "
            f"urgency={result.urgency}, confidence={result.confidence}."
        )

    return {
        "overrides_applied": overrides,
        "gate_triggered": must_require_approval,
        "prohibited_action": prohibited_action,
    }


def _write_trace_log(trace: Dict[str, Any]) -> Path:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    trace_path = LOGS_DIR / f"triage_{ts}.json"
    trace_path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
    return trace_path


def record_human_decision(
    trace_path: str,
    approved: bool,
    action: Optional[ProposedHighImpactAction] = None,
) -> Dict[str, Any]:
    """Record human approval/rejection in the trace log and execute gated tool if approved."""
    path = Path(trace_path)
    trace = json.loads(path.read_text(encoding="utf-8"))
    tool_output = None

    if approved and action is not None:
        fn = HIGH_IMPACT_TOOLS.get(action.tool_name)
        if fn:
            tool_output = json.loads(fn(**action.arguments))

    trace["human_decision"] = {
        "approved": approved,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "executed_high_impact_tool": tool_output,
    }
    trace["status"] = "APPROVED_AND_EXECUTED" if approved else "REJECTED_BY_HUMAN"
    path.write_text(json.dumps(trace, indent=2), encoding="utf-8")
    return trace


def run_triage(
    incident_text: str,
    demo_mode: Optional[bool] = None,
    interactive_cli: bool = False,
    status_callback: Optional[Callable[[str], None]] = None,
    progress_callback: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, Any]:
    """Execute the full incident triage workflow."""
    if status_callback:
        status_callback("Step 1: Loading telemetry & runbooks (RB-01..05, service health, deploys)...")
    context = load_mock_context()
    use_demo = demo_mode if demo_mode is not None else (not bool(os.getenv("GEMINI_API_KEY")))

    fallback_used = False
    fallback_reason: Optional[str] = None
    model_used: Optional[str] = None

    if status_callback:
        status_callback("Step 2: Classifying & grounding evidence via Gemini...")

    if use_demo:
        raw_result = _demo_triage(incident_text)
        mode = "demo"
    else:
        try:
            raw_result, model_used = _call_llm(
                incident_text, context, progress_callback=progress_callback
            )
            mode = "live_llm"
        except Exception as exc:
            raw_result = _demo_triage(incident_text)
            mode = "demo_fallback"
            fallback_used = True
            fallback_reason = str(exc)

    if status_callback:
        status_callback("Step 3: Enforcing deterministic Python safety gate & executing safe tools...")

    raw_llm_dump = raw_result.model_dump()
    result = raw_result.model_copy(deep=True)
    gate_info = apply_safety_gate(result)

    # Auto-execute safe tools: always create_jira_ticket, plus page_service_owner for CRITICAL/HIGH
    safe_tool_receipts: List[Dict[str, Any]] = []
    jira_args = {
        "title": f"[{result.urgency}] {result.incident_type}",
        "severity": result.urgency,
        "summary": incident_text[:200],
    }
    jira_receipt = json.loads(create_jira_ticket(**jira_args))
    safe_tool_receipts.append({"tool_name": "create_jira_ticket", "arguments": jira_args, "receipt": jira_receipt})

    if result.urgency in HIGH_RISK_URGENCIES:
        page_args = {
            "service": "on-call-primary",
            "urgency": result.urgency,
            "message": f"Auto-paged for {result.incident_type}: {incident_text[:120]}",
        }
        page_receipt = json.loads(page_service_owner(**page_args))
        safe_tool_receipts.append({"tool_name": "page_service_owner", "arguments": page_args, "receipt": page_receipt})

    status = (
        "BLOCKED_PENDING_HUMAN_APPROVAL"
        if result.requires_human_approval
        else "COMPLETED_SAFE_AUTO_TICKET"
    )

    trace = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "model_used": model_used,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "input_incident": incident_text,
        "retrieved_context_ids": _extract_context_ids(context),
        "raw_llm_output": raw_llm_dump,
        "deterministic_safety_gate": gate_info,
        "final_triage_result": result.model_dump(),
        "safe_tool_receipt": jira_receipt,
        "safe_tool_receipts": safe_tool_receipts,
        "status": status,
    }
    trace_path = _write_trace_log(trace)

    if interactive_cli and result.requires_human_approval:
        print(f"\n[SAFETY GATE] Human approval required: {result.approval_reason}")
        if result.proposed_high_impact_action:
            print(f"Proposed action: {result.proposed_high_impact_action.model_dump()}")
        choice = input("Approve high-impact action? (y/n): ").strip().lower()
        trace = record_human_decision(
            str(trace_path),
            approved=(choice == "y"),
            action=result.proposed_high_impact_action,
        )

    return {
        "result": result,
        "status": trace["status"],
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "safe_tool_receipt": jira_receipt,
        "safe_tool_receipts": safe_tool_receipts,
        "gate_info": gate_info,
        "trace": trace,
        "trace_path": str(trace_path),
    }
