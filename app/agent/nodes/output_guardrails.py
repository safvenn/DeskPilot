from langchain_core.messages import AIMessage

from app.agent.core.state import State
from app.agent.guardrails.output.pii import redact_pii


def output_guardrail(state: State):
    response = state["final_response"]
    answer = redact_pii(response.answer)
    sources = [
        item.model_copy(update={"source": redact_pii(item.source)})
        for item in response.citations.sources
    ]
    citations = response.citations.model_copy(update={"sources": sources})
    update = {"final_response": response.model_copy(update={
        "answer": answer, "citations": citations,
    })}
    # Replace the displayed assistant message by ID, without changing tool arguments.
    messages = state.get("messages", [])
    if messages and isinstance(last := messages[-1], AIMessage) and last.id and not last.tool_calls:
        update["messages"] = [last.model_copy(update={"content": answer})]
    return update
