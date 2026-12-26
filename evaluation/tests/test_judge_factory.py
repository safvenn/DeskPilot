from unittest.mock import patch
import pytest
from evaluation.evaluators.judge_factory import create_judge
from evaluation.config import evaluation_delay


def test_ollama_default(monkeypatch):
    for key in ("EVAL_JUDGE_PROVIDER", "EVAL_JUDGE_MODEL", "OLLAMA_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    with patch("langchain_ollama.ChatOllama") as factory:
        assert create_judge() is factory.return_value
        assert factory.call_args.kwargs["model"] == "qwen3:4b"


def test_unknown_provider(monkeypatch):
    monkeypatch.setenv("EVAL_JUDGE_PROVIDER", "unknown")
    with pytest.raises(ValueError):
        create_judge()


def test_delay(monkeypatch):
    monkeypatch.setenv("EVAL_DELAY_SECONDS", "0")
    assert evaluation_delay() == 0
    monkeypatch.setenv("EVAL_DELAY_SECONDS", "-1")
    with pytest.raises(ValueError):
        evaluation_delay()
