# FormGuard rule-engine test plan

This is the frozen test plan for the [rule-engine specification](rule_engine_spec.md). **Implementation status (2026-12-23):** the Run 1 evaluator and API are implemented and covered by `backend/tests/test_verification.py`, `backend/tests/test_rulepack.py` and the frontend contract tests. Measured results are in [testing_evidence.md](testing_evidence.md). The held-out split remains untouched for a future independent evaluation. Build new, minimal fictional fixtures from the inputs below. Do not open or reuse the existing evaluation packets or expected answers. Reference the [source register](scholarship_sources.md) for each rule. Freeze time and inject a test rulepack and schedule. Test deadlines and any illustrative policy matrix are fixtures only.

## Test conventions

- Start rule-level tests with confirmed fresh AY 2026–27 scope and only the inputs explicitly needed by the rule. Test the global scope gate separately. Use exact canonical statuses and stable reason codes when implemented. For rules emitting several findings, assert the subject key, status, cited section, explanation, action and evidence individually.
- Use synthetic, controlled candidate/review objects and actual test geometry when testing provenance. Screen for identity information in results and logs. Reuse the existing coordinate/preview contract when testing overlays without inspecting packet assets.
- Distinguish official facts, source-dated cautions, local packet-check decisions, and mock policy for unavailable current-cycle mappings. Treat the R3 and conditional R7 cases explicitly labeled “hypothetical approved mapping” as isolation tests for policy activation, with no production authority.

## Run 1 rule cases

