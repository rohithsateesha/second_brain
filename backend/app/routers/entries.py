from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, cast
from sqlalchemy.dialects.postgresql import JSONB
from datetime import date
from typing import Optional

from app.database import get_db
from app.models.entry import Entry
from app.schemas.entry import EntryCreate, EntryResponse, EntryListResponse
from app.services.meta_extractor import process_entry_background

router = APIRouter()


@router.post("/", response_model=EntryResponse, status_code=201)
async def create_entry(
    data: EntryCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    entry = Entry(
        content=data.content,
        entry_date=data.entry_date or date.today(),
        ai_meta={},
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    # Process silently in background — user gets instant response
    background_tasks.add_task(process_entry_background, entry.id, entry.content)

    return entry


@router.get("/", response_model=EntryListResponse)
async def list_entries(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    domain: Optional[str] = Query(None),
    mood: Optional[str] = Query(None),
    from_date: Optional[date] = Query(None),
    to_date: Optional[date] = Query(None),
):
    query = select(Entry).order_by(Entry.entry_date.desc(), Entry.created_at.desc())

    if domain:
        query = query.where(Entry.ai_meta["domain"].astext == domain)
    if mood:
        query = query.where(Entry.ai_meta["mood"].astext == mood)
    if from_date:
        query = query.where(Entry.entry_date >= from_date)
    if to_date:
        query = query.where(Entry.entry_date <= to_date)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar()

    result = await db.execute(query.limit(limit).offset(offset))
    entries = result.scalars().all()

    return EntryListResponse(entries=list(entries), total=total)


@router.get("/search", response_model=EntryListResponse)
async def search_entries(
    q: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(20, le=50),
):
    from app.services.vector_store import vector_store

    entry_ids = vector_store.search(q, n_results=limit)
    if not entry_ids:
        return EntryListResponse(entries=[], total=0)

    result = await db.execute(select(Entry).where(Entry.id.in_(entry_ids)))
    entries = result.scalars().all()

    # Preserve relevance order from vector search
    id_to_entry = {e.id: e for e in entries}
    ordered = [id_to_entry[eid] for eid in entry_ids if eid in id_to_entry]

    return EntryListResponse(entries=ordered, total=len(ordered))


@router.get("/{entry_id}", response_model=EntryResponse)
async def get_entry(entry_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Entry).where(Entry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    return entry


@router.delete("/{entry_id}", status_code=204)
async def delete_entry(entry_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Entry).where(Entry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")

    if entry.embedding_id:
        from app.services.vector_store import vector_store
        vector_store.delete_entry(entry.embedding_id)

    await db.delete(entry)
    await db.commit()
