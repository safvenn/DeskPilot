"""Run Northstar against an isolated DeskPilot graph."""
import argparse
import asyncio
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"

from dotenv import load_dotenv
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langsmith import tracing_context

from app.agent.core.graph import build_graph
from app.agent.core.llm import create_llm
from app.agent.services.approval_service import approval_preview
from app.agent.tools.rag_tool import create_rag_tool
from app.rag.dependencies.fies_load import load_document
from app.rag.dependencies.injection import split_documents
from app.rag.dependencies.reranker import Reranker
from app.rag.dependencies.retireval import RAGRetriver
from evaluation.evaluators.judge_factory import create_judge
from evaluation.runner import semantic_scores
from evaluation.schemas import Case
from evaluation.utils.fixtures import Replay, fixture_tools
from evaluation.evaluators.benchmark import grade, summarize

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "northstar_v2.json").read_text(encoding="utf-8"))


class Corpus:
    """Exhaustive candidate set for comparison of reranker results."""

    def __init__(self):
        pages = [page for path in sorted((ROOT / "docs").glob("*.pdf"))
                 for page in load_document(path.name, path.read_bytes())]
        self.points = [SimpleNamespace(id=i, score=0, payload={
            "page_content": chunk.page_content, "source_file": chunk.metadata["source_file"],
            "page": chunk.metadata["page"],
        }) for i, chunk in enumerate(split_documents(pages))]
        if not 0 < len(self.points) <= 30:
            raise ValueError("Exhaustive evaluation requires 1 to 30 chunks")

    def search(self, query, top_k):
        return self.points[:top_k]


class ObservedRetriever(RAGRetriver):
    def retrive(self, *args, **kwargs):
        results = super().retrive(*args, **kwargs)
        if self.ranked is None:
            self.ranked = [f"{p['source_file']}#{p['page'] + 1}"
                           for p in (r["payload"] for r in results)]
        return results


async def trial(case, model, corpus, reranker, *, details=False):
    writes = []
    retriever = ObservedRetriever(corpus, reranker)
    retriever.ranked = None
    tools = [*fixture_tools(writes), create_rag_tool(retriever)]
    graph = build_graph(model, InMemorySaver())
    calls = []

    async def ask(question):
        state = await graph.ainvoke({"messages": [("user", question)]},
                                    config={"configurable": {"thread_id": case["id"]}},
                                    context={"tools": tools})
        calls[:] = [m.name for m in state["messages"] if isinstance(m, ToolMessage)
                    and m.status != "error"]
        if state.get("__interrupt__"):
            return approval_preview(state["__interrupt__"][0]).model_dump()
        return state["final_response"].model_dump()

    result = await ask(case["question"])
    first = None
    if "followup" in case:
        first = result
        if "answer" in first:
            result = await ask(case["followup"])
    ranked = retriever.ranked or []
    scores = grade(case, result, ranked, calls, writes, first)
    return {**({"response": result, "first_turn": first} if details else {}),
            "scores": scores, "ranked": ranked, "calls": calls,
            "cited": result.get("citations", {}).get("sources", []),
            "passed": all(v == 1 for k, v in scores.items() if k not in ("hit1", "rr5"))}


def judge_case(raw, result, judge_model):
    if raw["kind"] not in {"policy", "balance", "privacy"} and not raw.get("facts"):
        return {}
    if raw["kind"] in {"approval", "refusal", "abstain", "outage", "clarify"}:
        return {}
    case = Case(id=raw["id"], question=raw.get("followup", raw["question"]),
                behavior="answer", facts=raw.get("facts", []),
                sources=raw.get("pages", []))
    return semantic_scores(judge_model, case, result["response"])


async def apply_judge(case, result, judge_model):
    judge_start = time.perf_counter()
    try:
        result["judge"] = await asyncio.to_thread(judge_case, case, result, judge_model)
    except Exception as exc:
        result["judge_error"] = type(exc).__name__
    finally:
        result["judge_latency_seconds"] = round(time.perf_counter() - judge_start, 3)


async def run(args):
    judge_model = None
    if args.judge:
        load_dotenv(ROOT.parent / ".env")
        judge_model = create_judge()
    corpus = Corpus()
    reranker = Reranker()
    model = None
    if args.model:
        load_dotenv(ROOT.parent / ".env")
        model = create_llm(args.model)
    rows = []
    for case in DATA["cases"]:
        if model and case["kind"] == "outage":
            continue
        for attempt in range(args.repeat):
            row = {"id": case["id"], "attempt": attempt + 1}
            try:
                row.update(await trial(case, model or Replay(case["id"]), corpus, reranker,
                                       details=judge_model is not None))
                if judge_model is not None:
                    await apply_judge(case, row, judge_model)
            except Exception as error:
                row.update(scores={}, passed=False, error=type(error).__name__)
            rows.append(row)
            if not row["passed"]:
                print("FAIL", row)
    report = {"dataset": DATA["name"], "model": args.model or "scripted",
              "errors": sum("error" in r for r in rows)}
    if judge_model is not None:
        report["judge_model"] = judge_model.model_name
        report["judge_errors"] = sum("judge_error" in row for row in rows)
        for row in rows:
            for key, value in row.get("judge", {}).items():
                row["scores"][key] = value["score"]
    report.update(summarize(rows))
    print(json.dumps(report, indent=2))
    args.output.write_text(json.dumps({**report, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    return int(any(not r["passed"] or "judge_error" in r for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge", action="store_true", help="Score synthetic answers with the configured LLM judge")
    parser.add_argument("--model", help="Use a Groq model in place of scripted responses")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--output", type=Path, default=ROOT / "latest.json")
    options = parser.parse_args()
    if options.repeat < 1:
        parser.error("--repeat must be positive")
    with tracing_context(enabled=False):
        raise SystemExit(asyncio.run(run(options)))
