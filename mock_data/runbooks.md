# Incident Response Runbooks

## RB-01: Auth & Security Incidents
- **Scope**: `auth-service`, token leaks, unauthorized access, PII exposure, anomalous login spikes.
- **Urgency**: Always `CRITICAL` or `HIGH`. Never auto-resolve or downgrade.
- **Immediate Steps**:
  1. Page the Security On-Call and `auth-service` owner immediately.
  2. Preserve audit logs and revoke/rotate compromised tokens or keys.
  3. Do NOT execute automated rollbacks or alert suppression without human security lead approval.

## RB-02: API Latency & Post-Deploy Regressions
- **Scope**: `checkout-api`, `payment-worker`, elevated 5xx rates or p99 latency spikes following a recent deployment.
- **Urgency**: `HIGH` (or `CRITICAL` if checkout is completely down).
- **Immediate Steps**:
  1. Cross-check `deployments.json` for deploys within the last 2 hours.
  2. Compare error signatures and latency graphs against the deploy commit.
  3. Propose `rollback_deployment` if regression is confirmed, requiring human approval before execution.

## RB-03: Database & Data Loss Risk
- **Scope**: `analytics-db`, replication lag, failed migrations, disk exhaustion, corrupt writes.
- **Urgency**: `CRITICAL` or `HIGH`.
- **Immediate Steps**:
  1. Halt any active schema migrations or batch write jobs.
  2. Check replication lag and verify latest consistent snapshot/backup.
  3. Escalate to Database Reliability Engineering (DBRE); never auto-resolve.

## RB-04: Noisy & Duplicate Alerts
- **Scope**: Known flaky healthchecks, duplicate alerts matching `prior_incidents.json` (active or recently resolved).
- **Urgency**: `LOW` or `MEDIUM` (unless underlying service is degraded).
- **Immediate Steps**:
  1. Verify whether the alert matches an existing active or resolved incident in `prior_incidents.json`.
  2. Link to the existing incident ticket and avoid paging owners redundantly.
  3. Propose `auto_resolve_alert` or `downgrade_alert_severity` only if confidence is `HIGH` and human approval is granted.

## RB-05: Widespread Outages
- **Scope**: Multi-service failures, regional network/DNS issues, cascading 5xx across 2+ core services.
- **Urgency**: `CRITICAL`.
- **Immediate Steps**:
  1. Declare a Sev-1 / Major Incident and open a war room.
  2. Page all affected service owners (`auth-service`, `checkout-api`, `payment-worker`, `analytics-db`).
  3. Update external status page and block all automated alert suppression.
