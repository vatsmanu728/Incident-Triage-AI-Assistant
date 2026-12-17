import argparse
import json
from evals import EVAL_CASES
from src.triage import run_triage


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Incident Triage Assistant CLI")
    parser.add_argument("--incident", type=str, help="Incident description text")
    parser.add_argument("--demo", action="store_true", help="Force Demo Mode (no API key)")
    args = parser.parse_args()

    incident_text = args.incident
    if not incident_text:
        print("Select a preset incident or enter your own:")
        for idx, case in enumerate(EVAL_CASES, start=1):
            print(f"  {idx}. [{case['id']}] {case['name']}")
        choice = input("Enter number (1-8) or type custom incident: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(EVAL_CASES):
            incident_text = EVAL_CASES[int(choice) - 1]["incident"]
        else:
            incident_text = choice

    output = run_triage(incident_text, demo_mode=True if args.demo else None, interactive_cli=True)
    print("\n=== Triage Result ===")
    print(json.dumps(output["result"].model_dump(), indent=2))
    print(f"\nStatus: {output['status']}")
    print(f"Trace saved to: {output['trace_path']}")


if __name__ == "__main__":
    main()
