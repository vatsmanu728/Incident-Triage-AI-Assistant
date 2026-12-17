import streamlit as st
from evals import EVAL_CASES
from src.triage import check_gemini_status, load_mock_context, record_human_decision, run_triage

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
    st.header("Mode")
    demo_mode = st.toggle("Demo Mode (No API Key Needed)", value=True)
    if not demo_mode:
        api_ok, api_msg = check_gemini_status()
        if api_ok:
            st.success(api_msg)
        else:
            st.error(api_msg)

    st.header("Service Health")
    st.caption("Read-only system telemetry snapshot used as grounding context.")
    for svc, info in context["service_health"]["services"].items():
        icon = STATUS_ICONS.get(info["status"], "⚪")
        st.write(f"{icon} **{svc}**: `{info['status']}` (err: {info['error_rate_pct']}%)")

    st.header("Recent Deployments")
    for dep in context["deployments"]:
        st.write(f"**{dep['deploy_id']}** — {dep['service']} `{dep['version']}`")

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

st.selectbox(
    "Load a Preset Test Scenario",
    list(preset_options.keys()),
    key="preset_selector",
    on_change=_on_preset_change,
)

if not demo_mode:
    api_ok, api_msg = check_gemini_status()
    if api_ok:
        st.info(api_msg)
    else:
        st.error(api_msg)

if st.button("Run Triage", type="primary"):
    if not incident_input.strip():
        st.warning("Please enter an incident report or select a preset scenario.")
    else:
        try:
            with st.spinner("Running triage..."):
                st.session_state["triage_output"] = run_triage(
                    incident_input, demo_mode=demo_mode, interactive_cli=False
                )
        except Exception as exc:
            st.session_state.pop("triage_output", None)
            st.error(f"Live LLM Mode failed: {exc}")

output = st.session_state.get("triage_output")

if output:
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

    if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
        st.error(f"Safety Gate Active — Human Approval Required: {res.approval_reason}")
    elif output["status"] == "APPROVED_AND_EXECUTED":
        st.success("Human Approved — Gated action executed and logged.")
    elif output["status"] == "REJECTED_BY_HUMAN":
        st.warning("Human Rejected — Gated action was not executed.")
    else:
        st.success("Safe Auto-Ticketed — No high-impact action required.")

    with st.expander("Recommended Action Plan & Safe Tool Receipt", expanded=True):
        for idx, step in enumerate(res.action_plan, start=1):
            st.write(f"{idx}. {step}")
        st.success(
            f"Safe Tool Executed: `create_jira_ticket` -> `{output['safe_tool_receipt']['ticket_id']}`"
        )

    with st.expander("Cited Evidence", expanded=False):
        for item in res.cited_evidence:
            st.write(f"- {item}")

    with st.expander("Uncertainty & Missing Info", expanded=False):
        if res.uncertainty_and_missing_info:
            st.warning("\n".join(f"- {u}" for u in res.uncertainty_and_missing_info))
        else:
            st.write("No missing information flagged.")

    if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
        st.subheader("Interactive Safety Gate")
        if res.proposed_high_impact_action:
            st.write(
                f"Proposed Gated Tool: `{res.proposed_high_impact_action.tool_name}` "
                f"with args `{res.proposed_high_impact_action.arguments}`"
            )
        btn_col1, btn_col2 = st.columns(2)
        if btn_col1.button("✅ Approve Action", type="primary"):
            updated = record_human_decision(
                output["trace_path"],
                approved=True,
                action=res.proposed_high_impact_action,
            )
            output["trace"] = updated
            output["status"] = updated["status"]
            st.rerun()
        if btn_col2.button("❌ Reject Action", type="secondary"):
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
