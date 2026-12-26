from langchain_core.messages import RemoveMessage

from app.agent.core.state import State
from app.agent.schemas.response import ChatResponse


def refusal_node(state: State):
    answer = (
        "I couldn't check your request because the AI service is unavailable. Please try again later."
        if state["guardrail_allowed"] is None
        else "I can only assist with authorized HR and IT requests."
    )
    return {
        "messages": [
            RemoveMessage(id=state["messages"][-1].id)
        ],
        "final_response": ChatResponse(answer=answer),
    }
