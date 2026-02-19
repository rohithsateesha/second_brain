export function showToast(message, duration = 2500) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), duration);
}

export function formatDate(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function formatDateTime(isoStr) {
  if (!isoStr) return "";
  return new Date(isoStr).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function moodEmoji(mood) {
  const map = {
    happy: "😊", excited: "🤩", hopeful: "🌟", calm: "😌",
    content: "😌", neutral: "😐", tired: "😴", anxious: "😰",
    frustrated: "😤", sad: "😢", angry: "😠", overwhelmed: "🤯",
  };
  return map[mood] || "💭";
}

export function renderEntryCard(entry, onClick) {
  const meta = entry.ai_meta || {};
  const card = document.createElement("div");
  card.className = "entry-card";
  card.innerHTML = `
    <div class="entry-card-header">
      <span class="entry-date">${formatDate(entry.entry_date)}</span>
      ${meta.mood ? `<span class="entry-mood">${moodEmoji(meta.mood)} ${meta.mood}</span>` : ""}
      ${meta.domain ? `<span class="entry-domain">${meta.domain}</span>` : ""}
    </div>
    <div class="entry-content">${escapeHtml(entry.content)}</div>
    ${meta.brief_summary ? `<div class="entry-summary">${escapeHtml(meta.brief_summary)}</div>` : ""}
  `;
  card.addEventListener("click", () => onClick(entry));
  return card;
}

export function renderEntryModal(entry) {
  const meta = entry.ai_meta || {};
  const modal = document.getElementById("entry-modal");
  const modalDate = document.getElementById("modal-date");
  const modalContent = document.getElementById("modal-content");
  const modalMeta = document.getElementById("modal-meta");
  const modalEntryId = document.getElementById("modal-entry-id");
  modalEntryId.value = entry.id;

  modalDate.textContent = formatDate(entry.entry_date);
  modalContent.textContent = entry.content;

  modalMeta.innerHTML = "";
  const chips = [
    meta.mood && `${moodEmoji(meta.mood)} ${meta.mood}`,
    meta.energy && `⚡ ${meta.energy}/10`,
    meta.domain && meta.domain,
    meta.entry_type && meta.entry_type,
    ...(meta.topics || []).slice(0, 3),
  ].filter(Boolean);

  chips.forEach((chip, i) => {
    const el = document.createElement("span");
    el.className = i < 2 ? "chip accent" : "chip";
    el.textContent = chip;
    modalMeta.appendChild(el);
  });

  modal.classList.add("open");
}

export function renderAIResponse(data, question) {
  const container = document.getElementById("ai-responses");
  const div = document.createElement("div");
  div.className = "ai-response";
  div.innerHTML = `
    <div class="ai-response-header">
      <span class="ai-label">Second Brain</span>
      <span>· used ${data.context_entries_used} entries as context</span>
    </div>
    <div class="ai-response-body">${escapeHtml(data.response)}</div>
    <div class="context-note">Based on your journal history</div>
  `;
  container.prepend(div);
}

export function renderPatterns(patterns) {
  const container = document.getElementById("patterns-list");
  container.innerHTML = "";

  if (!patterns.length) {
    container.innerHTML = `
      <div class="empty-state">
        <div style="font-size:2rem">🔍</div>
        <p>No patterns detected yet.<br>Write at least 10 entries to start seeing patterns.</p>
      </div>`;
    return;
  }

  patterns.forEach((p) => {
    const card = document.createElement("div");
    card.className = "pattern-card";
    card.innerHTML = `
      <div class="pattern-type">${p.pattern_type || "pattern"}</div>
      <div class="pattern-title">${escapeHtml(p.title)}</div>
      ${p.description ? `<div class="pattern-desc">${escapeHtml(p.description)}</div>` : ""}
      <div class="pattern-meta">Detected ${p.occurrence_count}× · Last seen ${formatDateTime(p.last_seen)}</div>
    `;
    container.appendChild(card);
  });
}

export function renderConversations(conversations) {
  const container = document.getElementById("conversation-history");
  container.innerHTML = "";

  if (!conversations.length) return;

  const heading = document.createElement("h3");
  heading.style.cssText = "font-size:0.85rem;color:var(--text-muted);margin-bottom:12px;";
  heading.textContent = "Past conversations";
  container.appendChild(heading);

  conversations.forEach((c) => {
    const item = document.createElement("div");
    item.className = "conversation-item";
    item.innerHTML = `
      <div class="conversation-question">
        <span>${escapeHtml(c.question)}</span>
        <span style="font-size:0.75rem;margin-left:12px;flex-shrink:0">${formatDateTime(c.created_at)}</span>
      </div>
      <div class="conversation-answer">${escapeHtml(c.response)}</div>
    `;
    item.querySelector(".conversation-question").addEventListener("click", () => {
      item.querySelector(".conversation-answer").classList.toggle("open");
    });
    container.appendChild(item);
  });
}

export function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function setLoading(id, state) {
  const el = document.getElementById(id);
  if (el) el.style.display = state ? "block" : "none";
}
