import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { DEMO_ANSWERS } from "../lib/demo.js";
import { useSession } from "../state/sessionContext.js";

export default function Welcome() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const endedNotice = state.notice;
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  async function begin(mode) {
    setBusy(mode);
    setError(null);
    try {
      const { id, expiresAt } = await api.createSession();
      dispatch({ type: "SESSION", id, expiresAt });
      if (mode === "demo") {
        await api.saveAnswers(id, DEMO_ANSWERS);
        dispatch({ type: "ANSWERS", sessionId: id, answers: DEMO_ANSWERS });
        navigate("/upload", { state: { demo: true } });
      } else {
        navigate("/questions");
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not start a session. Check that the server is running and try again.",
      );
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="page-narrow">
      <h1>Check your scholarship packet before you submit.</h1>
      <p className="lead">
        {api.mode === "mock"
          ? "You’re in the fictional demo. Upload sample documents to try document review and see simulated results."
          : "Prepare your PM-USP CSSS application. Upload documents, review the values FormGuard reads, and correct anything that needs attention. Scholarship verification is not yet available."}
      </p>

      {endedNotice && (
        <div className="notice ok" role="status">
          {endedNotice}
        </div>
      )}

      <div className="card-grid">
        <section className="card">
          <h2>
            <span aria-hidden="true">✓ </span>What you can do
          </h2>
          <ul>
            <li>Save questionnaire answers and upload your documents.</li>
            <li>Review extracted values against highlighted document previews.</li>
            <li>Leave uncertain or missing information unresolved.</li>
          </ul>
        </section>

        <section className="card">
          <h2>
            <span aria-hidden="true">? </span>What it cannot check
          </h2>
          <ul>
            <li>
              Whether you are above the 80th percentile on your board&apos;s
              list.
            </li>
            <li>
              Whether your institute is recognised and has active AISHE status.
            </li>
            <li>Whether your bank account is Aadhaar-seeded.</li>
          </ul>
          <p className="hint">
            Check these separately before submitting your application.
          </p>
        </section>
      </div>

      <section className="card privacy">
        <h2>Your privacy</h2>
        <p>
          In real mode, documents are read on the FormGuard server without an
          external AI service. Use Delete session to request removal. The browser
          also requests deletion after 15 minutes of inactivity. Server sessions
          expire after 24 hours by default. Use fictional SPECIMEN documents in the demo.
        </p>
        <p className="hint">
          FormGuard is not an official verification. The institute and state
          decide.
        </p>
      </section>

      {error && (
        <p className="error" role="alert">
          Error: {error}
        </p>
      )}

      <div className="actions">
        {state.sessionId ? (
          <button type="button" className="btn-full" onClick={() => navigate("/questions")} disabled={busy !== null}>
            Resume session
          </button>
        ) : (
          <>
            <button type="button" className="btn-full" onClick={() => begin("start")} disabled={busy !== null}>
              {busy === "start" ? "Starting…" : "Start a new session"}
            </button>
            {api.mode === "mock" && (
              <button type="button" className="btn-secondary btn-full" onClick={() => begin("demo")} disabled={busy !== null}>
                {busy === "demo" ? "Loading demo…" : "Try demo"}
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
