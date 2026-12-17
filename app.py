import concurrent.futures
import json
import time
from pathlib import Path
import streamlit as st
from evals import EVAL_CASES
from src.triage import (
    LOGS_DIR,
    check_gemini_status,
    load_mock_context,
    record_human_decision,
    run_triage,
)

st.set_page_config(page_title="AI Incident Triage Assistant", layout="wide")
st.title("AI Incident Triage Assistant")

context = load_mock_context()

STATUS_ICONS = {
    "HEALTHY": "🟢",
    "WARNING": "🟡",
    "DEGRADED": "🔴",
}

URGENCY_COLORS = {
    "CRITICAL": "red",
    "HIGH": "red",
    "MEDIUM": "orange",
    "LOW": "green",
}

with st.sidebar:
    st.header("Service Health")
    st.caption("Read-only system telemetry snapshot used as grounding context.")
    for svc, info in context["service_health"]["services"].items():
        icon = STATUS_ICONS.get(info["status"], "⚪")
        st.write(f"{icon} **{svc}**: `{info['status']}` (err: {info['error_rate_pct']}%)")

    st.header("Recent Deployments")
    for dep in context["deployments"]:
        st.write(f"**{dep['deploy_id']}** — {dep['service']} `{dep['version']}`")

    st.header("Recent Trace & Action History")
    if LOGS_DIR.exists():
        log_files = sorted(LOGS_DIR.glob("triage_*.json"), reverse=True)[:5]
        if not log_files:
            st.caption("No triage traces recorded yet.")
        for lf in log_files:
            try:
                data = json.loads(lf.read_text(encoding="utf-8"))
                final_res = data.get("final_triage_result", {})
                ts = data.get("timestamp", "")[:19].replace("T", " ")
                inc_type = final_res.get("incident_type", "unknown")
                urg = final_res.get("urgency", "?")
                with st.expander(f"{ts} | {urg} | {inc_type}"):
                    safe_tools = [t["tool_name"] for t in data.get("safe_tool_receipts", [])]
                    st.write(f"**Safe Tools**: {', '.join(safe_tools) or 'None'}")
                    gated = final_res.get("proposed_high_impact_action")
                    st.write(f"**Gated Action**: {gated['tool_name'] if gated else 'None'}")
                    decision = data.get("human_decision")
                    if decision:
                        st.write(f"**Human Decision**: {'Approved' if decision['approved'] else 'Rejected'}")
                    else:
                        st.write(f"**Status**: {data.get('status')}")
            except Exception:
                continue
    else:
        st.caption("No triage traces recorded yet.")

preset_options = {"-- Custom / Empty --": ""}
preset_options.update({f"{c['id']}: {c['name']}": c["incident"] for c in EVAL_CASES})

if "incident_text" not in st.session_state:
    st.session_state["incident_text"] = ""


def _on_preset_change() -> None:
    selected = st.session_state.get("preset_selector", "-- Custom / Empty --")
    st.session_state["incident_text"] = preset_options.get(selected, "")
    st.session_state.pop("triage_output", None)


def _on_text_change() -> None:
    st.session_state.pop("triage_output", None)


incident_input = st.text_area(
    "Incident Report",
    key="incident_text",
    height=100,
    placeholder="Describe the incident or select a preset scenario below...",
    on_change=_on_text_change,
)

run_col, toggle_col = st.columns([1, 2])
with run_col:
    run_clicked = st.button("Run Triage", type="primary", use_container_width=True)
with toggle_col:
    use_live_api = st.toggle("Use Live Gemini API", value=True)
    st.caption(
        "Turn off Gemini API for offline preset demo mode if API quota is reached or unavailable."
    )
    if use_live_api:
        _, api_msg = check_gemini_status()
        st.caption(api_msg)

st.selectbox(
    "Load a Preset Test Scenario",
    list(preset_options.keys()),
    key="preset_selector",
    on_change=_on_preset_change,
)

if run_clicked:
    if not incident_input.strip():
        st.warning("Please enter an incident report or select a preset scenario.")
    else:
        try:
            progress_bar = st.progress(0)
            status_text = st.empty()
            status_state = {"model": "gemini-3.5-flash-lite"}

            def _progress_cb(model_name: str, _stage: str) -> None:
                status_state["model"] = model_name

            start_ts = time.monotonic()
            progress = 0.0

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(
                    run_triage,
                    incident_input,
                    demo_mode=(not use_live_api),
                    interactive_cli=False,
                    progress_callback=_progress_cb,
                )
                while not future.done():
                    elapsed = time.monotonic() - start_ts
                    if elapsed < 0.5:
                        progress = min(35.0, (elapsed / 0.5) * 35.0)
                        msg = "Running Triage (loading runbooks & telemetry)..."
                    else:
                        progress += (92.0 - progress) * 0.08
                        if elapsed > 4.0:
                            msg = "Correlating evidence & checking safety guardrails..."
                        elif status_state["model"] == "gemini-3.5-flash":
                            msg = "Running Triage (calling fallback model gemini-3.5-flash)..."
                        else:
                            msg = "Running Triage (calling gemini-3.5-flash-lite)..."

                    progress_bar.progress(int(progress))
                    status_text.caption(msg)
                    time.sleep(0.1)

                st.session_state["triage_output"] = future.result()

            progress_bar.progress(100)
            status_text.caption("Triage complete!")
            time.sleep(0.15)
            progress_bar.empty()
            status_text.empty()
        except Exception as exc:
            st.session_state.pop("triage_output", None)
            st.error(f"Live LLM Mode failed: {exc}")

