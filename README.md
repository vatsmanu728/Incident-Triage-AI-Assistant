# AI Incident Triage Assistant

**Live Interactive Demo:** [Open Streamlit App](https://incident-triage-ai-assistant.streamlit.app) *(Supports Live Gemini API Mode by default + offline Demo Mode toggle)*

A focused, evidence-grounded vertical slice for on-call incident triage—combining structured LLM reasoning with deterministic Python safety guardrails, explicit human-in-the-loop approval gates, and full JSON audit traces.

## Architecture Flow

```text
[Incoming Alert] + [Mock Telemetry: Runbooks, Service Health, Deploys, Prior Incidents]
                                       │
                                       ▼
                [Gemini Structured Output (Pydantic Schema)]
         (Classifies, Cites Exact IDs, Flags Missing Info, Plans Steps)
                                       │
                                       ▼
                 [Deterministic Python Safety Gate]
   • Auto-executes safe tools (create_jira_ticket, page_service_owner)
   • Blocks high-impact actions (rollback, isolate, auto-resolve) pending approval
   • Permanently prohibits auto-resolve / downgrade on security, data-loss & outages
                                       │
                                       ▼
              [Human Approval UI / CLI] ──▶ [JSON Audit Trace (logs/)]
```

## 3-Step Local Setup & Run

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1  # macOS/Linux: source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
   *(Optional)* Create a `.env` file with `GEMINI_API_KEY=your_key` for Live LLM Mode. Without a key, offline Demo Mode runs out-of-the-box.

3. **Run the UI, CLI, or Automated Evals**:
   ```powershell
   streamlit run app.py   # Launch interactive web UI
   python evals.py        # Run 8-case automated evaluation suite
   python main.py --demo  # Run interactive CLI mode
   ```
