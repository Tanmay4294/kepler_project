# FormGuard testing evidence

Date of measurements: **23 December 2026**. Environment: Windows, Python 3.12.10,
Node 24.20.0, Chrome headless (Playwright), backend on `127.0.0.1:8000`, Vite on
`127.0.0.1:5173`. All packets and screenshots use fictional SPECIMEN data.

Only measured results are recorded here. The historical held-out split
(`samples/held_out/`) was not present or inspected. No usability sessions have
been run yet.

## 1. Backend regression suite

Tesseract 5.5.6 is installed per user on this machine (see section 5). Set the
executable before running the tests:

```bash
export TESSERACT_CMD="C:/Users/Tanmay/AppData/Local/Programs/Tesseract-OCR/tesseract.exe"
python -m pytest backend/tests -q -rs
```

```
110 passed
```

No tests were skipped. The three OCR integration tests in
`backend/tests/test_ocr_integration.py` ran against the real Tesseract 5.5.6
executable for synthetic PDF, JPG and PNG uploads. They assert `extracted`
status, `ocr` method, exact line text, word indices, OCR confidence, bounding
box position, an identical GET receipt and temp-file cleanup.

The other 107 tests cover session auth/expiry, upload validation and limits,
document deletion, extraction and previews, field review and attestation,
revision bumps, selections, document reviews, rulepack loading/validation, all
R1–R11 branches, scope gate, evidence/source integrity, privacy/no-log checks,
concurrency (409), missing rulepack (503), CORS headers, and no report writes.
OCR-unavailable and OCR-error paths are also covered by mocked tests.

## 2. Frontend regression suite, lint and build

Commands from `frontend/`:

```
npm test          → 12 tests, 12 passed, 0 failed
npm run lint      → 0 warnings, 0 errors
npm run build     → Vite production build completed (dist/)
```

The contract tests cover token privacy, wrapped answers, multipart categories,
authenticated previews, 404 session handling, deletion, validation errors,
review provenance and attestation, geometry mapping, the real check endpoint,
headers/revision tracking, safe 503 handling, malformed check responses, report
normalisation and canonical status mapping.

## 3. Development packet run against the real API

Command (backend running with `TESSERACT_CMD` set):

```bash
python tools/samples.py
python tools/run_packets.py --api http://127.0.0.1:8000 --split all --out results
python eval/score.py samples/packets results
```

All 10 development packets and the Meera demo packet completed with **0 contract
problems**. Every report passed envelope validation: all five count keys, counts
sum to findings, unique finding IDs, unique `(rule_id, check_key)`, resolvable
sources, no eligibility flags, valid evidence geometry.

```
Packets scored: 10 (results found: 10, missing: 0)
Planted issues caught: 12/12 (100.0%)
Clean packets with a false needs_attention warning: 0/3
By split:
  development: planted caught 12/12 (100.0%); clean packets with a false needs_attention warning 0/3
By rule:
  R4: 2/2
  R7: 6/6
  R8: 4/4
```

| Packet | Expected check status | Observed | Counts (passed / needs attention / manual / missing / N/A) |
| --- | --- | --- | --- |
| `pack_01_clean` | R7 marksheet+income passed, R8 all passed, R4 passed, R9 DOB passed | Matched all | 11 / 0 / 8 / 0 / 2 |
| `pack_02_father_name_mismatch` | R8 father needs_attention, student passed | Matched | 10 / 1 / 8 / 0 / 2 |
| `pack_03_missing_income` | R7 income needs_attention, R4 missing | Matched | 9 / 1 / 8 / 1 / 2 |
| `pack_04_blurry_income` | R7 income needs_attention (unreadable image), R4 missing | Matched | 8 / 1 / 8 / 2 / 2 |
| `pack_05_category_certificate` | R7 category passed, income passed, R8 student passed | Matched | 12 / 0 / 8 / 0 / 1 |
| `pack_06_rotated_income` | R7 income passed (clear rotated image) | Matched | 10 / 0 / 8 / 1 / 2 |
| `pack_07_missing_category` | R7 category needs_attention, income passed | Matched | 11 / 1 / 8 / 0 / 1 |
| `pack_08_blurry_marksheet` | R7 marksheet needs_attention (unreadable image), R8 student missing | Matched | 6 / 1 / 8 / 4 / 2 |
| `pack_09_mismatch_missing_income` | R7 income needs_attention, R8 father needs_attention | Matched | 7 / 2 / 8 / 2 / 2 |
| `pack_10_mismatch_blurry_income` | R7 income needs_attention (unreadable image), R8 father needs_attention | Matched | 8 / 2 / 8 / 1 / 2 |

