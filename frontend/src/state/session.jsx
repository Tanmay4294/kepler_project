import { createContext, useContext, useReducer } from "react";

export const initial = {
  sessionId: null,
  answers: {},
  docs: {},
  fields: [],
  findings: [],
  checked: false,
  stale: false,
  notice: null,
};

function reducer(s, a) {
  const stale = s.findings.length > 0; // old findings no longer trustworthy
  switch (a.type) {
    case "SESSION":
      return { ...s, sessionId: a.id, notice: null };
    case "ANSWERS":
      return { ...s, answers: a.answers, stale };
    case "DOC":
      return { ...s, docs: { ...s.docs, [a.slot]: a.doc }, stale };
    case "FIELDS":
      return { ...s, fields: a.fields };
    case "EDIT":
      return {
        ...s,
        stale,
        fields: s.fields.map((f) =>
          f.id === a.id ? { ...f, value: a.value, confirmed: false } : f,
        ),
      };
    case "CONFIRM":
      return {
        ...s,
        fields: s.fields.map((f) =>
          f.id === a.id ? { ...f, confirmed: true, needs_review: false } : f,
        ),
      };
    case "CONFIRM_CLEAR": // never auto-confirms a field that needs review
      return {
        ...s,
        fields: s.fields.map((f) =>
          f.needs_review ? f : { ...f, confirmed: true },
        ),
      };
    case "FINDINGS":
      return { ...s, findings: a.findings, checked: true, stale: false };
    case "RESET":
      return { ...initial, notice: a.notice ?? null };
    default:
      return s;
  }
}

const Ctx = createContext(null);

export function SessionProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initial);
  return <Ctx.Provider value={{ state, dispatch }}>{children}</Ctx.Provider>;
}

export const useSession = () => useContext(Ctx);

export const allConfirmed = (fields) =>
  fields.length > 0 && fields.every((f) => f.confirmed);
