from langchain_core.messages import RemoveMessage
def refusal_node(state: State):

    return {
        "messages": [
            RemoveMessage(id=state["messages"][-1].id)
        ],
        "final_response": ChatResponse(
            answer="I can only assist with authorized HR and IT requests.",
            citations=[]
        )
    }