Notes on these numbers:

- This is a **10-packet synthetic development set**, not an independent held-out
  evaluation. It exercises R4, R7 and R8 expectations; the other rules are
  covered by backend unit and API tests.
- Image packets were measured with Tesseract 5.5.6. The 3 packets that are now
  clean (no expected `needs_attention`) are `pack_01`, `pack_05` and `pack_06`.
- In `pack_06`, R4 income stayed `insufficient_information`: OCR extracted the
  income page and R7 passed, but the extracted income field was left for
  applicant review instead of being auto-confirmed.

## 4. Meera Sen scenario against the real backend

`samples/meera_sen/` contains fictional `marksheet.pdf` (prints **Mira Sen**),
`income.pdf` and `expected.json`. `tools/run_packets.py` ran the scenario through
sessions → answers → uploads → field confirmation → check → attested
correction → check again.

- Before correction: R8 `student_name` = `needs_attention` (`values_differ`),
  R8 father/roll = `passed`, R4 `passed`, R7 both baseline documents `passed`,
  R9 all three `passed`. Counts: 10 passed / 1 needs attention / 8 manual /
  0 missing / 2 not applicable.
- Correction: `PUT /fields/{id}` with `action=correct`, `candidate_index=0`,
  `value="Meera Sen"`, `transcription_attested=true` → field status `corrected`.
- After correction: R8 `student_name` = `passed`; counts: **11 passed / 0 needs
  attention / 8 manual / 0 missing / 2 not applicable**. The evidence still
  carries the original candidate “Mira Sen” for highlighting.

## 5. Real OCR recognition (Tesseract 5.5.6)

- Install: official `tesseract-ocr` 5.5.6 Windows installer, silent per-user
  install with `eng` and `osd` at
  `C:\Users\Tanmay\AppData\Local\Programs\Tesseract-OCR`. `tesseract --version`
  reports `5.5.6.20261219`; `--list-langs` reports `eng` and `osd`.
- The test run and the backend used for the packet run pointed at this
  executable through `TESSERACT_CMD`.
- Integration tests: **3/3 passed** for synthetic PDF, JPG and PNG uploads
  (section 1).
- Image packets from the development run (section 3):

| Packet | Image | Observed OCR outcome | Related findings |
| --- | --- | --- | --- |
| `pack_04_blurry_income` | blurry PNG | No usable words → unreadable | R7 income `needs_attention` (`document_illegible`); R4 income `insufficient_information` |
| `pack_06_rotated_income` | clear PNG rotated 3° | Reoriented and text extracted → readable | R7 income `passed`; R4 income `insufficient_information` (extracted field left for review); R9 DOB `passed` |
| `pack_08_blurry_marksheet` | blurry PNG | No usable words → unreadable | R7 marksheet `needs_attention` (`document_illegible`); R8 all three `insufficient_information`; R4 income `passed` |
| `pack_10_mismatch_blurry_income` | blurry PNG | No usable words → unreadable | R7 income `needs_attention` (`document_illegible`); R8 father `needs_attention`; R4 income `insufficient_information` |

- Limits: OCR is measured only on synthetic English images. Real scans, phone
  photos, handwriting and other languages were not tested. This is not a
  real-world OCR accuracy claim.

## 6. Authenticated real-API browser acceptance

Script run with headless Chrome against the Vite frontend and the real FastAPI
backend (13 assertions passed, no page or console errors after adding the
favicon). This run happened **before Tesseract was installed**, so image
uploads reported `ocr_unavailable`. Browser acceptance was not repeated after
the Tesseract installation.

1. Welcome shows the real-mode page; no mock label.
2. `POST /sessions` creates a session; token used as Bearer.
3. Manual questionnaire in 5 sections saved as wrapped `{"answers": ...}` with
   `income: "240000"`, ISO DOBs `2006-05-22`, application track and benefit
   stage.
4. Meera `marksheet.pdf` and `income.pdf` uploaded with real extraction.
5. Review screen shows preview, highlight and “Mira Sen”; all pending fields
   confirmed.
