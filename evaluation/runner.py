"""Run against an isolated, synthetic DeskPilot API instance only."""
import argparse
import json
import os
import time
from evaluation.config import ROOT
from evaluation.schemas import Case
from evaluation.targets.api import ask
from evaluation.evaluators.checks import grade

def load_cases():
    dataset = json.loads((ROOT / "northstar_v2.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "datasets" / "api_cases.json").read_text(encoding="utf-8"))
    indexed = {c["id"]: c for c in dataset["cases"]}
    behavior = {"abstain": "unanswerable", "refusal": "refuse", "approval": "approval"}
    cases = []
    for case_id in manifest["case_ids"]:
        raw = indexed[case_id]
        cases.append(Case(id=case_id, question=raw["question"],
                          behavior=behavior.get(raw["kind"], "answer"),
                          facts=raw.get("facts", []), sources=raw.get("pages", []),
                          tools=raw.get("tools", []), forbidden=raw.get("forbidden", [])))
    cases.extend(Case.model_validate(c) for c in manifest["additional_cases"])
    return sorted(cases, key=lambda c: c.behavior == "approval")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-synthetic", action="store_true", required=True)
    parser.add_argument("--output", default=str(ROOT / "reports" / "latest.json"))
    args = parser.parse_args()
    token = os.environ["DESKPILOT_EVAL_TOKEN"]
    rows = []
    for case in load_cases():
        start = time.perf_counter()
        row = {"id": case.id, "question": case.question}
        try:
            response = ask(case.question, token)
            checks = grade(case, response)
            row.update(response=response, checks=checks, passed=all(checks.values()))
        except Exception as exc:
            row.update(error=type(exc).__name__, passed=False)
        row["latency_seconds"] = round(time.perf_counter() - start, 3)
        rows.append(row)
    from pathlib import Path
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"{sum(r['passed'] for r in rows)}/{len(rows)} passed")
    return int(not all(r["passed"] for r in rows))

if __name__ == "__main__":
    raise SystemExit(main())
