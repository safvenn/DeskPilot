from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def allowed_query(monkeypatch):
    """Isolate downstream graph tests from the combined classifier."""
    from app.agent.guardrails.input.combined import GuardrailResult
    from app.agent.nodes import input_guardrails

    monkeypatch.setattr(input_guardrails, "classify_input", AsyncMock(
        return_value=GuardrailResult(is_injection=False, is_allowed=True, reason="test", policy_query="")
    ))
