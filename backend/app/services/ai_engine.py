from abc import ABC, abstractmethod
import json
from app.config import settings


class AIProvider(ABC):
    @abstractmethod
    async def complete(self, system_prompt: str, user_message: str) -> str:
        pass


class ClaudeProvider(AIProvider):
    name = "claude"

    def __init__(self):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    async def complete(self, system_prompt: str, user_message: str) -> str:
        response = await self.client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        return response.content[0].text


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def complete(self, system_prompt: str, user_message: str) -> str:
        response = await self.client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content


class GrokProvider(AIProvider):
    name = "grok"

    def __init__(self):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI(
            api_key=settings.XAI_API_KEY,
            base_url="https://api.x.ai/v1",
        )

    async def complete(self, system_prompt: str, user_message: str) -> str:
        response = await self.client.chat.completions.create(
            model="grok-2",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content


def _get_provider() -> AIProvider:
    providers = {
        "claude": ClaudeProvider,
        "openai": OpenAIProvider,
        "grok": GrokProvider,
    }
    cls = providers.get(settings.AI_PROVIDER, ClaudeProvider)
    return cls()


def _parse_json_response(text: str) -> dict | list:
    """Strip markdown code fences and parse JSON."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        cleaned = parts[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    return json.loads(cleaned.strip())


class AIEngine:
    def __init__(self):
        self.provider = _get_provider()
        self.provider_name = self.provider.name

    async def extract_meta(self, content: str) -> dict:
        """Called silently on every new entry. Returns structured metadata."""
        system = (
            "You are a metadata extractor for a private personal journal. "
            "Extract structured metadata from journal entries. "
            "Return ONLY valid JSON — no explanation, no markdown."
        )
        user = f"""Analyze this journal entry and return metadata as JSON:

\"\"\"{content}\"\"\"

Return exactly this JSON structure:
{{
  "mood": "one word — happy/sad/anxious/angry/calm/excited/frustrated/hopeful/tired/overwhelmed/neutral",
  "energy": <integer 1-10>,
  "sentiment": <float -1.0 to 1.0>,
  "topics": ["up to 5 key topics"],
  "people": ["names of people mentioned, empty if none"],
  "domain": "primary life area: work/health/relationships/finance/personal_growth/home/hobbies/other",
  "entry_type": "reflection/goal/vent/idea/event/gratitude/decision",
  "brief_summary": "one sentence, max 15 words"
}}"""

        try:
            response = await self.provider.complete(system, user)
            return _parse_json_response(response)
        except Exception:
            # Fallback if AI or JSON parsing fails — entry is still saved
            return {
                "mood": "neutral",
                "energy": 5,
                "sentiment": 0.0,
                "topics": [],
                "people": [],
                "domain": "other",
                "entry_type": "reflection",
                "brief_summary": content[:80],
            }

    async def ask(
        self,
        question: str,
        context_entries: list[dict],
        pattern_context: list[dict] = None,
    ) -> str:
        """Core decision support. Called when user asks a question."""
        context_str = ""
        for i, entry in enumerate(context_entries, 1):
            meta = entry.get("ai_meta", {})
            context_str += f"\n--- Entry {i} ({entry['entry_date']}) ---\n"
            context_str += f"{entry['content']}\n"
            if meta.get("mood"):
                context_str += f"[mood: {meta['mood']}, energy: {meta.get('energy', '?')}/10, domain: {meta.get('domain', '?')}]\n"

        pattern_str = ""
        if pattern_context:
            pattern_str = "\n\nDetected patterns about this person:\n"
            for p in pattern_context:
                pattern_str += f"- {p['title']}: {p.get('description', '')}\n"

        system = """You are the user's personal second brain — a thoughtful, honest advisor who knows them well through their journal.

Your role when they ask a question:
1. Reference specific things they've actually written (quote their own words)
2. Surface patterns across their entries that are relevant
3. Identify what factors they HAVEN'T mentioned — the blind spots they may be missing
4. Give a clear, direct recommendation with explicit reasoning
5. End with 2-3 clarifying questions that would help them think deeper

Be honest, not validating. Be specific, not generic. Show your reasoning.
Do NOT give action item bullet lists. Write in flowing paragraphs like a trusted advisor."""

        user = f"""The user asks: "{question}"

Relevant journal context:{context_str if context_str else chr(10) + "No relevant past entries found yet — this may be their first entry on this topic."}
{pattern_str}
Respond as their personal advisor. Reference their actual words. Surface blind spots. Give a reasoned recommendation."""

        return await self.provider.complete(system, user)

    async def detect_patterns(self, entries: list[dict]) -> list[dict]:
        """Analyze a batch of entries to find behavioral/emotional patterns."""
        if len(entries) < 5:
            return []

        entries_summary = ""
        for e in entries:
            meta = e.get("ai_meta", {})
            entries_summary += (
                f"Date: {e['entry_date']} | "
                f"Mood: {meta.get('mood', '?')} | "
                f"Energy: {meta.get('energy', '?')}/10 | "
                f"Domain: {meta.get('domain', '?')} | "
                f"Summary: {meta.get('brief_summary', e['content'][:60])}\n"
            )

        system = "You detect behavioral and emotional patterns from personal journal data. Return ONLY valid JSON."
        user = f"""Analyze these journal entries and identify clear, meaningful patterns:

{entries_summary}

Return a JSON array. Only include patterns you're confident about. Empty array [] if no clear patterns.

[
  {{
    "title": "short descriptive name",
    "description": "what the pattern is and why it matters",
    "pattern_type": "temporal/emotional/behavioral/trigger",
    "evidence_summary": "which entries/dates show this"
  }}
]"""

        try:
            response = await self.provider.complete(system, user)
            return _parse_json_response(response)
        except Exception:
            return []

    async def summarize_self(
        self, entries: list[dict], total_count: int, pattern_count: int
    ) -> str:
        """Generate a 'what I know about you' summary."""
        if not entries:
            return "No entries yet. Start writing your thoughts to build your second brain."

        entries_summary = ""
        for e in entries[:30]:
            meta = e.get("ai_meta", {})
            entries_summary += f"- {e['entry_date']}: [{meta.get('mood', '?')} / {meta.get('domain', '?')}] {meta.get('brief_summary', e['content'][:60])}\n"

        system = "You summarize what a second brain system has learned about a person from their journal."
        user = f"""Based on {total_count} total journal entries and {pattern_count} detected patterns, summarize what you know about this person.

Recent entries (most recent first):
{entries_summary}

Write a 3-4 paragraph summary covering:
- What life areas they write about most
- Their emotional patterns and typical mood states
- What seems to be important/recurring in their life
- Any notable trends or shifts you observe

Be specific. Reference actual things from their entries."""

        return await self.provider.complete(system, user)
