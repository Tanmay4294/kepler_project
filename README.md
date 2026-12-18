# FormGuard

FormGuard helps fresh applicants to the PM-USP Central Sector Scheme of Scholarship (CSSS) prepare an application. Applicants can save questionnaire answers, upload documents, and review extracted values against their source pages. Scholarship rule evaluation is planned. The real application shows a report availability message after document review.

**One-line pitch:** Find the mistake before the scholarship officer does.

FormGuard is not an official verification. The institute and state decide.

## Screenshots

All screenshots use fictional SPECIMEN data in mock mode. There is no real applicant data.

**Welcome**

![Welcome screen](docs/screenshots/01-welcome.png)

**Questions**

![Questions screen](docs/screenshots/02-questions.png)

**Upload**

![Upload screen with two documents added](docs/screenshots/03-upload.png)

**Confirm with highlight**

![Confirm screen with the father's name highlighted on the marksheet](docs/screenshots/04-confirm-highlight.png)

**Report**

![Report screen with counts and one Needs attention result](docs/screenshots/05-report.png)

**Evidence**

![Evidence screen with compared values, highlighted region, next step and official source](docs/screenshots/06-evidence.png)

**Report on mobile (375 px wide)**

![Mobile report screen](docs/screenshots/07-mobile-report.png)

## Document review

- View upload and extraction status, remove documents, and upload replacements. Missing documents can stay unresolved.
- Review labeled marksheet and income certificate fields against authenticated previews. Applicants can select an extracted candidate, enter a correction, or fill a field with no candidates.
- Ambiguous dates can be corrected with an explicit ISO date. Suggested income punctuation repairs require explicit confirmation or correction. OCR confidence is an engine estimate.
- The separate fictional demo illustrates future report categories and evidence links.

## What it cannot check

- Whether the student is above the 80th percentile on the board's list.
- Whether the institute is recognised with active AISHE status.
- Whether the bank account is Aadhaar-seeded.

Applicants should verify these separately. FormGuard prepares the packet for an applicant to submit themselves.

## Privacy and session controls

- Documents are read on the FormGuard server and are not sent to an AI service.
- A visible **Delete session** button sits in the header on every screen while a session is open. On narrow screens it spans the header width.
- Server sessions expire after 24 hours by default. Set `FORMGUARD_SESSION_TTL_SECONDS` to configure that lifetime. The browser also requests deletion after 15 minutes of inactivity.
- Confirmed deletion or session expiry clears the browser’s answers, documents, tokens and previews. When an idle deletion cannot be confirmed, the browser still clears local data and reports that server deletion was unconfirmed.
- Progress and credentials live in memory. Refreshing starts the browser flow over. Any prior server session follows the server expiry and cleanup settings.

## Project layout

- `frontend/` — React + Vite app
  - `src/pages/` — Welcome, Questions, Upload, Confirm, Report, Evidence
  - `src/components/` — authenticated preview and highlight box
  - `src/api/` — authenticated client, mode selection, and fictional mock
  - `src/lib/` — document category mapping, review adapters, and demo answers
  - `src/state/session.jsx` — session state, stale marking, confirmations
  - `src/styles/` — `tokens.css` palette and `app.css` layout
- `backend/` — FastAPI sessions, uploads, OCR, field review, and previews
- `tools/samples.py` — generates fictional SPECIMEN packets
- `tools/mock_pages.py` — makes mock-mode page images for the Confirm screen
- `samples/packets/` — 10 development packets with `expected.json`
- `eval/score.py` — scores results against expected findings
- `eval/usability_record.md` — blank record for 5 usability tests
- `docs/` — screenshots, demo script, post drafts, submission checklist

## Run locally

Install Python 3.12, a current Node.js LTS release, and Tesseract 5 with English data for scanned files. PDFs with usable embedded text can be read without Tesseract. See the [OCR setup in the API contract](docs/api_contract.md#install-and-configure-tesseract).

From the repository root in PowerShell, set up and start the backend.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell window, start the real frontend.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Set `VITE_API_URL` in `frontend/.env.local` for a different backend address. See [frontend setup](frontend/README.md) for the production build, tests, and explicit mock commands.

## API contract used by the frontend

The browser uses the token returned by `POST /sessions` as a Bearer credential for protected routes. It saves answers under `{"answers": {...}}`, uploads multipart `category` and `file`, and submits individual field reviews. The document preview route returns a PNG. The browser divides source boxes by the matching page dimensions and displays the image using a temporary URL. For route schemas and error responses, see the [API contract](docs/api_contract.md).

### Troubleshooting the real backend

| Symptom | What to check |
|---|---|
| Every request fails in the browser | Check the API address, backend process and CORS preflight for the exact Vite origin. |
| Upload returns 422 | Check the multipart `category` field and ensure a file was selected. |
| Confirm has no fields or image | Inspect the fields response and the PNG request for the same document and page. |
| Highlight is misplaced | Check page orientation, crop and normalized coordinates against the displayed PNG. |
| Report says verification is unavailable | Document review is complete or can be continued. The rule engine is still pending. |
| Delete reports a connection problem | Inspect authorization, the HTTP status and the empty 204 response. |
| Evidence has no highlighted region | Inspect the finding value's document, page and optional box. An unknown location has no highlight. |

## Make the sample packets

```bash
python -m pip install pymupdf reportlab pillow
python tools/samples.py
```

This generates the ten development packets (01–10) in `samples/packets/`. Each contains fictional SPECIMEN documents and an `expected.json` with API-ready answers and expected findings. The expected findings cover R4, R7 and R8.

Packets 11–30 are generated into the ignored local folder `samples/held_out/`. All 30 packets were inspected during extraction development and are development and regression data. Use a newly created, independently reserved set for any future independent evaluation.

Across both splits:

- **10 clean, 15 with one issue, 5 with several issues.** Cases include clean, father name mismatch, missing income, missing marksheet, missing category certificate, blurry (unreadable) income or marksheet, and rotated clear photos.

Mock-mode page images for the Confirm screen are in `frontend/public/samples/` (`marksheet-1.png`, `income-1.png`). To rebuild them, run `python tools/mock_pages.py` (needs `pymupdf` and `reportlab`). They are used only when `VITE_USE_MOCK=1`.

## Rulebook and sources

Status: draft from the project plan. The backend rulebook YAML and rule engine are owned by the teammate. Re-read the official guidelines and the official FAQ 2025-26 before release. Do not treat a drafted rule as final until it has a verified source.

Sources: official guidelines (G, section) and official FAQ 2025-26 (F, question). Official FAQ: https://scholarships.gov.in/public/schemeGuidelines/FAQ_DOHE_CSSS.pdf

| ID | Rule | Result if not met | Source |
|---|---|---|---|
| R1 | Above the 80th percentile in Class XII for the stream and board (not the same as 80% marks) | Check yourself: confirm on the board's list | G 4(i), F 10 |
| R2 | Regular degree course; not distance, correspondence or diploma | Fix / not eligible | G 4(ii), F 1 |
| R3 | No drop year after Class XII | Not eligible | F 1 |
| R4 | Gross family income up to Rs 4.5 lakh a year | Not eligible | G 4(v) |
| R5 | No other scholarship or fee reimbursement | Not eligible | G 4(iv), F 1 |
| R6 | Institution recognised by the relevant regulator, with active AISHE status | Check yourself | G 4(iii), F 18 |
| R7 | Fresh upload: Class XII marksheet and family income certificate; category and disability certificates if applicable | Fix: missing document | F 19 |
| R8 | Own name, father's name and roll number match the marksheet exactly | Fix | F 15(a) |
| R9 | Name, father's name and date of birth in registration match Aadhaar and the Class XII marksheet | Fix | F 15(e) |
| R10 | Bank account is Aadhaar-seeded for payment | Check yourself on NPCI BASE | F 6-9 |
| R11 | Application verified by institute and state before the cut-off | Reminder | F, closing notes |

Name matching: ignore only letter case and extra spaces. Initials and spelling differences must never pass. A fuzzy match may only suggest "this may be a scanning misread, please look"; it must never make a mismatch pass.

## Evaluation

The frontend contract tests run with `npm.cmd test` from `frontend/`. Run the backend regression suite from the repository root with `.\.venv\Scripts\python.exe -m pytest backend/tests`.

`tools/run_packets.py` uses the earlier prototype contract and expects a scholarship check endpoint. Update the runner once the rule engine is available before using it with `eval/score.py`. There are currently no measured rule-engine results.

Usability tests: **not run yet.** Use `eval/usability_record.md` and record real times, completions, hesitations and misreads.

## Demo and submission documents

- 60-second demo script: `docs/demo_script.md`
- Post drafts (LinkedIn and Instagram reel): `docs/submission_posts.md`
- Submission checklist: `docs/submission_checklist.md`
- Usability test record: `eval/usability_record.md`

## Known limitations and open gaps

- **Scholarship verification.** The real frontend has no rule results until the backend implements verification. The separate demo can simulate a name mismatch using fictional values.
- **Refresh loses the session.** State is in memory; a browser reload returns to Welcome.
- **No PDF report export yet.**
- **No public deployment yet.** The app has been tested locally at `http://127.0.0.1:5173`.
- **English only.** Printed English documents and PDF/JPG/PNG; no Hindi UI, no handwriting support, no other schemes.
- Structured field extraction currently covers marksheets and income certificates. Category and disability documents can be uploaded and previewed.

## Project summary (for the submission form)

> FormGuard helps fresh applicants to the PM-USP Central Sector Scheme of Scholarship (CSSS) prepare their documents. It extracts labeled values, shows their locations on the source page, and lets applicants confirm or correct them. Scholarship rule verification is planned. The demo uses fictional SPECIMEN documents.
