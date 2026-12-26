from pydantic import BaseModel, Field

class Case(BaseModel):
    id: str
    question: str
    behavior: str
    facts: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    forbidden: list[str] = Field(default_factory=list)
