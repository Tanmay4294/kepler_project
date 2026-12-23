# Submission posts (drafts)

Replace every `[PLACEHOLDER]` before posting. Do not add numbers or claims that
were not measured. Test all links while logged out. Use fictional SPECIMEN
documents only.

## LinkedIn post (draft)

One mismatch can stop a scholarship application. FormGuard checks a fresh
PM-USP Central Sector Scheme of Scholarship (CSSS) packet for AY 2026–27 before
the student submits it.

A student answers five short sections, uploads the Class XII marksheet and
family income certificate, confirms every value read from those documents
against the highlighted source page, and runs the R1–R11 check.

- Every finding shows the rule (R1–R11), the evidence, the official source with
  its AY label and locator, and a concrete next step.
- When a value is wrong — for example the form says Meera Sen but the marksheet
  prints Mira Sen — the applicant saves an attested correction, the old report
  becomes stale, and rerunning the check shows the updated result.
- Uncertain policies and external checks (board percentile, institute/AISHE,
  Aadhaar seeding, current-year gap/fresh pathway) stay as manual review. The
  app never guesses a pass.
- The report says clearly: “Not an official verification. The institute and
  state decide.”

What it does not do: it does not promise approval, does not detect forgery, and
does not invent dates or policies. The AY 2026–27 deadline register uses the
official NSP CSSS row; no official source for 30 January 2027 was found, so the
sourced 31 January 2027 L2 date stays a manual reminder.

Privacy: documents are parsed on a local FastAPI server and are not sent to an
AI service. Each session uses a Bearer token; reports are generated on demand
and not stored. A visible Delete session button is on every screen, and a
session with no activity expires after 15 minutes. Both show that nothing was
kept. Demo data is fictional SPECIMEN data.

Built with Kepler for the First Orbit hackathon. [TEAM / ROLES LINE]

Try it: [APP_URL]
Code: [REPO_URL]

Measured on 10 synthetic development packets: FormGuard matched 12 of 12
planted expectations with 0 false needs-attention warnings on the 3 clean
packets. That is a small synthetic development set, not an independent
evaluation or a guarantee of real-world accuracy. Real OCR was measured on four
synthetic images with Tesseract 5.5.6: blurry images became needs-attention
(unreadable), and a clear rotated image passed. Usability testing is not yet
verified.

#Scholarship #CSSS #FormGuard #FirstOrbit #Kepler

## Instagram reel (45–60 seconds, vertical 9:16)

Format: vertical 9:16, captions on screen, voiceover optional. Record the app
with the fictional Meera Sen SPECIMEN documents only. Never show real
documents. If you record a new clip, use the real backend, not mock mode.

| Time | On screen | On-screen text |
| --- | --- | --- |
| 0–6s | Welcome screen | “One mismatched name can stop a scholarship application.” |
| 6–15s | Questionnaire → Upload with Meera PDFs added | “Answer five short sections. Upload the marksheet and income certificate.” |
| 15–25s | Review screen, highlight on “Mira Sen” | “Confirm what was read. The form says Meera Sen; the marksheet says Mira Sen.” |
| 25–37s | Report counts → Evidence highlight and official source | “Every warning shows the rule, the place on the page, and the official source.” |
| 37–47s | Correction with attestation → stale banner → rerun report | “Add an attested correction, rerun, and the warning clears.” |
| 47–56s | Evidence after fix, then Delete session → Welcome notice | “Delete any time. Nothing is kept. Not an official verification.” |

Caption:

One mismatched name can stop a scholarship application. FormGuard checks a
fresh CSSS packet before submission, shows the rule and highlighted evidence
for each warning, and marks what it cannot verify. Fictional SPECIMEN data
only. Not an official verification. The institute and state decide.

Built with Kepler for First Orbit. Try it: [APP_URL] Code: [REPO_URL]

Measured on 10 synthetic development packets: 12 of 12 planted expectations
matched, 0 false needs-attention warnings on 3 clean packets. Small synthetic
development set; not an independent evaluation.

#Scholarship #CSSS #FormGuard #FirstOrbit #Kepler

## Checklist before posting

- [ ] Replace all `[PLACEHOLDER]` text, including `[APP_URL]`, `[REPO_URL]` and
      `[TEAM / ROLES LINE]`.
- [ ] Use only measured result numbers from `docs/testing_evidence.md`, with the
      sample size and synthetic-data caveat.
- [ ] Do not claim real-world OCR accuracy; OCR results come from four
      synthetic images tested with Tesseract 5.5.6.
- [ ] Say the results are from synthetic development packets, not real
      applicants or held-out evaluation.
- [ ] You may mention the Delete session button and the 15-minute idle expiry;
      both are in the tested build.
- [ ] Test the app link and repo link while logged out.
- [ ] Check the LinkedIn profile/company page and Instagram account are public.
- [ ] Confirm the repo is public and has a Kepler-created pull request with your
      teammate.
- [ ] The included demo video is silent WebM; convert to MP4 if the platform
      needs it, or record a new vertical reel following the table above.
