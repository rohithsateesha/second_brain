from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    response: str
    context_entries_used: int
    conversation_id: int


class PatternResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    pattern_type: Optional[str]
    occurrence_count: int
    last_seen: datetime

    class Config:
        from_attributes = True


class ConversationResponse(BaseModel):
    id: int
    question: str
    response: str
    context_ids: list[int]
    provider: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
