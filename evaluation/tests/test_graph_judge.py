import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from evaluation.evaluators.judge import Judgment
from evaluation.targets import graph


@pytest.mark.parametrize("offline", [False, True])
def test_graph_judge_report(monkeypatch, tmp_path, offline):
    case = next(c for c in graph.DATA["cases"] if c["id"] == "leave-1")
    monkeypatch.setitem(graph.DATA, "cases", [case])
    monkeypatch.setattr(graph, "load_dotenv", Mock())
    monkeypatch.setattr(graph, "Corpus", Mock())
    monkeypatch.setattr(graph, "Reranker", Mock())
    monkeypatch.setattr(graph, "trial", AsyncMock(return_value={
        "passed": True, "scores": {}, "response": {"answer": "Unknown"}
    }))
    model = Mock(model_name="openai/gpt-oss-20b")
    invoke = model.with_structured_output.return_value.invoke
    if offline:
        invoke.side_effect = ConnectionError()
    else:
        invoke.return_value = Judgment(score=0, reason="Missing information")
    monkeypatch.setattr(graph, "create_judge", lambda: model)
    args = SimpleNamespace(judge=True, model=None, repeat=1, output=tmp_path / "report.json")
    assert asyncio.run(graph.run(args)) == int(offline)
    report = json.loads(args.output.read_text())
    assert report["judge_model"] == "openai/gpt-oss-20b"
    assert report["judge_errors"] == int(offline)
    row = report["rows"][0]
    assert row["passed"]
    if offline:
        assert row["judge_error"] == "ConnectionError"
    else:
        assert invoke.call_count == 3
        assert row["judge"]["semantic_correctness"]["reason"] == "Missing information"
        assert report["metrics"]["semantic_correctness"] == {"mean": 0, "n": 1}
