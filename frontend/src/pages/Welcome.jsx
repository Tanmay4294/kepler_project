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
      const { session_id } = await api.createSession();
      dispatch({ type: "SESSION", id: session_id });
      if (mode === "demo") {
        await api.saveAnswers(session_id, DEMO_ANSWERS);
        dispatch({ type: "ANSWERS", answers: DEMO_ANSWERS });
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
        FormGuard checks your documents and answers against the published rules
        for fresh applicants to the PM-USP Central Sector Scheme of Scholarship
        (CSSS). Each warning shows the rule behind it and where to find the
        problem on your document.
      </p>

      {endedNotice && (
        <div className="notice ok" role="status">
          {endedNotice}
        </div>
      )}

      <div className="card-grid">
        <section className="card">
          <h2>
            <span aria-hidden="true">✓ </span>What FormGuard checks
          </h2>
          <ul>
            <li>Your required documents are present and readable.</li>
            <li>
              Your eligibility answers are checked against the rulebook, such as
              course type, gap year, family income and other scholarships.
            </li>
            <li>
              Your name, father&apos;s name, date of birth and roll number match
              between your answers and your documents.
            </li>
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
            FormGuard marks these as &ldquo;Check yourself&rdquo;. It never
            guesses them.
          </p>
        </section>
      </div>

      <section className="card privacy">
        <h2>Your privacy</h2>
        <p>
          Your documents are read on the FormGuard server and are not sent to
          any AI service. You can delete the session at any time with the
          Delete session button at the top. A session also expires after 15
          minutes with no activity. When a session ends, your answers, files
          and results are removed and nothing is kept. The demo uses fictional
          SPECIMEN documents only.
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
        <button
          type="button"
          className="btn-full"
          onClick={() => begin("start")}
          disabled={busy !== null}
        >
          {busy === "start" ? "Starting…" : "Start a new check"}
        </button>
        <button
          type="button"
          className="btn-secondary btn-full"
          onClick={() => begin("demo")}
          disabled={busy !== null}
        >
          {busy === "demo" ? "Loading demo…" : "Try demo"}
        </button>
      </div>
    </div>
  );
}
