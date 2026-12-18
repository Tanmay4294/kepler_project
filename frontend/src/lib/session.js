import { ApiError } from "../api/api.js";

export const SESSION_EXPIRED_NOTICE =
  "Your session expired. Nothing was kept. Start again.";

export function isSessionGone(err) {
  return err instanceof ApiError && err.status === 404;
}

// The session is gone (expired or deleted). Clear local state and start over.
export function goExpired(dispatch, navigate) {
  dispatch({ type: "RESET", notice: SESSION_EXPIRED_NOTICE });
  navigate("/", { replace: true });
}
