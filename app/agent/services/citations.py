import json
import re
from pathlib import PureWindowsPath

from langchain_core.messages import ToolMessage

from app.agent.schemas.response import ChatResponse, Citation, Citations, StructuredAnswer


def catalog_with_evidence(messages):
    """Group passages by display page and assign one source ID per page."""
    catalog = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.status == "error" or not message.name:
            continue
        if message.name != "search_knowledge_base":
            catalog[("mcp", message.name, None)] = []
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
            catalog.setdefault(("document", label, number), []).append(doc["page_content"])
    sources = {
        f"S{i}": Citation(id=f"S{i}", type=kind, source=name, page=page)
        for i, (kind, name, page) in enumerate(catalog, 1)
    }
    return sources, {key: chunks for key, chunks in zip(sources, catalog.values()) if chunks}


def source_catalog(messages) -> dict[str, Citation]:
    return catalog_with_evidence(messages)[0]


def answer_text(text: str, sources: dict[str, Citation]) -> str:
    """Keep model-generated citation markup out of user-visible prose."""
    text = re.split(
        r"(?im)^[ \t]*(?:#{1,6}[ \t]*|\*\*)?(?:sources?|references|citations|tools used)"
        r"(?:\*\*)?[ \t]*(?::|$)", text, maxsplit=1,
    )[0]
    text = re.sub(r"(?i)[ \t]*\[\s*S\d+(?:\s*[,;]\s*S\d+)*\s*\]", "", text)
    for entry in sources.values():
        name = re.escape(entry.source)
        text = re.sub(
            rf"(?i)[ \t]*[\[(]\s*(?:source:\s*)?{name}(?:,\s*(?:p\.?|page)\s*\d+)?\s*[\])]",
            "", text,
        )
        if (entry.type == "document" and "." in entry.source) or "_" in entry.source:
            reference = rf"(?<!\w){name}(?!\w)(?:,\s*(?:p\.|page)\s*\d+)?"
            text = re.sub(rf"(?i)\b(?:according to|as per|based on|using|from)\s+{reference},?\s*", "", text)
            text = re.sub(rf"(?i){reference}", "", text)
    return text.strip()


def build_response(answer: StructuredAnswer, sources: dict[str, Citation]) -> ChatResponse:
    used = [entry for entry in sources.values() if entry.type == "mcp"]
    for section in answer.sections:
        used.extend(sources[key] for key in section.source_ids if key in sources)
    text = "\n\n".join(section.text.strip() for section in answer.sections)
    return ChatResponse(answer=answer_text(text, sources), citations=Citations.from_entries(used))
