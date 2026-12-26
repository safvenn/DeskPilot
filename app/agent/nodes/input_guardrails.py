import logging

from app.agent.core.state import State
from app.agent.guardrails.input.combined import classify_input
from app.agent.guardrails.output.pii import redact_pii

logger = logging.getLogger(__name__)


async def input_guardrail(state: State, *, llm):

    query = state["messages"][-1].text

    try:
        decision = await classify_input(llm, query)
        allowed = decision.is_allowed and not decision.is_injection
        query = redact_pii(decision.policy_query.strip()) if allowed else ""
        return {"guardrail_allowed": allowed, "policy_query": query}
    except Exception as exc:
        # Never log the prompt or provider error text, which can contain secrets.
        logger.error("Input guardrail unavailable (%s)", type(exc).__name__)
        return {"guardrail_allowed": None, "policy_query": ""}
