from typing import Literal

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