| Case | Fixture | Expected result and salient assertion |
| --- | --- | --- |
| R1-01 | Self-reported listed candidate plus recorded marks above 80% | `manual_review`. Request the board, stream and year-specific list. Raw marks do not trigger a pass. |
| R1-02 | Self-reported not listed or unsure | `manual_review`. Direct to the official list and surface the reported status as self-report only. |
| R1-03 | No board, stream or placement answer | `manual_review`. Say how to find the board details. No observed percentile or highlight. |
| R2-01 | Declared regular degree | `passed`. Wording describes the course declaration. |
| R2-02 | Parameterize distance, correspondence via its combined input, and diploma | `needs_attention`. Cite G §4(ii) and ask the user to verify their course selection. |
| R2-03 | Other, blank or unknown mode | `insufficient_information`. No assumption about the course. |
| R3-01 | Complete ordinary first-year, no-gap answers with only the older FAQ configured | `manual_review`. Label the older AY. Repeat with a declared gap and confirm no current-cycle automatic disqualification. |
| R3-02 | Missing admission year or explicitly contradictory date declarations | `insufficient_information`. Explain which detail needs reconciliation. |
| R3-03 | Board-calendar exception or unusual session despite complete answers | `manual_review`. No subtraction-based gap inference or reuse of the older J&K example as a current-cycle mapping. |
| R3-04 | Hypothetical approved mapping, one matching and one conflicting complete case | Matching emits `passed`, conflicting emits `needs_attention`. Removing the mapping returns both to manual review. A field used as a required dependency must be reviewed before a pass. |
| R4-01 | Confirmed certificate and declaration each exactly INR 450000, then each INR 449999.99. Parameterize equivalent decimal spellings and an exact supported legacy integer. | `passed` in each case. Use decimal equality and the inclusive threshold without floating-point conversion. Reject unsupported legacy numeric precision and input with excess fractional digits without rounding. |
| R4-02 | Both amounts INR 450000.01 | `needs_attention`. Retain the fractional boundary without rounding down. |
| R4-03 | Different supported amounts below the limit, then different amounts with reviewed amount above it | `needs_attention`. In the second case explain both disagreement and excess in the same finding. |
| R4-04 | No certificate, no declaration, unconfirmed candidate, manual amount, or corrected amount without attestation | `insufficient_information` in each single-defect variant. R7 owns the missing-upload wording. |
| R4-05 | Pending punctuation-repair candidate, followed by explicit selection and matching declaration | Before review, `insufficient_information`. After selection, `passed` under the boundary and basis conditions. Preserve the original punctuation alongside the reviewed value. |
| R4-06 | Monthly/net-only string, unclear income basis or comparable period, and competing certificates awaiting selection | Monthly/net-only with no usable annual amount yields `insufficient_information` when the basis is otherwise settled. Ambiguous comparability or unselected competing records yields `manual_review`. No annualization or arbitrary document choice. |
| R4-07 | Candidate-linked attested correction and matching declaration. Then invalidate its candidate link. | `passed` initially with separately labeled original candidate and corrected value. The invalid link yields `insufficient_information`. |
| R5-01 | Stage receiving with merit/state scholarship or fee waiver/reimbursement type, including a known covered benefit among several | `needs_attention` per qualifying variant. Cite the scheme benefit condition. |
| R5-02 | Applied only with the received-type field empty | `passed` for receipt. Do not count applications or treat applying as receiving. |
| R5-03 | Receiving with other welfare or mixed/unsure type, or stage unsure due to an offer or unclear prior benefit timing | `manual_review`. Avoid granting or refusing eligibility from the general NSP application policy. |
| R5-04 | Legacy binary answer alone, missing stage, missing type for receipt, or a received type with a non-receiving stage | `insufficient_information`. Do not infer missing scope or turn inconsistent data into a pass. |
| R5-05 | Stage none with no received type | `passed` for the declared receipt check. Confirm the new scalar answers round-trip in the existing flat payload. |
| R6-01 | Self-reported recognized private institute with an active AISHE code | `manual_review`. Direct to both the regulator and AISHE. |
| R6-02 | Code missing, or self-reported AISHE inactive | `manual_review`. Distinguish lack of data from status and avoid an official rejection claim. |
| R7-01 | Both baseline categories present and applicant confirms correct type and readable relevant content | Both `passed` for local readiness. Do not claim official acceptance or add extracted boxes to an upload-status finding. |
| R7-02 | Applicable marksheet or income certificate absent | The absent category yields `needs_attention` for missing upload. R4/R8/R9 handle their separate evidence dependencies. |
| R7-03 | Attached relevant file known unreadable with no readable alternative | `needs_attention` for unreadability. It is present and gets a different reason than R7-02. |
| R7-04 | Partial extraction, OCR unavailable, or processing failed and no positive visual review | `manual_review`. Show the true technical status and offer visual review or replacement. |
| R7-05 | Hypothetical approved conditional mapping, applicant explicitly confirms inapplicability | Conditional finding is `not_applicable`. An existing extra upload does not itself make the requirement applicable. |
| R7-06 | Same hypothetical mapping, applicant circumstances unknown, then confirmed applicable with no upload | First `insufficient_information`, then `needs_attention`. Conditional application data and upload status remain separate inputs. |
| R7-07 | Unresolved EWS or disability mapping, with and without uploaded certificate | `manual_review`. No presumed category requirement, no assumed UDID consent, and no inference of certificate type or authenticity from upload labels. |
| R8-01 | Reviewed fields match intended names after case/whitespace normalization and exact roll value | Three `passed` results with distinct IDs and keys. Preserve raw strings and evidence. |
| R8-02 | Mismatched initials, accents, punctuation, name order or spelling, including a multi-character case expansion | The affected finding is `needs_attention`. No fuzzy match, initials expansion or multi-character folding. |
| R8-03 | Roll separator, case, leading zero or internal whitespace differs, including two values that become equal after generic field normalization | `needs_attention` for roll only. Compare the original candidate or attested entered text. Do not coerce to a number or collapse internal whitespace. |
| R8-04 | Legacy Aadhaar names only, pending field, or manually entered marksheet value | `insufficient_information` per affected comparison. An Aadhaar answer is not the intended application name. |
| R8-05 | Reviewed and attested correction points to a real candidate and matches the intended value | `passed` for the applicable name/roll finding. Original nearby source remains labeled as original candidate; no location is invented for the corrected string. |
| R8-06 | Two plausible marksheets before and after explicit selection, or roll-card-only applicant | Without a selection, `manual_review`. After a selection use only that document. Roll-card-only is `insufficient_information` for the unsupported document-dependent comparisons. |
| R9-01 | Entered Aadhaar and OTR name pairs match, and three valid ISO DOBs agree using a reviewed marksheet | Two `passed` findings for self-reported name pairs and one `passed` DOB finding. None claims authentication. No application-to-marksheet name or roll finding under R9. |
| R9-02 | Distinct Aadhaar/OTR name mismatch and a reviewed DOB mismatch | `needs_attention` per affected subcheck with source-specific wording. A simultaneous R8 name mismatch represents a different comparison. |
| R9-03 | Ambiguous `03/04/2008`, impossible calendar date, unreviewed marksheet date or a manually entered field without source evidence | DOB `insufficient_information` for each variant. Replacing it with mutually agreeing explicit ISO dates and a valid reviewed source can resolve it. |
| R9-04 | Intended application name filled but OTR name omitted | Affected R9 name `insufficient_information`. Do not substitute R8 inputs or duplicate its finding. |
| R9-05 | Several plausible marksheets are present and no selection exists | DOB `manual_review`. The stated Aadhaar/OTR-only name comparisons are unaffected. |
| R10-01 | Applicant self-reports seeded, routine bank-linked or unseeded | `manual_review` in all variants. Direct to BASE/bank and classify as payment readiness. |
| R10-02 | No seeding answer | `manual_review` with no request for Aadhaar number, bank details or credentials. |
| R11-01 | Inject three distinct verified stage dates | Three `manual_review` findings, one per stage with correct source and schedule entry. Optional defective date appears only when configured and relevant. |
| R11-02 | One stage unknown or sourced from an older or conflicting cycle | `manual_review` for all reminders, with no asserted date for the unverified stage. No copying between stages. |
| R11-03 | Test before, on and after a date-only deadline, and either side of a source-specified instant | Correct stage wording and no invented cutoff time or official outcome. The report stops being current at any known relevant transition. |
| R11-04 | Applicant says submitted/verified, or the schedule is extended between checks | Reminders retain `manual_review` and differentiate self-report from portal status. Updated configuration invalidates the earlier report and uses the revised stage dates after rerun. |

