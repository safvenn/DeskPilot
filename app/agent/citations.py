import json
from pathlib import PureWindowsPath
from typing import Literal

from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field


class AnswerSection(BaseModel):
    text: str = Field(min_length=1, description="One paragraph without citation markers")
    source_ids: list[str] = Field(description="Catalog IDs supporting this paragraph")


class StructuredAnswer(BaseModel):
    sections: list[AnswerSection] = Field(min_length=1)


class Citation(BaseModel):
    id: str
    type: Literal["document", "mcp"]
    source: str
    page: int | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]


def source_catalog(messages) -> dict[str, Citation]:
    """Assign stable, request-local references to successful tool results."""
    catalog = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.status == "error" or not message.name:
            continue
        if message.name != "search_knowledge_base":
            catalog[("mcp", message.name, None)] = None
            continue
        try:
            docs = json.loads(message.text)
        except (ValueError, TypeError):
            continue
        if not isinstance(docs, list):
            continue
        for doc in docs:
            if not isinstance(doc, dict) or not doc.get("page_content"):
                continue
            source = doc.get("source_file") or doc.get("source")
            if not isinstance(source, str) or not source.strip():
                continue
            label = " ".join(PureWindowsPath(source).name.split())
            page = doc.get("page")
            number = page + 1 if type(page) is int and page >= 0 else None
            catalog[("document", label, number)] = None
    return {
        f"S{i}": Citation(id=f"S{i}", type=kind, source=name, page=page)
        for i, (kind, name, page) in enumerate(catalog, 1)
    }


def build_response(answer: StructuredAnswer, sources: dict[str, Citation]) -> ChatResponse:
    used = {}
    paragraphs = []
    for section in answer.sections:
        ids = [key for key in dict.fromkeys(section.source_ids) if key in sources]
        used.update((key, sources[key]) for key in ids)
        markers = "".join(f"[{key}]" for key in ids)
        paragraphs.append(f"{section.text.strip()} {markers}".rstrip())
    return ChatResponse(answer="\n\n".join(paragraphs), citations=list(used.values()))
