from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.conversation import Conversation
from app.models.pattern import Pattern
from app.models.entry import Entry
from app.schemas.ai import AskRequest, AskResponse, PatternResponse, ConversationResponse

router = APIRouter()


@router.post("/ask", response_model=AskResponse)
async def ask(data: AskRequest, db: AsyncSession = Depends(get_db)):
    from app.services.vector_store import vector_store
    from app.services.ai_engine import AIEngine

    # 1. Find relevant past entries via semantic search
    entry_ids = vector_store.search(data.question, n_results=20)

    context_entries = []
    if entry_ids:
        result = await db.execute(select(Entry).where(Entry.id.in_(entry_ids)))
        entries = result.scalars().all()
        id_to_entry = {e.id: e for e in entries}
        # Preserve relevance order
        for eid in entry_ids:
            if eid in id_to_entry:
                e = id_to_entry[eid]
                context_entries.append({
                    "id": e.id,
                    "content": e.content,
                    "entry_date": str(e.entry_date),
                    "ai_meta": e.ai_meta or {},
                })

    # 2. Pull active patterns for extra context
    pattern_result = await db.execute(
        select(Pattern).where(Pattern.is_active == True).limit(10)
    )
    patterns = pattern_result.scalars().all()
    pattern_context = [
        {"title": p.title, "description": p.description}
        for p in patterns
    ]

    # 3. Ask AI
    engine = AIEngine()
    response = await engine.ask(data.question, context_entries, pattern_context)

    # 4. Save conversation
    conversation = Conversation(
        question=data.question,
        response=response,
        context_ids=[e["id"] for e in context_entries],
        provider=engine.provider_name,
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)

    return AskResponse(
        response=response,
        context_entries_used=len(context_entries),
        conversation_id=conversation.id,
    )


@router.get("/patterns", response_model=list[PatternResponse])
async def get_patterns(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pattern)
        .where(Pattern.is_active == True)
        .order_by(Pattern.last_seen.desc())
    )
    return result.scalars().all()


@router.get("/conversations", response_model=list[ConversationResponse])
async def get_conversations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation).order_by(Conversation.created_at.desc()).limit(50)
    )
    return result.scalars().all()


@router.get("/about-me")
async def about_me(db: AsyncSession = Depends(get_db)):
    """What the AI knows about you so far — a summary of your patterns and meta."""
    from app.services.vector_store import vector_store
    from app.services.ai_engine import AIEngine
    from sqlalchemy import func

    entry_count = (await db.execute(select(func.count(Entry.id)))).scalar()
    pattern_count = (await db.execute(
        select(func.count(Pattern.id)).where(Pattern.is_active == True)
    )).scalar()

    # Get recent entries for AI to summarize
    result = await db.execute(
        select(Entry).order_by(Entry.created_at.desc()).limit(50)
    )
    recent = result.scalars().all()

    entries_data = [
        {"content": e.content, "entry_date": str(e.entry_date), "ai_meta": e.ai_meta or {}}
        for e in recent
    ]

    engine = AIEngine()
    summary = await engine.summarize_self(entries_data, entry_count, pattern_count)

    return {
        "total_entries": entry_count,
        "active_patterns": pattern_count,
        "summary": summary,
    }
