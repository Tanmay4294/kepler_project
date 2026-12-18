import { mock } from "./mockApi.js";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const MOCK = import.meta.env.MODE === "mock" && import.meta.env.VITE_USE_MOCK === "1";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// Some backend revisions issue a bearer credential alongside the session ID.
let credential;

async function call(path, options = {}) {
  const headers = new Headers(options.headers);
  if (credential && path.split("/")[2] === credential.id) {
    headers.set("Authorization", `Bearer ${credential.token}`);
  }
  const res = await fetch(BASE + path, { ...options, headers });
  if (!res.ok) {
    if (res.status === 404 && credential?.id === path.split("/")[2]) credential = null;
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body.detail ?? "Something went wrong. Try again.");
  }
  return res.status === 204 ? null : res.json();
}

const json = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const real = {
  async createSession() {
    const session = await call("/sessions", { method: "POST" });
    const id = session.session_id ?? session.id;
    if (typeof id !== "string" || !id) {
      throw new ApiError(502, "The server did not return a session ID.");
    }
    credential = session.access_token ? { id, token: session.access_token, wrappedAnswers: !session.session_id } : null;
    return { session_id: id };
  },
  saveAnswers(id, answers) {
    const wrapped = credential?.id === id && credential.wrappedAnswers;
    return call(`/sessions/${id}/answers`, json("PUT", wrapped ? { answers } : answers));
  },
  uploadDocument: (id, slot, file) => {
    const form = new FormData();
    form.append("slot", slot);
    form.append("file", file);
    return call(`/sessions/${id}/documents`, { method: "POST", body: form });
  },
  getFields: (id) => call(`/sessions/${id}/fields`),
  saveFields: (id, fields) => call(`/sessions/${id}/fields`, json("PUT", fields)),
  check: (id) => call(`/sessions/${id}/check`, { method: "POST" }),
  async deleteSession(id) {
    try {
      return await call(`/sessions/${id}`, { method: "DELETE" });
    } finally {
      if (credential?.id === id) credential = null;
    }
  },
  pageUrl: (id, doc, page) =>
    `${BASE}/sessions/${id}/documents/${doc}/pages/${page}.png`,
};

export const api = MOCK ? mock : real;
