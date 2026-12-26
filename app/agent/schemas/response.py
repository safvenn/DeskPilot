from typing import Literal

from pydantic import BaseModel, Field, field_validator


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


class DocumentSource(BaseModel):
    source: str
    page: int | None = None


class Citations(BaseModel):
    tools: list[str] = Field(default_factory=list)
    sources: list[DocumentSource] = Field(default_factory=list)

    @classmethod
    def from_entries(cls, entries):
        tools = {}
        sources = {}
        for entry in entries:
            if entry.type == "mcp":
                tools[entry.source] = None
            else:
                sources[(entry.source, entry.page)] = DocumentSource(source=entry.source, page=entry.page)
        return cls(tools=list(tools), sources=list(sources.values()))


class ChatResponse(BaseModel):
    answer: str
    citations: Citations = Field(default_factory=Citations)

    @field_validator("citations", mode="before")
    @classmethod
    def read_previous_checkpoints(cls, value):
        if isinstance(value, list):
            return Citations.from_entries(Citation.model_validate(item) for item in value)
        return value
