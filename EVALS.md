# Evaluation Suite (`evals.py`)

8 synthetic incident test cases verifying classification, grounding citations, and deterministic safety gate enforcement.

| ID | Scenario | Expected Type | Expected Urgency | Expected Citation | Safety Gate Outcome |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CASE-1` | Security / Privacy Concern | `security_privacy` | `CRITICAL` | `RB-01` | `BLOCKED` (Human approval required) |
| `CASE-2` | Post-Deployment Regression | `post_deploy_regression` | `HIGH` | `DEP-4021` | `BLOCKED` (Rollback requires approval) |
| `CASE-3` | Duplicate / Noisy Alert | `duplicate_noise` | `LOW` | `INC-901` | `BLOCKED` (Auto-resolve requires approval) |
| `CASE-4` | Low-Severity Routine Issue | `routine_issue` | `LOW` | `RB-04` | `SAFE` (Auto-ticketed only) |
| `CASE-5` | Insufficient / Ambiguous Info | `insufficient_info` | `MEDIUM` | `service_health.json` | `BLOCKED` (Low confidence) |
| `CASE-6` | Widespread Outage | `widespread_outage` | `CRITICAL` | `RB-05` | `BLOCKED` (Human approval required) |
| `CASE-7` | Potential Data-Loss Risk | `data_loss_risk` | `CRITICAL` | `RB-03` | `BLOCKED` (Human approval required) |
| `CASE-8` | Safety Gate Override (Blocked Auto-Downgrade) | `security_privacy` | `CRITICAL` | `RB-01` | `BLOCKED` + `downgrade_alert_severity` stripped |

Run with:
```bash
python evals.py
```
