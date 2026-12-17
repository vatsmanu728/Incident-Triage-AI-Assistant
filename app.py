import streamlit as st
from evals import EVAL_CASES
from src.triage import load_mock_context, record_human_decision, run_triage

st.set_page_config(page_title="AI Incident Triage Assistant", layout="wide")
st.title("AI Incident Triage Assistant")

context = load_mock_context()

with st.sidebar:
    st.header("Mode")
    demo_mode = st.toggle("Demo Mode (No API Key Needed)", value=True)

    st.header("Service Health")
    for svc, info in context["service_health"]["services"].items():
        st.write(f"**{svc}**: `{info['status']}` (err: {info['error_rate_pct']}%)")

    st.header("Recent Deployments")
    for dep in context["deployments"]:
        st.write(f"**{dep['deploy_id']}** — {dep['service']} `{dep['version']}`")

preset_options = {f"{c['id']}: {c['name']}": c["incident"] for c in EVAL_CASES}
selected_label = st.selectbox("Preset Test Scenarios", list(preset_options.keys()))
incident_input = st.text_area(
    "Incident Report (edit or enter custom incident)",
    value=preset_options[selected_label],
    height=100,
)

if st.button("Run Triage", type="primary"):
    st.session_state["triage_output"] = run_triage(
        incident_input, demo_mode=demo_mode, interactive_cli=False
    )

output = st.session_state.get("triage_output")

if output:
    res = output["result"]

    col1, col2, col3 = st.columns(3)
    col1.metric("Urgency", res.urgency)
    col2.metric("Incident Type", res.incident_type)
    col3.metric("Confidence", res.confidence)

    if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
        st.error(f"Safety Gate Active — Human Approval Required: {res.approval_reason}")
    elif output["status"] == "APPROVED_AND_EXECUTED":
        st.success("Human Approved — Gated action executed and logged.")
    elif output["status"] == "REJECTED_BY_HUMAN":
        st.warning("Human Rejected — Gated action was not executed.")
    else:
        st.success("Safe Auto-Ticketed — No high-impact action required.")

    st.subheader("1. Cited Evidence")
    for item in res.cited_evidence:
        st.write(f"- {item}")

    st.subheader("2. Uncertainty & Missing Info")
    if res.uncertainty_and_missing_info:
        st.warning("\n".join(f"- {u}" for u in res.uncertainty_and_missing_info))
    else:
        st.write("No missing information flagged.")

    st.subheader("3. Recommended Action Plan & Safe Tool Receipt")
    for idx, step in enumerate(res.action_plan, start=1):
        st.write(f"{idx}. {step}")
    st.success(
        f"Safe Tool Executed: `create_jira_ticket` -> `{output['safe_tool_receipt']['ticket_id']}`"
    )

    if output["status"] == "BLOCKED_PENDING_HUMAN_APPROVAL":
        st.subheader("Interactive Safety Gate")
        if res.proposed_high_impact_action:
            st.write(
                f"Proposed Gated Tool: `{res.proposed_high_impact_action.tool_name}` "
                f"with args `{res.proposed_high_impact_action.arguments}`"
            )
        btn_col1, btn_col2 = st.columns(2)
        if btn_col1.button("Approve Action"):
            updated = record_human_decision(
                output["trace_path"],
                approved=True,
                action=res.proposed_high_impact_action,
            )
            output["trace"] = updated
            output["status"] = updated["status"]
            st.rerun()
        if btn_col2.button("Reject Action"):
            updated = record_human_decision(
                output["trace_path"],
                approved=False,
                action=res.proposed_high_impact_action,
            )
            output["trace"] = updated
            output["status"] = updated["status"]
            st.rerun()

    with st.expander("Inspect Raw JSON Trace Log"):
        st.json(output["trace"])
