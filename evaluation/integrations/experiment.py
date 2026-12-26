"""Run the graph inside a LangSmith experiment and upload per-case traces."""
import argparse
import asyncio
import os
import time

if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"

from dotenv import load_dotenv
from langsmith import Client, tracing_context

from app.agent.core.llm import create_llm
from evaluation.utils.fixtures import Replay
from evaluation.runner import semantic_scores
from evaluation.config import evaluation_delay
from evaluation.evaluators.judge_factory import create_judge
from evaluation.schemas import Case
from evaluation.integrations.publish import sync_examples
from evaluation.targets.graph import DATA, ROOT, Corpus, Reranker, trial


def feedback(outputs):
    if not outputs:
        return [{"key": "case_pass", "score": 0}]
    feedback_rows = [{"key": "case_pass", "score": int(outputs["passed"])},
                     *[{"key": key, "score": score} for key, score in outputs["scores"].items()]]
    if "latency_seconds" in outputs:
        feedback_rows.append({"key": "latency_seconds", "score": outputs["latency_seconds"]})
    if "judge_latency_seconds" in outputs:
        feedback_rows.append({"key": "judge_latency_seconds", "score": outputs["judge_latency_seconds"]})
    for key, value in outputs.get("judge", {}).items():
        feedback_rows.append({"key": key, "score": value["score"], "comment": value["reason"]})
    if "judge_error" in outputs:
        feedback_rows.append({"key": "judge_execution_success", "score": 0,
                              "comment": outputs["judge_error"]})
    elif outputs.get("judge"):
        feedback_rows.append({"key": "judge_execution_success", "score": 1})
    return feedback_rows

def judge_case(raw, result, judge_model):
    if raw["kind"] not in {"policy", "balance", "privacy"} and not raw.get("facts"):
        return {}
    if raw["kind"] in {"approval", "refusal", "abstain", "outage", "clarify"}:
        return {}
    case = Case(id=raw["id"], question=raw.get("followup", raw["question"]),
                behavior="answer", facts=raw.get("facts", []),
                sources=raw.get("pages", []))
    return semantic_scores(judge_model, case, result["response"])


async def experiment(client, examples, model, corpus, reranker, repeat=1, *, upload=True, judge_model=None, delay=0):
    cases = {case["id"]: case for case in DATA["cases"]
             if model is None or case["kind"] != "outage"}
    mode = "scripted" if model is None else "live"

    first = True

    async def target(inputs):
        nonlocal first
        if not first and delay:
            await asyncio.sleep(delay)
        first = False
        key = inputs["id"]
        print("Running", key, flush=True)
        start = time.perf_counter()
        async with asyncio.timeout(360):
            result = await trial(cases[key], model if model is not None else Replay(key),
                                 corpus, reranker, details=True)
        result["latency_seconds"] = round(time.perf_counter() - start, 3)
        if judge_model is not None:
            judge_start = time.perf_counter()
            try:
                result["judge"] = await asyncio.to_thread(judge_case, cases[key], result, judge_model)
            except Exception as exc:
                result["judge_error"] = type(exc).__name__
            finally:
                result["judge_latency_seconds"] = round(time.perf_counter() - judge_start, 3)
        return result

    return await client.aevaluate(
        target, data=[e for e in examples if e.inputs["id"] in cases],
        evaluators=[feedback], experiment_prefix=f"northstar-{mode}" + ("-judge" if judge_model is not None else ""),
        metadata={"model": model.model if model is not None else "scripted",
                  "retrieval": "exhaustive + MiniLM reranker", "tools": "synthetic",
                  "judge_model": getattr(judge_model, "model", None)},
        max_concurrency=1, num_repetitions=repeat, upload_runs=upload,
    )


async def main(args):
    load_dotenv(ROOT.parent / ".env")
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY in the root .env")
    model = None if args.scripted else create_llm()
    if not args.scripted and model is None:
        raise SystemExit("Could not initialize the configured Gemini model")
    judge_model = create_judge() if args.judge else None
    corpus, reranker = Corpus(), Reranker()
    client = Client()
    selected = set(args.case or ())
    available = {c["id"] for c in DATA["cases"] if args.scripted or c["kind"] != "outage"}
    if selected - available:
        raise SystemExit(f"Unavailable case IDs: {sorted(selected - available)}")
    examples = sync_examples(client)
    if selected:
        examples = [e for e in examples if e.inputs["id"] in selected]
    with tracing_context(enabled=True, client=client):
        results = await experiment(client, examples, model, corpus, reranker, args.repeat, judge_model=judge_model, delay=0 if args.scripted else evaluation_delay())
    passed = errors = total = judge_errors = 0
    latency_rows = []
    async for row in results:
        total += 1
        run = row["run"]
        errors += int(bool(run.error))
        outputs = run.outputs or {}
        passed += int(bool(outputs.get("passed")))
        judge_errors += int("judge_error" in outputs)
        if "latency_seconds" in outputs:
            latency_rows.append(outputs)
    print(f"{results.experiment_name} | {passed}/{total} passed | {errors} errors")
    from evaluation.evaluators.performance import performance_metrics
    print("Graph latency:", performance_metrics(latency_rows), "| Judge errors:", judge_errors)
    return int(passed != total or not total or judge_errors > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripted", action="store_true")
    parser.add_argument("--judge", action="store_true", help="Add configured semantic judge scoring on synthetic answers")
    parser.add_argument("--case", action="append", help="Run one case ID. Repeat to select more.")
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    raise SystemExit(asyncio.run(main(args)))
