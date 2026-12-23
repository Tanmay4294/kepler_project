import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import DocumentPreview from "../components/DocumentPreview.jsx";
import ReviewField from "../components/ReviewField.jsx";
import Icon from "../components/Icon.jsx";
import { adaptField, evidenceBox, isReviewed, reportFromResult } from "../lib/review.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";

export default function Confirm() {
  const { state, dispatch } = useSession();
  const { sessionId, docs, fields, drafts } = state;
  const navigate = useNavigate();
  const request = useRef(false);
  const preview = useRef(null);
  const [zoom, setZoom] = useState(1);
  const [fitWidth, setFitWidth] = useState(false);
  const [focusRequest, setFocusRequest] = useState(0);
  const [filter, setFilter] = useState("all");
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
    fieldId: initialField?.id,
  };
  const doc = docs.find((item) => item.id === shown.docId);
  const metadata = doc?.pages.find((page) => page.page_number === shown.page);
  const box = shown.evidence?.document_id === doc?.id ? evidenceBox(shown.evidence, metadata) : null;
  const confirmed = fields.filter((field) => field.status === "confirmed").length;
  const missing = fields.filter((field) => field.status === "missing").length;
  const edited = fields.filter((field) => ["corrected", "manual"].includes(field.status)).length;
  const unresolved = fields.length - confirmed - missing - edited;
  const visible = fields.filter((field) => filter === "all" || (
    filter === "unresolved" ? !isReviewed(field) : isReviewed(field)
  ));
  const unsaved = Object.keys(drafts).length > 0;

  function showCandidate(field, index, moveToPreview = false) {
    const evidence = field.candidates[index]?.evidence;
    setSelection({ docId: field.document_id, page: evidence?.page_number ?? 1, evidence, label: field.label, fieldId: field.id });
    setFocusRequest((value) => value + 1);
    if (moveToPreview && window.matchMedia("(max-width: 760px)").matches) {
      if (!fitWidth) setZoom((value) => Math.max(2, value));
      preview.current?.focus({ preventScroll: true });
      preview.current?.scrollIntoView({ block: "start" });
    }
  }

  function fitPreview(width) {
    setFitWidth(width);
    setZoom(1);
    setFocusRequest((value) => value + 1);
  }

  function returnToField() {
    const field = document.getElementById(`review-field-${shown.fieldId}`);
    field?.focus({ preventScroll: true });
    field?.scrollIntoView({ block: "center" });
  }

  async function saveField(field, update) {
    if (request.current) return;
    request.current = true;
    setSaving(field.id);
    setSaveError(null);
    try {
      const saved = await api.saveField(sessionId, field.id, update);
      dispatch({ type: "REVIEW", sessionId, field: adaptField(saved) });
      return true;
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
      const { findings, report } = reportFromResult(result);
      dispatch({ type: "FINDINGS", sessionId, findings, report });
      navigate("/report");
    } catch (err) {
      if (isSessionGone(err)) goExpired(dispatch, sessionId);
      else setSaveError({ id: "report", text: err instanceof ApiError ? err.message : "Could not run the check." });
    } finally {
      request.current = false;
      setSaving(null);
    }
  }

  return (
    <div className="review-page">
      <header className="flow-heading">
        <div>
          <h1>Review document values</h1>
          <p className="lead">Check each value against its source. You can leave uncertain or missing values unresolved.</p>
        </div>
        {!loading && !error && fields.length > 0 && (
          <dl className="review-summary" aria-label="Review summary" aria-live="polite">
            <div><dt>Confirmed</dt><dd>{confirmed}</dd></div>
            <div><dt>Unresolved</dt><dd>{unresolved}</dd></div>
            <div><dt>Missing</dt><dd>{missing}</dd></div>
            {edited > 0 && <div><dt>Edited</dt><dd>{edited}</dd></div>}
          </dl>
        )}
      </header>

      {loading && <p className="notice" role="status">Loading extracted values…</p>}
      {error && (
        <div className="notice warn">
          <p className="error" role="alert">{error}</p>
          <button type="button" className="btn-secondary" onClick={() => setRetry((number) => number + 1)}>Try again</button>
        </div>
      )}

      <div className={`review-workspace${docs.length ? "" : " no-preview"}`}>
        {docs.length > 0 && (
          <section className="review-preview" ref={preview} tabIndex={-1} aria-labelledby="review-preview-title">
            <div className="pane-heading">
              <span className="section-icon"><Icon name="file" /></span>
              <h2 id="review-preview-title">Document preview</h2>
              {visible.some((field) => field.id === shown.fieldId) &&
                <button className="btn-text btn-small mobile-return" type="button" onClick={returnToField}>Back to field</button>}
            </div>
            <div className="preview-toolbar">
              <label className="toolbar-control" htmlFor="preview-document">Document
                <select id="preview-document" title={doc?.original_filename} value={doc?.id ?? ""} onChange={(event) =>
                  setSelection({ docId: event.target.value, page: 1 })}>
                  {docs.map((item) => <option key={item.id} value={item.id}>{item.original_filename}</option>)}
                </select>
              </label>
              <label className="toolbar-control page-select" htmlFor="preview-page">Page
                <select id="preview-page" value={shown.page} onChange={(event) =>
                  setSelection({ ...shown, page: Number(event.target.value) })}>
                  {Array.from({ length: doc?.page_count ?? 0 }, (_, index) => index + 1)
                    .map((number) => <option key={number} value={number}>{number}</option>)}
                </select>
              </label>
              <div className="zoom-controls" role="group" aria-label="Preview zoom">
                <button className="btn-secondary" type="button" aria-label="Zoom out" disabled={zoom <= 1}
                  onClick={() => setZoom((value) => Math.max(1, value - 0.25))}><Icon name="minus" /></button>
                <button className="btn-secondary" type="button" aria-label="Fit page" title="Fit page"
                  aria-pressed={!fitWidth && zoom === 1} onClick={() => fitPreview(false)}>
                  {zoom === 1 ? "Fit" : `${zoom * 100}%`}
                </button>
                <button className="btn-secondary" type="button" aria-pressed={fitWidth && zoom === 1}
                  onClick={() => fitPreview(true)}>Fit width</button>
                <button className="btn-secondary" type="button" aria-label="Zoom in" disabled={zoom >= 3}
                  onClick={() => setZoom((value) => Math.min(3, value + 0.25))}><Icon name="plus" /></button>
              </div>
            </div>
            <DocumentPreview documentId={doc?.id} page={shown.page} box={box} label={box ? shown.label : null}
              zoom={zoom} fitWidth={fitWidth} focusRequest={focusRequest} />
          </section>
        )}

        {!loading && !error && (
          <section className="review-fields" aria-labelledby="review-fields-title">
            <div className="pane-heading">
              <h2 id="review-fields-title">Extracted fields</h2>
              {fields.length > 0 && (
                <select aria-label="Filter fields" value={filter} onChange={(event) => setFilter(event.target.value)}>
                  <option value="all">All fields</option>
                  <option value="unresolved">Unresolved or missing</option>
                  <option value="reviewed">Reviewed</option>
                </select>
              )}
            </div>
            <div className="confirm-form">
              {visible.length === 0 && <p className="notice">
                {fields.length ? "No fields match this filter." : "There are no fields to review. Continue or go back to upload documents."}
              </p>}
              {visible.map((field) => {
                const index = indices[field.id] ?? field.review?.candidate_index ?? 0;
                return (
                  <ReviewField key={field.id} field={field} document={docs.find((item) => item.id === field.document_id)}
                    candidateIndex={index} draft={drafts[field.id]} active={shown.fieldId === field.id}
                    busy={Boolean(saving)} saving={saving === field.id}
                    error={saveError?.id === field.id ? saveError.text : null}
                    onSelect={(next) => {
                      setIndices((values) => ({ ...values, [field.id]: next }));
                      showCandidate(field, next);
                    }}
                    onShow={() => showCandidate(field, index, true)}
                    onDraft={(value) => dispatch({ type: "DRAFT", sessionId, id: field.id, value })}
                    onSave={(update) => saveField(field, update)}
                    onDismissError={() => { if (saveError?.id === field.id) setSaveError(null); }} />
                );
              })}
            </div>
          </section>
        )}
      </div>

      <div className="review-footer">
        {unsaved && <p className="hint">Save or discard your edits before continuing.</p>}
        {saveError?.id === "report" && <p className="error" role="alert">{saveError.text}</p>}
        <div className="actions row flow-actions">
          <Link to="/upload" className="btn-secondary btn-link" aria-disabled={Boolean(saving)}
            onClick={(event) => { if (saving) event.preventDefault(); }}>Back to uploads</Link>
          <button type="button" disabled={loading || Boolean(error) || Boolean(saving) || unsaved} onClick={finish}>
            {saving === "report" ? "Running check…" : api.mode === "mock" ? "Continue to report" : "Run check"} <Icon name="arrow" />
          </button>
        </div>
      </div>
    </div>
  );
}
