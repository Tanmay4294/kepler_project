import { useCallback, useEffect, useRef, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api/api.js";
import { useIdleExpiry } from "./lib/idle.js";
import { goExpired, isSessionGone } from "./lib/session.js";
import Confirm from "./pages/Confirm.jsx";
import Evidence from "./pages/Evidence.jsx";
import Questions from "./pages/Questions.jsx";
import Report from "./pages/Report.jsx";
import Upload from "./pages/Upload.jsx";
import Welcome from "./pages/Welcome.jsx";
import { useSession } from "./state/sessionContext.js";
import ApplicationProgress from "./components/ApplicationProgress.jsx";
import Icon from "./components/Icon.jsx";

const IDLE_MINUTES = 15;

export default function App() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const sessionId = state.sessionId;
  const expiresAt = state.expiresAt;
  const endingRef = useRef(false);
  const [ending, setEnding] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  const endSession = useCallback(async (idle = false) => {
    if (!sessionId || endingRef.current) return;
    endingRef.current = true;
    setEnding(true);
    setError(null);
    try {
      await api.deleteSession(sessionId);
      const notice = idle
        ? "Your session expired after 15 minutes with no activity. Nothing was kept."
        : "Session deleted. Nothing was kept.";
      dispatch({ type: "RESET", sessionId, notice });
      navigate("/", { replace: true });
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, sessionId);
      } else if (idle) {
        api.forgetSession(sessionId);
        dispatch({
          type: "RESET", sessionId,
          notice: "This browser cleared the session after inactivity. Server deletion could not be confirmed.",
        });
      } else {
        try {
          await api.getSession(sessionId);
        } catch (verifyError) {
          if (isSessionGone(verifyError)) {
            api.forgetSession(sessionId);
            dispatch({
              type: "RESET", sessionId,
              notice: "This session is no longer accessible. Server file removal could not be confirmed.",
            });
            return;
          }
        }
        setError("Server deletion could not be confirmed. Try Delete session again.");
      }
    } finally {
      endingRef.current = false;
      setEnding(false);
    }
  }, [sessionId, dispatch, navigate]);

  useIdleExpiry(IDLE_MINUTES, () => endSession(true), Boolean(sessionId));

  // Keep session credentials and applicant data in memory only.
  // Warn before refreshing or closing the tab while a session is open.
  useEffect(() => {
    if (!sessionId) return undefined;
    const warnBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warnBeforeUnload);
    return () => window.removeEventListener("beforeunload", warnBeforeUnload);
  }, [sessionId]);

  useEffect(() => {
    const deadline = Date.parse(expiresAt);
    if (!sessionId || !Number.isFinite(deadline)) return;
    let active = true;
    let timer;
    async function verifyExpiry() {
      if (Date.now() >= deadline && !endingRef.current) {
        try {
          await api.getSession(sessionId);
        } catch (err) {
          if (active && isSessionGone(err)) {
            goExpired(dispatch, sessionId);
            return;
          }
        }
      }
      if (active) timer = setTimeout(verifyExpiry, Math.max(60_000, Math.min(deadline - Date.now(), 2_147_000_000)));
    }
    timer = setTimeout(verifyExpiry, Math.max(0, Math.min(deadline - Date.now(), 2_147_000_000)));
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [sessionId, expiresAt, dispatch]);

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <Link to="/" className="brand">
            <span className="brand-mark"><Icon name="shield" /></span>FormGuard
          </Link>
          <div className="header-actions">
            {api.mode === "mock" && <span className="mode-label">Fictional demo</span>}
            {sessionId && (
              <button type="button" className="delete-session" onClick={() => endSession()} disabled={ending}>
                <Icon name="trash" />{ending ? "Deleting session…" : "Delete session"}
              </button>
            )}
          </div>
        </div>
      </header>

      {sessionId && error && <p className="error" role="alert">{error}</p>}
      <main className={pathname === "/" ? "app-main is-home" : "app-main"} inert={ending}>
        {sessionId && <ApplicationProgress pathname={pathname} />}
        <Routes>
          <Route path="/" element={<Welcome />} />
          <Route path="/questions" element={<Questions />} />
          <Route path="/upload" element={<Upload />} />
          <Route path="/confirm" element={<Confirm />} />
          <Route path="/report" element={<Report />} />
          <Route path="/evidence/:findingId" element={<Evidence />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>

      <footer className="app-footer">
        Not an official verification. The institute and state decide.
      </footer>
    </div>
  );
}
