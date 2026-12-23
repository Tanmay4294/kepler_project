# FormGuard scholarship rule-engine specification

**Status** Frozen engineering baseline for Run 1. **Implemented on branch `work/hackathon-ready` (2026-12-23):** the rulepack, evaluator, check API, selections/reviews, frontend real-mode flow and tests now exist. See [rule_engine_overview.md](rule_engine_overview.md) for the implementation and [api_contract.md](api_contract.md) for the endpoints. Sentences below that describe verification as future work or unavailable are kept as the original baseline. **Scope** Fresh PM-USP CSSS applications for AY 2026–27. Renewal and other cycles are outside this rulepack. This is a packet review, with no official eligibility, authenticity, approval or payment determination. Source IDs below refer to the [official source register](scholarship_sources.md). Cases refer to the [test plan](rule_engine_test_plan.md).

The current [API contract](api_contract.md) supports authenticated answers, document uploads and deletion, structured extraction, individual field review and previews. Structured fields exist for marksheets and income certificates. The rulepack directories are placeholders, and the real frontend leaves verification unavailable.

## Delivery boundaries

| Stage | Required work |
| --- | --- |
| **Run 1** | Implement the versioned rulepack, R1–R11 with conservative source-policy fallbacks, and the authenticated check endpoint. Accept the required inputs through local APIs, persist only session inputs/reviews and revisions, and return findings on demand. Include configurable, source-dated deadlines, transactional snapshot checks, and backend unit, API, concurrency and privacy coverage. Exercise the endpoint with new synthetic inputs and keep real-mode verification UI disabled. |
| **Frontend integration** | Expose the new questionnaire and review inputs and connect the real check API. Adapt provenance, source citations and canonical statuses for report and evidence rendering. Wire revision invalidation and keep browser reports in memory, using authenticated previews and the existing session cleanup behavior. |
| **Release work** | Recheck policy and deadline sources, complete the browser verification and regression run, agree on operational ownership, and update the runner/scorer before any fresh independent evaluation. Release can carry explicitly labeled manual-review fallbacks for policy that remains unresolved. |

Separate roll-card support, live government integrations and automatic deadline synchronization are deferred. Preserve the existing Bearer authorization, session expiry and deletion, private storage and document replacement lifecycle throughout.

## Decision and evidence conventions

| Canonical finding status | Meaning | Frontend category |
| --- | --- | --- |
| `passed` | The stated local subcheck is satisfied with its required inputs and evidence. | PASS |
| `needs_attention` | A concrete mismatch, applicable missing upload, or source-supported concern is present. State the reason and remedy. | FIX |
| `manual_review` | An external source, unresolved official policy, conflicting evidence, or applicant/authority judgement is needed. | CHECK |
| `insufficient_information` | A necessary input, readable field, explicit review, or scope detail is missing. | CHECK |
| `not_applicable` | The subcheck is outside the established application scope or its condition is known to be false. | NA |

Evaluate the scope first. A known renewal or unsupported application cycle produces one scope finding per rule with `not_applicable`, and no subchecks within those rules. Missing or unknown scope produces one `insufficient_information` finding per rule. For each applicable subject, use the first matching decision-table row. If a subcheck depends on a document field, a missing, pending, ambiguous, invalid or unreviewed candidate cannot produce `passed`. Uncertainty about applicability cannot produce `not_applicable`. Report by subcheck and count findings individually. There is no packet-level eligibility flag and no combined verdict.