6. Run check shows **10 passed / 1 needs attention / 8 manual / 0 missing /
   2 not applicable**; R8 student name differs; no eligibility flags.
7. Evidence page shows intended “Meera Sen” vs reviewed “Mira Sen”, resolves the
   official FAQ Q15(a) link, labels prior-cycle guidance, and highlights
   “Name: Mira Sen” with a real bounding box on the page image.
8. Correction form requires attestation: save button disabled before the
   checkbox, enabled after; PUT returns 200 with `corrected` and
   `transcription_attested: true`.
9. Returning to the report shows the **stale** alert; “Run check again” returns
   **0 needs attention / 11 passed** and “Student name matches the marksheet”.
10. Corrected evidence shows `Meera Sen (attested correction; original extracted
    value: Mira Sen)` and highlights the original value.
11. A real external `PUT /answers` bumped the revision; a browser `focus` event
    marked the open report stale, and rerun refreshed it.
12. **Delete session** returned to Welcome with “Session deleted. Nothing was
    kept.”; `GET /sessions/{id}` and `POST /sessions/{id}/check` then returned
    404.
13. Second session via “Try fictional Meera Sen demo”: blurry PNG income upload
    shows **OCR unavailable**; report shows R7 “Family income certificate:
    Inspect this document before you rely on it” as manual review and R4 missing
    information. Session deleted cleanly.

Screenshots from this run are in `docs/assets/screenshots/` and are embedded in
`README.md` and the presentation. A real 47-second silent screen recording of
the same flow is `docs/assets/demo/formguard-meera-demo.webm` (VP9 WebM).

Not covered by browser automation: mobile narrow layout (existing responsive
CSS and earlier screenshots), 15-minute idle expiry (covered by unit/timer tests
and code inspection, not by waiting 15 minutes in the browser), production
deployment (not deployed), and OCR in the browser after Tesseract installation
(OCR is covered by the real Tesseract integration tests and image packets in
section 5).

## 7. Usability evidence

No usability sessions have been run. `eval/usability_record.md` remains a blank
template. No timings or completion counts are claimed. Run real sessions with
fictional data before filling it in.

## 8. Release validation re-run with Tesseract enabled (28 December 2026)

Re-run on commit `1a83c28` in an isolated validation worktree (`release/final-validation`)
on Windows with Python 3.12.10, Node.js v26.14.0, and **Tesseract `v5.4.0.20240606`**
(`eng` + `osd`, via `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`).
`tools/run_packets.py` was switched from `requests` (missing from
`backend/requirements.txt`) to `httpx` (already declared) so the runner works
from the documented environment without extra packages.

All tests in this section use **synthetic fictional SPECIMEN data only**. They
are **not** an independent real-world evaluation, and `samples/held_out/` was
not present or inspected.

### 8.1 Automated checks

- Backend pytest (`backend/tests`): **112 passed, 0 skipped, 0 failed** (10.72 s;
  1 Starlette deprecation warning; includes `test_report_pdf.py` verifying auth,
  `application/pdf`, `no-store`, non-sensitive `FG-` reference, zero embedded
  images, `page 1` evidence refs, R1–R11 presence, and post-delete `404`).
- Frontend clean install (`npm ci --offline --no-audit --no-fund`): **29 packages
  in 2 s**.
- Frontend tests (`node --test`): **13 passed, 0 failed** (184.9 ms; includes
  `downloadReportPdf` Bearer auth & content-type validation).
- Frontend lint (`oxlint`): **0 warnings, 0 errors** (25 files, 104 rules).
- Frontend production build (`vite build`): **passed** in 221 ms (`dist/`).
- Persistent browser storage audit: **0 references** to `localStorage`,
  `sessionStorage`, or `document.cookie` in `frontend/src/`.
- Summary length (`python tools/check_summary.py`): **978 characters** (allowed
  50–1200).
- Development packets + `meera_sen` demo against live API: **0 contract
  problems**, **12/12 planted issues caught** (R4: 2/2, R7: 6/6, R8: 4/4),
  **0/3 clean packets** with a false `needs_attention` warning.

### 8.4 PDF export & session refresh protection browser check (28 December 2026)

Executed against `http://127.0.0.1:5173` and `http://127.0.0.1:8000` (all 8 steps
passed, **0 console or page errors**):