## Run 1 cross-rule, API and storage tests

| Case | Exercise | Expected result |
| --- | --- | --- |
| S-01 | Known renewal or another AY. Repeat with scope absent or unknown. | Known unsupported scope returns 11 scope-level `not_applicable` findings. Unknown scope returns 11 `insufficient_information` findings. In both cases suppress in-scope subchecks. |
| S-02 | Complete fresh questionnaire, absent uploads, and unanswered external checks | Only supported declaration checks may pass. Every dependent document-field comparison remains unresolved and manual-only rules remain manual. |
| S-03 | A candidate with unreadable/missing location, mismatched document ID or disallowed geometry | No fabricated box. A mismatched document/candidate relationship cannot satisfy review provenance. A valid candidate with incomplete geometry may still show source text with no highlight. |
| S-04 | Unlinked, linked-but-unattested, and linked-attested corrections, alongside manual entries | Only source-eligible confirmed or linked-attested corrected values can support document-dependent passes. Verify original candidate, review and manual evidence variants remain distinct. Manual entries never gain coordinates. |
| S-05 | Old FAQ used as evidence side by side with a current notice | Source AY, section, official URL and applicability basis are explicit. A prior-cycle FAQ cannot activate a missing current-cycle mapping. |
| A-01 | Authorized check with several R8 and R11 findings, including an absent status bucket | `200`, `Cache-Control: no-store`, schema validation, unique finding UUIDs, unique per-rule keys and deterministic ordering. Counts include all five keys and sum to the finding total. Every referenced source resolves. |
| A-02 | No Bearer token, wrong session/token, expired/deleted session and malformed path UUID | Existing `401`, `404`, `404`, `422` respectively. No evidence or session data in errors. |
| A-03 | Rulepack fails to load and then only one official deadline is unavailable | Missing rulepack yields `503`. Missing deadline yields a `200` report with the corresponding R11 manual finding. No fallback to mock findings. |
| A-04 | Same snapshot checked twice with frozen time | Distinct verification and finding IDs, same subcheck keys, decision data and provenance. No finding history or report payload persists between requests. |
| A-05 | Select a document or attest a correction with cross-session, wrong-category, deleted, or missing source references as applicable | Reject invalid references without storing or disclosing foreign evidence. Deleting or replacing a selected document clears its selection and document-scoped checks. Legacy indexed corrections require fresh attestation to pass dependent checks. |
| A-06 | Session expires or is deleted during evaluation | Return the existing session error without evidence. A check creates no new data that could outlive session cleanup. |
| V-01 | Saved questionnaire edit, upload, document delete or replacement, selection change, visual review, re-extraction and each field review or attestation action | Each real mutation atomically advances the revision. No-op or failed mutations leave it unchanged. A partial replacement invalidates reports after the successful step. |
| V-02 | An authenticated mutation commits during a check | Return a coherently recomputed report or `409` with `verification_inputs_changed`. No mixed-snapshot result. |
| V-03 | Rulepack or timetable changes and the clock crosses a known boundary | A fresh check yields current revisions and the correct `valid_until`. Pin all revisions in one report. |
| V-04 | Session GET, mutation responses including a `204` document delete, and configured origin browser access to headers | The authoritative revisions are present and readable cross-origin by the configured frontend. CORS and Bearer boundaries remain in force. |
| P-01 | Sensitive values in a synthetic in-memory request, success response and log capture | Only required response fields contain relevant applicant values. A Bearer credential, OTR/Aadhaar numbers, bank details, document bytes and irrelevant text never enter the report, logs or public URLs. |

