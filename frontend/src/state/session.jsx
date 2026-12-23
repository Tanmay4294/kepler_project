import { useReducer } from "react";
import { SessionContext } from "./sessionContext.js";

const initial = {
  sessionId: null,
  answers: {},
  expiresAt: null,
  docs: [],
  fields: [],
  drafts: {},
  findings: [],
  report: null,
  checked: false,
  stale: false,
  notice: null,
};

function retainDrafts(drafts, fields) {
  const fieldIds = new Set(fields.map((field) => field.id));
  return Object.fromEntries(Object.entries(drafts).filter(([id]) => fieldIds.has(id)));
}

function reducer(s, a) {
  if (a.sessionId && a.sessionId !== s.sessionId) return s;
  const stale = s.checked || s.findings.length > 0;
  switch (a.type) {
    case "SESSION":
      return { ...initial, sessionId: a.id, expiresAt: a.expiresAt };
    case "ANSWERS":
      return { ...s, answers: a.answers, stale };
    case "DOCUMENTS": {
      const documentIds = new Set(a.docs.map((doc) => doc.id));
      const fields = s.fields.filter((field) => documentIds.has(field.document_id));
      return { ...s, docs: a.docs, fields, drafts: retainDrafts(s.drafts, fields), stale };
    }
    case "FIELDS":
      return { ...s, fields: a.fields, drafts: retainDrafts(s.drafts, a.fields) };
    case "DRAFT": {
      const drafts = { ...s.drafts };
      if (a.value === undefined) delete drafts[a.id];
      else drafts[a.id] = a.value;
      return { ...s, drafts, stale: s.checked || s.findings.length > 0 };
    }
    case "REVIEW": {
      const drafts = { ...s.drafts };
      delete drafts[a.field.id];
      return { ...s, stale, drafts, fields: s.fields.map((field) => field.id === a.field.id ? a.field : field) };
    }
    case "FINDINGS":
      return { ...s, findings: a.findings, report: a.report ?? s.report, checked: true, stale: false };
    case "STALE":
      return { ...s, stale: true };
    case "RESET":
      return { ...initial, notice: a.notice ?? null };
    default:
      return s;
  }
}

export function SessionProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initial);
  return <SessionContext.Provider value={{ state, dispatch }}>{children}</SessionContext.Provider>;
}
