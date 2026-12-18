import Icon from "./Icon.jsx";

const steps = [
  { path: "/questions", label: "Questions" },
  { path: "/upload", label: "Documents" },
  { path: "/confirm", label: "Review" },
  { path: "/report", label: "Report" },
];

export default function ApplicationProgress({ pathname }) {
  const current = steps.findIndex(({ path }) => path === pathname || (path === "/report" && pathname.startsWith("/evidence/")));
  if (current < 0) return null;
  return (
    <nav className="progress-nav" aria-label="Application progress">
      <ol>
        {steps.map(({ label, path }, index) => (
          <li key={path} className={index < current ? "is-complete" : index === current ? "is-current" : ""}
            aria-current={index === current ? "step" : undefined}>
            <span className="step-marker" aria-hidden="true">{index < current ? <Icon name="check" /> : index + 1}</span>
            <span>{label}{index < current && <span className="sr-only">, complete</span>}</span>
          </li>
        ))}
      </ol>
    </nav>
  );
}