1. Welcome privacy text verified: states 15 minutes of inactivity *while this
   tab is open* and *up to 24 hours on the server if you close the tab without
   deleting*, plus in-memory refresh note.
2. Uploaded `marksheet.pdf` + `income.pdf` (Meera Sen demo), confirmed all 7
   pending fields, ran check (`10/1/8/0/2`).
3. **Download PDF report** button enabled; clicked and downloaded
   `formguard-review-report.pdf` (`69.1 kB`) with no errors.
4. Corrected Student name to `Meera Sen` with attestation; returned to Report →
   stale alert shown AND **Download PDF report** disabled with hint *"Run the
   check again before exporting."*
5. Clicked *Run check again* → `11/0/8/0/2` and **Download PDF report**
   re-enabled.
6. Deleted session → returned to Welcome with *"Session deleted. Nothing was
   kept."*

### 8.2 Browser acceptance with Tesseract OCR enabled

This re-run closes the prior gap from section 6 (where Tesseract was not yet
installed during browser testing). Executed against `http://127.0.0.1:5173` and
`http://127.0.0.1:8000` with `TESSERACT_CMD` set (11/11 steps passed, **0 console
or page errors**):

1. Welcome loaded in real mode (no mock banner or label).
2. **Session 1 (`marksheet.pdf` + `blurry_income.png`):** `blurry_income.png`
   displayed **`Added · 1 page · No readable text`** (confirming Tesseract ran —
   not `OCR unavailable`). After confirming 4 marksheet fields, R7 reported
   `Family income certificate: The document appears unreadable` as
   `needs_attention`. Counts: 2 needs attention, 8 manual review, 1 missing,
   8 passed, 2 N/A.
3. Deleted Session 1 → returned to Welcome with *"Session deleted. Nothing was
   kept."*
4. **Session 2 (`marksheet.pdf` + `income.pdf`):** Confirmed 7 pending fields
   (keeping `Mira Sen`). Initial check: **10 passed, 1 needs attention, 8 manual
   review, 0 missing, 2 N/A**.
5. Opened R8 *"Student name differs from the marksheet"*; verified page 1
   highlight on `Name: Mira Sen` and official FAQ Q15(a) link labelled
   prior-cycle guidance.
6. Entered correction `Meera Sen`: verified *Save attested correction* remained
   disabled until the attestation checkbox was ticked; saved (`Corrected`).
7. Returned to Report → stale alert displayed; clicked *Run check again* →
   **11 passed, 0 needs attention, 8 manual review, 0 missing, 2 N/A**.
8. Deleted Session 2 → returned to Welcome with *"Session deleted. Nothing was
   kept."*

### 8.3 Fresh synthetic validation set (11 cases) & session lifecycle probe (10 checks)

A separate 11-case synthetic probe tested boundaries and rules beyond the 10
development packets against the live API with Tesseract `v5.4.0`:

- **11/11 passed:** R2 distance course (`needs_attention`), R4 exact boundary
  `450000` (`passed`), R4 exact boundary `450001` (`needs_attention`), R4
  disagreement `180000` vs `240000` (`needs_attention`), R5 overlapping benefit
  (`receiving` + `merit_or_state_scholarship` → `needs_attention`), R7 missing
  disability certificate (`manual_review`, documented conservative policy), R8
  roll mismatch (`needs_attention`, student name `passed`), R9 DOB mismatch
  (`needs_attention`), R9 non-ISO DOB `14/08/2007` (`insufficient_information`),
  clean synthetic OCR marksheet PNG (R7 `passed`, 11/0/8/0/2), and blurry
  synthetic OCR income PNG (R7 `needs_attention`, R4 `insufficient_information`).
- **Session auth, expiry & deletion probe (10/10 passed):** missing token →
  `401`, wrong token → `404`, `Cache-Control: no-store` present, uploaded file
  present before expiry, `GET` after 3 s TTL expiry → `404`, file purged from
  disk after cleanup, SQLite row count `0`, explicit `DELETE` → `204`,
  subsequent `GET` and `POST /check` → `404`, uploaded file removed after
  `DELETE`.

**Important distinction:** Both the 10 development packets and the 11 fresh
synthetic cases use generated English SPECIMEN documents. They verify software
behaviour and conservative rule logic, **not** real-world scholarship accuracy,
scanned/handwritten document OCR quality, or independent human usability.
