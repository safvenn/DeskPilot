import json
import re

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately

from app.agent.prompts.summarization import SUMMARY_PROMPT

TOKEN_THRESHOLD = 6_000
KEEP_EXCHANGES = 3

_CREDENTIAL = re.compile(
    r"""(?ix)\b(?:bearer\s+|(?:password|api[_ -]?key|(?:access|refresh)[_ -]?token)"""
    r"""["']?\s*(?:[:=]|\bis\b)\s*["']?)[^\s"',;]+"""
    r"""|\beyJ[\w-]+\.[\w-]+\.[\w-]+"""
)


def _clean_text(text: str) -> str:
    return re.sub(r"\[S\d+\]", "", _CREDENTIAL.sub("[redacted]", text)).strip()


async def generate_summary(
    llm: BaseChatModel, older_messages: list[BaseMessage], previous_summary: str = ""
) -> str | None:
    """Summarize Step 1's selection. A missing result must leave history intact."""
    transcript = []
    for message in older_messages:
        if isinstance(message, HumanMessage):
            role = "user"
        elif isinstance(message, AIMessage) and not message.tool_calls and not message.invalid_tool_calls:
            role = "assistant"
        else:
            continue
        transcript.append({"role": role, "text": _clean_text(message.text)})

    if not transcript:
        return None

    data = {"previous_summary": _clean_text(previous_summary), "exchanges": transcript}
    response = await llm.ainvoke([
        SystemMessage(content=SUMMARY_PROMPT),
        HumanMessage(content=json.dumps(data, ensure_ascii=False)),
    ])
    if response.tool_calls or response.invalid_tool_calls:
        return None
    summary = _clean_text(response.text)
    return summary if 0 < len(summary.split()) <= 250 else None


def messages_to_summarize(
    messages: list[BaseMessage], previous_summary: str = ""
) -> list[BaseMessage]:
    """Select old, complete exchanges at the start of a new question without changing state."""
    starts = [i for i, msg in enumerate(messages) if isinstance(msg, HumanMessage)]
    if len(starts) <= KEEP_EXCHANGES + 1:
        return []

    # The last user message starts the current turn, even if tools have already run.
    completed = []
    for start, end in zip(starts, starts[1:]):
        reply = messages[end - 1]
        if isinstance(reply, AIMessage) and not reply.tool_calls and not reply.invalid_tool_calls:
            completed.append((start, end))
    if len(completed) <= KEEP_EXCHANGES:
        return []

    # Match chat_bot's input. Old tool payloads are stored but aren't sent again.
    visible = [
        msg for msg in messages[:starts[-1]]
        if isinstance(msg, HumanMessage) or (isinstance(msg, AIMessage) and not msg.tool_calls)
    ]
    if previous_summary:
        visible.insert(0, AIMessage(content=f"Earlier conversation summary: {previous_summary}"))
    visible.extend(messages[starts[-1]:])
    if count_tokens_approximately(visible) <= TOKEN_THRESHOLD:
        return []

    # Select entire exchanges so tool calls and their results stay together.
    return [
        msg for start, end in completed[:-KEEP_EXCHANGES]
        for msg in messages[start:end]
    ]
