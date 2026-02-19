import { api } from "./api.js";
import {
  showToast,
  renderEntryCard,
  renderEntryModal,
  renderAIResponse,
  renderPatterns,
  renderConversations,
  setLoading,
} from "./ui.js";

// ── State ──────────────────────────────────────────────────────────
let currentTab = "journal";
let searchTimeout = null;

// ── Tab Navigation ─────────────────────────────────────────────────
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    const target = tab.dataset.tab;
    switchTab(target);
  });
});

function switchTab(name) {
  currentTab = name;
  document.querySelectorAll(".tab").forEach((t) =>
    t.classList.toggle("active", t.dataset.tab === name)
  );
  document.querySelectorAll(".panel").forEach((p) =>
    p.classList.toggle("active", p.id === name + "-panel")
  );

  if (name === "journal") loadEntries();
  if (name === "ask") loadConversations();
  if (name === "patterns") loadPatterns();
}

// ── Journal Panel ──────────────────────────────────────────────────
const entryTextarea = document.getElementById("entry-textarea");
const recordBtn = document.getElementById("record-btn");
const charCount = document.getElementById("char-count");

entryTextarea.addEventListener("input", () => {
  charCount.textContent = entryTextarea.value.length + " chars";
  recordBtn.disabled = entryTextarea.value.trim().length === 0;
});

recordBtn.addEventListener("click", async () => {
  const content = entryTextarea.value.trim();
  if (!content) return;

  recordBtn.disabled = true;
  recordBtn.innerHTML = `<span class="spinner"></span>Saving...`;

  try {
    await api.createEntry(content);
    entryTextarea.value = "";
    charCount.textContent = "0 chars";
    showToast("Saved. AI is processing in the background.");
    await loadEntries();
  } catch (err) {
    showToast("Error: " + err.message);
  } finally {
    recordBtn.disabled = false;
    recordBtn.textContent = "Record";
  }
});

// Search
const searchInput = document.getElementById("search-input");
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    const q = searchInput.value.trim();
    if (q.length > 2) {
      searchEntries(q);
    } else if (q.length === 0) {
      loadEntries();
    }
  }, 400);
});

async function loadEntries() {
  setLoading("entries-loading", true);
  const list = document.getElementById("entries-list");
  list.innerHTML = "";

  try {
    const data = await api.listEntries({ limit: 50 });
    setLoading("entries-loading", false);

    if (!data.entries.length) {
      list.innerHTML = `
        <div class="empty-state">
          <div style="font-size:2rem">📝</div>
          <p>No entries yet.<br>Write your first thought above.</p>
        </div>`;
      return;
    }

    data.entries.forEach((entry) => {
      list.appendChild(renderEntryCard(entry, openEntryModal));
    });
  } catch (err) {
    setLoading("entries-loading", false);
    showToast("Failed to load entries: " + err.message);
  }
}

async function searchEntries(q) {
  setLoading("entries-loading", true);
  const list = document.getElementById("entries-list");
  list.innerHTML = "";

  try {
    const data = await api.searchEntries(q);
    setLoading("entries-loading", false);

    if (!data.entries.length) {
      list.innerHTML = `<div class="empty-state"><p>No entries found for "${q}"</p></div>`;
      return;
    }

    data.entries.forEach((entry) => {
      list.appendChild(renderEntryCard(entry, openEntryModal));
    });
  } catch (err) {
    setLoading("entries-loading", false);
    showToast("Search failed: " + err.message);
  }
}

// ── Entry Modal ────────────────────────────────────────────────────
function openEntryModal(entry) {
  renderEntryModal(entry);
}

document.getElementById("modal-close").addEventListener("click", () => {
  document.getElementById("entry-modal").classList.remove("open");
});

document.getElementById("modal-delete").addEventListener("click", async () => {
  const id = document.getElementById("modal-entry-id").value;
  if (!id) return;
  if (!confirm("Delete this entry?")) return;

  try {
    await api.deleteEntry(parseInt(id));
    document.getElementById("entry-modal").classList.remove("open");
    showToast("Entry deleted.");
    await loadEntries();
  } catch (err) {
    showToast("Delete failed: " + err.message);
  }
});

document.getElementById("entry-modal").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) {
    e.currentTarget.classList.remove("open");
  }
});

// ── Ask AI Panel ───────────────────────────────────────────────────
const askTextarea = document.getElementById("ask-textarea");
const askBtn = document.getElementById("ask-btn");

askTextarea.addEventListener("input", () => {
  askBtn.disabled = askTextarea.value.trim().length === 0;
});

askBtn.addEventListener("click", async () => {
  const question = askTextarea.value.trim();
  if (!question) return;

  askBtn.disabled = true;
  askBtn.innerHTML = `<span class="spinner"></span>Thinking...`;

  try {
    const data = await api.ask(question);
    renderAIResponse(data, question);
    askTextarea.value = "";
    askBtn.disabled = true;
  } catch (err) {
    showToast("Error: " + err.message);
  } finally {
    askBtn.textContent = "Ask";
    askBtn.disabled = askTextarea.value.trim().length === 0;
  }
});

async function loadConversations() {
  try {
    const convs = await api.getConversations();
    renderConversations(convs);
  } catch (err) {
    // Non-critical
  }
}

// ── Patterns Panel ─────────────────────────────────────────────────
async function loadPatterns() {
  setLoading("patterns-loading", true);
  try {
    const patterns = await api.getPatterns();
    setLoading("patterns-loading", false);
    renderPatterns(patterns);
  } catch (err) {
    setLoading("patterns-loading", false);
    showToast("Failed to load patterns: " + err.message);
  }
}

// ── Init ───────────────────────────────────────────────────────────
switchTab("journal");
