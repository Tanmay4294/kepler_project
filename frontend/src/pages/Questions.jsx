import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/api.js";
import { goExpired, isSessionGone } from "../lib/session.js";
import { useSession } from "../state/sessionContext.js";

const STEPS = [
  {
    title: "Your course",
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
    ],
  },
  {
    title: "Family and support",
    intro: "Answer these questions about your family income and other support.",
    questions: [
      {
        key: "income",
        label: "Gross annual family income (Rs)",
        type: "number",
        placeholder: "For example: 320000",
        help: "The total income of your family for one year, before tax, in rupees.",
      },
      {
        key: "other_scholarship",
        label: "Do you receive any other scholarship or fee reimbursement?",
        type: "radio",
        options: [
          { value: "no", label: "No" },
          { value: "yes", label: "Yes" },
        ],
        help: "Include scholarships from state, central or private schemes.",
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
        help: "Choose Yes if you have a valid disability certificate.",
      },
    ],
  },
  {
    title: "Identity details",
    intro: "Type the details exactly as printed on your Aadhaar and marksheet.",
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
        help: "Type your father's name exactly as printed on your Aadhaar.",
      },
      {
        key: "dob_aadhaar",
        label: "Date of birth as on Aadhaar",
        type: "text",
        placeholder: "DD-MM-YYYY",
        help: "Use DD-MM-YYYY format. For example: 01-01-2006.",
      },
      {
        key: "roll_typed",
        label: "Class XII roll number",
        type: "text",
        placeholder: "For example: SP-000123",
        help: "Type your roll number exactly as printed on your Class XII marksheet.",
      },
    ],
  },
];

function isEmpty(value) {
  return value === undefined || value === null || value === "";
}

function validateQuestion(q, value) {
  if (q.type === "radioBool") {
    return value === true || value === false
      ? null
      : "Please choose Yes or No.";
  }
  if (isEmpty(value)) {
    return q.type === "select" || q.type === "radio"
      ? "Please choose an option."
      : "Please enter a value.";
  }
  if (q.type === "number" && !/^\d+$/.test(String(value).trim())) {
    return "Enter digits only. For example: 320000.";
  }
  return null;
}

function cleanAnswers(answers) {
  const out = {};
  for (const step of STEPS) {
    for (const q of step.questions) {
      const value = answers[q.key];
      if (q.type === "number") out[q.key] = Number(String(value).trim());
      else if (q.type === "text") out[q.key] = String(value ?? "").trim();
      else out[q.key] = value;
    }
  }
  return out;
}

export default function Questions() {
  const { state, dispatch } = useSession();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState(() => ({ ...state.answers }));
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

        <form className="form" onSubmit={handleSubmit} noValidate inert={saving}>
          {current.questions.map((q) => {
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
                <label htmlFor={`q-${q.key}`}>{q.label}</label>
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
                    type="text"
                    inputMode={q.type === "number" ? "numeric" : undefined}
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
