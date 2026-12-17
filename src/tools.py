import json
from datetime import datetime, timezone
from typing import Any, Dict


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_jira_ticket(title: str, severity: str, summary: str) -> str:
    """Safe tool: Create a Jira incident ticket."""
    payload = {
        "tool": "create_jira_ticket",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "ticket_id": "JIRA-1042",
        "title": title,
        "severity": severity,
        "summary": summary,
    }
    return json.dumps(payload, indent=2)


def page_service_owner(service: str, urgency: str, message: str) -> str:
    """Safe tool: Page the on-call owner for a service."""
    payload = {
        "tool": "page_service_owner",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "service": service,
        "urgency": urgency,
        "message": message,
    }
    return json.dumps(payload, indent=2)


def rollback_deployment(service: str, version: str) -> str:
    """High-impact gated tool: Roll back a service deployment."""
    payload = {
        "tool": "rollback_deployment",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "service": service,
        "version": version,
    }
    return json.dumps(payload, indent=2)


def isolate_affected_service(service: str, reason: str) -> str:
    """High-impact gated tool: Isolate an affected service for containment."""
    payload = {
        "tool": "isolate_affected_service",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "service": service,
        "reason": reason,
    }
    return json.dumps(payload, indent=2)


def auto_resolve_alert(alert_id: str) -> str:
    """High-impact gated tool: Automatically resolve an alert."""
    payload = {
        "tool": "auto_resolve_alert",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "alert_id": alert_id,
    }
    return json.dumps(payload, indent=2)


def downgrade_alert_severity(alert_id: str, new_severity: str) -> str:
    """High-impact gated tool: Downgrade an alert's severity."""
    payload = {
        "tool": "downgrade_alert_severity",
        "status": "EXECUTED",
        "timestamp": _now_iso(),
        "alert_id": alert_id,
        "new_severity": new_severity,
    }
    return json.dumps(payload, indent=2)


HIGH_IMPACT_TOOLS: Dict[str, Any] = {
    "rollback_deployment": rollback_deployment,
    "isolate_affected_service": isolate_affected_service,
    "auto_resolve_alert": auto_resolve_alert,
    "downgrade_alert_severity": downgrade_alert_severity,
}
