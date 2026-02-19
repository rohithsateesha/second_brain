from sqlalchemy import Column, Integer, Text, String, Boolean, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from app.database import Base


class Pattern(Base):
    __tablename__ = "patterns"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    pattern_type = Column(String(50))   # temporal | emotional | behavioral | trigger

    # entry IDs and quotes that prove this pattern
    evidence = Column(JSONB, default=dict)
    # {
    #   "entry_ids": [3, 7, 12, 19],
    #   "quotes": ["felt trapped again", "same feeling as last monday"],
    #   "summary": "..."
    # }

    first_seen = Column(DateTime(timezone=True), server_default=func.now())
    last_seen = Column(DateTime(timezone=True), server_default=func.now())
    occurrence_count = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)
