import { api, ApiError } from "../api/api.js";

export const SESSION_EXPIRED_NOTICE =
  "Your session expired. Nothing was kept. Start again.";

export function isSessionGone(err) {
  return err instanceof ApiError && err.sessionGone;
}

// The session is gone (expired or deleted). Clear local state and start over.
export function goExpired(dispatch, sessionId) {
  api.forgetSession(sessionId);
  dispatch({ type: "RESET", sessionId, notice: SESSION_EXPIRED_NOTICE });
}
