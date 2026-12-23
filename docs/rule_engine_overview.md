# FormGuard R1–R11 rule engine — technical overview

This document explains the implemented engine. The frozen design baseline is
[rule_engine_spec.md](rule_engine_spec.md), the case matrix is
[rule_engine_test_plan.md](rule_engine_test_plan.md), and the citations are in
[scholarship_sources.md](scholarship_sources.md).

**Scope:** fresh PM-USP CSSS applications for academic year **2026–27**.
Renewal applications and other cycles are outside the rulepack. FormGuard is a
local pre-submission packet check, not an official eligibility decision. The
institute and state decide.

## Implementation

| Piece | Location |
| --- | --- |
| Versioned rulepack (sources, schedule, policies) | `backend/rulepacks/pm-usp-csss-2026-27.yaml` |
| Rulepack loader and validation | `backend/app/rules/rulepack.py` |
| Pure evaluator | `backend/app/rules/engine.py` |
| Snapshot and concurrency check | `backend/app/services/rule_service.py` |
| Check, selection and document-review routes | `backend/app/routes/verification.py` |
| Unit and API tests | `backend/tests/test_verification.py`, `backend/tests/test_rulepack.py` |
| Real-browser acceptance flow | `docs/testing_evidence.md` |

The engine is a pure Python function over one immutable snapshot. It makes no
network calls, writes no database rows, and does not log applicant values.
`POST /sessions/{id}/check` reads the snapshot and `input_revision`, pins the
rulepack and deadline revision, evaluates, then re-authorizes the session and
checks that `input_revision` did not change. A concurrent change returns
`409 verification_inputs_changed`. A missing or invalid rulepack returns
`503 rulepack_unavailable`; the server never falls back to mock findings.

## Scope gate

Every check first reads `application_track` and `application_ay`.

- `fresh` + `2026-27` → evaluate R1–R11.
- A known other value (for example `renewal`, or AY `2025-26`) → eleven
  `not_applicable` findings with `check_key: "scope"`, and all in-scope
  subchecks are suppressed.
- Missing or `unsure` scope → eleven `insufficient_information` findings with
  `reason_code: "scope_missing"`.

## Canonical statuses

All five keys are always present in `status_counts`, including zeros. Counts
count findings, not rules, because one rule can emit several findings (R7, R8,
R9 and R11 do).

| Status | UI label | Meaning |
| --- | --- | --- |
| `passed` | Passed | The documented local comparison succeeds (a declaration or reviewed value). Never means official eligibility. |
| `needs_attention` | Needs attention | A mismatch, missing required document, income above the limit, or a covered benefit. The applicant should fix or verify before submitting. |
| `manual_review` | Manual review | An external list/lookup is needed, or current-cycle policy is not confirmed. FormGuard does not guess. |
| `insufficient_information` | Missing information | An input is missing, invalid, unconfirmed, unattested, or ambiguous. |
| `not_applicable` | Not applicable | A conditional check does not apply to the applicant's answer (for example no disability claim). |

## Rule summary

