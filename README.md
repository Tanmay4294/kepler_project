# FormGuard

FormGuard is a pre-submission checker for fresh applicants to the PM-USP Central Sector Scheme of Scholarship (CSSS). A student answers eligibility questions, uploads documents, confirms the values read from them, and gets source-backed warnings that show what to fix, where on the document, and which official rule applies.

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

## What FormGuard checks

- Required documents are present and readable.
- Eligibility answers are checked against the rulebook (course type, gap year, family income, other scholarships, category, disability).
- Names, father's name, date of birth and roll number are compared between answers and documents where available.
- Results are grouped as **Needs attention**, **Manual verification**, **Passed** and **Not applicable**, each with an icon and words.
- Every warning links the rule, the compared values, the highlighted document region (when the backend provides a box), the official source and a next step.

## What it cannot check

- Whether the student is above the 80th percentile on the board's list.
- Whether the institute is recognised with active AISHE status.
- Whether the bank account is Aadhaar-seeded.

These are marked "Check yourself". FormGuard does not guess them. It does not promise approval, does not check forgery, and does not submit anything to the portal.

## Privacy and session controls

- Documents are read on the FormGuard server and are not sent to an AI service.
- A visible **Delete session** button sits in the header on every screen while a session is open. On narrow screens it spans the header width.
- A session expires after 15 minutes with no clicks, keys or scrolling.
- Deleting a session, or letting it expire, clears the answers, documents, fields and results in the browser and shows a "Nothing was kept" message on Welcome.
- If the server answers 404 because the session has expired, the app clears local state and returns to Welcome with: "Your session expired. Nothing was kept. Start again."
- Progress is kept in memory only. A browser refresh starts over; it is not restored.

## Project layout

- `frontend/` — React + Vite app
  - `src/pages/` — Welcome, Questions, Upload, Confirm, Report, Evidence
  - `src/components/HighlightViewer.jsx` — page image and highlight box
  - `src/api/` — `api.js` (real client), `mockApi.js` (mock mode), `fixtures.json`
  - `src/lib/` — document rules (`docs.js`), demo answers (`demo.js`)
  - `src/state/session.jsx` — session state, stale marking, confirmations
  - `src/styles/` — `tokens.css` palette and `app.css` layout
- `backend/` — FastAPI backend, OCR and rule engine (owned by the other teammate; not in this repository yet)
- `tools/samples.py` — generates fictional SPECIMEN packets
- `tools/mock_pages.py` — makes mock-mode page images for the Confirm screen
- `samples/packets/` — 10 development packets with `expected.json`
- `eval/score.py` — scores results against expected findings
- `eval/usability_record.md` — blank record for 5 usability tests
- `docs/` — screenshots, demo script, post drafts, submission checklist

## Run locally

Install Node.js (current LTS). Python 3.11+ is needed for the sample tools.

```bash
cd frontend
npm ci
npm run dev:mock
```

Open the address Vite prints (normally `http://localhost:5173`).

The committed `frontend/.env.mock` enables the development mock. Use `npm run build:mock` for a mock build. To use the real backend, start it separately and run `npm run dev` (or `npm run build` for production). The API defaults to `http://localhost:8000`. Set `VITE_API_URL` in `frontend/.env.local` to use a different address.

To try Upload, use `samples/packets/pack_01_clean/marksheet.pdf` and `income.pdf`.

## API contract used by the frontend