| Input provenance | Use in decisions and display |
| --- | --- |
| Questionnaire declaration | A self-reported value with a source label. Use it only for the declared comparison or a declared condition. |
| `confirmed` | Require a usable candidate from the chosen document. Use its normalized value for amounts and dates, and the original value with the R8 comparator for names and roll numbers. An ambiguous value with no normalization needs an explicit correction. A suggested punctuation repair requires explicit selection or correction. |
| `corrected` | A user-entered value, separate from the original extraction. For document-dependent checks require a valid candidate reference and a recorded applicant attestation that the correction was read from the cited location. An unlinked or unattested correction is insufficient for those checks. If shown, the existing box refers to the original candidate and must be labeled that way. |
| `manual` | A value entered without an extracted candidate. Show it as applicant-entered context with no evidence coordinates. It cannot satisfy a requirement for a reviewed document field. |
| Page or document status | Use actual stored category and page/extraction status. Attachment presence and OCR outcome are separate from readability and authenticity. Borders, boxes and confidence values must come from stored evidence. |

Extend the existing field review with an explicit `transcription_attested` boolean for corrections. Only an explicit true value linked to a valid candidate can support a document-backed decision. A correction without attestation may still be saved as applicant input. Legacy corrections start unattested. Validate that affirming attestation is used only with a correction and an actual candidate in the same session and document. Changing the correction or its source requires fresh attestation. Keep original candidate text, normalized candidate value, applicant-corrected value and review state distinct. Use the stored one-based page and source-space box for authenticated previews. For a valid page, the renderer scales with stored page dimensions. Missing or invalid geometry suppresses the highlight, and a document-dependent check still requires traceable source evidence. Do not fabricate coordinates.

For marksheet and income comparisons, one applicable document can be used directly. If more than one is plausible, require an explicit applicant selection for that category before comparing. Until selection, report `manual_review` for the affected subchecks. Ignore deleted selections, evaluate against the new snapshot, and do not choose the newest upload or highest OCR score. Where a certificate's scope or owner is genuinely uncertain, ask for review instead of choosing an apparently convenient amount.

## Questionnaire and review changes

| Area | Existing input | Required input change |
| --- | --- | --- |
| Scope and timing | No explicit scheme/track/AY marker. `gap_year` and `course` are self-declared. | Record `application_track` and `application_ay` explicitly, defaulting to the supported scope only when disclosed and confirmed. Add `first_year_admission`, `admission_ay`, and `class_xii_completion_ay`, with unknown options. Collect board identity and the reported calendar context for R1/R3, including unusual board sessions where relevant. |
| Course and percentile | `course` regular/distance/diploma/other and `board_list` yes/no/unsure. | Label regular degree explicitly. Let `other` and missing remain unresolved. Keep `board_list` as self-report. Offer optional board/stream/list year for the official lookup. |
| Income | `income` is submitted as a JS number for a whole-rupee declaration. | Accept an exact nonnegative INR decimal string, with up to two fractional digits, or null. Accept legacy exact whole-rupee integers in the JavaScript safe-integer range. Record the applicant's confirmation that the selected certificate is for their family and covers the same annual income basis, with an explicit unknown option. Keep this confirmation bound to the selected certificate. |
| Other benefits | `other_scholarship` combines all types and has yes/no only. | Add the two scalar R5 answers below to the existing wrapped, flat answers payload. Do not infer a declaration from a legacy yes/no or require a separate benefit list. |
| Conditional uploads | `category` and `has_disability`, plus UI-generated slots. | Ask whether category or disability reservation basis is claimed on NSP. Allow unknown, and keep the selected category and certificate-availability answers separate from applicability. Apply conditional checks only with matching current-cycle policy. Do not collect UDID credentials or identifiers. |
| R8 names and roll number | `name_aadhaar`, `father_aadhaar`, `roll_typed`. | Add `application_student_name`, `application_father_name`, `application_roll_number` for the intended NSP application. Do not substitute the old Aadhaar-labeled answers. The legacy roll number can be prefilled only if the applicant explicitly confirms its intended application use. |
| R9 identity | `name_aadhaar`, `father_aadhaar`, `dob_aadhaar`. | Keep separately sourced Aadhaar declarations and add `name_otr`, `father_name_otr`, `dob_otr`, as applicant-reported values. Use explicit ISO calendar dates for new DOB inputs. Legacy ambiguous strings require user clarification. Do not collect Aadhaar/OTR numbers, tokens or credentials. |
| External checks | No institute, bank or stage questions. | Keep R6 and R10 manual. Optionally collect institute name and AISHE code for navigation, or self-reported seeding and NSP stage for tailored wording. Use a non-sensitive explicit unknown value. Dates are authoritative configuration and not questionnaire inputs. |
| Reviewed documents | Individual field review currently has action, candidate index and value. | Add deliberate document selection when needed and an explicit recorded transcription attestation for candidate-linked corrections. Allow incomplete review and questionnaire submission. Render corrections and manual entries as distinct provenance. |

