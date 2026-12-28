# FormGuard

FormGuard helps fresh applicants to the PM-USP Central Sector Scheme of
Scholarship (CSSS), academic year **2026–27**, check their application packet
before they submit it. Applicants answer a short questionnaire, upload their
documents, confirm the values read from those documents against the highlighted
source page, and run the R1–R11 check. Every finding shows the rule, the
evidence, the official source and the next step. When a value is wrong, the
applicant can correct it with an attestation and run the check again.

**One-line pitch:** Find the mistake before the scholarship officer does.

FormGuard is **not an official verification**. The institute and state decide.
All screenshots, documents and packets use fictional **SPECIMEN** data.

## Status at a glance

- Real-mode frontend wired to the FastAPI backend and the versioned rulepack.
- R1–R11 implemented with five canonical statuses, evidence links, official
  source citations, conservative manual-review fallbacks, revision tracking and
  stale-result invalidation.
- Measured on 23 December 2026 (teammate run, Tesseract 5.5.6) and re-verified
  on **28 December 2026** (release validation worktree, Tesseract `v5.4.0.20240606`
  `eng` + `osd`): **112 backend tests passed** (0 skipped; includes PDF report
  export tests), **13 frontend tests passed** (includes `downloadReportPdf`
  contract test), lint 0 errors, production build OK, **12/12 planted issues
  matched** on 10 synthetic development packets with **0/3 clean packets**
  raising a false needs-attention warning, **11/11 independent synthetic
  validation cases passed**, **10/10 session expiry/deletion/auth checks
  passed**, and **real-API browser acceptance passed with Tesseract OCR enabled
  and PDF export verified** (`formguard-review-report.pdf`, 69.1 kB, 0 console
  or page errors).
- Real OCR is measured on **synthetic English images only**: blurry synthetic
  images give R7 `needs_attention` (`document_illegible`), a clear PNG marksheet
  extracts cleanly and passes R7, and a clear rotated image is reoriented and
  passes R7. **Not yet done:** public deployment, usability sessions with real
  participants, real-world OCR evaluation, and a reserved held-out evaluation.

Full results and commands: [docs/testing_evidence.md](docs/testing_evidence.md).

## Screenshots

All screenshots are from the real-API browser acceptance run with fictional
SPECIMEN documents.

**Welcome**

![Welcome screen](docs/assets/screenshots/01-welcome.png)

**Questionnaire (course and timing)**

![Questionnaire screen](docs/assets/screenshots/02-questionnaire.png)

**Review extracted values against the page**

![Review screen with marksheet preview and extracted fields](docs/assets/screenshots/04-review.png)

**Evidence: Meera Sen vs Mira Sen, highlighted on the marksheet**

![Evidence screen with highlighted name on the marksheet and official source](docs/assets/screenshots/06-evidence-mismatch.png)

**Report after the attested correction and rerun**

![Report screen after correction](docs/assets/screenshots/08-report-after-correction.png)

**OCR-unavailable document shown as a manual-review finding (captured before
Tesseract was installed)**

![Report screen showing OCR unavailable handling](docs/assets/screenshots/10-ocr-report.png)

More screenshots (upload, report before correction, stale report, corrected
evidence) are in `docs/assets/screenshots/`. A real 47-second silent screen
recording of the Meera flow is
[`docs/assets/demo/formguard-meera-demo.webm`](docs/assets/demo/formguard-meera-demo.webm).

## What it does

