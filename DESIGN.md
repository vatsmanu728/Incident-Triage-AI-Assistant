# Engineering Design Note: AI Incident Triage Assistant

## 1. Problem Framing
On-call engineers face alert fatigue, fragmented context (runbooks, deploy logs, service health, prior incidents), and high-stakes decisions under time pressure. An AI triage assistant can synthesize context quickly, but **must never** autonomously execute destructive or alert-suppressing actions on high-risk incidents.

## 2. Responsibility Boundaries
- **AI-Assisted (LLM / Demo Classifier)**: Classifies `incident_type`, `urgency`, and `confidence`; extracts `cited_evidence` and `uncertainty_and_missing_info`; drafts an ordered `action_plan`; optionally proposes a `proposed_high_impact_action`.
- **Deterministic Python Safety Gate (`apply_safety_gate`)**: Enforces hard invariants regardless of LLM output:
  - Forces `requires_human_approval = True` if `incident_type` is `security_privacy`, `data_loss_risk`, or `widespread_outage`, OR `urgency` is `CRITICAL`/`HIGH`, OR `confidence == "LOW"`, OR a high-impact action is proposed.
  - Strips `auto_resolve_alert` and `downgrade_alert_severity` on security, data-loss, or outage incidents.
- **Human-Approved**: Any gated tool (`rollback_deployment`, `auto_resolve_alert`, `downgrade_alert_severity`) pauses in `BLOCKED_PENDING_HUMAN_APPROVAL` until an engineer explicitly approves or rejects it.

## 3. Grounding Strategy
All triage calls load `mock_data/` (`runbooks.md`, `service_health.json`, `deployments.json`, `prior_incidents.json`) into context and require exact ID citations (`RB-xx`, `DEP-xxxx`, `INC-xxx`, service names) in `cited_evidence`.

## 4. Auditability & Trade-offs
- Every run writes a timestamped JSON trace to `logs/` containing inputs, retrieved context IDs, raw LLM output, deterministic overrides, safe tool receipts, and human decisions.
- **Trade-off**: Using a single-shot structured-output call + deterministic Python gate keeps latency low and behavior inspectable, at the cost of not supporting multi-turn autonomous investigation loops.