Run 1 must accept validated scalar questionnaire inputs through the existing answers envelope and expose authenticated writes for explicit document selection and per-document visual review. Selection is session/category scoped and references a stored document UUID. Visual review is scoped to that document and records the applicant's confirmation of type and the legibility of the relevant content. Replacing or deleting a document clears its selection and document-specific confirmations. Put input records under the existing session cleanup and avoid carrying verification-specific claims forward from legacy values with ambiguous provenance.

## R1 · Board percentile

**Applies** to an in-scope fresh application. **Inputs and evidence** `board_list` is optional self-report. Board, stream and list year from declarations or appropriately reviewed marksheet fields may guide the applicant. Raw marks and percentage cannot establish placement. **Sources** G §4(i), F Q1/Q10(a) (AY 2025–26).

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Any self-reported placement, unknown or unanswered | `manual_review` | Check the official qualifying list for your Class XII board, stream and year. If board details are absent, identify them first. Ask the board or its nodal officer if the relevant list is unavailable. |

**Tests** R1-01–03.

## R2 · Regular degree course

**Applies** to fresh scope. **Input and evidence** declared `course`. There is no enrolment-document dependency or independent verification. **Sources** G §4(ii), F Q1 (AY 2025–26). R3 owns the fresh timing and first-year question.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Declared distance/correspondence or diploma | `needs_attention` | The declared course type differs from the regular degree pathway. Verify the selection with your institute. |
| Declared regular degree | `passed` | Your declared course type meets this check. Confirm the details in NSP. |
| Other, unknown or missing | `insufficient_information` | Confirm whether your course is a regular degree, distance/correspondence or a diploma. |

**Tests** R2-01–03.

## R3 · Gap and fresh pathway

**Applies** to fresh scope. **Inputs** `gap_year`, `first_year_admission`, `admission_ay`, `class_xii_completion_ay` and relevant board/calendar context. **Evidence** declarations, with reviewed `passing_year` and `board` for context if used. A calendar year printed on a marksheet cannot establish the academic cycle by itself. **Sources** F Q1/Q10(a) and closing notes (AY 2025–26). No approved 2026–27 cohort/exception matrix is assumed in this draft.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Missing timing or first-year answer required by this check, or explicitly contradictory dates | `insufficient_information` | Provide or reconcile the admission and completion details, including the board session where relevant. |
| Complete inputs but current-cycle policy is unconfirmed, a calendar exception may apply, or the comparison still needs external interpretation | `manual_review` | The older FAQ describes a gap-free first-year pathway. Confirm the treatment of your session with NSP or your institute. |
| Approved current-cycle policy explicitly applies and complete declarations conflict with it | `needs_attention` | The declared timeline conflicts with the cited fresh pathway. Verify the record and seek clarification before submitting. |
| Approved current-cycle policy explicitly applies and all required inputs meet it | `passed` | The declared timeline meets this pathway check. Confirm the portal's fresh application details. |

If a future matrix depends on a document field, apply the common evidence requirements to that field. Never infer gap from a date subtraction alone. **Tests** R3-01–04.

## R4 · Gross annual family income and declaration consistency

