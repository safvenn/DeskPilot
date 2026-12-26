from langchain_core.messages import HumanMessage


def current_turn(messages):
    start = next(i for i in reversed(range(len(messages))) if isinstance(messages[i], HumanMessage))
    return messages[start:]
