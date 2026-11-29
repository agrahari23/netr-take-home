"""POST /api/ask request and response."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.ask_service.dtos.evidence import Evidence
from app.config.ask import MAX_QUESTION_CHARS

SESSION_ID = r"^[0-9a-f]{32}$"


class AskIn(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_CHARS)
    session_id: Optional[str] = Field(None, pattern=SESSION_ID, description="from the previous answer; omit to start a chat")

    @field_validator("question")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = " ".join("".join(c if c.isprintable() else " " for c in v).split())
        if not v:
            raise ValueError("type a question first")
        return v


class ResetIn(BaseModel):
    session_id: str = Field(pattern=SESSION_ID)


class AskOut(BaseModel):
    session_id: str
    status: Literal["answered", "declined", "blocked", "unverified"] = Field(
        description="answered = every number was found in `evidence`; declined = the data can't answer this; "
                    "blocked = refused before reaching the model; unverified = the draft failed the number "
                    "check (or never finished), so it is not shown")
    answer: str
    evidence: List[Evidence] = []
    suggestions: List[str] = Field(default=[], description="questions to ask next, each answerable from this data")
    memory_expired: bool = Field(False, description="the chat sent was no longer remembered, so this started a new one")
