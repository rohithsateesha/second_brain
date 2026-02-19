from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional


class EntryCreate(BaseModel):
    content: str
    entry_date: Optional[date] = None   # defaults to today; user can backdate


class EntryResponse(BaseModel):
    id: int
    content: str
    ai_meta: dict
    entry_date: date
    created_at: datetime

    class Config:
        from_attributes = True


class EntryListResponse(BaseModel):
    entries: list[EntryResponse]
    total: int
