import { useRef, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { DOCUMENT_CATEGORIES, extractionLabel, missingSlots, requiredDocs, validateFile } from "../lib/docs.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";
import Icon from "../components/Icon.jsx";

export default function Upload() {
  const { state, dispatch } = useSession();
  const { sessionId } = state;
  const location = useLocation();
  const navigate = useNavigate();
  const running = useRef(false);
  const [busy, setBusy] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [uncertain, setUncertain] = useState(false);
  const [dragSlot, setDragSlot] = useState(null);

  if (!sessionId) return <Navigate to="/" replace />;

  const slots = requiredDocs(state.answers, state.docs);
  const missing = missingSlots(slots, state.docs);
  const showDocuments = (docs) => dispatch({ type: "DOCUMENTS", sessionId, docs });

  async function run(slot, label, perform) {
    if (running.current) return;
    running.current = true;
    setBusy(label);
    setFeedback(null);
    try {
      await perform();
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, sessionId);
        return;
      }
      const message = err instanceof ApiError ? err.message : "The document request failed. Try again.";
      setFeedback({ slot, message });
      try {
        showDocuments(await api.listDocuments(sessionId));
        setUncertain(false);
      } catch (refreshError) {
        if (isSessionGone(refreshError)) goExpired(dispatch, sessionId);
        else setUncertain(true);
      }
    } finally {
      running.current = false;
      setBusy(null);
    }
  }

  function handleFile(slot, oldDoc, file) {
    if (!file || running.current) return;
    const problem = validateFile(file);
    if (problem) {
      setFeedback({ slot, message: problem });
      return;
    }
    void run(slot, oldDoc ? "Replacing document…" : "Uploading document…", async () => {
      const replacement = await api.uploadDocument(sessionId, slot, file);
      const updated = [...state.docs, replacement];
      showDocuments(updated);
      if (!oldDoc) return;
      try {
        await api.deleteDocument(sessionId, oldDoc.id);
        showDocuments(updated.filter((doc) => doc.id !== oldDoc.id));
      } catch (error) {
        if (isSessionGone(error)) throw error;
        throw new ApiError(error?.status, "The new file was uploaded. Removal of the original could not be confirmed. Check the file list and remove any extra copy.");
      }
    });
  }

  function onPick(slot, oldDoc, event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    handleFile(slot, oldDoc, file);
  }

  function remove(slot, docId) {
    void run(slot, "Removing document…", async () => {
      await api.deleteDocument(sessionId, docId);
      showDocuments(state.docs.filter((doc) => doc.id !== docId));
    });
  }

  return (
    <div className="upload-page">
      <header className="flow-heading">
        <div>
          <h1>Upload your documents</h1>
          <p className="lead">Add the files you have. You can continue with missing documents.</p>
        </div>
        <span className="count-label">{slots.length - missing.length} of {slots.length} added</span>
      </header>

      {location.state?.demo && api.mode === "mock" && (
        <p className="notice">Demo answers are loaded. Use fictional SPECIMEN files for this step.</p>
      )}

      {busy && <p className="notice" role="status">{busy}</p>}
      {uncertain && (
        <div className="notice warn" role="alert">
          <p>The server’s file list could not be confirmed.</p>
          <button type="button" className="btn-secondary" disabled={Boolean(busy)}
            onClick={() => run(null, "Refreshing uploads…", async () => {
              showDocuments(await api.listDocuments(sessionId));
              setUncertain(false);
            })}>
            Refresh uploads
          </button>
        </div>
      )}
      {feedback && !feedback.slot && <p className="error" role="alert">{feedback.message}</p>}

      <ul className="slot-list">
        {slots.map(({ slot, label }) => {
          const uploaded = state.docs.filter((doc) => doc.category === DOCUMENT_CATEGORIES[slot]);
          const oldDoc = uploaded[0];
          const disabled = Boolean(busy) || uncertain || uploaded.length > 1;
          return (
            <li key={slot} className="slot">
              <div className="slot-head">
                <span className="section-icon"><Icon name="file" /></span>
                <h2>{label}</h2>
                <span className={oldDoc ? "badge pass" : "badge check"}>{oldDoc ? "Added" : "Missing"}</span>
              </div>
              {uploaded.map((doc) => (
                <div key={doc.id} className="attached-file">
                  <div>
                    <p className="file-ok">{doc.original_filename}</p>
                    <p className="hint">{doc.page_count} {doc.page_count === 1 ? "page" : "pages"} · {extractionLabel(doc.extraction_status)}</p>
                  </div>
                  <button type="button" className="btn-secondary btn-small"
                    aria-label={`Remove ${doc.original_filename}`} disabled={Boolean(busy) || uncertain}
                    onClick={() => remove(slot, doc.id)}>
                    <Icon name="trash" />Remove
                  </button>
                </div>
              ))}
              {uploaded.length > 1 && <p className="hint">Remove the extra upload before replacing this document.</p>}

              <div className={`drop-zone${dragSlot === slot ? " is-dragging" : ""}`} data-upload-slot={slot}
                onDragOver={(event) => {
                  if (!event.dataTransfer.types.includes("Files")) return;
                  event.preventDefault();
                  event.dataTransfer.dropEffect = disabled ? "none" : "copy";
                  if (!disabled) setDragSlot(slot);
                }}
                onDragLeave={(event) => {
                  if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) {
                    setDragSlot(null);
                  }
                }}
                onDrop={(event) => {
                  event.preventDefault();
                  setDragSlot(null);
                  if (disabled) return;
                  if (event.dataTransfer.files.length > 1) {
                    setFeedback({ slot, message: "Choose one file for this document." });
                    return;
                  }
                  handleFile(slot, oldDoc, event.dataTransfer.files[0]);
                }}>
                <input id={`file-${slot}`} className="sr-only" type="file"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" disabled={disabled}
                  onChange={(event) => onPick(slot, oldDoc, event)} />
                <label htmlFor={`file-${slot}`}>
                  <Icon name="upload" /><strong>{oldDoc ? "Replace file" : "Choose a file"}</strong>
                  <span aria-hidden="true">or drop it here</span>
                  <span className="sr-only">{label}</span>
                </label>
                <p className="hint">PDF, JPEG or PNG · up to 10 MiB</p>
              </div>
              <div className="camera-action">
                <input id={`camera-${slot}`} className="sr-only" type="file" accept="image/jpeg,image/png"
                  capture="environment" disabled={disabled} onChange={(event) => onPick(slot, oldDoc, event)} />
                <label htmlFor={`camera-${slot}`}><Icon name="camera" /> Take a photo <span className="sr-only">of {label}</span></label>
              </div>
              {feedback?.slot === slot && <p className="error" role="alert">{feedback.message}</p>}
            </li>
          );
        })}
      </ul>

      <div className="actions row flow-actions">
        <Link to="/questions" className="btn-secondary btn-link" aria-disabled={Boolean(busy)}
          onClick={(event) => { if (busy) event.preventDefault(); }}>
          Back to questions
        </Link>
        <button type="button" disabled={Boolean(busy) || uncertain} onClick={() => navigate("/confirm")}>
          Continue to review values <Icon name="arrow" />
        </button>
      </div>
    </div>
  );
}
