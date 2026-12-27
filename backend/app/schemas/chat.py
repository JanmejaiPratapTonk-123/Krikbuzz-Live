from datetime import datetime
from typing import List

from pydantic import BaseModel, Field, field_validator


class CreateChatMessageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Chat message cannot be empty")
        if len(cleaned) > 500:
            raise ValueError("Chat message cannot exceed 500 characters")
        return cleaned


class ChatMessageOut(BaseModel):
    id: str
    match_id: str
    user_id: str
    user_name: str
    text: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatHistoryResponse(BaseModel):
    messages: List[ChatMessageOut]
