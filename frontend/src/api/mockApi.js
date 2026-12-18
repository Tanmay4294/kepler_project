import fixtures from "./fixtures.json";
const wait = (ms = 400) => new Promise((r) => setTimeout(r, ms));
const norm = (s) => String(s ?? "").trim().replace(/\s+/g, " ").toUpperCase();
// Mock mode now remembers what the student typed and confirmed, so the demo
// can show a warning clearing after a correction. Real checks happen in the
// backend; this only imitates the exact father's-name rule (R8).
let answers = {};
let fields = structuredClone(fixtures.fields);
const r8Pass = {
  rule_id: "R8", status: "PASS", blocks_eligibility: false,
  title: "Father's name matches the marksheet",
  message: "The name you typed and the marksheet agree exactly.",
  values: [], source: fixtures.findings[0].source, next_step: "",
};
export const mock = {
  async createSession() {
    await wait();
    answers = {};
    fields = structuredClone(fixtures.fields);
    return { session_id: "demo-1" };
  },
  async saveAnswers(id, a) {
    await wait();
    answers = structuredClone(a);
    return { ok: true };
  },
  async uploadDocument(id, slot, file) {
    await wait(600);
    return { slot, filename: file.name, pages: 1 };
  },
  async getFields() {
    await wait();
    return structuredClone(fields);
  },
  async saveFields(id, saved) {
    await wait(200);
    fields = structuredClone(saved);
    return { ok: true };
  },
  async check() {
    await wait(800);
    const father = fields.find((f) => f.key === "father_name");
    const typed = answers.father_aadhaar;
    if (!father || !typed || norm(father.value) === norm(typed)) {
      return { findings: [r8Pass] };
    }
    const f = structuredClone(fixtures.findings[0]);
    f.values[0].value = typed;
    f.values[1].value = father.value;
    return { findings: [f] };
  },
  async deleteSession() {
    await wait(100);
    answers = {};
    fields = structuredClone(fixtures.fields);
    return null;
  },
  pageUrl: (id, doc, page) => `/samples/${doc}-${page}.png`,
};
