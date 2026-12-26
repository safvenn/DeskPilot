"""Run the graph inside a LangSmith experiment and upload per-case traces."""
import argparse
import asyncio
import os

if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"

from dotenv import load_dotenv
from langsmith import Client, tracing_context

from app.agent.core.llm import create_llm
from evaluation.utils.fixtures import Replay
from evaluation.integrations.publish import sync_examples
from evaluation.targets.graph import DATA, ROOT, Corpus, Reranker, trial


def feedback(outputs):
    if not outputs:
        return [{"key": "case_pass", "score": 0}]
    return [{"key": "case_pass", "score": int(outputs["passed"])},
            *[{"key": key, "score": score} for key, score in outputs["scores"].items()]]


async def experiment(client, examples, model, corpus, reranker, repeat=1, *, upload=True):
    cases = {case["id"]: case for case in DATA["cases"]
             if model is None or case["kind"] != "outage"}
    mode = "scripted" if model is None else "live"

    async def target(inputs):
        key = inputs["id"]
        print("Running", key, flush=True)
        async with asyncio.timeout(360):
            return await trial(cases[key], model if model is not None else Replay(key),
                               corpus, reranker, details=True)

    return await client.aevaluate(
        target, data=[e for e in examples if e.inputs["id"] in cases],
        evaluators=[feedback], experiment_prefix=f"northstar-{mode}",
        metadata={"model": model.model if model is not None else "scripted",
                  "retrieval": "exhaustive + MiniLM reranker", "tools": "synthetic"},
        max_concurrency=1, num_repetitions=repeat, upload_runs=upload,
    )


async def main(args):
    load_dotenv(ROOT.parent / ".env")
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY in the root .env")
    model = None if args.scripted else create_llm()
    if not args.scripted and model is None:
        raise SystemExit("Could not initialize the configured Ollama model")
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
        results = await experiment(client, examples, model, corpus, reranker, args.repeat)
    passed = errors = total = 0
    async for row in results:
        total += 1
        run = row["run"]
        errors += int(bool(run.error))
        passed += int(bool((run.outputs or {}).get("passed")))
    print(f"{results.experiment_name} | {passed}/{total} passed | {errors} errors")
    return int(passed != total or not total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripted", action="store_true")
    parser.add_argument("--case", action="append", help="Run one case ID. Repeat to select more.")
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    raise SystemExit(asyncio.run(main(args)))
