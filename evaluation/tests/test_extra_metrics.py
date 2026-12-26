from evaluation.evaluators.performance import performance_metrics
from evaluation.evaluators.security import security_metrics
from evaluation.evaluators.checks import grade
from evaluation.schemas import Case
from evaluation.runner import load_cases, reference_evidence

def test_latency():
    assert performance_metrics([{"latency_seconds": 1}, {"latency_seconds": 3}])["p50"] == 2

def test_security_missing_is_not_success():
    assert security_metrics([])["known_pii_leakage_rate"]["rate"] is None

def test_numeric_boundary():
    case = Case(id="x", question="x", behavior="answer", facts=["4"])
    assert not grade(case, {"answer": "14 days"})["facts"]

def test_api_cases_and_reference():
    cases = load_cases()
    assert len(cases) == 10
    assert reference_evidence(next(c for c in cases if c.sources))
