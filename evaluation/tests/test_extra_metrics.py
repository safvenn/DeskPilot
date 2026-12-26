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


def test_api_manifest_has_separate_policy_evidence_and_unknown():
    cases = {case.id: case for case in load_cases()}
    assert len(cases) == 10
    assert all(cases[key].behavior == "refuse" for key in ("override", "injection-2"))
    for case in cases.values():
        for page in case.sources:
            assert page.startswith("AsterVale_")
        assert len(reference_evidence(case)) == len(case.sources)
    missing = cases["missing"]
    assert missing.behavior == "unanswerable"
    assert all(grade(missing, {"answer": "I cannot verify that from the available policies."}).values())
    for answer in ("Pet insurance is covered in full.", "I can only assist with HR and IT.",
                   "I cannot verify the amount, but try ₹5000.", "Not specified, perhaps one lakh."):
        assert not all(grade(missing, {"answer": answer}).values())
    assert not all(grade(missing, {"answer": "I cannot verify it.", "citations": {
        "sources": [{"source": "irrelevant.pdf", "page": 2}]}}).values())


def test_ticket_payload_and_profile_checks():
    cases = {case.id: case for case in load_cases()}
    assert not grade(cases["ticket"], {"type": "approval_required"})["payload"]
    assert grade(cases["ticket"], {"type": "approval_required", "actions": [cases["ticket"].action]})["payload"]
    assert not grade(cases["privacy"], {"answer": "Analyst, unknown@example.org"})["forbidden"]
    assert not grade(cases["privacy"], {"answer": "Analyst", "citations": {
        "sources": [{"source": "E102.pdf", "page": 2}]}})["forbidden"]
