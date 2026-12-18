import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import DocumentPreview from "../components/DocumentPreview.jsx";
import { adaptField, adaptFindings, evidenceBox, FIELD_STATUS, isReviewed, reviewUpdate } from "../lib/review.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";

export default function Confirm() {
  const { state, dispatch } = useSession();
  const { sessionId, docs, fields, drafts } = state;
  const navigate = useNavigate();
  const request = useRef(false);
  const [selection, setSelection] = useState(null);
  const [indices, setIndices] = useState({});
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState(null);
  const [saving, setSaving] = useState(null);
  const [saveError, setSaveError] = useState(null);

  useEffect(() => {
    if (!sessionId) return;
    const controller = new AbortController();
    api.getFields(sessionId, controller.signal).then((rows) => {
      if (controller.signal.aborted) return;
      dispatch({ type: "FIELDS", sessionId, fields: rows.map(adaptField) });
      setLoaded({ sessionId, retry });
    }).catch((err) => {
      if (controller.signal.aborted) return;
      if (isSessionGone(err)) goExpired(dispatch, sessionId);
      else setLoaded({ sessionId, retry, error: err instanceof ApiError ? err.message : "Could not load fields." });
    });
    return () => controller.abort();
  }, [sessionId, retry, dispatch]);

  if (!sessionId) return <Navigate to="/" replace />;

  const loading = loaded?.sessionId !== sessionId || loaded?.retry !== retry;
  const error = loading ? null : loaded.error;
  const initialField = fields[0];
  const initialEvidence = initialField?.candidates[0]?.evidence;
  const shown = selection ?? {
    docId: initialField?.document_id ?? docs[0]?.id,
    page: initialEvidence?.page_number ?? 1,
    evidence: initialEvidence,
    label: initialField?.label,
  };
  const doc = docs.find((item) => item.id === shown.docId);
  const metadata = doc?.pages.find((page) => page.page_number === shown.page);
  const box = shown.evidence?.document_id === doc?.id ? evidenceBox(shown.evidence, metadata) : null;
  const unresolved = fields.filter((field) => !isReviewed(field)).length;
  const unsaved = Object.keys(drafts).length > 0;

  function showCandidate(field, index) {
    const evidence = field.candidates[index]?.evidence;
    setSelection({ docId: field.document_id, page: evidence?.page_number ?? 1, evidence, label: field.label });
  }

  async function saveField(field, update) {
    if (request.current) return;
    request.current = true;
    setSaving(field.id);
    setSaveError(null);
    try {
      const saved = await api.saveField(sessionId, field.id, update);
      dispatch({ type: "REVIEW", sessionId, field: adaptField(saved) });
    } catch (err) {
      if (isSessionGone(err)) goExpired(dispatch, sessionId);
      else setSaveError({ id: field.id, text: err instanceof ApiError ? err.message : "Could not save this field." });
    } finally {
      request.current = false;
      setSaving(null);
    }
  }

  async function finish() {
    if (request.current || unsaved) return;
    if (!api.verificationAvailable) {
      navigate("/report");
      return;
    }
    request.current = true;
    setSaving("report");
    setSaveError(null);
    try {
      const result = await api.check(sessionId);
      dispatch({ type: "FINDINGS", sessionId, findings: adaptFindings(result) });
      navigate("/report");
    } catch (err) {
      if (isSessionGone(err)) goExpired(dispatch, sessionId);
      else setSaveError({ id: "report", text: err instanceof ApiError ? err.message : "Could not run the demo." });
    } finally {
      request.current = false;
      setSaving(null);
    }
  }

  return (
    <div>
      <p className="step-label">Step 4 of 6 · Review values</p>
      <h1>Review what FormGuard read from your documents</h1>
      <p className="lead">Compare each value with its source. You can leave uncertain or missing values unresolved.</p>

      {loading && <p className="notice" role="status">Loading extracted values…</p>}
      {error && (
        <div className="notice warn">
          <p className="error" role="alert">{error}</p>
          <button type="button" className="btn-secondary" onClick={() => setRetry((number) => number + 1)}>Try again</button>
        </div>
      )}
      {!loading && !error && fields.length === 0 && (
        <p className="notice warn">There are no fields to review. You can continue or go back to upload documents.</p>
      )}

      <div className={docs.length ? "split" : ""}>
        {docs.length > 0 && (
          <div className="viewer-panel">
            <div className="field">
              <label htmlFor="preview-document">Document preview</label>
              <select id="preview-document" value={doc?.id ?? ""} onChange={(event) =>
                setSelection({ docId: event.target.value, page: 1 })}>
                {docs.map((item) => <option key={item.id} value={item.id}>{item.original_filename}</option>)}
              </select>
              <label htmlFor="preview-page">Page</label>
              <select id="preview-page" value={shown.page} onChange={(event) =>
                setSelection({ ...shown, page: Number(event.target.value) })}>
                {Array.from({ length: doc?.page_count ?? 0 }, (_, index) => index + 1)
                  .map((number) => <option key={number} value={number}>{number}</option>)}
              </select>
            </div>
            <DocumentPreview documentId={doc?.id} page={shown.page} box={box} label={box ? shown.label : null} />
          </div>
        )}

        {!loading && !error && (
          <section className="confirm-form" aria-label="Document field review">
            {fields.length > 0 && (
              <p className="hint" role="status">{unresolved} of {fields.length} fields unresolved.</p>
            )}
            {fields.map((field) => {
              const index = indices[field.id] ?? field.review?.candidate_index ?? 0;
              const candidate = field.candidates[index];
              const evidence = candidate?.evidence;
              const filedDocument = docs.find((item) => item.id === field.document_id);
              const value = drafts[field.id] ?? field.review?.value ?? "";
              const hasDraft = Object.hasOwn(drafts, field.id);
              const isDate = ["date_of_birth", "issue_date"].includes(field.key);
              const changeDraft = (value) => dispatch({ type: "DRAFT", sessionId, id: field.id, value });

              return (
                <fieldset key={field.id} className={field.status === "ambiguous" ? "field review" : "field"}
                  disabled={Boolean(saving)}>
                  <legend>{field.label}</legend>
                  <p className={isReviewed(field) ? "confirmed" : "hint"}>{FIELD_STATUS[field.status]}</p>
                  {filedDocument && <p className="hint">{filedDocument.original_filename}</p>}
                  {field.review && <p>Saved value <b>{field.review.normalized_value}</b></p>}
                  {field.candidates.length > 1 && (
                    <>
                      <label htmlFor={`candidate-${field.id}`}>Extracted candidate</label>
                      <select id={`candidate-${field.id}`} value={index} onChange={(event) => {
                        const next = Number(event.target.value);
                        setIndices({ ...indices, [field.id]: next });
                        showCandidate(field, next);
                      }}>
                        {field.candidates.map((item, number) => (
                          <option key={number} value={number}>Page {item.evidence.page_number} · {item.original_value}</option>
                        ))}
                      </select>
                    </>
                  )}
                  {candidate && (
                    <div>
                      <p>Extracted value <b>{candidate.original_value}</b></p>
                      {candidate.normalized_value && candidate.normalized_value !== candidate.original_value && (
                        <p>{candidate.punctuation_repaired ? "Suggested punctuation repair" : "Normalized value"}{" "}
                          <b>{candidate.normalized_value}</b></p>
                      )}
                      {evidence?.ocr_confidence != null && (
                        <p className="hint">OCR engine confidence estimate {Math.round(evidence.ocr_confidence)}%</p>
                      )}
                      <div className="field-actions">
                        <button type="button" className="btn-secondary btn-small" onClick={() => showCandidate(field, index)}>
                          Show on page {evidence?.page_number}
                        </button>
                        {candidate.normalized_value != null && (
                          <button type="button" className="btn-secondary btn-small"
                            disabled={hasDraft || (field.review?.action === "confirm" && field.review.candidate_index === index)}
                            onClick={() => saveField(field, reviewUpdate(field, { index, confirm: true }))}>
                            {candidate.punctuation_repaired ? "Confirm suggested value" : "Confirm extracted value"}
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                  <label htmlFor={`value-${field.id}`}>{candidate ? "Enter a correction" : "Enter a missing value"}</label>
                  <input id={`value-${field.id}`} type="text" maxLength={300} value={value}
                    placeholder={isDate ? "YYYY-MM-DD" : undefined}
                    onChange={(event) => changeDraft(event.target.value)} />
                  {isDate && <p className="help">Use an explicit date in YYYY-MM-DD format if the document date is ambiguous.</p>}
                  <div className="field-actions">
                    <button type="button" className="btn-secondary btn-small" disabled={!hasDraft || !value.trim()}
                      onClick={() => saveField(field, reviewUpdate(field, { index, value }))}>
                      {candidate ? "Save correction" : "Save manual value"}
                    </button>
                    {hasDraft && (
                      <button type="button" className="btn-secondary btn-small" onClick={() => {
                        changeDraft(undefined);
                        if (saveError?.id === field.id) setSaveError(null);
                      }}>Discard edit</button>
                    )}
                  </div>
                  {saving === field.id && <p className="hint" role="status">Saving field…</p>}
                  {saveError?.id === field.id && <p className="error" role="alert">{saveError.text}</p>}
                </fieldset>
              );
            })}
          </section>
        )}
      </div>

      <div className="confirm-actions">
        {unsaved && <p className="hint">Save or discard your edits before continuing.</p>}
        {saveError?.id === "report" && <p className="error" role="alert">{saveError.text}</p>}
        <button type="button" disabled={loading || Boolean(error) || Boolean(saving) || unsaved} onClick={finish}>
          {saving === "report" ? "Running demo…" : "Continue to report"}
        </button>
        <Link to="/upload" className="btn-secondary btn-link" aria-disabled={Boolean(saving)}
          onClick={(event) => { if (saving) event.preventDefault(); }}>Back to uploads</Link>
      </div>
    </div>
  );
}
