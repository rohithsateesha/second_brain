const BASE = "http://localhost:8000/api";

async function request(method, path, body = null) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body) opts.body = JSON.stringify(body);

  const res = await fetch(BASE + path, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  // Entries
  createEntry: (content, entry_date = null) =>
    request("POST", "/entries", { content, entry_date }),

  listEntries: (params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null))
    ).toString();
    return request("GET", `/entries${qs ? "?" + qs : ""}`);
  },

  searchEntries: (q) =>
    request("GET", `/entries/search?q=${encodeURIComponent(q)}`),

  getEntry: (id) => request("GET", `/entries/${id}`),

  deleteEntry: (id) => request("DELETE", `/entries/${id}`),

  // AI
  ask: (question) => request("POST", "/ai/ask", { question }),

  getPatterns: () => request("GET", "/ai/patterns"),

  getConversations: () => request("GET", "/ai/conversations"),

  aboutMe: () => request("GET", "/ai/about-me"),
};
