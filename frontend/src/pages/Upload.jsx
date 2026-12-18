import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { missingSlots, requiredDocs, validateFile } from "../lib/docs.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";

export default function Upload() {
  const { state, dispatch } = useSession();
  const location = useLocation();
  const navigate = useNavigate();
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState({});

  if (!state.sessionId) return <Navigate to="/" replace />;

  const docs = requiredDocs(state.answers);
  const missing = missingSlots(docs, state.docs);

  async function handleFile(slot, file) {
    if (!file) return;
    const problem = validateFile(file);
    if (problem) {
      setErrors((prev) => ({ ...prev, [slot]: problem }));
      return;
    }
    setErrors((prev) => ({ ...prev, [slot]: null }));
    setBusy((prev) => ({ ...prev, [slot]: true }));
    try {
      const doc = await api.uploadDocument(state.sessionId, slot, file);
      dispatch({
        type: "DOC",
        slot,
        doc: { ...doc, filename: doc.filename ?? file.name },
      });
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, navigate);
        return;
      }
      setErrors((prev) => ({
        ...prev,
        [slot]:
          err instanceof ApiError
            ? err.message
            : "Upload failed. Check your connection and try again.",
      }));
    } finally {
      setBusy((prev) => ({ ...prev, [slot]: false }));
    }
  }

  function onPick(slot, event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    handleFile(slot, file);
  }

  return (
    <div className="page-narrow">
      <h1>Upload your documents</h1>
      <p className="lead">
        Add a clear photo or scan of each required document. Use PDF, JPG or
        PNG. Each file can be up to 5 MB.
      </p>

      {location.state?.demo && (
        <p className="notice">
          Demo answers are loaded. Pick the sample marksheet and income
          certificate from <code>samples/packets/pack_01_clean</code> to try
          this step.
        </p>
      )}

      {missing.length > 0 ? (
        <p className="notice warn">
          Still missing: {missing.map((d) => d.label).join(", ")}.
        </p>
      ) : (
        <div className="notice ok" role="status">
          <b>All required documents added.</b> The next step is to confirm the
          values read from your documents.
        </div>
      )}

      <ul className="slot-list">
        {docs.map((d) => {
          const doc = state.docs[d.slot];
          const isBusy = Boolean(busy[d.slot]);
          const error = errors[d.slot];
          return (
            <li key={d.slot} className="slot">
              <div className="slot-head">
                <div>
                  <h2>{d.label}</h2>
                  <p className="hint">Required · Checked by rules {d.rules}</p>
                </div>
                {doc ? (
                  <span className="badge pass">
                    <span aria-hidden="true">✓</span> Added
                  </span>
                ) : (
                  <span className="badge fix">
                    <span aria-hidden="true">!</span> Missing
                  </span>
                )}
              </div>

              {doc ? (
                <p className="file-ok">
                  {doc.filename}
                  {doc.pages
                    ? ` · ${doc.pages} ${doc.pages === 1 ? "page" : "pages"}`
                    : ""}
                </p>
              ) : (
                <p className="help">
                  Upload a clear photo or scan of the whole document. Make sure
                  your name and dates are visible.
                </p>
              )}

              <div className="upload-row">
                <span className="upload-caption" id={`cap-${d.slot}`}>
                  {isBusy
                    ? "Uploading…"
                    : doc
                      ? `Replace ${d.label} with a file`
                      : `Upload ${d.label}`}
                </span>
                <input
                  id={`file-${d.slot}`}
                  className="file-input"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  aria-labelledby={`cap-${d.slot}`}
                  disabled={isBusy}
                  onChange={(e) => onPick(d.slot, e)}
                />
              </div>

              <div className="upload-row">
                <span className="upload-caption" id={`cam-${d.slot}`}>
                  {isBusy ? "Uploading…" : `Or take a photo of ${d.label}`}
                </span>
                <input
                  className="file-input"
                  type="file"
                  accept="image/*"
                  capture="environment"
                  aria-labelledby={`cam-${d.slot}`}
                  disabled={isBusy}
                  onChange={(e) => onPick(d.slot, e)}
                />
              </div>

              {isBusy && (
                <p className="hint" role="status">
                  Uploading {d.label.toLowerCase()}…
                </p>
              )}
              {error && (
                <p className="error" role="alert">
                  Error: {error}
                </p>
              )}
            </li>
          );
        })}
      </ul>

      <div className="actions">
        {missing.length === 0 && (
          <button
            type="button"
            className="btn-full"
            onClick={() => navigate("/confirm")}
          >
            Continue to confirm values
          </button>
        )}
        <Link to="/questions" className="btn-secondary btn-link">
          Back to questions
        </Link>
      </div>
    </div>
  );
}
