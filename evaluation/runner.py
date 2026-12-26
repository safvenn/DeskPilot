"""Run against an isolated, synthetic DeskPilot API instance only."""
import argparse
import json
import os
import time
from evaluation.config import ROOT
from evaluation.schemas import Case
from evaluation.target import ask
from evaluation.evaluators.checks import grade

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-synthetic", action="store_true", required=True)
    parser.add_argument("--output", default=str(ROOT / "reports" / "latest.json"))
    args = parser.parse_args()
    token = os.environ["DESKPILOT_EVAL_TOKEN"]
    rows = []
    for path in sorted((ROOT / "datasets").glob("*.json")):
        for raw in json.loads(path.read_text(encoding="utf-8")):
            case = Case.model_validate(raw)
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
