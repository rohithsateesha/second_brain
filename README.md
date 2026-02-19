# Second Brain

A personal journal and AI decision support system. Record your thoughts passively — ask questions when you need insight.

## Setup

### 1. Start PostgreSQL
```bash
docker-compose up -d
```

### 2. Create virtual environment & install dependencies
```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment
```bash
cp .env.example .env
# Edit .env and add your AI API key
```

### 4. Run database migrations
```bash
alembic upgrade head
```

### 5. Start the server
```bash
uvicorn app.main:app --reload
```

### 6. Open the app
- Frontend: open `frontend/index.html` in your browser (or visit `http://localhost:8000`)
- API docs: `http://localhost:8000/docs`

## AI Providers

Set `AI_PROVIDER` in `.env` to one of: `claude`, `openai`, `grok`

Add the corresponding API key.

## Usage

1. **Record thoughts**: Type anything into the text area. The system silently learns.
2. **Ask questions**: Use the "Ask AI" tab when you need a decision, insight, or advice.
3. **View patterns**: See what the AI has detected about your habits and trends.