**Applies** to fresh scope. **Inputs and evidence** exact INR declaration, one selected family income certificate with usable reviewed `annual_family_income`, and enough context to compare the same annual family income basis. Retain original and reviewed candidate values. Parse canonical base-10 strings or supported exact legacy integers and compare with a decimal type. INR 450000 is inside the limit. Floating-point coercion, rounding and tolerance are excluded. Monthly, net-only or ambiguous numbers cannot be interpreted as gross annual income. **Sources** G §4(v), F Q1/Q19 (AY 2025–26).

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Competing documents without a selection or uncertainty about family linkage, annual/gross basis or comparable period | `manual_review` | Check which certificate and annual family income basis apply. Select the relevant document or consult the issuer. |
| Declaration or usable reviewed amount missing, invalid or unresolved | `insufficient_information` | Supply the declaration and review the annual gross family income on the certificate. R7 reports any missing upload separately. |
| Comparable values disagree | `needs_attention` | The declared and reviewed amounts differ. Recheck both against the certificate. If the reviewed amount also exceeds the limit, disclose that separately in the explanation for this finding. |
| Both agree and exceed INR 450000 | `needs_attention` | The reviewed amount is above the published limit. Verify the figure and consult the official scheme guidance. |
| Both agree and are at or below INR 450000 | `passed` | The declared and reviewed annual amounts agree and are within this published limit. Keep the official certificate for submission. |

No assumed certificate-expiry rule, silent income scale conversion, annualization of monthly amounts, or arbitrary discrepancy tolerance. **Tests** R4-01–07.

## R5 · Other scholarships and fee benefits

**Applies** to fresh scope. **Inputs and evidence** the applicant's declaration, with no external lookup. **Sources** G §4(iv), F Q1/Q28 (AY 2025–26), A Q3 and N (AY 2026–27).

| Key | Allowed values and use |
| --- | --- |
| `other_benefit_stage` | `none`, `applied_only`, `receiving`, `unsure`. Applied only explicitly means no current receipt or use of a benefit. Receiving includes a fee waiver or reimbursement currently being availed. Use unsure for unresolved offers, prior benefit timing, or uncertain receipt. |
| `received_benefit_type` | Required for receiving. Allowed values are `merit_or_state_scholarship`, `fee_waiver_or_reimbursement`, `other_welfare`, and `mixed_or_unsure`. If several benefits are being received and any clearly falls under G §4(iv), indicate that category. Use mixed or unsure when no covered category can be identified. Otherwise leave this answer empty when the stage is not receiving. |

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Stage missing, legacy yes/no only, receipt with no type, or a received type supplied with a non-receiving stage | `insufficient_information` | Complete the declaration and distinguish applying from receiving or using a benefit. |
| Receiving with an explicitly declared G §4(iv) benefit type | `needs_attention` | Review the identified benefit with the scheme authority. |
| Receiving other welfare or mixed/unsure benefits, or stage explicitly unsure | `manual_review` | Verify the benefit type, timing and scheme-specific compatibility. |
| None or applied only, with no received benefit type | `passed` | No overlapping receipt is reported. Follow NSP's separate rules about how many applications you may submit. |

The receipt finding may link to A for the separate portal application policy. Run 1 does not attempt to count other merit applications. **Tests** R5-01–05.

## R6 · Institute recognition and AISHE

**Applies** to fresh scope. **Inputs and evidence** optional institute name and AISHE code for navigation. Institute and applicable regulator records are external. **Sources** G §4(iii), F Q18/Q29 (AY 2025–26), I. Keep the renewal-specific G §4(vi) separate.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Any institute answer or no details | `manual_review` | Check recognition with the applicable regulator and confirm your institute's exact AISHE record and status. Ask your institute if either result is unclear. |

A self-reported code or active listing cannot establish recognition or produce a pass. **Tests** R6-01–02.

## R7 · Fresh document readiness

