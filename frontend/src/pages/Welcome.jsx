import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { DEMO_ANSWERS } from "../lib/demo.js";
import Icon from "../components/Icon.jsx";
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
    <div className="welcome">
      {endedNotice && <div className="notice ok" role="status">{endedNotice}</div>}
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">PM-USP CSSS application preparation</p>
          <h1>Get your scholarship documents ready.</h1>
          <p className="lead">Prepare your answers, upload your documents, and check what FormGuard reads against the original page.</p>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="hero-actions">
            {state.sessionId ? (
              <button type="button" onClick={() => navigate("/questions")} disabled={busy !== null}>
                Resume application <Icon name="arrow" />
              </button>
            ) : (
              <>
                <button type="button" onClick={() => begin("start")} disabled={busy !== null}>
                  {busy === "start" ? "Starting?" : "Start application"} <Icon name="arrow" />
                </button>
                {api.mode === "mock" && (
                  <button className="btn-secondary" type="button" onClick={() => begin("demo")} disabled={busy !== null}>
                    {busy === "demo" ? "Loading demo?" : "Try demo"}
                  </button>
                )}
              </>
            )}
          </div>
          <p className="hero-note"><Icon name="lock" /> Your uploads stay in your private session.</p>
        </div>
        <section className="hero-workflow" aria-labelledby="workflow-title">
          <h2 id="workflow-title">How document review works</h2>
          <div className="workflow-art" aria-hidden="true">
            <div className="sample-paper">
              <span className="sample-title">CLASS XII MARKSHEET</span>
              <span className="sample-line" />
              <mark>Student name</mark>
              <span className="sample-line short" />
              <span className="sample-line" />
            </div>
            <div className="sample-review">
              <Icon name="eye" />
              <span>Compare with source</span>
            </div>
          </div>
          <ol className="workflow-steps">
            <li>Answer questions</li><li>Add documents</li><li>Review values</li>
          </ol>
        </section>
      </section>

      <div className="welcome-details">
        <section>
          <span className="section-icon"><Icon name="lock" /></span>
          <div>
            <h2>Your documents stay private</h2>
            <p>FormGuard reads files on its own server. Use <strong>Delete session</strong> to request removal. The browser also requests deletion after 15 minutes of inactivity. Server sessions expire after 24 hours by default.</p>
          </div>
        </section>
        <section>
          <span className="section-icon"><Icon name="info" /></span>
          <div>
            <h2>Scholarship verification is still pending</h2>
            <p>Check your board percentile, institute recognition and Aadhaar bank seeding separately. FormGuard has no role in official scholarship approval.</p>
          </div>
        </section>
      </div>
    </div>
  );
}
