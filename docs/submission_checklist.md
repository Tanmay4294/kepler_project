# FormGuard submission checklist

Status as of this build. Update it as each item is completed.

## Deliverables

| Item | Status | Where / notes |
|---|---|---|
| Working app | Partial | Frontend runs locally in mock mode (`frontend/`, React + Vite). Real backend integration and public deployment are pending. |
| Screenshots | Done | `docs/screenshots/`: Welcome, Questions, Upload, Confirm with highlight, Report, Evidence, mobile Report (375 px). Re-captured after the reliability work. All use fictional SPECIMEN data in mock mode. |
| README visuals | Done | Embedded in `README.md` under "Screenshots". |
| Setup guide and architecture | Done | `README.md`. |
| Rule sources | Drafted | R1-R11 table with sources in `README.md`; rulebook YAML and engine are owned by the teammate. |
| 30 sample packets | Done | `samples/packets/` (10 development, 20 held-out; 10 clean, 15 single issue, 5 multi issue). Rebuild with `python tools/samples.py`. |
| Scorer | Done | `eval/score.py`. Tested on temporary results only; real results are pending. |
| Measured evaluation results | Pending | Run the teammate's evaluation script to write `results/<packet id>.json`, then `python eval/score.py samples/packets results`. Fill real numbers in README and posts. |
| Usability test (5 people) | Pending | Template in `eval/usability_record.md`. Must be filled from real tests. Task 4 (Delete session) can now run. |
| Delete session button | Done | Header button on every screen while a session is open. Calls `DELETE /sessions/{id}` (or the mock) and clears local state. |
| 15-minute idle expiry | Done | `useIdleExpiry(15, ...)` in `src/lib/idle.js`. Timer resets on clicks, keys and scrolling. Shows a "Nothing was kept" message on Welcome. |
| 404 expired-session recovery | Done | Questions, Upload, Confirm and Report handle a 404 by clearing state and returning to Welcome with "Your session expired. Nothing was kept. Start again." |
| 60-second demo video | Script ready, recording pending | Script in `docs/demo_script.md`. Record and keep a fallback copy. |
| Public GitHub repository | Check | `https://github.com/Tanmay4294/kepler_project`. Confirm it is public. |
| Kepler-created pull request | Check with teammate | No pull request exists in the local clone yet (only the initial commit). Confirm at least one PR is created by Kepler. |
| LinkedIn post | Draft ready, posting pending | Draft in `docs/submission_posts.md`. Replace placeholders and test links logged out. |
| Instagram reel | Script ready, recording and posting pending | Script in `docs/submission_posts.md`. Replace placeholders and test links logged out. |
| Project summary (50-1200 characters) | Draft ready | In `README.md` under "Project summary". Check the character count before submitting. |
| Claim check | Must do | Every claim must match what was measured and what exists in the build. |

## Gaps that affect the submission

1. **Backend not connected.** The frontend is in mock mode: `getFields` returns two
   fixture fields and `check` always returns the same R8 finding. Corrections do
   not change the mock finding. Do not record a "warning clears" demo on mock.
2. **Progress on refresh is not saved.** A browser reload loses the session and
   returns to Welcome.
3. **No report PDF export.** Not built.
4. **No public deployment yet.** The app is tested on `http://127.0.0.1:5173`.
5. **Rules and OCR are the teammate's backend.** The rule table in README is
   the agreed plan; verify every rule against the official guidelines and FAQ
   before submission.

## Before submitting

- [ ] Connect the real backend and run one full workflow in a clean browser.
- [ ] Run the evaluation on all 30 packets and record real numbers, including misses and false alarms.
- [ ] Run 5 usability tests and fill `eval/usability_record.md` with real results.
- [ ] Re-check the idle expiry and 404 paths against the real backend.
- [ ] Record the 60-second demo with only claims that are true on screen.
- [ ] Replace all placeholders in `docs/submission_posts.md`.
- [ ] Publish the app and the repo; test every link in an incognito window.
- [ ] Confirm at least one Kepler-created pull request on the repo.
- [ ] Check the project summary is between 50 and 1200 characters.
- [ ] Submit before 28 December; 29 December is the emergency buffer only.
