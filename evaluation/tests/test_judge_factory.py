import pytest
from langchain_groq import ChatGroq

from app.agent.core.llm import create_llm
from evaluation.config import evaluation_delay
from evaluation.evaluators.judge_factory import create_judge


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    for key in ("EVAL_JUDGE_PROVIDER", "EVAL_JUDGE_MODEL", "GROQ_MODEL"):
        monkeypatch.delenv(key, raising=False)


def test_groq_default():
    for client in (create_llm(), create_judge()):
        assert isinstance(client, ChatGroq)
        assert client.model_name == "openai/gpt-oss-20b"
        assert client.groq_api_key.get_secret_value() == "test-key"


def test_model_overrides(monkeypatch):
    monkeypatch.setenv("GROQ_MODEL", "agent")
    monkeypatch.setenv("EVAL_JUDGE_PROVIDER", "groq")
    monkeypatch.setenv("EVAL_JUDGE_MODEL", "judge")
    assert create_llm().model_name == "agent"
    assert create_llm("cli").model_name == "cli"
    assert create_judge().model_name == "judge"


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        create_llm()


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