## Subsequent frontend integration tests

| Case | Exercise | Expected result |
| --- | --- | --- |
| F-01 | Confirm and rerun through real mode using a saved session snapshot | The authenticated check POST replaces the local 501 behavior only after integration. A failed check never falls back to mock findings. |
| F-02 | Multiple findings under R8 and a report with all statuses | Navigate by unique finding ID. Show PASS/FIX/CHECK/CHECK/NA with meaningful differences between manual review and missing information. Preserve canonical counts and omit eligibility flags in real mode. |
| F-03 | Findings with several sources, corrected/confirmed candidate evidence on rotated or EXIF-oriented pages, manual entries and no geometry | Resolve all citations and show source AY and locator. Render aligned previews only where genuine candidate geometry exists and label a corrected row's highlight as the original. No preview coordinates for manual inputs. |
| F-04 | Unsaved edit, failed or cancelled save, successful mutation, and a late check response | Set stale immediately and restore currency only if identical saved revisions and configuration are established. Discard responses from superseded revisions or sessions. |
| F-05 | Focus or report re-entry after revision change, timetable extension or known time boundary, followed by session deletion/expiry | Show the stale state and rerun action. On deletion/expiry clear findings and credentials and revoke preview URLs. Keep reports out of persistent browser storage. |
| F-06 | Enter revised questionnaire answers, select among competing documents and save an attested correction | Decimals round-trip as strings, receipt stage and type remain distinct, and selections and attestations affect only their intended documents and fields. Missing and ambiguous inputs remain reviewable. |

## Execution and release gates

1. **Run 1 gate.** Pass the rule cases and backend cross-rule, auth, privacy, API and concurrency tests with fixed time and fresh synthetic inputs. Include an authenticated local API smoke test with a fresh fictional in-memory fixture and rerun the existing backend regression suite. Exercise open policy only as conservative outcomes or injected hypothetical policy. Browser integration and scoring are outside this gate.
2. **Frontend gate.** Pass F-01–06, the frontend regression suite and the production build. Smoke test the questionnaire, document review, report and stale-rerun flow in the real browser, with fictional inputs. Re-run relevant backend contract and privacy tests.
3. **Release gate.** Verify official source-year labels and configured deadlines, agree on maintenance ownership, and check the final UI for overclaims. Update the runner to the actual API and score by `(rule_id, check_key)` or an explicit aggregation policy before evaluating. The historical 30 packets are development/regression data. Use a newly reserved set for future independent evaluation, and report only measured results.