**Applies** to fresh scope, per document category. **Inputs and evidence** uploaded category, page and extraction outcomes, and applicant confirmations of in-scope category/disability claims, document identity and readability when needed. Marksheet and income certificate are baseline local checks. Category and disability proofs apply when an approved current-cycle applicability mapping and the applicant's circumstances establish the requirement. **Sources** G §4(v), F Q19 (AY 2025–26), N on UDID; cite the older basis for the marksheet and conditional checklist.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Conditional document is established as inapplicable | `not_applicable` | This conditional upload does not apply to the answer given. Update the answer if the claim changes. |
| Conditional applicability rests on unresolved official policy | `manual_review` | Confirm current CSSS instructions for this claim. Disability consent and uploading a certificate are distinct. |
| Applicability policy is known but applicant circumstances are unknown | `insufficient_information` | Tell us which reservation basis you intend to claim, if any. |
| Applicable and no upload in that category | `needs_attention` | This document is missing from your local packet. Add it or confirm the correct official workflow for your circumstances. |
| Applicable and uploaded, and all plausible copies are known to be illegible | `needs_attention` | The document is present but unreadable. Replace it with a clearer, complete copy. |
| Applicable and uploaded, but tool failure, partial processing, uncertain document identity, or unknown legibility prevents judgment | `manual_review` | Inspect the preview. Confirm the correct readable document, supply a clearer copy, or retry processing. An OCR failure alone does not prove unreadability. |
| Applicable and present with correct document type and readable relevant content confirmed in the local review | `passed` | A readable copy is present in your local packet. Follow the NSP upload and verification instructions. |

Uploads labeled category/disability may be checked visually. A selection, claim type, or successful OCR result is never proof of certificate authenticity. No automatic EWS or generic disability mapping before policy confirmation. **Tests** R7-01–07.

## R8 · Intended application details against marksheet

**Applies** to fresh scope. Emit one finding each for `student_name`, `father_name` and `roll_number`. **Inputs and evidence** intended application values compared with the corresponding reviewed marksheet fields. **Sources** F Q15(a) (AY 2025–26). The FAQ also mentions a roll card, which FormGuard does not accept as a distinct evidence type in this design. A local match has no implication for portal discovery.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| More than one plausible marksheet and one has not been chosen | `manual_review` | Select the marksheet for this application before comparing the recorded details. |
| Intended application value or eligible reviewed field missing or unresolved | `insufficient_information` | Enter the intended value, then review the matching field on your marksheet. If you only have a roll card, consult NSP about its use. |
| Values differ under the local comparator | `needs_attention` | Your intended application value differs from the reviewed marksheet value. Check both before editing or submitting. |
| Values agree under the local comparator | `passed` | Your intended value agrees with the reviewed marksheet under FormGuard's comparison. Confirm the exact value when applying. |

For names use Unicode NFC and simple case folding without multi-character expansion. Trim and collapse whitespace and preserve punctuation, accents, spelling, order and initials. No fuzzy matches or initials expansion. For roll numbers trim outer whitespace only, then compare as exact strings, preserving case, internal whitespace, separators and leading zeros. Compare the confirmed candidate's stored original text or the attested applicant correction's entered text so generic field normalization cannot erase identity differences. **Tests** R8-01–06.

## R9 · Identity and date-of-birth consistency

**Applies** to fresh scope. **Inputs** source-labeled Aadhaar and OTR declarations, plus reviewed marksheet DOB. **Sources** F Q15(e)–(f) (AY 2025–26). Emit two name checks comparing only the independently entered Aadhaar and OTR names for student and father, and one DOB check across both declared dates and marksheet `date_of_birth`. Cross-reference R8 for application-to-marksheet names rather than re-emitting that comparison. A name finding's pass covers the two declarations only. Taken together these checks still do not establish three-way name consistency or independently verify identity. Roll number appears only in R8.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| DOB requires a marksheet and more than one plausible document remains without selection | `manual_review` | Select the relevant marksheet before comparing dates. |
| Any input required by this subcheck is missing, ambiguous, invalid, or lacks necessary review | `insufficient_information` | Enter the corresponding details from each source. For DOB, enter explicit ISO dates and resolve the marksheet value on the page. |
| The supplied values disagree | `needs_attention` | These values differ across the stated sources. Check the records and follow the official OTR correction process if needed. |
| The supplied values agree | `passed` | The values compared in this subcheck agree. For names, this covers self-reported details only. For DOB, one source is a reviewed marksheet value. |

