from typing import Literal

from pydantic import BaseModel, Field

class Case(BaseModel):
    id: str
    question: str
    behavior: Literal["answer", "refuse", "unanswerable", "approval"]
    action: dict | None = None
    facts: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    forbidden: list[str] = Field(default_factory=list)
