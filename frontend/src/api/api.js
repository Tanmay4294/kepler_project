import { mock } from "./mockApi.js";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const MOCK = import.meta.env.MODE === "mock" && import.meta.env.VITE_USE_MOCK === "1";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function call(path, options = {}) {
  const res = await fetch(BASE + path, options);
  if (!res.ok) {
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
  createSession: () => call("/sessions", { method: "POST" }),
  saveAnswers: (id, answers) => call(`/sessions/${id}/answers`, json("PUT", answers)),
  uploadDocument: (id, slot, file) => {
    const form = new FormData();
    form.append("slot", slot);
    form.append("file", file);
    return call(`/sessions/${id}/documents`, { method: "POST", body: form });
  },
  getFields: (id) => call(`/sessions/${id}/fields`),
  saveFields: (id, fields) => call(`/sessions/${id}/fields`, json("PUT", fields)),
  check: (id) => call(`/sessions/${id}/check`, { method: "POST" }),
  deleteSession: (id) => call(`/sessions/${id}`, { method: "DELETE" }),
  pageUrl: (id, doc, page) =>
    `${BASE}/sessions/${id}/documents/${doc}/pages/${page}.png`,
};

export const api = MOCK ? mock : real;