[Phase B contract review](https://github.com/Tanmay4294/kepler_project/issues/1) tracks the backend owner's written answers and corrections for all eleven items.

- `POST /sessions` creates a session.
- `PUT /sessions/{id}/answers` saves answers (`course`, `gap_year`, `income`, `other_scholarship`, `category`, `has_disability`, `board_list`, `name_aadhaar`, `father_aadhaar`, `dob_aadhaar`, `roll_typed`).
- `POST /sessions/{id}/documents` uploads a file with form fields `slot` and `file` (PDF, JPG or PNG, up to 5 MB).
- `GET` and `PUT /sessions/{id}/fields` load and save extracted fields.
- `POST /sessions/{id}/check` runs the checks.
- `DELETE /sessions/{id}` deletes the session.
- Page images: `GET /sessions/{id}/documents/{doc}/pages/{page}.png`. Highlight boxes are fractions (0 to 1) of the page image, origin top-left. The live app never invents coordinates.

### Troubleshooting the real backend

| Symptom | What to check |
|---|---|
| Every request fails in the browser | Check the API address, backend process and CORS preflight for the exact Vite origin. |
| Upload returns 422 | Compare multipart field names and slot values with the backend schema. |
| Confirm has no fields or image | Inspect the fields response and the PNG request for the same document and page. |
| Highlight is misplaced | Check page orientation, crop and normalized coordinates against the displayed PNG. |
| Report is empty | Inspect the check route, findings array and uppercase status values. |
| Delete reports a connection problem | Inspect authorization, the HTTP status and the empty 204 response. |
| Evidence has no highlighted region | Inspect the finding value's document, page and optional box. An unknown location has no highlight. |

## Make the sample packets

```bash
python -m pip install pymupdf reportlab pillow
python tools/samples.py
```

This generates the ten development packets (01–10) in `samples/packets/`. Each contains fictional SPECIMEN documents and an `expected.json` with API-ready answers and expected findings. The expected findings cover R4, R7 and R8.

The evaluator keeps packets 11–30 and their generator inputs in the ignored local folder `samples/held_out/`. The checker author should use only the development packets until the checker is frozen for the final run. The reserved cases appeared in earlier Git history. If they informed tuning, disclose that when reporting results. On the evaluator's machine, `python tools/samples.py --held-out` regenerates them and `python eval/score.py samples/held_out results` scores the final backend output.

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

Start the backend, then run the frontend contract against the development packets from the repository root:

```bash
python -m pip install requests
python tools/run_packets.py --split development
```

The runner uses `http://localhost:8000` by default. Use `--api` for another address and `--out` for a fresh results directory. Each packet gets its own session. Fields that need review stay unconfirmed. A failed request or invalid response gives a nonzero exit code and the packet receives no score file. Score a run only after all packets complete successfully. Use a fresh, empty results directory for the final run.

Each completed packet produces one file:

```
results/<packet id>.json
{"findings": [{"rule_id": "R8", "status": "FIX"}]}
```

Statuses are `FIX`, `CHECK`, `PASS` and `NA`. Score the results against `expected.json` from the project root:

```bash
python eval/score.py samples/packets results
```

The scorer prints planted issues caught, clean packets with a false FIX warning, a breakdown by split and rule, missing results, and every miss and false alarm. It was checked on temporary results only.

### Measured results

**Not measured yet on the real rule engine.** The backend is not connected, and the mock always returns the same R8 finding. Do not quote accuracy numbers until `eval/score.py` is run on real backend output. Synthetic packet results do not prove real-world accuracy or rejection prevention.

Usability tests: **not run yet.** Use `eval/usability_record.md` and record real times, completions, hesitations and misreads.

## Demo and submission documents

- 60-second demo script: `docs/demo_script.md`
- Post drafts (LinkedIn and Instagram reel): `docs/submission_posts.md`
- Submission checklist: `docs/submission_checklist.md`
- Usability test record: `eval/usability_record.md`

## Known limitations and open gaps

- **Development mock.** The mock compares the typed father’s name with the saved marksheet field. Correct the field, confirm it and rerun to clear the R8 warning. Use the real backend for the final demo and evaluation.
- **Refresh loses the session.** State is in memory; a browser reload returns to Welcome.
- **No PDF report export yet.**
- **No public deployment yet.** The app has been tested locally at `http://127.0.0.1:5173`.
- **English only.** Printed English documents and PDF/JPG/PNG; no Hindi UI, no handwriting support, no other schemes.
- The frontend answer and result contract (statuses, field shape, box format, page-image URLs) still needs final confirmation with the teammate.

## Project summary (for the submission form)

> FormGuard is a pre-submission checker for fresh applicants to the PM-USP Central Sector Scheme of Scholarship (CSSS). It checks answers and documents against a versioned rulebook, lets the student confirm every extracted value, and shows each warning with the rule, the highlighted place on the document and a next step. What it cannot verify is marked for manual checking. The demo uses fictional SPECIMEN documents, and FormGuard is not an official verification. Built with Kepler.
