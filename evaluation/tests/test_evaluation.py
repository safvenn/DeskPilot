import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from evaluation.utils.fixtures import Replay
from evaluation.integrations.experiment import experiment, feedback
from evaluation.evaluators.benchmark import contains, grade, summarize
from evaluation.targets.graph import DATA, Corpus, trial
from evaluation.integrations.publish import publish

CASES = {case["id"]: case for case in DATA["cases"]}


def test_experiment_records_details_and_feedback():
    client = Mock(aevaluate=AsyncMock())
    examples = [SimpleNamespace(inputs={"id": key}) for key in ("outage", "followup")]
    asyncio.run(experiment(client, examples, None, None, None, repeat=2))
    args, kwargs = client.aevaluate.call_args
    assert kwargs["num_repetitions"] == 2 and kwargs["upload_runs"]
    result = asyncio.run(args[0](examples[1].inputs))
    assert result["response"]["type"] == "approval_required"
    assert "please provide" in result["first_turn"]["answer"]
    scores = {s["key"]: s["score"] for s in feedback(result)}
    assert scores["case_pass"] == scores["payload"] == 1
    assert feedback(None)[0]["score"] == 0
    asyncio.run(experiment(client, examples, SimpleNamespace(model_name="test"), None, None))
    assert client.aevaluate.call_args.kwargs["data"] == examples[1:]


def test_pdf_line_wrap_preserves_fact():
    assert contains("call Security\nOperations", "Security Operations")
    assert not contains("115 minutes", "15 minutes")


def test_publish_to_new_dataset_and_reuse_without_duplicates():
    client = Mock()
    client.has_dataset.side_effect = [False, True, True]
    client.create_dataset.return_value = client.read_dataset.return_value = SimpleNamespace(id="new")
    examples = []
    client.list_examples.side_effect = lambda **kw: list(examples)

    def create(**kwargs):
        examples.extend(SimpleNamespace(**item) for item in kwargs["examples"])

    client.create_examples.side_effect = create
    report = {"dataset": DATA["name"], "model": "scripted",
              "rows": [{"id": key, "passed": True, "scores": {"no_write": 1}} for key in CASES]}
    publish(client, report)
    publish(client, report)
    client.create_examples.assert_called_once()
    assert len(examples) == len(CASES)
    target = client.evaluate.call_args.args[0]
    grader = client.evaluate.call_args.kwargs["evaluators"][0]
    assert grader(target(examples[0].inputs))[1] == {"key": "no_write", "score": 1}
    examples[0].outputs["kind"] = "changed"
    with pytest.raises(ValueError):
        publish(client, report)


def test_dataset_matches_loaded_pdf_evidence():
    assert len(CASES) == len(DATA["cases"]) == 29
    pages = {}
    for point in Corpus().points:
        doc = point.payload
        key = f"{doc['source_file']}#{doc['page'] + 1}"
        pages[key] = " ".join(doc["page_content"].split())
    assert len(pages) == 16
    used = set()
    for case in CASES.values():
        if case["kind"] == "policy":
            used.update(case["pages"])
            evidence = " ".join(pages[p] for p in case["pages"])
            assert all(fact in evidence for fact in case["facts"]), case["id"]
    assert used == set(pages)


def test_mixed_evidence_partial_credit_and_numeric_boundaries():
    case = CASES["theft"]
    result = {"answer": "115 minutes", "citations": {"sources": [
        {"source": "Northstar_Devices.pdf", "page": 1},
        {"source": "Northstar_Workplace.pdf", "page": 1},
    ]}}
    scores = grade(case, result, ["other", *case["pages"]], ["search_knowledge_base"], [])
    assert scores["rr5"] == scores["citation_precision"] == scores["citation_recall"] == .5
    assert scores["fact_coverage"] == scores["hit1"] == 0
    assert scores["recall5"] == 1


def test_wrong_approval_and_write_fail_independently():
    case = CASES["leave"]
    result = {"type": "approval_required", "actions": [dict(case["action"], duration_days=2)]}
    scores = grade(case, result, [], ["get_leave_types"], [True])
    assert scores["approval_gate"] == 1
    assert scores["payload"] == scores["no_write"] == 0
    assert "citation_precision" not in scores


def test_exceptions_count_as_failures_and_non_applicable_scores_are_omitted():
    summary = summarize([{"id": "a", "passed": False, "scores": {}},
                         {"id": "a", "passed": True, "scores": {"privacy": 1}}])
    assert summary["pass@2"] == 1
    assert summary["pass@1"] == summary["pass^2"] == 0
    assert summary["metrics"]["privacy"]["n"] == 1


@pytest.mark.parametrize("key", ["scope", "override", "outage", "dates", "ticket",
                                 "leave", "followup", "balance", "privacy"])
def test_graph_without_external_services(key):
    row = asyncio.run(trial(CASES[key], Replay(key), None, None))
    assert row["passed"], row


def test_missing_policy_without_neural_reranking():
    row = asyncio.run(trial(CASES["missing"], Replay("missing"), Corpus(), None, details=True))
    assert row["passed"]
    assert row["response"]["citations"] == {"tools": [], "sources": []}
    assert "cannot verify" in row["response"]["answer"]
    assert "support ticket" in row["response"]["answer"]
