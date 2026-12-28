import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { DEMO_ANSWERS, MEERA_DEMO_ANSWERS } from "../lib/demo.js";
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
      const preset = mode === "meera" ? MEERA_DEMO_ANSWERS : mode === "demo" ? DEMO_ANSWERS : null;
      if (preset) {
        await api.saveAnswers(id, preset);
        dispatch({ type: "ANSWERS", sessionId: id, answers: preset });
        navigate("/upload", { state: { demo: mode } });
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
          <h1>Check your scholarship packet before you submit.</h1>
          <p className="lead">Answer the application questions, upload your documents, confirm what FormGuard reads against the original page, then run the R1–R11 check.</p>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="hero-actions">
            {state.sessionId ? (
              <button type="button" onClick={() => navigate("/questions")} disabled={busy !== null}>
                Resume application <Icon name="arrow" />
              </button>
            ) : (
              <>
                <button type="button" onClick={() => begin("start")} disabled={busy !== null}>
                  {busy === "start" ? "Starting…" : "Start application"} <Icon name="arrow" />
                </button>
                {api.mode === "real" && (
                  <button className="btn-secondary" type="button" onClick={() => begin("meera")} disabled={busy !== null}>
                    {busy === "meera" ? "Loading…" : "Try fictional Meera Sen demo"}
                  </button>
                )}
                {api.mode === "mock" && (
                  <button className="btn-secondary" type="button" onClick={() => begin("demo")} disabled={busy !== null}>
                    {busy === "demo" ? "Loading…" : "Try demo"}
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
            <p>FormGuard reads files on its own server. They are not sent to an AI service. Use <strong>Delete session</strong> at any time. A session also expires after 15 minutes of no activity while this tab is open (or up to 24 hours on the server if you close the tab without deleting). Progress is kept in memory only, so refreshing starts over. When a session ends, answers, files and results are removed. Nothing is kept.</p>
          </div>
        </section>
        <section>
          <span className="section-icon"><Icon name="info" /></span>
          <div>
            <h2>What FormGuard can and cannot verify</h2>
            <p>FormGuard checks 11 rules: local checks on your answers, documents and declarations, plus manual reminders for board percentile, institute recognition, Aadhaar seeding and official deadlines. It does not approve or reject your scholarship. The institute and state decide.</p>
          </div>
        </section>
      </div>
    </div>
  );
}
