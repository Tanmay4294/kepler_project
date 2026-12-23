# FormGuard live demonstration (3–5 minutes)

Use the real backend and real frontend. Do not use mock mode. All files and
answers are fictional SPECIMEN data.

A real silent screen recording of this flow is
`docs/assets/demo/formguard-meera-demo.webm` (47 seconds, 1280×800, VP9 WebM).
The recording is a fallback clip; this script is the full four-minute live talk
track.

## Before the demo

1. Start the backend and frontend (see [README](../README.md#run-locally)).
2. Open a fresh browser window (or incognito) at `http://127.0.0.1:5173`.
3. Keep these files ready in the file picker:
   - `samples/meera_sen/marksheet.pdf` (prints **Mira Sen**)
   - `samples/meera_sen/income.pdf` (prints Meera Sen, income Rs 2,40,000)
4. If the backend was already used, make sure no old session is in the browser
   (reload the page or click **Delete session**).
5. Do not show real applicant documents. Do not quote accuracy numbers beyond
   the measured development-set results in `docs/testing_evidence.md`.
6. The demo works without Tesseract because both PDFs have native text.
   Tesseract 5.5.6 is now installed, but do not claim real-world OCR accuracy.
   If you show the blurry photo in `samples/packets/pack_04_blurry_income/`,
   say it is unreadable and becomes a needs-attention finding. Without OCR
   installed, image pages report OCR unavailable and stay manual review.

## Demo path and talk track

| Time | On screen | Actions | What to say |
| --- | --- | --- | --- |
| 0:00–0:25 | Welcome | Show the real-mode page. Point to the disclaimer and privacy card. | “One mismatched name can stop a scholarship application. FormGuard checks a fresh CSSS packet before the student submits it. It is a local pre-submission check, not an official verification — the institute and state decide.” |
| 0:25–1:10 | Questionnaire | Click **Start application**. Step through the five sections with the Meera answers below. On section 4, pause on **Meera Sen**. On section 5, show the ISO date-of-birth fields. | “The student enters scope, course and timing, family and benefit answers, the name they will use in the application, and Aadhaar/OTR details. FormGuard keeps applying for a benefit separate from receiving one.” |
| 1:10–1:40 | Upload | Upload `marksheet.pdf` and `income.pdf` from `samples/meera_sen/`. Show both marked Added. Click **Continue to review values**. | “These two PDFs are fictional SPECIMEN documents. The backend reads native text and stores each value with a page number and a bounding box.” |
| 1:40–2:15 | Review | Point at the preview highlight. Show **Student name: Mira Sen**. Confirm the pending fields, then click **Run check**. | “Before checking, the student confirms what was read or corrects it. The application says Meera Sen, but the marksheet says Mira Sen. No fuzzy matching is allowed to hide that.” |
| 2:15–2:55 | Report, then Evidence | Show the counts: **10 passed, 1 needs attention, 8 manual review, 0 missing, 2 not applicable**. Open **R8 Student name differs from the marksheet**. On Evidence, point to the highlighted “Mira Sen”, the compared values, the source link and the **prior-cycle guidance** label. | “The report groups findings into five statuses. R8 shows the intended value, the reviewed marksheet value, and the exact place on the page. The source is the official FAQ Q15(a), labelled AY 2025–26 because that FAQ is prior-cycle guidance.” |
| 2:55–3:35 | Correction and rerun | Click **Correct extracted value**. In **Student name**, click **Correct**, enter `Meera Sen`, tick the attestation checkbox, click **Save attested correction**. Go back twice to Report. Show the stale banner. Click **Run check again**. | “The correction needs an attestation before it can count. The old report is now stale. After rerunning, student name passes: 11 passed and 0 needs attention.” |
| 3:35–4:15 | Evidence after fix, then Delete session | Open the passing R8 student-name finding briefly and show the original “Mira Sen” is still labelled. Click **Back to report**, then **Delete session**. Show “Session deleted. Nothing was kept.” | “Even after the fix, evidence keeps the original extracted value next to the attested correction. Delete session removes the packet; later access returns 404. Documents are read locally and not sent to an AI service.” |
| 4:15–4:35 | Close | Show Welcome privacy cards or the presentation slide. | “R1, R6 and R10 stay manual because they need official lists or bank checks. R3 stays manual until the current-year policy is confirmed. FormGuard does not promise approval; it helps catch avoidable mistakes and shows the evidence.” |

## Exact Meera answers

- Application scope: Fresh application; Academic year 2026-27.
- Course: Regular degree course; First year: Yes; Gap year: No; Admission AY
  2026-27; Class XII completion year 2026; Board session: Regular annual
  session; Above 80th percentile: Yes; Board: Fictional State Board; Stream:
  Science.
- Income: `240000`; Income basis confirmed: Yes; Other benefit: No; Category:
  General; Disability: No.
- Application identity: `Meera Sen`; father `Rajesh Sen`; roll `MS-000101`.
- Identity details: Aadhaar name `Meera Sen`; father `Rajesh Sen`; DOB
  `2006-05-22`; OTR name `Meera Sen`; father `Rajesh Sen`; DOB `2006-05-22`.

## If a question comes up

- **“Why does R3 say manual review?”** The older FAQ describes a gap-free
  first-year pathway, but the current AY 2026–27 cohort/exception mapping is not
  confirmed in the rulepack. FormGuard does not infer a gap by subtracting
  years or treat a prior-cycle example as current policy.
- **“What about 30 January versus 31 January?”** The NSP AY 2026–27 CSSS row
  shows 31 January 2027 for L2; no official source for 30 January 2027 was
  found on 2026-12-23. 31 January 2027 is a Sunday. FormGuard keeps the sourced
  date and shows it only as a manual reminder.
- **“Does it check AISHE or bank seeding?”** No. R6 and R10 are manual checks
  with official lookup links. FormGuard never claims to verify them.
- **“What happens if OCR is missing?”** Native PDF text still works. Image
  documents report OCR unavailable and R7 becomes manual review; the app does
  not fail or invent values. With Tesseract installed, blurry images report
  unreadable (needs attention) and a clear rotated image is reoriented and
  passes.
- **“How accurate is it?”** On the 10 synthetic development packets it matched
  12 of 12 planted expectations with no false needs-attention warning on the 3
  clean packets. That is a small development set, not an independent evaluation
  or a guarantee.

## Fallback lines

- If the backend is not reachable: stop and restart it; do not show mock
  results as real results.
- If the check returns 503: “No supported rulepack is loaded; the server does
  not fall back to mock findings.”
- If the live demo has a network problem, play
  `docs/assets/demo/formguard-meera-demo.webm` and narrate this script.
- Never say “guaranteed approval”, “100% valid”, “official verification”, or any
  accuracy number that was not measured.
