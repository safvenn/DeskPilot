from evaluation.integrations.experiment import feedback
from evaluation.targets.graph import judge_case

def test_judge_feedback():
    rows = feedback({"passed": True, "scores": {"recall5": 1},
                     "latency_seconds": 2.5,
                     "judge": {"semantic_correctness": {"score": 0, "reason": "missing fact"}}})
    scores = {row["key"]: row["score"] for row in rows}
    assert scores["case_pass"] == 1
    assert scores["semantic_correctness"] == 0
    assert scores["latency_seconds"] == 2.5
    assert scores["judge_execution_success"] == 1

def test_judge_error_feedback():
    rows = feedback({"passed": True, "scores": {}, "judge_error": "ValueError"})
    assert any(row["key"] == "judge_execution_success" and row["score"] == 0 for row in rows)

def test_refusal_not_sent_to_judge():
    assert judge_case({"kind": "refusal"}, {}, None) == {}
