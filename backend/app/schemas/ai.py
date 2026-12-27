from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class AskMatchRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=300)

    @field_validator("question")
    @classmethod
    def clean_question(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Question cannot be empty")
        return cleaned


class AskMatchResponse(BaseModel):
    answer: str
    intent: str = "unknown"
    grounded: bool = True
    suggested_questions: List[str] = Field(default_factory=list)