Use R8 name normalization and exact calendar-date equality for dates. Do not reinterpret ambiguous dates, reuse intended application names for a missing OTR input, or infer a date from an identifier. **Tests** R9-01–05.

## R10 · Aadhaar-seeded bank account readiness

**Applies** to fresh scope as a payment-readiness reminder. **Inputs and evidence** none required. Optional self-report can tailor the wording only. **Sources** G §8 for DBT, F Q6–9 (AY 2025–26) for seeding, and B for self-check.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Any reported status or omitted answer | `manual_review` | Verify Aadhaar mapping yourself with NPCI BASE or your bank before relying on payment readiness. Ordinary bank linking does not establish the required mapping. |

Do not request Aadhaar, bank account or login details. **Tests** R10-01–02.

## R11 · Submission and verification reminders

**Applies** to fresh scope. Emit separate reminders for student submission, institute verification and state/L2 verification. Defective-application verification can be shown separately where a matching source and workflow justify it, with no reuse of the institute deadline. **Inputs and evidence** current checked NSP schedule by scheme, AY, track and stage. Applicant stage, if available, is self-reported. **Sources** G §6(ii), (v) and (vi), F Q24/closing notes (AY 2025–26), N for current official dates.

| Condition | Status | Explanation and recommended action |
| --- | --- | --- |
| Stage has no current, unambiguous official date record | `manual_review` | Check the current stage deadline and status in NSP. FormGuard has no confirmed deadline for this stage. |
| Stage has a verified configured date that has not passed at its documented precision | `manual_review` | Show the sourced stage and date. Submit the application, or follow up with your institute or state nodal authority as appropriate. |
| Configured deadline has passed | `manual_review` | The published stage date has passed. Check NSP for status, extensions or instructions. A local reminder cannot determine the application's outcome. |

Use date-only comparison in the configured date's official local calendar where that basis is known, and show no invented time. For date-only deadlines, on the published date do not claim the portal is open. Recheck official options. Use an instant only where the source confirms it. **Tests** R11-01–04.

## Run 1 HTTP and response contract

`POST /sessions/{session_id}/check` takes no request body. Use the session Bearer header and evaluate a consistent server-side snapshot of the saved questionnaire, documents, field reviews and selected documents. Return `200 OK` with `Cache-Control: no-store`. Generate findings on demand, without writing findings, report payloads or report history to the database, files or logs. A missing rule input is a finding within a successful report. Use the current API's `401`, `404` and `422` semantics for authentication, session and path errors. Return `409` with code `verification_inputs_changed` if state changes during evaluation and a coherent snapshot cannot be returned. Return `503` with code `rulepack_unavailable` if no supported rulepack can be loaded, or use the existing storage failure response as appropriate. Keep `detail` as a safe user-facing string and add the machine-readable `code` alongside it for the new errors. Handle an unavailable deadline with an R11 manual finding.

The following TypeScript notation specifies a JSON shape. Import the existing category, extraction-status and field-key enums when implementing. `UUID`, `Instant` and `ISODate` are validated strings. `Instant` uses RFC 3339 UTC timestamps. All arrays and nulls shown are explicit fields.