1. **Questionnaire** — scope (fresh vs renewal, AY), course and timing, family
   support (income, basis confirmation, other benefits, category, disability),
   application identity (student name, father's name, roll number), and
   Aadhaar/OTR declarations with explicit ISO dates of birth.
2. **Documents** — upload the Class XII marksheet and family income certificate;
   conditional category/disability slots appear when the answers claim them.
   Files stay in a private session. Missing or unreadable documents can continue
   to a report as findings.
3. **Review** — extracted marksheet and income values are shown next to the
   authenticated page preview with a highlight on the source region. The
   applicant can confirm a candidate, enter an explicit correction **with an
   attestation**, or enter a missing value manually.
4. **Check** — `POST /sessions/{id}/check` runs R1–R11 on one consistent
   snapshot and returns findings, evidence, sources, all five status counts,
   the input revision, rulepack version and deadline revision.
5. **Evidence and correction** — each finding opens to a page that shows the
   compared values, highlights the original document location where one exists,
   lists the official source(s) with year and locator, and explains what to do.
6. **Stale results** — any change after a check (answers, upload, delete, field
   review, selection, document review, another tab/API mutation, or crossing
   `valid_until`) marks the report out of date until it is rerun.

### The eleven rules

Full technical explanation with sources and edge cases:
[docs/rule_engine_overview.md](docs/rule_engine_overview.md).

| Rule | Check | Conservative behaviour |
| --- | --- | --- |
| R1 | Above 80th percentile in Class XII for board and stream | Always manual review; points to official list. Marks/percentage never pass. |
| R2 | Regular degree course | Pass for declared regular; attention for distance/diploma; missing for unknown. |
| R3 | Gap year / fresh pathway | Manual review while AY 2026–27 cohort mapping is unconfirmed; no date subtraction guess. |
| R4 | Gross annual family income up to INR 4.5 lakh | Exact decimal compare; agreement and limit → pass; disagreement/excess → attention; missing/unattested basis → missing or manual. |
| R5 | Other scholarship or fee benefit | Receiving covered benefit → attention; applied only/none → pass; unsure/other welfare → manual; conflicting inputs → missing. |
| R6 | Institute recognition and AISHE status | Always manual review with official lookup guidance. |
| R7 | Fresh document readiness | Marksheet + income certificate baseline; category/disability conditional; OCR unavailable/unreadable/missing handled distinctly. |
| R8 | Application vs reviewed marksheet | Student name, father's name, roll number as separate findings; exact-ish name comparison and exact roll; no fuzzy pass. |
| R9 | Aadhaar vs OTR declarations | Student/father names and DOB against reviewed marksheet date; ambiguous dates stay missing. |
| R10 | Aadhaar-seeded bank account | Always manual review (payment readiness; NPCI BASE / bank). |
| R11 | Student, defective, L1 and L2 deadlines | Four manual reminders using dated NSP AY 2026–27 schedule entries. |

Statuses: `passed`, `needs_attention`, `manual_review`,
`insufficient_information`, `not_applicable`. A missing input is a finding in a
successful report, not an error.

### AY 2026–27 deadlines and the 30 vs 31 January question

Rulepack schedule revision `nsp-2026-12-23`, checked 2026-12-23:

| Stage | Date (Asia/Kolkata) |
| --- | --- |
| Student application | 31 December 2026 |
| Defective application and institute verification (L1) | 15 January 2027 |
| DNO/SNO/MNO verification (L2) | 31 January 2027 |

No official source for **30 January 2027** was found. The official NSP CSSS row
shows **31 January 2027**, which is a Sunday. FormGuard keeps the sourced date,
reports it only as a manual reminder, and does not claim the portal is open or
closed. See
[docs/scholarship_sources.md](docs/scholarship_sources.md#ay-202627-schedule-register-checked-2026-12-23).

## Demo scenario: Meera Sen vs Mira Sen

The fictional demo packet is in `samples/meera_sen/`:

- Application answers say **Meera Sen** (roll `MS-000101`, father Rajesh Sen,
  income INR 240000, DOB 2006-05-22).
- `marksheet.pdf` prints **Mira Sen**; `income.pdf` prints Meera Sen.

Real-backend result:

1. After confirming extracted fields, R8 student name is `needs_attention`.
   Counts: 10 passed, 1 needs attention, 8 manual review, 0 missing, 2 not
   applicable.
2. The evidence page highlights “Name: Mira Sen” on the marksheet and cites the
   official FAQ Q15(a) with its prior-cycle AY label.
3. The applicant saves an attested correction `Meera Sen`; the open report is
   marked stale.
4. Rerunning gives R8 `passed`: **11 passed, 0 needs attention, 8 manual review,
   0 missing, 2 not applicable**. The original “Mira Sen” remains labelled as
   the original extracted value in evidence.

Reproduce it with the runner:

```bash
python tools/samples.py
python tools/run_packets.py --api http://127.0.0.1:8000 --split demo --out results-demo
```

In the browser, start the app and enter the answers above, upload
`samples/meera_sen/marksheet.pdf` and `income.pdf`, or use **Try fictional Meera
Sen demo** on Welcome (which loads the answers and leaves upload/review/check to
you).

## Architecture

![FormGuard architecture diagram](docs/assets/architecture.png)

Source: [`docs/assets/architecture.svg`](docs/assets/architecture.svg). The
React frontend runs on Vite, the FastAPI backend on `127.0.0.1:8000`, and the
pure Python rule engine evaluates one snapshot per check. SQLite and uploaded
files live under `.formguard/` locally. No external AI service is used.

- `frontend/` — React + Vite app
  - `src/pages/` — Welcome, Questions, Upload, Confirm, Report, Evidence
  - `src/components/` — authenticated preview and highlight viewer
  - `src/api/` — authenticated client, mock client, mode selection
  - `src/lib/` — review adapters, status mapping, demo answers
  - `src/state/session.jsx` — session state, stale marking, findings
- `backend/` — FastAPI sessions, documents, extraction, field review,
  selections, document reviews and rule evaluation
  - `backend/rulepacks/` — versioned YAML rulepack
  - `backend/app/rules/` — rulepack loader and R1–R11 engine
  - `backend/tests/` — regression, concurrency, privacy and rule tests
- `samples/packets/` — 10 development packets with `expected.json`
- `samples/meera_sen/` — Meera Sen demo packet
- `tools/samples.py` — generates fictional SPECIMEN packets
- `tools/run_packets.py` — runs packets against the real API and validates reports
- `tools/build_presentation.py` — builds the presentation from real screenshots
- `eval/score.py` — scores results against expected check keys
- `eval/usability_record.md` — blank record for 5 real usability tests (not run)
- `docs/` — overview, API contract, sources, testing evidence, presentation,
  demo script, posts, checklist, screenshots and assets

## Run locally

Install Python 3.12, a current Node.js LTS release, and (for scanned/image
documents) Tesseract 5 with English data. PDFs with usable embedded text work
without Tesseract. See the [OCR setup in the API contract](docs/api_contract.md#install-and-configure-tesseract).
If Tesseract is not installed, image pages report `ocr_unavailable` and
FormGuard keeps them as manual-review findings. For a per-user Windows install,
set `TESSERACT_CMD` to its `tesseract.exe` path.

From the repository root in PowerShell, set up and start the backend:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window, start the real frontend:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Set `VITE_API_URL` in `frontend/.env.local` for a
different backend address. See [frontend/README.md](frontend/README.md) for the
production build, tests and explicit mock commands. Mock mode (`npm.cmd run
dev:mock`) remains for the fictional ASHA demo but is not used by the real
acceptance flow.

## Tests and evaluation

```bash
# Backend (from repository root)
python -m pytest backend/tests -q -rs

# Frontend (from frontend/)
npm test
npm run lint
npm run build

# Development packets against a running backend
python tools/samples.py
python tools/run_packets.py --api http://127.0.0.1:8000 --split all --out results
python eval/score.py samples/packets results
```

Measured on 2026-12-23:

- Backend: **110 passed, 0 skipped** (`test_ocr_integration.py` ran against real
  Tesseract 5.5.6 with `eng` and `osd` data; `TESSERACT_CMD` was set for the
  test run).
- Frontend: **12 passed**, lint 0 warnings/errors, build OK.
- Development packets: **12/12 planted issues matched (100%)**, **0/3 clean
  packets** with a false `needs_attention` warning; 0 contract problems across
  all 10 packets and the Meera demo. These numbers use real OCR for the four
  image packets.
- Real OCR on the image packets: three blurry images return no usable text, so
  R7 is `needs_attention` (`document_illegible`); the clear rotated image is
  reoriented and passes R7.
- Browser acceptance (repeated 28 December 2026 **with Tesseract `v5.4.0`
  enabled**): 11/11 steps passed with 0 console/page errors — `blurry_income.png`
  showed `Added · 1 page · No readable text` (not `OCR unavailable`) and R7
  `needs_attention`, followed by full Meera Sen PDF flow (`10/1/8/0/2` →
  evidence highlight → attested correction → stale alert → rerun `11/0/8/0/2` →
  delete session). Earlier 23 December run (13 checks, before Tesseract install)
  remains recorded in `docs/testing_evidence.md`.
- Fresh synthetic validation (28 December 2026): **11/11 cases passed** covering
  R2 distance course, R4 `450000`/`450001` boundaries and disagreement, R5
  overlapping benefit, R7 disability manual review, R8 roll mismatch, R9 DOB
  mismatch/non-ISO, and clean/blurry OCR PNGs. **10/10 session auth, TTL
  expiry (DB + file purge), and explicit `DELETE` (`204`/`404`) checks passed.**
- **Not measured:** reserved held-out packets (not present or inspected),
  usability with real participants, public deployment, and real-world document
  OCR accuracy (all OCR tests use synthetic English images only).

The 10 packets are synthetic development/regression data, not an independent
evaluation. `eval/score.py` uses `(rule_id, check_key)` expectations.
The historical held-out folder `samples/held_out/` is gitignored and must stay
untouched for a future reserved evaluation.

## Privacy and session controls

- Documents are read on the local FormGuard server and are **not sent to an AI
  service**. Applicant values, tokens and document bytes are not logged.
- Each session has an access token sent as a Bearer header; only its hash is
  stored. A token cannot access another session. Previews require the token.
- A visible **Delete session** button sits in the header on every screen while a
  session is open. Deletion removes answers, documents, fields, reviews,
  selections and files (`204`); later access returns `404`.
- Server sessions expire after 24 hours by default (`FORMGUARD_SESSION_TTL_SECONDS`).
  The browser requests deletion after 15 minutes of no activity.
- Confirmed deletion, expiry or a 404 clears answers, documents, findings,
  credentials and preview URLs from memory and shows a “Nothing was kept”
  notice. Progress and credentials live in memory; refreshing starts over.
- Reports/findings are generated on demand and never written to the database.
  No persistent browser storage is used for reports or tokens.

## API contract and docs

- [Rule engine overview](docs/rule_engine_overview.md) — R1–R11, statuses,
  evidence, policies, schedule and invalidation.
- [API contract](docs/api_contract.md) — all endpoints, check schema, headers,
  selections, document reviews, errors and OCR setup.
- [Rule engine specification](docs/rule_engine_spec.md) and
  [test plan](docs/rule_engine_test_plan.md) — frozen baseline plus status note.
- [Scholarship sources](docs/scholarship_sources.md) — official links, limits,
  schedule register and 30 vs 31 January note.
- [Testing evidence](docs/testing_evidence.md) — measured results and commands.
- [Project summary, abstract and innovation](docs/project_summary.md).
- [Presentation](docs/presentation/FormGuard_First_Orbit.pptx) — 12 slides with
  speaker notes; rebuild with `python tools/build_presentation.py`.
- [Demo script](docs/demo_script.md) — four-minute real-backend walkthrough.
- [Submission posts](docs/submission_posts.md) — LinkedIn and Instagram drafts.
- [Submission checklist](docs/submission_checklist.md) — deliverables and real
  gaps.

## Known limitations and open gaps

- **OCR is tested on synthetic English images only.** Tesseract 5.5.6 (`eng`,
  `osd`) passes the 3 OCR integration tests and the image packets on this
  machine. Blurry images return `needs_attention` (unreadable); a clear rotated
  image is reoriented and passes. Real scans, photos, handwriting and other
  languages are not evaluated. Without Tesseract, image pages report
  `ocr_unavailable` and stay manual review.
- **Manual-review policies.** R3 (gap/fresh pathway) and EWS/disability
  conditional uploads stay manual where AY 2026–27 policy is unconfirmed.
  No official source was found for a 30 January 2027 deadline; see above.
- **No public deployment.** The app is tested locally at
  `http://127.0.0.1:5173`; complete a security and privacy review before
  deploying.
- **Refresh loses the session.** State is in memory; a reload returns to Welcome.
- **English only**, printed English documents (PDF/JPG/PNG); structured
  extraction covers marksheets and income certificates. Category/disability
  files can be uploaded and previewed. No handwritten text support.
- **PDF report export (`POST /sessions/{id}/report.pdf`)** downloads a
  multi-page review summary generated on demand with PyMuPDF (navy/teal layout,
  non-sensitive `FG-` report reference, AY/rulepack/revision metadata, all five
  status counts, R1–R11 explanations/next steps/sources/evidence page refs, no
  embedded uploaded documents, and a non-official disclaimer). Disabled while
  the open report is stale.
- **Session refresh protection:** In-memory session state is preserved (zero
  `localStorage`, `sessionStorage`, or `document.cookie` usage); a
  `beforeunload` prompt warns before refreshing or closing the tab while a
  session is open.
- **Usability tests not run.** The template remains blank; do not invent
  feedback.
- **Demo video is silent WebM.** The included recording shows the real flow;
  convert it if a platform requires MP4.

## Project summary (for the submission form)

> FormGuard is a pre-submission checker for fresh PM-USP CSSS scholarship
> applications for AY 2026–27. A student answers a short questionnaire, uploads
> a Class XII marksheet and family income certificate, and confirms every value
> read from those documents against the highlighted source page. The backend
> then runs eleven documented checks (R1–R11) using a versioned rulepack with
> dated official sources and conservative manual-review outcomes where current
> policy is unconfirmed. Each finding explains the issue, shows the rule and
> source, and links back to the exact document location. When a value is wrong,
> the applicant can correct it with an attestation, rerun the check, and see the
> updated report. FormGuard is not an official verification; the institute and
> state decide. The demo uses fictional SPECIMEN data. Measured on 10 synthetic
> development packets, the engine matched 12 of 12 planted expectations with no
> false needs-attention warning on the three clean packets.

Character count: 978 (allowed 50–1200). Run `python tools/check_summary.py`.