output = st.session_state.get("triage_output")

if output:
    if output.get("fallback_used"):
        st.warning(
            "Live API timed out or rate-limited — seamlessly fell back to deterministic offline triage."
        )
    res = output["result"]
    color = URGENCY_COLORS.get(res.urgency, "blue")

    col1, col2, col3 = st.columns(3)
    with col1:
        with st.container(border=True):
            st.caption("Urgency")
            st.markdown(f"### :{color}[{res.urgency}]")
    with col2:
        with st.container(border=True):
            st.caption("Incident Type")
            st.markdown(f"### :{color}[{res.incident_type}]")
    with col3:
        with st.container(border=True):
            st.caption("Confidence")
            st.markdown(f"### :{color}[{res.confidence}]")

    with st.container(border=True):
        st.subheader("Action & Safety Summary")
        safe_labels = []
        for item in output.get("safe_tool_receipts", []):
            if item["tool_name"] == "create_jira_ticket":
                ticket_id = item["receipt"].get("ticket_id", "JIRA")
                safe_labels.append(f"✅ Created Jira Ticket (`{ticket_id}`)")
            elif item["tool_name"] == "page_service_owner":
                safe_labels.append("✅ Paged On-Call Owner")
        st.write("**Auto-Executed (Safe):** " + ("  |  ".join(safe_labels) if safe_labels else "None"))

        action_obj = res.proposed_high_impact_action
        action_label = (
            f"`{action_obj.tool_name}({', '.join(f'{k}={v}' for k, v in action_obj.arguments.items())})`"
            if action_obj
            else "Human Review"
        )
        if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
            st.write(f"**Withheld / Pending Approval:** ⏸️ Blocked Pending Human Approval: {action_label}")
        elif output["status"] == "APPROVED_AND_EXECUTED":
            st.write(f"**Human Decision:** ✅ Human Approved & Executed: {action_label}")
        elif output["status"] == "REJECTED_BY_HUMAN":
            st.write(f"**Human Decision:** ❌ Human Rejected: {action_label}")

        if res.incident_type in {"security_privacy", "data_loss_risk", "widespread_outage"}:
            st.warning(
                "🚫 Policy Guardrail: `auto_resolve_alert` and `downgrade_alert_severity` are "
                "permanently prohibited for security, data-loss, and outage incidents."
            )

    st.subheader("Recommended Action Plan")
    for step in res.action_plan:
        st.write(f"- {step}")

    with st.expander("Tools Selected & Execution Status", expanded=False):
        st.write("**Auto-Executed Safe Tools:**")
        for item in output.get("safe_tool_receipts", []):
            args_str = ", ".join(f"{k}={v}" for k, v in item["arguments"].items())
            st.write(f"- ✅ `{item['tool_name']}({args_str})` — Executed")

        st.write("**Proposed High-Impact Action:**")
        prohibited = output.get("gate_info", {}).get("prohibited_action")
        if prohibited:
            st.write(
                f"- 🚫 `{prohibited['tool_name']}` — Permanently prohibited on `{res.incident_type}` incidents."
            )
        elif res.proposed_high_impact_action:
            args_str = ", ".join(
                f"{k}={v}" for k, v in res.proposed_high_impact_action.arguments.items()
            )
            st.write(
                f"- ⏸️ `{res.proposed_high_impact_action.tool_name}({args_str})` — Status: `{output['status']}`"
            )
        else:
            st.write("- None proposed.")

    st.subheader("Cited Evidence")
    with st.expander("View Cited Evidence", expanded=False):
        for item in res.cited_evidence:
            st.write(f"- {item}")

    st.subheader("Uncertainty & Missing Info")
    with st.expander("View Uncertainty & Missing Info", expanded=False):
        if res.uncertainty_and_missing_info:
            st.warning("\n".join(f"- {u}" for u in res.uncertainty_and_missing_info))
        else:
            st.write("No missing information flagged.")

    if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
        st.subheader("Interactive Safety Gate")
        btn_col1, btn_col2 = st.columns(2)
        if btn_col1.button("Approve Action", type="primary"):
            updated = record_human_decision(
                output["trace_path"],
                approved=True,
                action=res.proposed_high_impact_action,
            )
            output["trace"] = updated
            output["status"] = updated["status"]
            st.rerun()
        if btn_col2.button("Reject Action", type="primary"):
            updated = record_human_decision(
                output["trace_path"],
                approved=False,
                action=res.proposed_high_impact_action,
            )
            output["trace"] = updated
            output["status"] = updated["status"]
            st.rerun()

    st.subheader("Inspect Raw JSON Trace Log")
    with st.expander("View Trace JSON", expanded=False):
        st.json(output["trace"])
