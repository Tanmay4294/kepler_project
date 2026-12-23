import { useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/api.js";
import DocumentPreview from "../components/DocumentPreview.jsx";
import { candidateBox, evidenceBox } from "../lib/review.js";
import { StatusBadge } from "./Report.jsx";
import { useSession } from "../state/sessionContext.js";

const CATEGORY_LABEL = {
  marksheet: "Class XII marksheet",
  income_certificate: "Income certificate",
  category_certificate: "Category certificate",
  disability_certificate: "Disability certificate",
};
const EXTRACTION_LABEL = {
  extracted: "extracted",
  partial: "partly extracted",
  failed: "not extracted",
  ocr_unavailable: "could not be read because OCR is unavailable",
  pending: "pending",
};
const STAGE_LABEL = {
  submission: "Student submission",
  defective_application: "Defective application correction",
  institute_verification: "Institute verification",
  state_l2_verification: "State L2 verification",
};
const BASIS_NOTE = {
  prior_cycle_guidance: "Prior-cycle guidance",
  scheme_guideline: "Scheme guideline",
  current_cycle_notice: "Current-cycle notice",
  operational_reference: "Operational reference",
};
const EDIT_STEP = { R8: 3, R9: 4, R1: 1, R2: 1, R3: 1, R5: 2, R4: 2 };

function textValue(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  if (value === null || value === undefined || value === "") return "Not provided";
  if (Array.isArray(value)) return value.join(", ");
  return String(value);
}

function deadlineText(deadline) {
  if (!deadline) return "Not available";
  if (deadline.precision === "date") {
    return `${deadline.local_date} (${deadline.timezone})`;
  }
  const instant = Date.parse(deadline.instant);
  return `${Number.isFinite(instant) ? new Date(instant).toLocaleString() : deadline.instant} (${deadline.timezone})`;
}

function realRows(finding) {
  return (finding.evidence ?? []).map((item, index) => {
    if (item.kind === "questionnaire") {
      return { key: `q-${index}`, label: item.label, value: textValue(item.value) };
    }
    if (item.kind === "confirmed_candidate") {
      return {
        key: `c-${index}`, label: item.label, value: item.reviewed_value,
        docId: item.candidate?.document_id, page: item.candidate?.page_number,
        box: candidateBox(item.candidate), highlightLabel: item.label,
      };
    }
    if (item.kind === "corrected_candidate") {
      const original = item.original_candidate;
      const status = item.transcription_attested ? "attested correction" : "correction not attested";
      const originalText = original?.original_value ? `; original extracted value: ${original.original_value}` : "";
      return {
        key: `c-${index}`, label: item.label,
        value: `${item.applicant_corrected_value} (${status}${originalText})`,
        docId: original?.document_id, page: original?.page_number,
        box: candidateBox(original),
        highlightLabel: `original extracted value for ${item.label}`,
      };
    }
    if (item.kind === "manual_value") {
      return { key: `m-${index}`, label: item.label, value: item.applicant_entered_value };
    }
    if (item.kind === "document_status") {
      const pageText = item.page_number ? `, page ${item.page_number}` : "";
      return {
        key: `d-${index}`, label: `${CATEGORY_LABEL[item.category] ?? item.category} status`,
        value: `${EXTRACTION_LABEL[item.extraction_status] ?? item.extraction_status}${pageText}`,
      };
    }
    if (item.kind === "applicant_document_review") {
      const type = item.type_confirmed === true ? "confirmed" : item.type_confirmed === false ? "not confirmed" : "not sure";
      const legibility = item.legibility === "readable" ? "readable" : item.legibility === "unreadable" ? "unreadable" : "not checked";
      return {
        key: `r-${index}`, label: `${CATEGORY_LABEL[item.category] ?? item.category} review`,
        value: `Document type ${type}; legibility ${legibility}`,
      };
    }
    if (item.kind === "official_deadline") {
      return {
        key: `e-${index}`, label: STAGE_LABEL[item.stage] ?? item.stage,
        value: deadlineText(item.deadline),
      };
    }
    return { key: `x-${index}`, label: "Evidence", value: "Unsupported evidence entry" };
  });
}

function legacyRows(finding) {
  return (finding.values ?? []).map((value, index) => ({
    key: `v-${index}`, label: value.label, value: value.value,
    docId: value.evidence?.document_id ?? (api.mode === "mock" ? value.document : null),
    page: value.evidence?.page_number ?? value.page,
    box: api.mode === "mock" ? value.box : null,
    highlightLabel: value.label,
  }));
}

export default function Evidence() {
  const { state } = useSession();
  const navigate = useNavigate();
  const { findingId } = useParams();
  const finding = state.findings.find((item) => String(item.id) === findingId);
  const [shownIndex, setShownIndex] = useState(null);
  const rows = finding ? (Array.isArray(finding.evidence) ? realRows(finding) : legacyRows(finding)) : [];
  const hasDocument = (row) => Boolean(row.docId);
  const shown = shownIndex != null ? rows[shownIndex] : rows.find(hasDocument);
  const metadata = state.docs.find((doc) => doc.id === shown?.docId)
    ?.pages.find((item) => item.page_number === shown?.page);
  let box = shown?.box ?? null;
  if (api.mode === "real" && shown && !box && finding?.evidence) {
    // Legacy fallback if a value carries a raw bbox evidence object.
    box = evidenceBox(shown.evidence, metadata);
  }

  if (!state.sessionId) return <Navigate to="/" replace />;
  if (!api.verificationAvailable) return <Navigate to="/report" replace />;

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

  const sources = Array.isArray(finding.source_ids)
    ? finding.source_ids.map((id) => (state.report?.sources ?? []).find((source) => source.id === id)).filter(Boolean)
    : [];
  const legacySource = finding.source;
  const hasSources = sources.length > 0 || Boolean(legacySource?.url);
  const isReal = Array.isArray(finding.evidence);
  const editStep = EDIT_STEP[finding.rule_id] ?? 0;

  return (
    <div className="evidence-page">
      <div className={shown ? "split" : ""}>
        {shown && (
          <div className="viewer-panel">
            <p className="viewer-caption">
              Showing <b>{shown.highlightLabel ?? shown.label}</b>
              {shown.page ? ` · page ${shown.page}` : ""}
            </p>
            <DocumentPreview documentId={shown.docId} page={shown.page} box={box}
              label={box ? (shown.highlightLabel ?? shown.label) : null} />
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
            <StatusBadge status={finding.canonical_status ?? finding.status} />
            {" "}<span className="hint">{finding.rule_id}</span>
          </p>

          {finding.blocks_eligibility && (
            <p className="eligibility-warning">
              <b>This may make you ineligible.</b>
            </p>
          )}

          <p>{finding.message}</p>

          {rows.length > 0 && (
            <table className="values-table">
              <tbody>
                {rows.map((row, index) => (
                  <tr key={row.key}>
                    <th scope="row">{row.label}</th>
                    <td>{row.value}</td>
                    <td>
                      {hasDocument(row) && (
                        <button
                          type="button"
                          className="btn-secondary btn-small"
                          onClick={() => setShownIndex(index)}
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
              <p className="hint">No separate action is needed for this finding.</p>
            )}
          </div>

          <div className="evidence-block evidence-source">
            <h2>Official source{hasSources && (sources.length > 1 || legacySource) ? "s" : ""}</h2>
            {sources.length > 0 ? (
              <ul className="source-list">
                {sources.map((source) => (
                  <li key={source.id}>
                    <a href={source.url} target="_blank" rel="noreferrer">
                      {source.title}
                    </a>
                    <span className="hint">
                      {" "}· {source.issuer} · {source.locator}
                      {source.document_ay ? ` · AY ${source.document_ay}` : ""}
                      {source.basis === "prior_cycle_guidance" ? " · prior-cycle guidance" : ""}
                    </span>
                    {BASIS_NOTE[source.basis] === "Prior-cycle guidance" && (
                      <p className="hint">
                        This source is prior-cycle guidance. Check the current AY 2026-27 notice before you rely on it.
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            ) : legacySource?.url ? (
              <p>
                <a href={legacySource.url} target="_blank" rel="noreferrer">
                  Official source: {legacySource.label ?? "Rule document"}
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
              {isReal ? "Correct extracted value" : "Correct a value"}
            </button>
            {isReal && (
              <button type="button" className="btn-secondary"
                onClick={() => navigate("/questions", { state: { step: editStep } })}>
                Edit application answers
              </button>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
