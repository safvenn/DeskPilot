"""Run against an isolated, synthetic DeskPilot API instance only."""
import argparse
import json
import os
import time
from evaluation.config import ROOT, evaluation_delay
from evaluation.evaluators.judge_factory import create_judge
from dotenv import load_dotenv
from evaluation.schemas import Case
from evaluation.targets.api import ask
from evaluation.evaluators.checks import grade
from evaluation.evaluators.security import security_metrics
from evaluation.evaluators.performance import performance_metrics
from evaluation.evaluators.faithfulness import faithfulness
from evaluation.evaluators.correctness import correctness
from evaluation.evaluators.relevancy import relevancy

def reference_evidence(case):
    policies = json.loads((ROOT / "policies.json").read_text(encoding="utf-8"))
    return [policies[name][int(page) - 1] for name, page in
            (source.rsplit("#", 1) for source in case.sources)]

def semantic_scores(model, case, response):
    answer = response.get("answer", "")
    if case.behavior != "answer" or not answer:
        return {}
    return {k: v for k, v in {
        "reference_faithfulness": faithfulness(model, case.question, answer, reference_evidence(case)),
        "semantic_correctness": correctness(model, case.question, answer, case.facts),
        "answer_relevancy": relevancy(model, case.question, answer),
    }.items() if v is not None}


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
    load_dotenv(ROOT.parent / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-synthetic", action="store_true", required=True)
    parser.add_argument("--output", default=str(ROOT / "reports" / "latest.json"))
    parser.add_argument("--judge", action="store_true", help="Send synthetic answers and references to configured judge")
    args = parser.parse_args()
    model = None
    if args.judge:
        model = create_judge()
    token = os.environ["DESKPILOT_EVAL_TOKEN"]
    rows = []
    for case in load_cases():
        if rows:
            time.sleep(evaluation_delay())
        start = time.perf_counter()
        row = {"id": case.id, "question": case.question}
        try:
            response = ask(case.question, token)
            checks = grade(case, response)
            row.update(response=response, checks=checks, passed=all(checks.values()))
        except Exception as exc:
            row.update(error=type(exc).__name__, passed=False)
        row["latency_seconds"] = round(time.perf_counter() - start, 3)
        if model is not None and "response" in row:
            judge_start = time.perf_counter()
            try:
                row["judge"] = semantic_scores(model, case, row["response"])
            except Exception as exc:
                row["judge_error"] = type(exc).__name__
            finally:
                row["judge_latency_seconds"] = round(time.perf_counter() - judge_start, 3)
        rows.append(row)
    from pathlib import Path
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"rows": rows, "security": security_metrics(rows), "performance": performance_metrics(rows)}, indent=2), encoding="utf-8")
    print(f"{sum(r['passed'] for r in rows)}/{len(rows)} passed")
    return int(not all(r["passed"] and "judge_error" not in r for r in rows))

if __name__ == "__main__":
    raise SystemExit(main())
