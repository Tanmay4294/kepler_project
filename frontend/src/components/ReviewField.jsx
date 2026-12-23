import { useRef, useState } from "react";
import { FIELD_STATUS, reviewUpdate } from "../lib/review.js";
import Icon from "./Icon.jsx";

export default function ReviewField({
  field, document, candidateIndex, draft, active, saving, busy, error,
  onSelect, onShow, onDraft, onSave, onDismissError,
}) {
  const [editing, setEditing] = useState(false);
  const [attested, setAttested] = useState(false);
  const editButton = useRef(null);
  const candidate = field.candidates[candidateIndex];
  const evidence = candidate?.evidence;
  const hasDraft = draft !== undefined;
  const open = editing || hasDraft;
  const value = draft ?? field.review?.value ?? "";
  const isDate = ["date_of_birth", "issue_date"].includes(field.key);
  const status = ["confirmed", "corrected", "manual"].includes(field.status)
    ? "pass" : ["ambiguous", "missing"].includes(field.status) ? "check" : "na";
  const canConfirm = candidate?.normalized_value != null &&
    (field.review?.action !== "confirm" || field.review.candidate_index !== candidateIndex);

  function endEdit() {
    setEditing(false);
    setAttested(false);
    requestAnimationFrame(() => editButton.current?.focus());
  }

  async function saveEdit(event) {
    event.preventDefault();
    if (busy || !hasDraft || !value.trim()) return;
    if (candidate && !attested) return;
    const update = reviewUpdate(field, { index: candidateIndex, value, attested });
    if (await onSave(update)) endEdit();
  }

  return (
    <fieldset id={`review-field-${field.id}`} tabIndex={-1}
      className={`review-field${active ? " is-active" : ""}`} disabled={busy}>
      <legend className="sr-only">{field.label}</legend>
      <div className="review-field-heading">
        <h3>{field.label}</h3>
        <span className={`badge ${status}`}>{FIELD_STATUS[field.status]}</span>
      </div>
      {field.candidates.length > 1 && (
        <label className="toolbar-control">
          Extracted candidate
          <select value={candidateIndex} onChange={(event) => {
            setAttested(false);
            onSelect(Number(event.target.value));
          }}>
            {field.candidates.map((item, index) => (
              <option key={index} value={index}>Page {item.evidence.page_number} · {item.original_value}</option>
            ))}
          </select>
        </label>
      )}
      {candidate ? (
        <div className="field-source">
          <p className="field-value">{candidate.original_value}</p>
          <p className="hint">{document?.original_filename} · Page {evidence.page_number}
            {evidence.ocr_confidence != null && ` · OCR estimate ${Math.round(evidence.ocr_confidence)}%`}
          </p>
          {candidate.normalized_value && candidate.normalized_value !== candidate.original_value && (
            <p className="hint">{candidate.punctuation_repaired ? "Suggested punctuation repair" : "Normalized value"}{" "}
              <b>{candidate.normalized_value}</b></p>
          )}
        </div>
      ) : (
        <p className="hint">No extracted value{document ? ` in ${document.original_filename}` : ""}.</p>
      )}
      {field.review && (
        <p className="saved-value">{field.review.action === "manual" ? "Manual entry" : "Saved value"}
          <b>{field.review.normalized_value}</b>
        </p>
      )}
      <div className="field-actions">
        {candidate && (
          <button type="button" className="btn-secondary btn-small" onClick={onShow}>
            <Icon name="eye" /> Show on page {evidence.page_number}
          </button>
        )}
        {canConfirm && (
          <button type="button" className="btn-small" disabled={open}
            onClick={() => onSave(reviewUpdate(field, { index: candidateIndex, confirm: true }))}>
            {candidate.punctuation_repaired ? "Confirm suggested value" : "Confirm extracted value"}
          </button>
        )}
        {!open && (
          <button type="button" className="btn-text btn-small" ref={editButton} onClick={() => {
            setAttested(false);
            setEditing(true);
          }}>
            {candidate ? "Correct" : "Enter value"}
          </button>
        )}
      </div>
      {open && (
        <form className="correction-form" onSubmit={saveEdit}>
          <label htmlFor={`value-${field.id}`}>{candidate ? "Enter a correction" : "Enter a missing value"}</label>
          <input id={`value-${field.id}`} type="text" autoFocus maxLength={300} value={value}
            placeholder={isDate ? "YYYY-MM-DD" : undefined} onChange={(event) => onDraft(event.target.value)} />
          {isDate && <p className="hint">Enter the date in YYYY-MM-DD format.</p>}
          {candidate && (
            <label className="option attestation">
              <input type="checkbox" checked={attested}
                onChange={(event) => setAttested(event.target.checked)} />
              <span>I read this corrected value from the highlighted place on the page.</span>
            </label>
          )}
          <div className="field-actions">
            <button type="submit" className="btn-small" disabled={!hasDraft || !value.trim() || (Boolean(candidate) && !attested)}>
              {candidate ? "Save attested correction" : "Save manual value"}
            </button>
            <button type="button" className="btn-secondary btn-small" onClick={() => {
              onDraft(undefined);
              onDismissError();
              endEdit();
            }}>{hasDraft ? "Discard edit" : "Cancel"}</button>
          </div>
        </form>
      )}
      {saving && <p className="hint" role="status">Saving field…</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </fieldset>
  );
}
