import logging

from langchain_core.messages import RemoveMessage

from app.agent.core.state import State
from app.agent.memory.summarization import generate_summary, messages_to_summarize

logger = logging.getLogger(__name__)


def make_prepare_history(llm):
    async def prepare_history(state: State):
        # Run once per question. Tool rounds reuse the same summary.
        previous = state.get("summary", "")
        older = messages_to_summarize(state["messages"], previous)
        if not older:
            return {}
        try:
            summary = await generate_summary(llm, older, previous)
        except Exception as exc:
            # Avoid logging provider errors that could contain conversation text.
            logger.warning("Conversation summary unavailable (%s)", type(exc).__name__)
            return {}
        if not summary:
            return {}
        # Commit the new summary and retire the corresponding exchanges together.
        return {"summary": summary, "messages": [RemoveMessage(id=msg.id) for msg in older]}

    return prepare_history