| Rule | Inputs | Outcomes and conservative boundaries | Primary sources |
| --- | --- | --- | --- |
| **R1** Board percentile | `board_list`, optional `board`, `stream`, `class_xii_completion_ay` | Always `manual_review`. Raw marks or percentage never pass. The finding repeats the self-report and directs the applicant to the official board/stream/year list. | G §4(i), F Q10(a), F Q1 |
| **R2** Regular degree | `course` | `regular` → `passed` (declaration only). `distance`/`diploma` → `needs_attention`. Blank/other → `insufficient_information`. | G §4(ii), F Q1 |
| **R3** Gap year and fresh pathway | `gap_year`, `first_year_admission`, `admission_ay`, `class_xii_completion_ay`, `board_session` | Missing timing → `insufficient_information`. Unusual/compartment/unsure board session → `manual_review`. Ordinary answers → `manual_review` while `r3_approved_mapping` is false, because the AY 2026–27 cohort/exception policy is not confirmed. No gap is inferred by subtracting years. | F Q1, F Q10(a), F Q24 |
| **R4** Family income | `income` (exact decimal string, up to 2 decimals), `income_basis_confirmed`, selected income certificate, reviewed `annual_family_income` | Exact `Decimal` compare; no floats or tolerance. Inclusive limit INR 450000. Declared ≠ reviewed → `needs_attention` (adds “also above INR 450000” when true). Both equal but above → `needs_attention`. Basis not `yes` → `manual_review`. Missing docs/declaration, unreviewed/manual/unattested/unnormalizable amount, or >2 decimals → `insufficient_information`. Multiple unselected income certificates → `manual_review`. | G §4(v), F Q19, F Q1 |
| **R5** Other scholarship or fee benefit | `other_benefit_stage`, `received_benefit_type` | Receiving a merit/state scholarship or fee waiver/reimbursement → `needs_attention`. Applied only or none → `passed` for receipt. Receiving other welfare/mixed, or unsure → `manual_review`. Missing stage/type, legacy yes/no only, or conflicting type → `insufficient_information`. | G §4(iv), F Q1, F Q28, A Q3 |
| **R6** Institute recognition and AISHE | optional self-reported `institute_name`, `aishe_code` | Always `manual_review` with direction to the regulator and AISHE lookup. A self-reported active code is not proof. | G §4(iii), F Q18, F Q29, I AISHE |
| **R7** Document readiness | Uploaded documents, extraction status, optional applicant document review, `category`, `has_disability` | Baseline marksheet and income certificate: extracted → `passed`; missing → `needs_attention`; two unselected copies → `manual_review`; `unreadable` or applicant-marked unreadable → `needs_attention`; OCR unavailable/partial/identity unclear → `manual_review`. Conditional category: OBC/SC/ST required → pass/attention depending on upload; general → `not_applicable`; EWS → `manual_review`. Disability `false` → `not_applicable`; `true` or missing mapping → `manual_review` (UDID consent is separate). | G §4(v), F Q19, N UDID |
| **R8** Application vs marksheet | `application_student_name`, `application_father_name`, `application_roll_number`; reviewed marksheet `student_name`, `father_name`, `roll_number` | Three separate findings. Names compare after NFC plus single-character case folding and whitespace collapse only; initials, spelling, accents and word order never pass. Roll numbers compare exactly after trimming outer spaces. Match → `passed`; difference → `needs_attention` (similar names add a “look again” hint, never a pass). Missing marksheet, unreviewed/manual/unattested value, or missing intended value → `insufficient_information`. Competing unselected marksheets → `manual_review`. | F Q15(a) |
| **R9** Aadhaar/OTR declarations and DOB | `name_aadhaar`/`name_otr`, `father_aadhaar`/`father_name_otr`, `dob_aadhaar`/`dob_otr`, reviewed marksheet `date_of_birth` | Two name findings compare declarations with the same name comparator (passed or needs attention; missing → `insufficient_information`). DOB requires explicit ISO `YYYY-MM-DD` from both answers and a reviewed marksheet date equal to both → `passed`; otherwise `insufficient_information` unless all three are valid and disagree → `needs_attention`. Ambiguous numeric dates such as `03/04/2008` are not reinterpreted. | F Q15(e)–(f) |
| **R10** Aadhaar seeding | optional `bank_seeding_status` | Always `manual_review`, classified as payment readiness. Never asks for Aadhaar or bank numbers. | G §8, F Q6–9, B BASE |
| **R11** Deadlines | Rulepack schedule and current time | One `manual_review` finding for each stage: student application, defective application, institute verification (L1), DNO/SNO/MNO verification (L2). Before the date: “has not passed yet at date-only precision; portal open not confirmed.” On/after: “date is today or has passed; check NSP.” A missing stage → `manual_review` with no asserted date. Dates are date-only in `Asia/Kolkata`; no cutoff time is invented. | N scheme list, G §6, F Q24 |

## Income and date parsing decisions

- `income` accepts a string of digits with up to two fractional digits, or a
  legacy whole-rupee integer in the JavaScript safe-integer range. A decimal
  with more than two fractional digits, a float, a boolean, a negative value, a
  monthly amount or a net-only amount is not converted: it yields
  `insufficient_information` (or `manual_review` for an unclear basis).
- Certificate income normalization rejects monthly labels and never
  annualizes. A punctuation repair suggestion (for example `Rs 3,65.000` →
  `365000`) stays `ambiguous` until the applicant confirms that candidate or
  enters a correction.
