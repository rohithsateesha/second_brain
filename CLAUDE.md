# CLAUDE.md — Second Brain Project Context

This file exists so any AI assistant can understand this project immediately before making changes.
Read this fully before touching any code.

---

## What This Is

A **personal journal and AI decision support system**. Single user (the owner). Not a SaaS product.

### Core Philosophy (Do Not Violate)
1. **Capture silently** — user writes, system saves instantly, AI processes in the background
2. **Advise on demand** — AI only gives insight when user explicitly asks a question
3. **No unsolicited suggestions** — never auto-surface action items, tips, or prompts
4. **Learn over time** — every entry builds a memory; patterns emerge automatically
5. **Decision support is the output** — when asked, AI surfaces what the user missed, references their own words, shows reasoning

The app has three tabs: **Journal** (write + browse), **Ask AI** (question → reasoned response), **Patterns** (auto-detected behavioral patterns).

---

## Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| API | FastAPI (Python, async) | Runs on port 8000 |
| ORM | SQLAlchemy 2.0 async | Uses `AsyncSession` everywhere |
| DB | PostgreSQL 16 | Same DB for dev and prod. Dev via Docker. |
| Migrations | Alembic | Config in `backend/alembic.ini` |
| Vector store | ChromaDB | Local, persistent. Singleton in `services/vector_store.py` |
| AI | Multi-provider abstraction | Claude / OpenAI / Grok — set via `AI_PROVIDER` env var |
| Frontend | Vanilla HTML/CSS/JS | ES modules (`type="module"`). No framework. |

---

## Project Structure

```
second_brain/
├── CLAUDE.md                        ← you are here
├── docker-compose.yml               ← PostgreSQL only
├── .gitignore
├── README.md
├── data/                            ← gitignored. PostgreSQL + ChromaDB live here
│   ├── postgres/
│   └── chroma/
├── backend/
│   ├── requirements.txt
│   ├── .env.example                 ← copy to .env, fill API keys
│   ├── alembic.ini                  ← points to postgresql+asyncpg://...
│   ├── alembic/
│   │   ├── env.py                   ← imports all models for autogenerate
│   │   ├── script.py.mako
│   │   └── versions/               ← migration files go here
│   ├── tests/
│   └── app/
│       ├── __init__.py
│       ├── main.py                  ← FastAPI app, CORS, mounts frontend at /
│       ├── config.py                ← Pydantic Settings, reads .env
│       ├── database.py              ← async engine, AsyncSessionLocal, Base, get_db
│       ├── models/
│       │   ├── __init__.py          ← exports Entry, Conversation, Pattern
│       │   ├── entry.py             ← main table
│       │   ├── conversation.py      ← Q&A history
│       │   └── pattern.py          ← AI-detected behavioral patterns
│       ├── schemas/
│       │   ├── entry.py             ← EntryCreate, EntryResponse, EntryListResponse
│       │   └── ai.py                ← AskRequest, AskResponse, PatternResponse, ConversationResponse
│       ├── routers/
│       │   ├── entries.py           ← /api/entries — CRUD + semantic search
│       │   └── ai.py                ← /api/ai — ask, patterns, conversations, about-me
│       ├── services/
│       │   ├── vector_store.py      ← ChromaDB singleton (VectorStore class + `vector_store` instance)
│       │   ├── ai_engine.py         ← AIEngine class + provider abstraction
│       │   └── meta_extractor.py    ← background task: extract meta + embed + detect patterns
│       └── utils/
│           └── __init__.py
└── frontend/
    ├── index.html                   ← single page app, 3 tabs
    ├── css/style.css                ← dark theme, mobile-responsive, CSS variables
    └── js/
        ├── api.js                   ← all fetch() calls to backend. export `api` object.
        ├── app.js                   ← tab switching, event listeners, orchestration
        └── ui.js                    ← pure render functions, no API calls
```

---

## Database Schema

### `entries` table
```
id           SERIAL PK
content      TEXT NOT NULL          — raw user text, never modified
ai_meta      JSONB DEFAULT {}       — AI populates this in background, never user
embedding_id VARCHAR(255)           — ChromaDB doc ID for this entry
entry_date   DATE                   — defaults to today, user can backdate
created_at   TIMESTAMPTZ
updated_at   TIMESTAMPTZ
```

**`ai_meta` JSONB shape** (always this exact structure):
```json
{
  "mood":          "anxious",
  "energy":        4,
  "sentiment":     -0.6,
  "topics":        ["work", "stress", "deadline"],
  "people":        ["manager", "wife"],
  "domain":        "work",
  "entry_type":    "vent",
  "brief_summary": "Stressed about upcoming performance review"
}
```
- `mood`: one of `happy/sad/anxious/angry/calm/excited/frustrated/hopeful/tired/overwhelmed/neutral`
- `energy`: integer 1–10
- `sentiment`: float -1.0 to 1.0
- `domain`: one of `work/health/relationships/finance/personal_growth/home/hobbies/other`
- `entry_type`: one of `reflection/goal/vent/idea/event/gratitude/decision`

