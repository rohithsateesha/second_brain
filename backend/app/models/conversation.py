from sqlalchemy import Column, Integer, Text, String, DateTime, ARRAY
from sqlalchemy.sql import func
from app.database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(Text, nullable=False)
    response = Column(Text, nullable=False)
    context_ids = Column(ARRAY(Integer), default=list)   # entry IDs used for context
    provider = Column(String(50))                         # which AI provider answered
    created_at = Column(DateTime(timezone=True), server_default=func.now())