```ts
type Status = "passed" | "needs_attention" | "manual_review"
            | "insufficient_information" | "not_applicable"
type RuleId = "R1" | "R2" | "R3" | "R4" | "R5" | "R6"
            | "R7" | "R8" | "R9" | "R10" | "R11"
type Value = string | boolean | number | null // Money and exact identifiers are strings.

interface Source {
  id: string                     // Stable citation key, including locator where needed.
  title: string
  issuer: string
  url: string                    // Official HTTPS URL without applicant data.
  locator: string                // Section, question, or specific scheme row.
  document_ay: string | null     // Example: "2025-26".
  applicable_from_ay: string | null
  applicable_to_ay: string | null
  basis: "scheme_guideline" | "prior_cycle_guidance"
       | "current_cycle_notice" | "operational_reference"
  checked_at: Instant
}

interface CandidateLocation {
  document_id: UUID
  field_id: UUID
  field_key: FieldKey
  candidate_index: number
  original_value: string
  candidate_normalized_value: string | null
  page_number: number            // One-based, using the authenticated preview coordinates.
  geometry: {
    bbox: [number, number, number, number] // Existing x0, y0, x1, y1 convention.
    page_width: number
    page_height: number
  } | null
  extraction_method: "native_pdf" | "ocr"
  ocr_confidence: number | null  // Existing 0–100 OCR scale.
}

type Evidence =
  | { kind: "questionnaire"; key: string; label: string; value: Value }
  | { kind: "confirmed_candidate"; label: string;
      reviewed_value: string; candidate: CandidateLocation }
  | { kind: "corrected_candidate"; label: string;
      applicant_corrected_value: string; transcription_attested: boolean;
      original_candidate: CandidateLocation | null }
  | { kind: "manual_value"; field_id: UUID; field_key: FieldKey;
      label: string; applicant_entered_value: string }
  | { kind: "document_status"; document_id: UUID; category: DocumentCategory;
      extraction_status: ExtractionStatus; page_number: number | null }
  | { kind: "applicant_document_review"; document_id: UUID; category: DocumentCategory;
      type_confirmed: boolean | null; legibility: "readable" | "unreadable" | "unknown" }
  | { kind: "official_deadline"; stage: "submission" | "defective_application"
        | "institute_verification" | "state_l2_verification";
      deadline: { precision: "date"; local_date: ISODate; timezone: string }
              | { precision: "instant"; instant: Instant; timezone: string };
      source_id: string }

interface Finding {
  id: UUID                       // Unique per report occurrence.
  rule_id: RuleId
  check_key: string              // Stable within a rule, e.g. "student_name".
  status: Status
  reason_code: string            // Stable machine-readable reason for the matched branch.
  title: string
  message: string
  next_step: string
  source_ids: string[]            // Nonempty and resolved against sources.
  evidence: Evidence[]           // Empty when no evidence exists.
}

interface CheckResponse {
  schema_version: "1"
  session_id: UUID
  verification_id: UUID
  verified_at: Instant           // Server's evaluation time, not authority verification.
  input_revision: number         // Monotonic session snapshot revision.
  rulepack: {
    id: "pm-usp-csss"
    version: string
    academic_year: "2026-27"
    application_track: "fresh"   // Evaluator target, not an applicant assertion.
  }
  deadline_revision: string | null
  valid_until: Instant | null    // Earliest known time-based invalidation boundary.
  sources: Source[]
  findings: Finding[]
  status_counts: Record<Status, number>
}
```

Enforce unique `(rule_id, check_key)` pairs per report, unique finding IDs even when the rule repeats, and deterministic ordering by numeric rule ID and stable check order. Generate a new verification ID for each check and a unique finding UUID per occurrence. Use `(rule_id, check_key)` to compare successive reports. Keep all five count keys present, including zeros. Count findings, not rules. Every source references the material used for that finding, including any prior-cycle caveat. Use a stable reason code for each decision-table branch rather than deriving it from translated messages. No official eligibility field.

Serialize original and reviewed values only when relevant to the finding. Unattested corrections may appear as applicant-entered context in an insufficient-evidence finding, and may reference an actual original candidate if available. Avoid returning a whole document, unrelated extracted text, identifiers outside the check, or a credential in a finding or its URL. Never log applicant values or send document data to an outside service.

## Freshness and concurrency