### `conversations` table
```
id           SERIAL PK
question     TEXT NOT NULL          — what the user asked
response     TEXT NOT NULL          — full AI response
context_ids  INTEGER[]              — entry IDs used as context
provider     VARCHAR(50)            — which AI provider answered
created_at   TIMESTAMPTZ
```

### `patterns` table
```
id                SERIAL PK
title             VARCHAR(255)       — short name e.g. "Sunday evening anxiety"
description       TEXT               — human-readable explanation
pattern_type      VARCHAR(50)        — temporal/emotional/behavioral/trigger
evidence          JSONB              — {"summary": "...", "entry_ids": [...]}
first_seen        TIMESTAMPTZ
last_seen         TIMESTAMPTZ
occurrence_count  INTEGER DEFAULT 1
is_active         BOOLEAN DEFAULT TRUE
```

---

## How the AI Pipeline Works

### On every new entry (background, user doesn't wait):
```
POST /api/entries
  → Entry saved to DB immediately (ai_meta = {})
  → BackgroundTask: process_entry_background(entry_id, content)
      → AIEngine.extract_meta(content)     — one AI call, returns ai_meta dict
      → VectorStore.add_entry(...)          — embed + store in ChromaDB
      → Entry row updated with ai_meta + embedding_id
      → If total entries % 10 == 0: detect_patterns() runs
```

### On user question (POST /api/ai/ask):
```
question text
  → VectorStore.search(question, n=20)     — semantic similarity search
  → fetch those Entry rows from PostgreSQL  — get content + ai_meta
  → fetch active Patterns                  — inject as extra context
  → AIEngine.ask(question, entries, patterns)
      → builds prompt with: entries' content, mood, date + patterns
      → AI reasons: quotes user, surfaces blind spots, gives recommendation
  → save Conversation row
  → return response
```

### Pattern detection (every 10 entries, automatic):
```
→ fetch last 50 entries with ai_meta
→ AIEngine.detect_patterns(entries)
→ for each detected pattern:
    → if title exists in DB: update occurrence_count + last_seen
    → else: insert new Pattern row
```

---

## AI Provider System

`backend/app/services/ai_engine.py` — the only file to change when adding a new provider.

```python
class AIProvider(ABC):
    name: str
    async def complete(self, system_prompt: str, user_message: str) -> str: ...

# Current providers: ClaudeProvider, OpenAIProvider, GrokProvider
# Active provider set by AI_PROVIDER env var
```

**To add a new provider** (e.g. Gemini):
1. Add class `GeminiProvider(AIProvider)` in `ai_engine.py`
2. Add `"gemini": GeminiProvider` to the `providers` dict in `_get_provider()`
3. Add `GEMINI_API_KEY` to `config.py` Settings and `.env.example`
4. Add `"gemini"` to the `Literal` type in `config.py`

**Current models used:**
- Claude: `claude-sonnet-4-6`
- OpenAI: `gpt-4o`
- Grok: `grok-2`

---

## Key Architectural Decisions

### Why JSONB instead of separate category/mood/tag tables?
AI extracts all metadata automatically — the schema can't be rigid. JSONB lets us add new fields
to `ai_meta` without migrations. PostgreSQL JSON operators let us filter by JSONB fields:
```python
Entry.ai_meta["domain"].astext == "work"   # works in SQLAlchemy
```

### Why ChromaDB as a singleton?
ChromaDB's `PersistentClient` writes to disk. One instance is created at module import
(`vector_store = VectorStore()` at bottom of `vector_store.py`) and shared across all requests.
Do not instantiate `VectorStore()` elsewhere — import `vector_store` from `services/vector_store.py`.

### Why `BackgroundTasks` for AI processing?
Entry save is instant. AI extraction takes 1-3 seconds. User should never wait.
`ai_meta` starts as `{}` and is filled after the background task completes.
Frontend should handle entries where `ai_meta` may be empty `{}`.

### Why vanilla JS (no React)?
Speed of iteration. This is a personal tool. If mobile app is needed later, it will be
React Native using the same backend API — not code-sharing with this frontend.

### Why same PostgreSQL for dev and prod?
SQLite → PostgreSQL migrations are painful. Docker makes local Postgres trivial.
Never use SQLite in this project.

---

## Environment Variables

```env
DATABASE_URL=postgresql+asyncpg://second_brain:second_brain@localhost:5432/second_brain
CHROMA_PATH=../data/chroma
AI_PROVIDER=claude         # claude | openai | grok
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
XAI_API_KEY=
```

`config.py` uses Pydantic Settings — reads from `.env` file in the `backend/` directory.
The server is started from inside `backend/` so `.env` must be there.

---

## API Endpoints

### Entries (`/api/entries`)
| Method | Path | What it does |
|--------|------|--------------|
| POST | `/` | Create entry. Returns immediately. AI runs in background. |
| GET | `/` | List entries. Query params: `limit`, `offset`, `domain`, `mood`, `from_date`, `to_date` |
| GET | `/search?q=` | Semantic search via ChromaDB. Returns relevance-ordered entries. |
| GET | `/{id}` | Single entry |
| DELETE | `/{id}` | Deletes from DB + removes embedding from ChromaDB |

