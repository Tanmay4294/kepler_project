import { useEffect, useState } from "react";
import { useSession } from "../state/sessionContext.js";
import { api, ApiError } from "../api/api.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import HighlightViewer from "./HighlightViewer.jsx";

export default function DocumentPreview({ documentId, page, box, label, zoom, fitWidth, focusRequest }) {
  const { state: { sessionId }, dispatch } = useSession();
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState(null);
  const requestId = `${sessionId}/${documentId}/${page}/${retry}`;

  useEffect(() => {
    if (!sessionId || !documentId || !page) return;
    const controller = new AbortController();
    let objectUrl;
    api.previewPage(sessionId, documentId, page, controller.signal).then((image) => {
      if (controller.signal.aborted) return;
      objectUrl = URL.createObjectURL(image);
      setResult({ requestId, src: objectUrl });
    }).catch((err) => {
      if (controller.signal.aborted) return;
      if (isSessionGone(err)) {
        goExpired(dispatch, sessionId);
        return;
      }
      setResult({ requestId, error: err instanceof ApiError ? err.message : "The preview could not be loaded." });
    });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [documentId, page, sessionId, requestId, dispatch]);

  if (!documentId || !page || !sessionId) return null;
  if (result?.requestId !== requestId) return <p className="notice" role="status">Loading preview…</p>;
  if (result.error) return (
    <div className="notice warn">
      <p role="alert">{result.error}</p>
      <button type="button" className="btn-secondary btn-small" onClick={() => setRetry((number) => number + 1)}>
        Retry preview
      </button>
    </div>
  );
  return <HighlightViewer src={result.src} box={box} label={label} zoom={zoom} fitWidth={fitWidth} focusRequest={focusRequest} />;
}
