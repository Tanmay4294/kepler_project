import fixtures from "./fixtures.json";

const wait = (ms = 400) => new Promise((r) => setTimeout(r, ms));

export const mock = {
  async createSession() {
    await wait();
    return { session_id: "demo-1" };
  },
  async saveAnswers() {
    await wait();
    return { ok: true };
  },
  async uploadDocument(id, slot, file) {
    await wait(600);
    return { slot, filename: file.name, pages: 1 };
  },
  async getFields() {
    await wait();
    return fixtures.fields;
  },
  async saveFields() {
    await wait(200);
    return { ok: true };
  },
  async check() {
    await wait(800);
    return { findings: fixtures.findings };
  },
  async deleteSession() {
    await wait(100);
    return null;
  },
  pageUrl: (id, doc, page) => `/samples/${doc}-${page}.png`,
};