- Dates: marksheet dates that are unambiguous (ISO, or numeric where the day is
  greater than 12 or the components are equal) normalize to ISO. Numbers like
  `03/04/2008` stay unnormalized and need an explicit correction. Applicant
  `dob_aadhaar` and `dob_otr` must be explicit ISO strings.

## Evidence and source contract

Each finding has a unique `id`, a stable `(rule_id, check_key)`, a stable
`reason_code`, title, message, `next_step`, non-empty `source_ids` that resolve
against the response `sources`, and an `evidence` array. Evidence kinds:

- `questionnaire` — answer key, label and value.
- `confirmed_candidate` / `corrected_candidate` — original candidate location
  (document, field, candidate index, page, geometry, extraction method, OCR
  confidence). A corrected value keeps the original candidate for highlighting;
  manual values never carry geometry.
- `manual_value` — entered value only, never usable for a document-backed pass.
- `document_status` — category, extraction status and page.
- `applicant_document_review` — type confirmation and legibility.
- `official_deadline` — stage, date precision, timezone and source ID.

A confirmed candidate, or a correction linked to a real candidate **and**
marked `transcription_attested: true`, can support a pass. An unlinked,
unattested, manual, or unnormalizable value cannot. A source record includes
issuer, HTTPS URL, locator, document AY/applicable range, basis
(`scheme_guideline`, `prior_cycle_guidance`, `current_cycle_notice`,
`operational_reference`) and `checked_at`. Prior-cycle guidance (the AY
2025–26 FAQ) is labelled in the UI and cannot settle an unknown current-cycle
policy.

## AY 2026–27 deadline register and the 30 vs 31 January question

Rulepack schedule revision `nsp-2026-12-23`, checked 2026-12-23 against the NSP
All-Scholarships CSSS row and announcements:

| Stage | Local date (Asia/Kolkata) | Source |
| --- | --- | --- |
| Student application | 31 December 2026 | N-SCHEME-LIST |
| Defective application verification | 15 January 2027 | N-SCHEME-LIST |
| Institute verification (L1) | 15 January 2027 | N-SCHEME-LIST |
| DNO/SNO/MNO verification (L2) | 31 January 2027 | N-SCHEME-LIST |

**30 vs 31 January discrepancy:** some summaries mention 30 January 2027. No
official NSP source with that date was found when the register was checked on
2026-12-23. The official CSSS row shows **31 January 2027**, which is a Sunday.
FormGuard keeps the sourced date 31 January 2027, displays it only as a manual
reminder, and says that the date is today or has passed on/after that day.
It does not claim the portal is open or closed. If NSP publishes a corrected or
extended date, update the YAML schedule, bump the revision, and rerun checks;
`valid_until` and `deadline_revision` make stale schedules visible.

## Policy fallbacks

Open policy stays conservative in the YAML:

- `r3_approved_mapping: false` keeps R3 at `manual_review` even for complete
  ordinary answers.
- Category certificate: general → not applicable; OBC/SC/ST → required;
  EWS → `manual_review`.
- Disability certificate: false → not applicable; true → `manual_review`
  (UDID consent and certificate applicability need current confirmation).
- An injected test rulepack can enable a hypothetical mapping in unit tests;
  the production YAML does not.

## Freshness and invalidation

- Every real mutation bumps `sessions.input_revision`: answers, upload, delete,
  document review, selection change, and field review/correction. No-op or
  failed requests do not bump it.
- Mutating responses and `GET /sessions/{id}` include
  `X-FormGuard-Input-Revision`; the check response adds
  `X-FormGuard-Rulepack-Version` and `X-FormGuard-Deadline-Revision`. CORS
  exposes these headers to the configured Vite origins.
- The check response includes `input_revision`, `rulepack`, `deadline_revision`,
  `valid_until` (earliest of session expiry and the next local midnight for a
  configured deadline) and a fresh `verification_id` per call.
- The frontend stores the report only in memory. Any local mutation, a focus or
  visibility change with a changed revision, or crossing `valid_until` marks
  the report stale. Rerunning replaces it only with the response for the
  current session and revision. Expiry or deletion clears state and credentials.
