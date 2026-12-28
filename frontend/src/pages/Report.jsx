import { useEffect, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import {
  FINDING_ORDER, STATUS_LABEL, canonicalStatus, isReviewed, reportFromResult,
} from "../lib/review.js";
import { useSession } from "../state/sessionContext.js";
import Icon from "../components/Icon.jsx";

const ICON = {
  needs_attention: "!", manual_review: "?", insufficient_information: "?",
  passed: "✓", not_applicable: "–",
};
const BADGE = {
  needs_attention: "fix", manual_review: "check", insufficient_information: "check",
  passed: "pass", not_applicable: "na",
};

export function StatusBadge({ status }) {
  const key = canonicalStatus(status);
  const label = STATUS_LABEL[key] ?? status;
  const badge = BADGE[key] ?? String(status).toLowerCase();
  return (
    <span className={`badge ${badge}`}>
      <span aria-hidden="true">{ICON[key] ?? "?"}</span>{" "}
      {label}
    </span>
  );
}

export default function Report() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const [rerunning, setRerunning] = useState(false);
  const [rerunError, setRerunError] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [pdfError, setPdfError] = useState(null);
  const report = state.report;
  const sessionId = state.sessionId;
  const inputRevision = report?.inputRevision ?? null;
  const validUntil = report?.validUntil ?? null;

  // A result is only valid for the input revision it was computed from and
  // until its earliest known invalidation boundary.
  useEffect(() => {
    if (!sessionId || !state.checked || api.mode === "mock") return undefined;
    let active = true;
    let timer;
    const markStale = () => {
      if (active) dispatch({ type: "STALE", sessionId });
    };
    const boundary = validUntil ? Date.parse(validUntil) : NaN;
    if (Number.isFinite(boundary)) {
      if (Date.now() >= boundary) markStale();
      else timer = setTimeout(markStale, Math.min(boundary - Date.now(), 2_147_483_647));
    }
    async function sync() {
      if (document.visibilityState === "hidden") return;
      try {
        await api.getSession(sessionId);
      } catch (err) {
        if (active && isSessionGone(err)) goExpired(dispatch, sessionId);
        return;
      }
      if (!active) return;
      const current = api.revision?.(sessionId) ?? null;
      if (current != null && inputRevision != null && current !== inputRevision) markStale();
      if (Number.isFinite(boundary) && Date.now() >= boundary) markStale();
    }
    window.addEventListener("focus", sync);
    document.addEventListener("visibilitychange", sync);
    return () => {
      active = false;
      clearTimeout(timer);
      window.removeEventListener("focus", sync);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [sessionId, state.checked, inputRevision, validUntil, dispatch]);

  if (!state.sessionId) return <Navigate to="/" replace />;

  const findings = state.findings ?? [];

  async function rerun() {
    setRerunning(true);
    setRerunError(null);
    try {
      const res = await api.check(state.sessionId);
      const normalized = reportFromResult(res);
      dispatch({
        type: "FINDINGS", sessionId: state.sessionId,
        findings: normalized.findings, report: normalized.report,
      });
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, state.sessionId);
        return;
      }
      setRerunError(
        err instanceof ApiError
          ? err.message
          : "Could not run the check again. Check your connection and try again.",
      );
    } finally {
      setRerunning(false);
    }
  }

  async function downloadPdf() {
    if (!state.sessionId || downloadingPdf || state.stale) return;
    setDownloadingPdf(true);
    setPdfError(null);
    try {
      const blob = await api.downloadReportPdf(state.sessionId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "formguard-review-report.pdf";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, state.sessionId);
        return;
      }
      setPdfError(
        err instanceof ApiError
          ? err.message
          : "Could not download the PDF report. Try again.",
      );
    } finally {
      setDownloadingPdf(false);
    }
  }

  if (!api.verificationAvailable) {
    return (
      <div className="report-page">
        <h1>Scholarship verification</h1>
        <div className="report-empty">
          <span className="section-icon"><Icon name="info" /></span>
          <div>
            <h2>Scholarship verification is not yet available</h2>
            <p>Your answers and document reviews remain available in this session.</p>
            <button type="button" onClick={() => navigate("/confirm")}>Back to document review</button>
          </div>
        </div>
        <dl className="packet-summary" aria-label="Your packet">
          <div><dt>Documents added</dt><dd>{state.docs.length}</dd></div>
          <div><dt>Fields reviewed</dt><dd>{state.fields.filter(isReviewed).length}</dd></div>
          <div><dt>Fields unresolved</dt><dd>{state.fields.filter((field) => !isReviewed(field)).length}</dd></div>
        </dl>
      </div>
    );
  }

  if (!state.checked) {
    return (
      <div className="page-narrow">
        <h1>Your check results</h1>
        <div className="notice warn">
          <p>
            No check has run for this session yet. Confirm the values read from
            your documents first.
          </p>
          <button type="button" onClick={() => navigate("/confirm")}>
            Go to confirm values
          </button>
        </div>
      </div>
    );
  }

  const counts = report?.statusCounts ?? Object.fromEntries(FINDING_ORDER.map((key) => [
    key, findings.filter((finding) => finding.canonical_status === key).length,
  ]));
  const isMock = api.mode === "mock";
  const rulepackVersion = report?.rulepack?.version ?? null;
  const verifiedAt = report?.verifiedAt && Number.isFinite(Date.parse(report.verifiedAt))
    ? new Date(report.verifiedAt).toLocaleString() : null;

  return (
    <div className="report-page">
      <h1>Your check results</h1>
      <p className="lead">
        {isMock
          ? "Simulated results from the fictional FormGuard demo."
          : "Pre-submission check for a fresh AY 2026-27 application. FormGuard checked your answers, documents and declarations against the loaded rulepack."}
      </p>
      {!isMock && report && (
        <p className="hint">
          {verifiedAt && <>Checked {verifiedAt}. </>}
          {rulepackVersion && <>Rulepack {rulepackVersion}. </>}
          This is not an official verification.
        </p>
      )}
      {!isMock && api.downloadReportPdf && (
        <div className="report-actions">
          <button
            type="button"
            className="btn-secondary"
            onClick={downloadPdf}
            disabled={downloadingPdf || state.stale}
          >
            <Icon name="download" />{" "}
            {downloadingPdf ? "Preparing PDF…" : "Download PDF report"}
          </button>
          {state.stale && (
            <span className="hint">Run the check again before exporting.</span>
          )}
        </div>
      )}
      {pdfError && (
        <p className="error" role="alert">
          Error: {pdfError}
        </p>
      )}

      {state.stale && (
        <div role="alert" className="stale">
          <p>
            You changed something after this check. These results are out of
            date.
          </p>
          <button type="button" onClick={rerun} disabled={rerunning}>
            {rerunning ? "Checking…" : "Run check again"}
          </button>
        </div>
      )}

      {rerunError && (
        <p className="error" role="alert">
          Error: {rerunError}
        </p>
      )}

      <ul className="counts" aria-label="Result counts">
        {FINDING_ORDER.map((key) => (
          <li key={key}>
            <StatusBadge status={key} />
            <b className="count">{counts[key] ?? 0}</b>
          </li>
        ))}
      </ul>

      {findings.length === 0 && (
        <div className="notice ok">
          <b>No results were returned by this check.</b> Read the manual checks
          again before you submit.
        </div>
      )}

      <div className={state.stale ? "dim" : ""}>
        {FINDING_ORDER.map((key) => {
          const items = findings.filter((finding) => finding.canonical_status === key);
          if (!items.length) return null;
          return (
            <details key={key} className="group" open>
              <summary>
                <StatusBadge status={key} />
                <span className="group-count">{items.length}</span>
              </summary>
              <ul className="finding-list">
                {items.map((f) => (
                  <li key={f.id}>
                    <button
                      type="button"
                      className="finding"
                      onClick={() =>
                        navigate(
                          `/evidence/${encodeURIComponent(f.id)}`,
                        )
                      }
                    >
                      <span className="finding-meta"><StatusBadge status={f.canonical_status} /><b>{f.rule_id}</b></span>
                      <strong>{f.title}</strong>
                      <span className="hint">{f.message}</span>
                      <span className="finding-action">View evidence <Icon name="arrow" /></span>
                      {f.blocks_eligibility && (
                        <span className="eligibility-flag">
                          May make you ineligible
                        </span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </details>
          );
        })}
      </div>

      <p className="disclaimer">
        Not an official verification. The institute and state decide.
      </p>
    </div>
  );
}
