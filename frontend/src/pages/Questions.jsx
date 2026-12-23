import { useEffect, useRef, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";

const STEPS = [
  {
    title: "Application scope",
    intro: "This rulepack checks fresh applications for academic year 2026-27 only. Change these answers if they do not match your application.",
    questions: [
      {
        key: "application_track",
        label: "Application track",
        type: "select",
        options: [
          { value: "fresh", label: "Fresh application" },
          { value: "renewal", label: "Renewal application" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "FormGuard checks fresh applications only. A renewal is outside this rulepack.",
      },
      {
        key: "application_ay",
        label: "Academic year",
        type: "select",
        options: [
          { value: "2026-27", label: "2026-27" },
          { value: "other", label: "Another academic year" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "The rulepack and deadline register apply to AY 2026-27.",
      },
    ],
  },
  {
    title: "Your course and timing",
    intro: "Answer these questions about your current course and Class XII.",
    questions: [
      {
        key: "course",
        label: "What are you studying now?",
        type: "select",
        options: [
          { value: "regular", label: "Regular degree course" },
          { value: "distance", label: "Distance or correspondence course" },
          { value: "diploma", label: "Diploma course" },
          { value: "other", label: "Other" },
        ],
        help: "Choose the option that matches your current admission.",
      },
      {
        key: "first_year_admission",
        label: "Is this your first year of the current course?",
        type: "radio",
        options: [
          { value: "yes", label: "Yes" },
          { value: "no", label: "No" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "The fresh pathway generally applies to the first year of a regular degree.",
      },
      {
        key: "gap_year",
        label: "Did you take a gap year after Class XII?",
        type: "radio",
        options: [
          { value: "no", label: "No" },
          { value: "yes", label: "Yes" },
        ],
        help: "A gap year means a break after Class XII before you started your current course.",
      },
      {
        key: "admission_ay",
        label: "Academic year you started the current course",
        type: "text",
        placeholder: "For example: 2026-27",
        help: "Use the format YYYY-YY.",
      },
      {
        key: "class_xii_completion_ay",
        label: "Year you completed Class XII",
        type: "text",
        placeholder: "For example: 2026",
        help: "Enter the four-digit year printed on your Class XII result.",
      },
      {
        key: "board_session",
        label: "Which board session did you complete Class XII in?",
        type: "select",
        options: [
          { value: "regular", label: "Regular annual session" },
          { value: "compartment", label: "Compartment or supplementary session" },
          { value: "unusual", label: "Another unusual session" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "Choose Compartment, Another unusual session or Not sure if your board calendar was unusual. FormGuard does not infer a gap from dates.",
      },
      {
        key: "board_list",
        label:
          "Are you above the 80th percentile in Class XII for your stream and board?",
        type: "radio",
        options: [
          { value: "yes", label: "Yes" },
          { value: "no", label: "No" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "The 80th percentile is not the same as 80% marks. Check your board's official list. Choose 'Not sure' if you do not know.",
      },
      {
        key: "board",
        label: "Board name (optional)",
        type: "text",
        placeholder: "For example: Fictional State Board",
        optional: true,
        help: "This only helps the official list lookup. FormGuard cannot confirm the list.",
      },
      {
        key: "stream",
        label: "Stream (optional)",
        type: "text",
        placeholder: "For example: Science",
        optional: true,
        help: "This only helps the official list lookup.",
      },
    ],
  },
  {
    title: "Family and support",
    intro: "Answer these questions about your family income and other support.",
    questions: [
      {
        key: "income",
        label: "Gross annual family income (INR)",
        type: "decimal",
        placeholder: "For example: 320000",
        help: "The total income of your family for one year, before tax, in rupees. Use digits and up to two decimals.",
      },
      {
        key: "income_basis_confirmed",
        label: "Is your income certificate for your family and does it show gross annual family income?",
        type: "radio",
        options: [
          { value: "yes", label: "Yes" },
          { value: "unknown", label: "Not sure" },
        ],
        help: "Monthly or net-only amounts are not converted. If you are not sure, choose Not sure; the check will ask for manual verification.",
      },
      {
        key: "other_benefit_stage",
        label: "Do you receive or apply for another scholarship or fee benefit?",
        type: "radio",
        options: [
          { value: "none", label: "No" },
          { value: "applied_only", label: "I applied only; I do not receive one" },
          { value: "receiving", label: "I receive one" },
          { value: "unsure", label: "Not sure" },
        ],
        help: "Applying for a benefit is not the same as receiving it. Fee waivers and reimbursements count as benefits.",
      },
      {
        key: "received_benefit_type",
        label: "Which benefit do you receive?",
        type: "select",
        showIf: (answers) => answers.other_benefit_stage === "receiving",
        options: [
          { value: "merit_or_state_scholarship", label: "Merit or state scholarship" },
          { value: "fee_waiver_or_reimbursement", label: "Fee waiver or reimbursement" },
          { value: "other_welfare", label: "Other welfare benefit" },
          { value: "mixed_or_unsure", label: "Mixed or not sure" },
        ],
        help: "If you receive several benefits and any is a scholarship or fee benefit, choose that category.",
      },
      {
        key: "category",
        label: "Which category do you belong to?",
        type: "select",
        options: [
          { value: "general", label: "General" },
          { value: "obc", label: "OBC" },
          { value: "sc", label: "SC" },
          { value: "st", label: "ST" },
          { value: "ews", label: "EWS" },
        ],
        help: "Choose General if no reserved category applies to you.",
      },
      {
        key: "has_disability",
        label: "Do you have a disability?",
        type: "radioBool",
        options: [
          { value: false, label: "No" },
          { value: true, label: "Yes" },
        ],
        help: "Choose Yes if you have a valid disability certificate. UDID consent on NSP is a separate step.",
      },
    ],
  },
  {
    title: "Application identity",
    intro: "Type the details you will use in your NSP application. FormGuard compares these with your Class XII marksheet (R8).",
    questions: [
      {
        key: "application_student_name",
        label: "Your name as you will apply",
        type: "text",
        placeholder: "Full name",
        help: "Type the name exactly as you intend to submit it. FormGuard ignores letter case and extra spaces only.",
      },
      {
        key: "application_father_name",
        label: "Father's name as you will apply",
        type: "text",
        placeholder: "Full name",
        help: "Type the name exactly as you intend to submit it.",
      },
      {
        key: "application_roll_number",
        label: "Class XII roll number as you will apply",
        type: "text",
        placeholder: "For example: SP-000123",
        help: "Type the roll number exactly as printed on your Class XII marksheet.",
      },
    ],
  },
  {
    title: "Identity details",
    intro: "Enter the details from your Aadhaar and OTR. Do not enter Aadhaar numbers or OTR numbers. FormGuard compares only the names and dates of birth (R9).",
    questions: [
      {
        key: "name_aadhaar",
        label: "Your name as on Aadhaar",
        type: "text",
        placeholder: "Full name",
        help: "Type your name exactly as printed on your Aadhaar.",
      },
      {
        key: "father_aadhaar",
        label: "Father's name as on Aadhaar",
        type: "text",
        placeholder: "Full name",
        help: "Type your father's name exactly as printed on his Aadhaar.",
      },
      {
        key: "dob_aadhaar",
        label: "Date of birth as on Aadhaar",
        type: "date",
        help: "Choose the date. Use the format YYYY-MM-DD.",
      },
      {
        key: "name_otr",
        label: "Your name in OTR",
        type: "text",
        placeholder: "Full name",
        help: "Type the name recorded in your One Time Registration (OTR) on NSP.",
      },
      {
        key: "father_name_otr",
        label: "Father's name in OTR",
        type: "text",
        placeholder: "Full name",
        help: "Type the father's name recorded in your OTR.",
      },
      {
        key: "dob_otr",
        label: "Date of birth in OTR",
        type: "date",
        help: "Choose the date. Use the format YYYY-MM-DD.",
      },
    ],
  },
];

function isEmpty(value) {
  return value === undefined || value === null || value === "";
}

function isShown(q, answers) {
  return !q.showIf || q.showIf(answers);
}

function validateQuestion(q, value) {
  if (q.type === "radioBool") {
    return value === true || value === false
      ? null
      : "Please choose Yes or No.";
  }
  if (isEmpty(value)) {
    if (q.optional) return null;
    return q.type === "select" || q.type === "radio"
      ? "Please choose an option."
      : "Please enter a value.";
  }
  if (q.type === "number" && !/^\d+$/.test(String(value).trim())) {
    return "Enter digits only. For example: 320000.";
  }
  if (q.type === "decimal" && !/^\d+(\.\d{1,2})?$/.test(String(value).trim())) {
    return "Use digits with up to two decimals. For example: 320000 or 320000.50.";
  }
  if (q.type === "date") {
    const text = String(value).trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) {
      return "Use the format YYYY-MM-DD. For example: 2006-05-12.";
    }
    const parsed = new Date(`${text}T00:00:00Z`);
    if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== text) {
      return "Enter a real calendar date in YYYY-MM-DD format.";
    }
  }
  if (q.key === "admission_ay" && !/^\d{4}-\d{2}$/.test(String(value).trim())) {
    return "Use the academic year format YYYY-YY. For example: 2026-27.";
  }
  if (q.key === "class_xii_completion_ay" && !/^\d{4}$/.test(String(value).trim())) {
    return "Enter the four-digit year. For example: 2026.";
  }
  return null;
}

function cleanAnswers(answers) {
  const out = {};
  for (const step of STEPS) {
    for (const q of step.questions) {
      if (!isShown(q, answers)) continue;
      const value = answers[q.key];
      if (isEmpty(value) && q.optional) continue;
      if (q.type === "text" || q.type === "decimal" || q.type === "date") {
        out[q.key] = String(value ?? "").trim();
      } else if (q.type === "number") {
        out[q.key] = Number(String(value).trim());
      } else {
        out[q.key] = value;
      }
    }
  }
  return out;
}

export default function Questions() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const requestedStep = Number.isInteger(location.state?.step)
    ? Math.min(Math.max(location.state.step, 0), STEPS.length - 1) : 0;
  const [step, setStep] = useState(requestedStep);
  const [answers, setAnswers] = useState(() => ({
    application_track: "fresh", application_ay: "2026-27", ...state.answers,
  }));
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const heading = useRef(null);

  useEffect(() => {
    heading.current?.focus();
  }, [step]);

  if (!state.sessionId) return <Navigate to="/" replace />;
  const current = STEPS[step];
  const lastStep = step === STEPS.length - 1;
  const percent = Math.round(((step + 1) / STEPS.length) * 100);

  function setAnswer(key, value) {
    setAnswers((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => (prev[key] ? { ...prev, [key]: null } : prev));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const stepErrors = {};
    for (const q of current.questions) {
      if (!isShown(q, answers)) continue;
      const message = validateQuestion(q, answers[q.key]);
      if (message) stepErrors[q.key] = message;
    }
    setErrors(stepErrors);
    if (Object.keys(stepErrors).length > 0) return;

    if (!lastStep) {
      setStep(step + 1);
      return;
    }

    setSaving(true);
    setSaveError(null);
    try {
      const clean = cleanAnswers(answers);
      await api.saveAnswers(state.sessionId, clean);
      dispatch({ type: "ANSWERS", sessionId: state.sessionId, answers: clean });
      navigate("/upload");
    } catch (err) {
      if (isSessionGone(err)) {
        goExpired(dispatch, state.sessionId);
        return;
      }
      setSaveError(
        err instanceof ApiError ? err.message : "Could not save your answers. Try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="question-layout">
      <aside className="question-guide" aria-label="Question sections">
        <h2>Application questions</h2>
        <ol>
          {STEPS.map(({ title }, index) => (
            <li key={title} aria-current={index === step ? "step" : undefined}
              className={index < step ? "done" : ""}>
              <span aria-hidden="true">{index < step ? "✓" : index + 1}</span> {title}
            </li>
          ))}
        </ol>
      </aside>
      <section className="question-content">
        <p className="eyebrow">Section {step + 1} of {STEPS.length}</p>
        <div
          className="progress"
          role="progressbar"
          aria-label="Question progress"
          aria-valuemin={0}
          aria-valuemax={STEPS.length}
          aria-valuenow={step + 1}
        >
          <div className="progress-bar" style={{ width: `${percent}%` }} />
        </div>

        <h1 ref={heading} tabIndex={-1}>{current.title}</h1>
        <p className="lead">{current.intro}</p>
        {state.checked && (
          <p className="notice">Changing an answer marks the last report out of date. Run the check again to refresh it.</p>
        )}

        <form className="form" onSubmit={handleSubmit} noValidate inert={saving}>
          {current.questions.filter((q) => isShown(q, answers)).map((q) => {
            const error = errors[q.key];
            const describedBy = `help-${q.key}${error ? ` err-${q.key}` : ""}`;
            const errorText = error && (
              <p className="error" id={`err-${q.key}`} role="alert">
                Error: {error}
              </p>
            );

            if (q.type === "radio" || q.type === "radioBool") {
              return (
                <fieldset
                  key={q.key}
                  className={error ? "field has-error" : "field"}
                >
                  <legend>{q.label}</legend>
                  <p className="help" id={`help-${q.key}`}>
                    {q.help}
                  </p>
                  <div className="options">
                    {q.options.map((opt) => (
                      <label className="option" key={String(opt.value)}>
                        <input
                          type="radio"
                          name={q.key}
                          value={String(opt.value)}
                          checked={answers[q.key] === opt.value}
                          onChange={() => setAnswer(q.key, opt.value)}
                          aria-describedby={describedBy}
                          aria-invalid={Boolean(error)}
                        />
                        <span>{opt.label}</span>
                      </label>
                    ))}
                  </div>
                  {errorText}
                </fieldset>
              );
            }

            return (
              <div
                key={q.key}
                className={error ? "field has-error" : "field"}
              >
                <label htmlFor={`q-${q.key}`}>{q.label}{q.optional ? "" : " *"}</label>
                <p className="help" id={`help-${q.key}`}>
                  {q.help}
                </p>
                {q.type === "select" ? (
                  <select
                    id={`q-${q.key}`}
                    value={answers[q.key] ?? ""}
                    onChange={(e) => setAnswer(q.key, e.target.value)}
                    aria-describedby={describedBy}
                    aria-invalid={Boolean(error)}
                  >
                    <option value="" disabled>
                      Choose an option
                    </option>
                    {q.options.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    id={`q-${q.key}`}
                    type={q.type === "date" ? "date" : "text"}
                    inputMode={q.type === "number" || q.type === "decimal" ? "decimal" : undefined}
                    value={answers[q.key] ?? ""}
                    placeholder={q.placeholder}
                    onChange={(e) => setAnswer(q.key, e.target.value)}
                    aria-describedby={describedBy}
                    aria-invalid={Boolean(error)}
                  />
                )}
                {errorText}
              </div>
            );
          })}

          {saveError && (
            <p className="error" role="alert">
              Error: {saveError}
            </p>
          )}

          <div className="actions row">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => (step === 0 ? navigate("/") : setStep(step - 1))}
              disabled={saving}
            >
              Back
            </button>
            <button type="submit" disabled={saving}>
              {saving
                ? "Saving…"
                : lastStep
                  ? "Save and continue to upload"
                  : "Next"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
