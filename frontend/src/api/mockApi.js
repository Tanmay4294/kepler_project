import fixtures from "./fixtures.json";
import { DOCUMENT_CATEGORIES } from "../lib/docs.js";
import { ApiError } from "./realApi.js";

const wait = (ms = 200) => new Promise((resolve) => setTimeout(resolve, ms));
const norm = (value) => String(value ?? "").trim().replace(/\s+/g, " ").toUpperCase();

let sessionId;
let answers = {};
let documents = [];
let fields = [];

function requireSession(id) {
  if (!sessionId || id !== sessionId) throw new ApiError(404, "Session not found", { sessionGone: true });
}

function mockField(fixture, doc) {
  const { x, y, w, h } = fixture.box;
  return {
    id: `${doc.id}-${fixture.id}`,
    document_id: doc.id,
    category: doc.category,
    key: fixture.key === "annual_income" ? "annual_family_income" : fixture.key,
    status: fixture.needs_review ? "ambiguous" : "pending",
    candidates: [{
      original_value: fixture.value,
      normalized_value: fixture.needs_review ? null : fixture.value,
      punctuation_repaired: false,
      evidence: {
        document_id: doc.id, page_number: 1, bbox: [x, y, x + w, y + h],
        text: fixture.value, extraction_method: "ocr", ocr_confidence: fixture.confidence * 100,
      },
    }],
    review: null,
  };
}

function clear() {
  sessionId = undefined;
  answers = {};
  documents = [];
  fields = [];
}

export const mock = {
  mode: "mock",
  verificationAvailable: true,
  async createSession() {
    await wait();
    clear();
    sessionId = crypto.randomUUID();
    return { id: sessionId };
  },
  async getSession(id) {
    requireSession(id);
    return { id };
  },
  async saveAnswers(id, values) {
    await wait();
    requireSession(id);
    answers = structuredClone(values);
    return { answers };
  },
  async uploadDocument(id, slot, file) {
    await wait();
    requireSession(id);
    const doc = {
      id: crypto.randomUUID(), category: DOCUMENT_CATEGORIES[slot], original_filename: file.name,
      page_count: 1, extraction_status: "extracted",
      pages: [{ page_number: 1, page_width: 1, page_height: 1 }],
    };
    documents.push(doc);
    fields.push(...fixtures.fields.filter((field) => field.document === slot).map((field) => mockField(field, doc)));
    return doc;
  },
  async listDocuments(id) {
    requireSession(id);
    return structuredClone(documents);
  },
  async deleteDocument(id, docId) {
    await wait();
    requireSession(id);
    documents = documents.filter((doc) => doc.id !== docId);
    fields = fields.filter((field) => field.document_id !== docId);
  },
  async getFields(id) {
    await wait();
    requireSession(id);
    return structuredClone(fields);
  },
  async saveField(id, fieldId, update) {
    await wait();
    requireSession(id);
    const field = fields.find((item) => item.id === fieldId);
    if (!field) throw new ApiError(404, "Field not found");
    const candidate = field.candidates[update.candidate_index];
    const value = update.action === "confirm" ? candidate?.normalized_value : update.value;
    if (!value) throw new ApiError(422, "Enter a value or select a usable candidate.");
    field.review = { ...update, normalized_value: value };
    field.status = { confirm: "confirmed", correct: "corrected", manual: "manual" }[update.action];
    return structuredClone(field);
  },
  async check(id) {
    await wait();
    requireSession(id);
    const father = fields.find((field) => field.key === "father_name" && field.review);
    const typed = answers.father_aadhaar;
    if (!father || !typed) return { findings: [] };
    if (norm(father.review.normalized_value) === norm(typed)) {
      return { findings: [{
        id: "mock-r8-match", rule_id: "R8", status: "passed", blocks_eligibility: false,
        title: "Father's name matches the marksheet",
        message: "The name you typed and the marksheet agree exactly.",
        values: [], source: fixtures.findings[0].source, next_step: "",
      }] };
    }
    const finding = structuredClone(fixtures.findings[0]);
    finding.id = "mock-r8-mismatch";
    finding.status = "needs_attention";
    finding.values[0].value = typed;
    finding.values[1].value = father.review.normalized_value;
    finding.values[1].document = father.document_id;
    if (father.review.action !== "confirm") delete finding.values[1].box;
    return { findings: [finding] };
  },
  async deleteSession(id) {
    await wait();
    requireSession(id);
    clear();
  },
  forgetSession(id) {
    if (sessionId === id) clear();
  },
  async previewPage(id, docId, page, signal) {
    requireSession(id);
    const doc = documents.find((item) => item.id === docId);
    const slot = Object.keys(DOCUMENT_CATEGORIES).find((key) => DOCUMENT_CATEGORIES[key] === doc?.category);
    if (!["marksheet", "income"].includes(slot) || page !== 1) throw new ApiError(404, "No demo preview is available.");
    const response = await fetch(`/samples/${slot}-1.png`, { signal });
    if (!response.ok) throw new ApiError(response.status, "The demo page image could not be loaded.");
    return response.blob();
  },
};
