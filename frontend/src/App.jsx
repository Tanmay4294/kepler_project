import { useCallback } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api, ApiError } from "./api/api.js";
import { useIdleExpiry } from "./lib/idle.js";
import Confirm from "./pages/Confirm.jsx";
import Evidence from "./pages/Evidence.jsx";
import Questions from "./pages/Questions.jsx";
import Report from "./pages/Report.jsx";
import Upload from "./pages/Upload.jsx";
import Welcome from "./pages/Welcome.jsx";
import { useSession } from "./state/sessionContext.js";

const IDLE_MINUTES = 15;

export default function App() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const sessionId = state.sessionId;

  const endAndNotify = useCallback(
    async (notice, fallbackNotice) => {
      let finalNotice = notice;
      try {
        if (sessionId) await api.deleteSession(sessionId);
      } catch (err) {
        const gone = err instanceof ApiError && err.status === 404;
        if (!gone) finalNotice = fallbackNotice;
      }
      // Clear the session and go to Welcome. The notice lives in session state
      // so the page guard redirect cannot drop it.
      navigate("/", { replace: true });
      dispatch({ type: "RESET", notice: finalNotice });
    },
    [sessionId, dispatch, navigate],
  );

  useIdleExpiry(
    IDLE_MINUTES,
    () =>
      endAndNotify(
        "Your session expired after 15 minutes with no activity. Nothing was kept.",
        "Your session expired after 15 minutes with no activity. Data was cleared in this browser; the server could not be reached.",
      ),
    Boolean(sessionId),
  );

  async function handleDelete() {
    await endAndNotify(
      "Session deleted. Nothing was kept.",
      "Session closed in this browser. The server could not be reached to confirm deletion.",
    );
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand-block">
          <Link to="/" className="brand">
            FormGuard
          </Link>
          <span className="tagline">Scholarship packet pre-check</span>
        </div>
        {sessionId && (
          <button
            type="button"
            className="delete-session"
            onClick={handleDelete}
          >
            Delete session
          </button>
        )}
      </header>

      <main className="app-main">
        <Routes>
          <Route path="/" element={<Welcome />} />
          <Route path="/questions" element={<Questions />} />
          <Route path="/upload" element={<Upload />} />
          <Route path="/confirm" element={<Confirm />} />
          <Route path="/report" element={<Report />} />
          <Route path="/evidence/:ruleId" element={<Evidence />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>

      <footer className="app-footer">
        Not an official verification. The institute and state decide.
      </footer>
    </div>
  );
}
