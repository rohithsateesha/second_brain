"""
Background processing for new entries.
Runs after save — user never waits for this.
"""
import asyncio
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.entry import Entry
from app.models.pattern import Pattern
from app.services.vector_store import vector_store
from app.services.ai_engine import AIEngine


async def process_entry_background(entry_id: int, content: str):
    """
    Called as a FastAPI BackgroundTask after an entry is saved.
    1. Extract AI metadata
    2. Store embedding in ChromaDB
    3. Check for new patterns every 10 entries
    """
    engine = AIEngine()

    async with AsyncSessionLocal() as db:
        # 1. Extract metadata via AI
        meta = await engine.extract_meta(content)

        # 2. Store embedding in ChromaDB
        embedding_id = vector_store.add_entry(entry_id, content, meta)

        # 3. Update the entry row with metadata + embedding ID
        result = await db.execute(select(Entry).where(Entry.id == entry_id))
        entry = result.scalar_one_or_none()
        if entry:
            entry.ai_meta = meta
            entry.embedding_id = embedding_id
            await db.commit()

        # 4. Run pattern detection every 10 entries
        total = vector_store.count()
        if total > 0 and total % 10 == 0:
            await _detect_and_save_patterns(db, engine)


async def _detect_and_save_patterns(db, engine: AIEngine):
    """
    Pull last 50 entries, ask AI to find patterns, save new ones.
    Existing patterns are updated; new ones are inserted.
    """
    result = await db.execute(
        select(Entry)
        .where(Entry.ai_meta.isnot(None))
        .order_by(Entry.created_at.desc())
        .limit(50)
    )
    entries = result.scalars().all()

    if len(entries) < 5:
        return

    entries_data = [
        {
            "content": e.content,
            "entry_date": str(e.entry_date),
            "ai_meta": e.ai_meta or {},
        }
        for e in entries
    ]

    detected = await engine.detect_patterns(entries_data)

    for p in detected:
        title = p.get("title", "")
        if not title:
            continue

        # Check if pattern already exists
        existing = await db.execute(
            select(Pattern).where(Pattern.title == title)
        )
        existing_pattern = existing.scalar_one_or_none()

        if existing_pattern:
            from sqlalchemy.sql import func
            existing_pattern.occurrence_count += 1
            existing_pattern.last_seen = func.now()
            existing_pattern.description = p.get("description", existing_pattern.description)
        else:
            new_pattern = Pattern(
                title=title,
                description=p.get("description"),
                pattern_type=p.get("pattern_type"),
                evidence={"summary": p.get("evidence_summary", "")},
                occurrence_count=1,
            )
            db.add(new_pattern)

    await db.commit()
