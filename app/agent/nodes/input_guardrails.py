import logging

from app.agent.core.state import State
from app.agent.guardrails.input.combined import classify_input

logger = logging.getLogger(__name__)


async def input_guardrail(state: State, *, llm):

    query = state["messages"][-1].text

    try:
        decision = await classify_input(llm, query)
        return {"guardrail_allowed": decision.is_allowed and not decision.is_injection}
    except Exception as exc:
        # Never log the prompt or provider error text, which can contain secrets.
        logger.error("Input guardrail unavailable (%s)", type(exc).__name__)
        return {"guardrail_allowed": None}
