import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { adaptFindings, isReviewed } from "../lib/review.js";
import { useSession } from "../state/sessionContext.js";
import Icon from "../components/Icon.jsx";

const ORDER = ["FIX", "CHECK", "PASS", "NA"];
const LABEL = {
  FIX: "Needs attention",
  CHECK: "Manual verification",
  PASS: "Passed",
  NA: "Not applicable",
};
const ICON = { FIX: "!", CHECK: "?", PASS: "✓", NA: "–" };

export function StatusBadge({ status }) {
  return (
    <span className={`badge ${String(status).toLowerCase()}`}>
      <span aria-hidden="true">{ICON[status] ?? "?"}</span>{" "}
      {LABEL[status] ?? status}
    </span>
  );
}

export default function Report() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const [rerunning, setRerunning] = useState(false);
  const [rerunError, setRerunError] = useState(null);

  if (!state.sessionId) return <Navigate to="/" replace />;

  const findings = state.findings ?? [];
  const groups = ORDER.map((s) => ({
    s,
    items: findings.filter((f) => f.status === s),
  }));

  async function rerun() {
    setRerunning(true);
    setRerunError(null);
    try {
      const res = await api.check(state.sessionId);
      dispatch({ type: "FINDINGS", sessionId: state.sessionId, findings: adaptFindings(res) });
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

  return (
    <div className="report-page">
      <h1>Your check results</h1>
      <p className="lead">
        Simulated results from the fictional FormGuard demo.
      </p>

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
        {groups.map(({ s, items }) => (
          <li key={s}>
            <StatusBadge status={s} />
            <b className="count">{items.length}</b>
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
        {groups
          .filter((g) => g.items.length)
          .map(({ s, items }) => (
            <details key={s} className="group" open>
              <summary>
                <StatusBadge status={s} />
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
                      <span className="finding-meta"><StatusBadge status={f.status} /><b>{f.rule_id}</b></span>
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
          ))}
      </div>

      <p className="disclaimer">
        Not an official verification. The institute and state decide.
      </p>
    </div>
  );
}
