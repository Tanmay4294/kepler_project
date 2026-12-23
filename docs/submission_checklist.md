# FormGuard submission checklist

Status as of **23 December 2026**. Update it only when an item is actually
done. Do not mark usability, deployment or posting items done without doing
them.

## Kepler First Orbit requirements (checked 2026-12-23)

Official page: <https://kepler.aichargelabs.com/hackathon/> · Unstop listing:
<https://unstop.com/hackathons/first-orbit-build-using-kepler-ai-charge-labs-1856637>

- **Judging:** usefulness, execution and clarity.
- **Entry:** public GitHub repository, a LinkedIn post and an Instagram reel
  sharing the project summary.
- **Registration deadline:** 29 December 2026, 11:59 pm IST (Unstop listing).
  Do not wait for the last day; submit earlier.
- **Format:** online; teams of 1–4; one project submission per registered
  participant; bring your own model; free entry.
- The official page loads some dates dynamically; recheck the Unstop listing
  and the official page before submitting.

## Deliverables

| Item | Status | Where / notes |
| --- | --- | --- |
| Working app (real frontend + backend + R1–R11) | Done locally | Real mode tested on `127.0.0.1:5173` + `127.0.0.1:8000`. Not publicly deployed. |
| Backend regression tests | Done | 110 passed, 0 skipped (includes 3 real Tesseract 5.5.6 OCR integration tests). `docs/testing_evidence.md`. |
| Frontend tests, lint, build | Done | 12 passed, lint 0 errors, build OK. |
| Development packet run | Done | 10/10 packets, 0 contract problems, 12/12 planted expectations matched, 0/3 clean false warnings (with real OCR on the image packets). |
| Held-out evaluation | Not run / not inspected | Historical held-out set is not present in this repo and must stay untouched. Report only measured numbers. |
| Real-API browser acceptance | Done | 13 checks passed in headless Chrome against real backend, including Meera correction, stale invalidation, delete → 404 and OCR-unavailable path (run before Tesseract was installed). |
| Screenshots | Done | `docs/assets/screenshots/` from real API + fictional SPECIMEN data. Embedded in README and deck. |
| Presentation | Done | `docs/presentation/FormGuard_First_Orbit.pptx`, 12 slides with speaker notes. Rebuild: `python tools/build_presentation.py`. |
| Architecture diagram | Done | `docs/assets/architecture.svg` and `.png`; embedded in README and deck. |
| Updated README | Done | Root `README.md` reflects the implemented rule engine, real-mode flow, measured results, limitations and links. |
| Abstract + innovation statement + project summary | Done | `docs/project_summary.md`. Summary is 976 characters (allowed 50–1200). |
| R1–R11 technical explanation | Done | `docs/rule_engine_overview.md`. |
| Sources + AY 2026–27 schedule + 30 vs 31 Jan note | Done | `docs/scholarship_sources.md`; rulepack schedule revision `nsp-2026-12-23`. |
| API documentation | Done | `docs/api_contract.md` includes check, selections, document reviews, headers, errors, limits. |
| Demo script (3–5 min live) | Done | `docs/demo_script.md` uses real backend and Meera Sen scenario. |
| Demo video | Done (silent WebM) | `docs/assets/demo/formguard-meera-demo.webm`, 47 s screen recording of the real flow. Not voiced; convert to MP4 or re-record vertical if needed for the post. |
| Usability test (5 people) | **Not done** | Template in `eval/usability_record.md`. Must be filled from real tests; do not invent results. |
| Public GitHub repository | Check | `https://github.com/Tanmay4294/kepler_project`. Confirm it is public and contains this branch's work after review/merge/push. |
| Kepler-created pull request | Check with teammate | No push/merge/PR created in this session. Confirm at least one Kepler-created PR exists. |
| LinkedIn post | Draft ready; posting pending | `docs/submission_posts.md`. Replace placeholders and test links logged out. |
| Instagram reel | Script ready; recording/posting pending | `docs/submission_posts.md`. Use only SPECIMEN data. |
| Public deployment | **Not done** | Complete a security/privacy review before hosting. Not required for the repo, but needed if you share a live [APP_URL]. |
| OCR recognition verification | Done | Tesseract 5.5.6 (`eng`, `osd`) installed per user; 3/3 OCR integration tests pass; 4 synthetic image packets re-measured: 3 blurry → R7 `needs_attention` (unreadable), 1 clear rotated → R7 `passed`. Not a real-world accuracy claim. |

## Gaps that affect the submission

1. **OCR evidence is synthetic.** Tesseract 5.5.6 is installed and measured on
   synthetic English images. Do not claim real-world OCR accuracy; real scans,
   photos, handwriting and other languages were not tested.
2. **Held-out evaluation not run.** The 10 packets are the synthetic development
   set. Report the measured development result with its sample size and caveat.
3. **Usability sessions not run.** Leave `eval/usability_record.md` blank or
   complete it with real participants only.
4. **No public deployment.** Share a repo link or deploy after a security and
   privacy review. Do not expose real applicant documents.
5. **Demo video is silent WebM.** It is a real screen recording, not voiced. For
   LinkedIn/Instagram, convert to MP4 or re-record a vertical reel from the
   script.
6. **Manual-review policies.** R3 and EWS/disability conditional checks remain
   manual until current AY 2026–27 mappings are confirmed. No official source
   for 30 January 2027 was found; the sourced L2 date is 31 January 2027 (a
   Sunday) and stays a manual reminder.

## Before submitting

- [x] Connect the real backend and verify complete questionnaire → upload →
      review → report → evidence → correction → rerun → delete in a clean browser.
- [x] Run backend and frontend regression checks; record measured numbers.
- [x] Record the Meera Sen real-backend flow and store the clip.
- [x] Write the presentation, architecture diagram, README, abstract/innovation,
      R1–R11 explanation, sources/schedule note and API contract.
- [x] Install Tesseract 5.5.6 per user (`eng`, `osd`), set `TESSERACT_CMD`,
      rerun the 3 OCR tests and the image packets; update
      `docs/testing_evidence.md` only with new measured results.
- [ ] Run 5 real usability sessions and fill `eval/usability_record.md`.
- [x] Review the branch diff, commit, and push to `origin/main` with owner
      approval. Git history was preserved (fast-forward).
- [ ] Confirm the GitHub repository is public and contains a Kepler-created pull
      request (if required by the organiser).
- [ ] Replace every placeholder in `docs/submission_posts.md`; test links while
      logged out.
- [ ] Publish the LinkedIn post and Instagram reel with the project summary
      (976 characters; run `python tools/check_summary.py`).
- [ ] Check the project summary is between 50 and 1200 characters.
- [ ] Submit before **29 December 2026, 11:59 pm IST**; do not use the final
      hours as the plan.
