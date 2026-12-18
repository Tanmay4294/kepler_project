import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import HighlightViewer from "../components/HighlightViewer.jsx";
import { goExpired, isSessionGone } from "../lib/session.js";
import { allConfirmed, useSession } from "../state/sessionContext.js";

export default function Confirm() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const [activeId, setActiveId] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [completed, setCompleted] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);

  const fieldCount = state.fields.length;

  const { sessionId } = state;
  const loaded = completed?.sessionId === sessionId && completed.attempt === attempt;
  const loading = fieldCount === 0 && !loaded;
  const loadError = loaded ? completed.error : null;

  useEffect(() => {
    if (!sessionId || fieldCount > 0) return;
    let active = true;
    async function loadFields() {
      try {
        const res = await api.getFields(sessionId);
        if (!active) return;
        dispatch({ type: "FIELDS", fields: Array.isArray(res) ? res : (res?.fields ?? []) });
        setCompleted({ sessionId, attempt });
      } catch (err) {
        if (!active) return;
        if (isSessionGone(err)) {
          goExpired(dispatch, navigate);
          return;
        }
        const error = err instanceof ApiError
          ? err.message
          : "Could not load the values from your documents. Try again.";
        setCompleted({ sessionId, attempt, error });
      }
    }
    loadFields();
    return () => { active = false; };
  }, [sessionId, fieldCount, dispatch, navigate, attempt]);

  if (!state.sessionId) return <Navigate to="/" replace />;

  const active = state.fields.find((f) => f.id === activeId) ?? state.fields[0];
  const pending = state.fields.filter((f) => !f.confirmed).length;
  const clearPending = state.fields.filter(
    (f) => !f.confirmed && !f.needs_review,
  ).length;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!allConfirmed(state.fields)) return;
    setSaving(true);
    setSaveError(null);
    try {
      await api.saveFields(state.sessionId, state.fields);
      const res = await api.check(state.sessionId);
      const findings = Array.isArray(res) ? res : (res?.findings ?? []);
      dispatch({ type: "FINDINGS", findings });
      navigate("/report");
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, navigate);
        return;
      }
      setSaveError(
        err instanceof ApiError
          ? err.message
          : "Could not save your confirmed values. Check your connection and try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <p className="step-label">Step 4 of 6: Confirm values</p>
      <h1>Confirm what we read from your documents</h1>
      <p className="lead">
        Click a field to see where it appears on the document. Correct any
        wrong value, then confirm each one. The check runs only after every
        value is confirmed.
      </p>

      {loading && (
        <p className="notice" role="status">
          Reading the values from your documents…
        </p>
      )}

      {loadError && (
        <div className="notice warn" role="alert">
          <p className="error">Error: {loadError}</p>
          <button type="button" className="btn-secondary" onClick={() => setAttempt((n) => n + 1)}>
            Try again
          </button>
        </div>
      )}

      {!loading && !loadError && fieldCount === 0 && (
        <div className="notice warn">
          <p>
            No values could be read from your documents. Go back and upload
            clearer files.
          </p>
          <Link to="/upload" className="btn-secondary btn-link">
            Back to upload
          </Link>
        </div>
      )}

      {fieldCount > 0 && (
        <div className="split">
          <div className="viewer-panel">
            {active && (
              <>
                <p className="viewer-caption">
                  Showing <b>{active.label}</b>
                  {active.page ? ` · page ${active.page}` : ""}
                </p>
                <HighlightViewer
                  label={active.label}
                  box={active.box}
                  src={api.pageUrl(
                    state.sessionId,
                    active.document,
                    active.page,
                  )}
                />
              </>
            )}
          </div>

          <form className="confirm-form" onSubmit={handleSubmit} noValidate>
            {state.fields.map((f) => (
              <div
                key={f.id}
                className={f.needs_review ? "field review" : "field"}
                onClick={() => setActiveId(f.id)}
              >
                <label htmlFor={`field-${f.id}`}>
                  {f.label}
                  {f.needs_review && (
                    <span className="review-tag">
                      <span aria-hidden="true">! </span>Please check this value
                    </span>
                  )}
                </label>
                <input
                  id={`field-${f.id}`}
                  type="text"
                  value={f.value}
                  onFocus={() => setActiveId(f.id)}
                  onChange={(e) =>
                    dispatch({ type: "EDIT", id: f.id, value: e.target.value })
                  }
                />
                <div className="field-actions">
                  {f.confirmed ? (
                    <span className="confirmed" role="status">
                      <span aria-hidden="true">✓ </span>Confirmed
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() =>
                        dispatch({ type: "CONFIRM", id: f.id })
                      }
                    >
                      Confirm {f.label}
                    </button>
                  )}
                </div>
              </div>
            ))}

            <div className="confirm-actions">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => dispatch({ type: "CONFIRM_CLEAR" })}
                disabled={clearPending === 0 || saving}
              >
                Confirm all clear fields
              </button>
              <button
                type="submit"
                disabled={!allConfirmed(state.fields) || saving}
              >
                {saving
                  ? "Saving…"
                  : `Run check${pending > 0 ? ` (${pending} to confirm)` : ""}`}
              </button>
            </div>

            {state.checked && (
              <Link to="/report" className="btn-secondary btn-link">
                Back to report
              </Link>
            )}

            {saveError && (
              <p className="error" role="alert">
                Error: {saveError}
              </p>
            )}
            <p className="hint">
              Your corrections are saved before the check runs.
            </p>
          </form>
        </div>
      )}
    </div>
  );
}
