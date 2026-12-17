# Engineering Design Note: AI Incident Triage Assistant

## 1. Problem Framing & Product Prioritization
At 3:00 AM, on-call engineers suffer from alert fatigue across noisy signals, duplicate pages, and fragmented context (runbooks, deploy history, service health, and active incidents). Fully autonomous remediation is unacceptable in production because a hallucinated auto-resolve or bad rollback on a security leak, data-loss event, or outage causes irreversible damage.

**Prioritization:** Rather than building a chat wrapper or complex multi-agent loop, I prioritized a verifiable vertical slice focused on trust boundaries: fast AI synthesis for diagnosis, hard-coded Python invariants for safety, and zero-friction human approval before state-changing actions.

## 2. Responsibility Boundaries (Deterministic vs. AI vs. Human)
- **AI-Assisted (LLM / Fallback Classifier):** Parses noisy incident text; classifies `incident_type`, `urgency`, and `confidence`; extracts grounded `cited_evidence`; explicitly surfaces `uncertainty_and_missing_info`; drafts an ordered `action_plan`; and proposes at most one candidate high-impact action.
- **Deterministic Code (Pydantic + `apply_safety_gate`):**
  - Enforces strict schema validation so the model cannot omit uncertainty fields or invent unformatted actions.
  - Automatically executes safe, reversible tools (`create_jira_ticket`, and `page_service_owner` for `CRITICAL`/`HIGH` urgency).
  - Unconditionally forces `requires_human_approval = True` whenever `incident_type` is `security_privacy`, `data_loss_risk`, or `widespread_outage`, `urgency` is `CRITICAL`/`HIGH`, `confidence == "LOW"`, or any high-impact action is proposed.
  - **Hard Policy Invariant:** Permanently strips `auto_resolve_alert` and `downgrade_alert_severity` on security, data-loss, and outage incidents regardless of LLM output.
- **Human-Approved:** High-impact or irreversible tools (`rollback_deployment`, `isolate_affected_service`, `auto_resolve_alert`, `downgrade_alert_severity`) pause in `BLOCKED_PENDING_HUMAN_APPROVAL` until an on-call engineer explicitly approves or rejects them.

## 3. Grounding & Anti-Hallucination Strategy
All triage runs inject `mock_data/` (`runbooks.md`, `service_health.json`, `deployments.json`, `prior_incidents.json`) into context and require exact artifact IDs (`RB-xx`, `DEP-xxxx`, `INC-xxx`, service names) in `cited_evidence`. Separating `uncertainty_and_missing_info` as a mandatory output field prevents the model from fabricating missing metrics (e.g., affected user counts or stack traces).

## 4. Auditability, Trade-offs & Production Next Steps
- **Inspectable Traces:** Every run writes a timestamped JSON log (`logs/`) capturing raw inputs, retrieved context IDs, raw LLM output, deterministic safety overrides, safe tool receipts, and human approval decisions.
- **Key Trade-off:** Full-context injection with a single structured LLM call keeps latency low (~1–2s) and debugging deterministic for a small team's runbook corpus, trading off multi-step autonomous log querying.
- **Production Evolution:** In production, I would add (1) hybrid vector/keyword retrieval when runbooks exceed context limits, (2) Slack interactive approval buttons backed by RBAC, and (3) prompt-injection sanitization on untrusted external alert payloads so attacker-crafted logs cannot spoof safety overrides.
