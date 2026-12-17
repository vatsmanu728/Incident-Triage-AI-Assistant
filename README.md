# AI Incident Triage Assistant

A clean, minimal Python prototype for AI-assisted incident triage with deterministic safety gates, structured outputs, and full JSON trace logging.

## 3-Step Setup & Run

1. **Create and activate the local virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
   *(Optional)* Add `GEMINI_API_KEY=your_key` to `.env` for Live LLM Mode. Without it, Demo Mode works out-of-the-box.

3. **Run the Streamlit UI or Evaluation Suite**:
   ```powershell
   streamlit run app.py
   ```
   ```powershell
   python evals.py
   ```
   You can also run the CLI:
   ```powershell
   python main.py --incident "checkout-api 5xx spike after v2.14.0" --demo
   ```
