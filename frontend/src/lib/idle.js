import { useEffect, useRef } from "react";

// Calls onExpire after `minutes` without clicks, keys or scrolling
export function useIdleExpiry(minutes, onExpire, active = true) {
  const cb = useRef(onExpire);
  useEffect(() => {
    cb.current = onExpire;
  }, [onExpire]);
  useEffect(() => {
    if (!active) return;
    let timer;
    const reset = () => {
      clearTimeout(timer);
      timer = setTimeout(() => cb.current(), minutes * 60_000);
    };
    const events = ["pointerdown", "keydown", "scroll"];
    events.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    reset();
    return () => {
      clearTimeout(timer);
      events.forEach((e) => window.removeEventListener(e, reset));
    };
  }, [minutes, active]);
}

// Used by the "Delete session" button and by the idle timer
export async function endSession(sessionId, dispatch, api) {
  try {
    if (sessionId) await api.deleteSession(sessionId);
  } finally {
    dispatch({ type: "RESET" });
  }
}