### AI (`/api/ai`)
| Method | Path | What it does |
|--------|------|--------------|
| POST | `/ask` | Takes `{"question": "..."}`. Returns full AI response with context. |
| GET | `/patterns` | Active patterns, ordered by last_seen |
| GET | `/conversations` | Last 50 Q&A sessions |
| GET | `/about-me` | AI summary of what it knows about the user |

### Other
| Method | Path | What it does |
|--------|------|--------------|
| GET | `/api/health` | `{"status": "ok"}` |
| GET | `/` | Serves `frontend/index.html` |
| GET | `/docs` | FastAPI Swagger UI — use this to test endpoints |

---

## Frontend Architecture

Three JS files with clear separation:
- **`api.js`** — only file that calls `fetch()`. Exports `api` object. No DOM access.
- **`ui.js`** — only file that touches the DOM to render things. No `fetch()` calls. Pure functions.
- **`app.js`** — orchestrator. Imports both. Handles events, calls API, passes results to UI renderers.

All three use ES modules (`import`/`export`). `index.html` loads `app.js` with `type="module"`.

**Important:** The frontend is served directly from `frontend/` as static files by FastAPI.
No build step. No bundler. Changes to JS/HTML/CSS take effect immediately on reload.

---

## Development Commands

```bash
# Start PostgreSQL
docker-compose up -d

# Activate virtualenv (from backend/)
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Create + run migrations (from backend/)
alembic revision --autogenerate -m "description"
alembic upgrade head

# Start server (from backend/)
uvicorn app.main:app --reload

# API docs
open http://localhost:8000/docs
```

---

## Rules When Making Changes

### Always do:
- Run `alembic revision --autogenerate -m "..."` after any model change
- Keep `ai_meta` JSONB shape consistent with the structure documented above
- Keep frontend split: API calls in `api.js`, DOM in `ui.js`, orchestration in `app.js`
- Import the `vector_store` singleton — never create a new `VectorStore()` instance
- Handle empty `ai_meta = {}` in frontend (entries being processed may not have it yet)

### Never do:
- Add user-facing forms for mood/category/tags — AI fills these, user never does
- Return action items automatically from the AI — only when user explicitly asks
- Use SQLite for anything — always PostgreSQL
- Create a new `VectorStore()` — use the singleton `from app.services.vector_store import vector_store`
- Add synchronous blocking calls in async route handlers
- Put business logic in routers — routers call services, services do the work

### Adding a new API endpoint:
1. Add route to appropriate router (`entries.py` or `ai.py`)
2. Add Pydantic schema to `schemas/` if needed
3. Business logic goes in `services/`, not in the router function
4. Add corresponding `api.xxx()` method to `frontend/js/api.js`

### Adding a new model:
1. Create `backend/app/models/yourmodel.py`
2. Import it in `backend/app/models/__init__.py`
3. Import it in `backend/alembic/env.py` (so Alembic sees it)
4. Run `alembic revision --autogenerate -m "add yourmodel"`
5. Run `alembic upgrade head`

---

## Planned Future Features (Not Yet Built)

These are planned — don't build them unless asked, but design changes with these in mind:

| Feature | Notes |
|---------|-------|
| Voice input | Whisper API → transcribe → same entry flow |
| Photo capture | Store in `data/media/`, embed with CLIP, link to entry |
| Android app | React Native, uses same FastAPI backend API |
| AWS deployment | ECS (backend) + RDS PostgreSQL + Pinecone (vector) + CloudFront (frontend) |
| Auth | Single-user for now. If multi-user added, all DB queries need user_id filter. |

---

## Common Gotchas

1. **ChromaDB metadata values** must be `str/int/float/bool` — no lists or dicts.
   The `VectorStore.add_entry()` method flattens lists to comma-joined strings before storing.

2. **`ai_meta` is `{}` right after save** — the background task fills it. Frontend must
   handle entries with empty `ai_meta` gracefully (skip mood/domain chips, etc.).

3. **Alembic uses asyncpg** — `alembic/env.py` uses `async_engine_from_config`.
   The sync Alembic CLI triggers `asyncio.run()` internally. Don't change this.

4. **Frontend is ES modules** — `import`/`export` requires a server (CORS). Opening
   `index.html` directly from filesystem may fail. Use `http://localhost:8000` instead.
   The frontend is mounted at `/` in FastAPI (`html=True`). API routes are registered first
   so `/api/*` is never caught by the static file handler.

5. **`/api/entries/search` must be declared before `/{entry_id}`** in the router —
   otherwise FastAPI routes `search` as an entry ID. This ordering is already correct.

6. **Pattern detection fires every 10 entries** (when `vector_store.count() % 10 == 0`).
   This is approximate — ChromaDB count is total embeddings, not total DB entries.