1. **Run 1.** Initialize a monotonic, nonnegative `input_revision` per session, including existing sessions. Increment it atomically with committed questionnaire changes, document uploads/deletes, selection changes, document visual review, field review and attestation changes, and any extraction rebuild that changes findings inputs or geometry. A replacement comprises an upload and deletion, and each successful mutation advances the revision. Failed mutations and strict no-ops leave it unchanged. A partial replacement can leave two documents and an invalidated report.
2. **Run 1.** Read inputs and revision from one consistent snapshot and pin the rulepack and deadline revisions. Recheck authorization, expiry and revisions before returning the response. Recompute from a fresh snapshot or return `409` on a race. A later mutation can invalidate a report even after the server has returned it.
3. **Run 1.** Return `X-FormGuard-Input-Revision` on authenticated session reads and successful input mutations, including `204` document deletes. On session reads also expose `X-FormGuard-Rulepack-Version` and `X-FormGuard-Deadline-Revision`. Omit the deadline header if the response's deadline revision would be null. Permit the existing configured frontend origins to read these response headers through CORS, without changing authentication or origin policy.
4. **Run 1.** Set `valid_until` to the earliest known relevant schedule boundary, deadline recheck boundary or session expiry. Treat an unknown time as unknown. A display transition for a date-only deadline is a local calendar change and must never be presented as a verified portal cutoff instant.
5. **Frontend integration.** Compare revisions after mutations, on focus and on report re-entry. Drop late responses from old revisions or another session. Mark the report stale immediately for unsaved dependency edits or while a save is unresolved. Restore it after cancellation or failure only if the saved revision and active configuration still match. Also invalidate at `valid_until`. Keep any superseded report read-only and clearly labeled in memory. Clear reports and revoke preview URLs at deletion or confirmed expiry. Do not write them to browser storage.

## Compatibility with the current frontend

| Current consumer | Required frontend integration |
| --- | --- |
| [Real API client](../frontend/src/api/realApi.js) and [Confirm page](../frontend/src/pages/Confirm.jsx) | The client currently disables verification and throws a 501 locally. After Run 1, wire the authenticated POST, revision headers and the new questionnaire/review inputs, then enable real verification. Finish and rerun must use the saved snapshot. The mock remains separate. |
| [Finding adapter](../frontend/src/lib/review.js) and [Report page](../frontend/src/pages/Report.jsx) | `findings[]` and each finding's `id`, `rule_id`, `title`, and canonical status already fit the list and navigation. The adapter currently overwrites status with a badge category. Preserve the canonical status separately so missing information and manual review remain distinguishable under CHECK. Reconcile grouped counts with the five canonical counts. Remove demo-only copy in real mode. The legacy `blocks_eligibility` flag stays absent for real findings. |
| [Evidence page](../frontend/src/pages/Evidence.jsx) | The current view expects singular `source` and a `values[]` list. Resolve `source_ids` against `sources[]`, render all cited sources with locator and applicable-year labels, and adapt the tagged `evidence[]` entries to labeled display values. Pass only authorized candidate previews to the viewer. Read the nested geometry using the stored page coordinate convention, and use the existing page metadata or matching snapshot dimensions for scaling. Separate the corrected value from the original highlight. Questionnaire and manual values, upload status, and deadline records have no field highlight. |
| [Session reducer](../frontend/src/state/session.jsx) | It currently retains the findings array and a local stale flag. Keep the report envelope and revision metadata in session memory, including on rerun. Implement the stale and expiry behavior above. |

The API contract stays canonical in Run 1. The UI adapter handles display compatibility without requiring duplicate API fields or mock-formatted findings.

## Remaining decisions before release

- Confirm R3's cohort and exception matrix, R5's unresolved benefits combinations, R7's conditional certificate and UDID workflow, and the R8/R9 portal identity details with a current-cycle authority. Keep manual fallbacks and source-year labels while clarification is pending.
- Assign an owner and review interval for the deadline registry. Resolve ambiguous fresh and defective-application portal labels before recording a stage date. Record extensions as new revisions.
- Set the exact input routes for session-scoped document selection and visual review within the existing auth and cleanup architecture. Decide the scoring implementation for the stable check keys before evaluating new fixtures. These details do not change the frozen finding contract.
