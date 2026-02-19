from sqlalchemy import Column, Integer, Text, String, Date, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.database import Base


class Entry(Base):
    __tablename__ = "entries"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)

    # AI populates this automatically after save — never filled by user
    ai_meta = Column(JSONB, default=dict)
    # {
    #   "mood": "anxious",
    #   "energy": 4,
    #   "sentiment": -0.6,
    #   "topics": ["work", "stress"],
    #   "people": ["manager"],
    #   "domain": "work",
    #   "entry_type": "vent",
    #   "brief_summary": "..."
    # }

    embedding_id = Column(String(255))          # ChromaDB document ID

    entry_date = Column(Date, server_default=func.current_date())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
