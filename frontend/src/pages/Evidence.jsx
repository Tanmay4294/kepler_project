import { useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/api.js";
import HighlightViewer from "../components/HighlightViewer.jsx";
import { StatusBadge } from "./Report.jsx";
import { useSession } from "../state/sessionContext.js";

export default function Evidence() {
  const { state } = useSession();
  const navigate = useNavigate();
  const { ruleId } = useParams();
  const finding = state.findings.find((f) => f.rule_id === ruleId);
  const values = finding?.values ?? [];
  const withDoc = values.filter((v) => v.document);
  const [shownLabel, setShownLabel] = useState(null);
  const shown =
    withDoc.find((v) => v.label === shownLabel) ?? withDoc[0] ?? null;

  if (!state.sessionId) return <Navigate to="/" replace />;

  if (!finding) {
    return (
      <div className="page-narrow">
        <h1>Result not found</h1>
        <div className="notice warn">
          <p>
            This result is not available. Run the check again to see current
            results.
          </p>
          <Link to="/report" className="btn-secondary btn-link">
            Back to report
          </Link>
        </div>
      </div>
    );
  }

  const source = finding.source;
  const hasSource = Boolean(source?.url);

  return (
    <div>
      <p className="step-label">Step 6 of 6: Evidence</p>

      <div className={shown ? "split" : ""}>
        {shown && (
          <div className="viewer-panel">
            <p className="viewer-caption">
              Showing <b>{shown.label}</b>
              {shown.page ? ` · page ${shown.page}` : ""}
            </p>
            <HighlightViewer
              box={shown.box}
              label={shown.label}
              src={api.pageUrl(state.sessionId, shown.document, shown.page)}
            />
          </div>
        )}

        <section className="evidence-panel">
          <p>
            <Link to="/report" className="btn-secondary btn-link">
              Back to report
            </Link>
          </p>

          <h1>{finding.title}</h1>
          <p>
            <StatusBadge status={finding.status} />
          </p>

          {finding.blocks_eligibility && (
            <p className="eligibility-warning">
              <b>This may make you ineligible.</b>
            </p>
          )}

          <p>{finding.message}</p>

          {values.length > 0 && (
            <table className="values-table">
              <tbody>
                {values.map((v, index) => (
                  <tr key={`${v.label}-${index}`}>
                    <th scope="row">{v.label}</th>
                    <td>{v.value}</td>
                    <td>
                      {v.document && (
                        <button
                          type="button"
                          className="btn-secondary btn-small"
                          onClick={() => setShownLabel(v.label)}
                        >
                          Show on document
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <div className="evidence-block">
            <h2>What to do</h2>
            {finding.next_step ? (
              <p>{finding.next_step}</p>
            ) : (
              <p className="error" role="alert">
                This result is missing a next step. Report this to the team.
              </p>
            )}
          </div>

          <div className="evidence-block evidence-source">
            <h2>Official source</h2>
            {hasSource ? (
              <p>
                <a href={source.url} target="_blank" rel="noreferrer">
                  Official source: {source.label ?? "Rule document"}
                </a>
              </p>
            ) : (
              <p className="error" role="alert">
                This result is missing its official source. Report this to the
                team.
              </p>
            )}
          </div>

          <div className="actions row">
            <button type="button" onClick={() => navigate("/confirm")}>
              Correct a value
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
