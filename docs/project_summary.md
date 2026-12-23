# FormGuard — abstract, innovation and submission summary

## Abstract

FormGuard is a local pre-submission checker for fresh applications to the
PM-USP Central Sector Scheme of Scholarship (CSSS) for academic year 2026–27.
Applicants answer a short questionnaire, upload their Class XII marksheet and
family income certificate, and confirm each value extracted from those
documents against the highlighted source page. A versioned rulepack drives
eleven documented checks (R1–R11): board percentile, regular degree, gap/fresh
pathway, family income limit, other benefits, institute recognition, document
readiness, application-vs-marksheet data, Aadhaar/OTR declarations and date of
birth, Aadhaar seeding, and NSP deadlines. Each finding explains the issue,
cites its official source with document year and locator, and links to the
evidence on the page. Uncertain current-cycle policies and external lookups
stay as manual review. When an extracted value is wrong, the applicant can
correct it with an attestation, which marks the old report stale and lets them
rerun the check. FormGuard does not approve or reject scholarships; the
institute and state decide. All demonstrations use fictional SPECIMEN data.

## Innovation statement

Most scholarship preparation tools are either static checklists or generic
chatbots. FormGuard links three things that usually stay separate: **a
versioned, source-dated rulepack**, **document-grounded evidence with real page
coordinates**, and **a correction loop with an attestation**. The applicant can
see exactly where an extracted value came from, why a rule fired, and what to
do next. The engine uses conservative, explicit policy fallbacks for gaps in
current-cycle guidance (R3, EWS, disability/UDID) instead of inventing rules. It
also treats stale results, concurrent edits, unconfirmed values, unattested
corrections and unavailable OCR as first-class states rather than silently
guessing. Everything runs locally with session-scoped tokens and no external AI
service.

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

Character count of the blockquote text: checked by `python tools/check_summary.py`
(see repository); keep it between 50 and 1200 characters.
