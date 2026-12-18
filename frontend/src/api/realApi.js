import { DOCUMENT_CATEGORIES } from "../lib/docs.js";

const DEFAULT_API_URL = "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(status, message, { sessionGone = false, validation = [] } = {}) {
    super(message);
    this.status = status;
    this.sessionGone = sessionGone;
    this.validation = validation;
  }
}

export const isMockMode = (mode, flag) => mode === "mock" && flag === "1";

function responseError(status, detail, sessionGone) {
  const validation = Array.isArray(detail) ? detail.filter((entry) => entry && typeof entry === "object")
    .map(({ loc, type }) => ({
      path: Array.isArray(loc) ? loc.map(String) : [],
      code: typeof type === "string" ? type : "invalid",
    })) : [];
  const known = typeof detail === "string" && detail.trim();
  let message = known ? detail : "The request could not be completed.";
  if (validation.length) message = "Some information was invalid. Check the values you entered.";
  if (status >= 500) message = "FormGuard’s server is temporarily unavailable. Try again.";
  return new ApiError(status, message, { sessionGone, validation });
}

export function createRealApi(base = DEFAULT_API_URL, fetcher = globalThis.fetch) {
  const baseUrl = (base.trim() || DEFAULT_API_URL).replace(/\/+$/, "");
  let credential = null;

  async function request(path, { sessionId, body, method = "GET", signal, preview = false } = {}) {
    const headers = new Headers();
    const session = sessionId && credential?.id === sessionId ? credential : null;
    if (sessionId && !session) throw new ApiError(401, "This session is no longer available in this browser.", {
      sessionGone: true,
    });
    if (session) headers.set("Authorization", `Bearer ${session.token}`);
    let payload = body;
    if (body !== undefined && !(body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
      payload = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetcher(baseUrl + path, {
        method, headers, body: payload, signal, cache: "no-store", redirect: "error",
      });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw new ApiError(0, "Could not reach FormGuard’s server. Check your connection and try again.");
    }
    if (!response.ok) {
      const detail = (await response.json().catch(() => null))?.detail;
      const gone = Boolean(session && (
        response.status === 401 ||
        (response.status === 404 && detail === "Session not found")
      ));
      if (gone && credential === session) credential = null;
      const safeDetail = session && typeof detail === "string" && detail.includes(session.token)
        ? undefined : detail;
      throw responseError(response.status, safeDetail, gone);
    }
    if (response.status === 204) return null;
    if (preview) {
      if (response.headers.get("Content-Type")?.split(";")[0] !== "image/png") {
        throw new ApiError(502, "The server did not return a PNG preview.");
      }
      return response.blob();
    }
    try {
      return await response.json();
    } catch {
      throw new ApiError(502, "The server returned an unreadable response. Try again.");
    }
  }

  const sessionPath = (id) => `/sessions/${encodeURIComponent(id)}`;
  const protectedRequest = (id, suffix = "", options) =>
    request(sessionPath(id) + suffix, { ...options, sessionId: id });
  const documentPath = (id) => `/documents/${encodeURIComponent(id)}`;

  return {
    mode: "real",
    verificationAvailable: false,
    async createSession() {
      const { id, access_token: token, expires_at: expiresAt } = await request("/sessions", { method: "POST" }) ?? {};
      if (typeof id !== "string" || !id || typeof token !== "string" || !token) {
        throw new ApiError(502, "The server did not provide a usable session.");
      }
      credential = { id, token };
      return { id, expiresAt };
    },
    getSession: (id) => protectedRequest(id),
    saveAnswers: (id, answers) => protectedRequest(id, "/answers", { method: "PUT", body: { answers } }),
    listDocuments: (id) => protectedRequest(id, "/documents"),
    getFields: (id, signal) => protectedRequest(id, "/fields", { signal }),
    saveField: (id, fieldId, update) =>
      protectedRequest(id, `/fields/${encodeURIComponent(fieldId)}`, { method: "PUT", body: update }),
    uploadDocument(id, slot, file) {
      const category = DOCUMENT_CATEGORIES[slot];
      if (!Object.hasOwn(DOCUMENT_CATEGORIES, slot)) throw new ApiError(422, "Choose a supported document category.");
      const body = new FormData();
      body.set("category", category);
      body.set("file", file);
      return protectedRequest(id, "/documents", { method: "POST", body });
    },
    deleteDocument: (id, docId) => protectedRequest(id, documentPath(docId), { method: "DELETE" }),
    previewPage: (id, docId, page, signal) =>
      protectedRequest(id, `${documentPath(docId)}/pages/${page}.png`, { signal, preview: true }),
    async deleteSession(id) {
      const result = await protectedRequest(id, "", { method: "DELETE" });
      if (credential?.id === id) credential = null;
      return result;
    },
    async check() {
      throw new ApiError(501, "Scholarship verification is not yet available.");
    },
    forgetSession(id) {
      if (credential?.id === id) credential = null;
    },
  };
}
