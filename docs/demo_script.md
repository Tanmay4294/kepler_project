# FormGuard 60-second demo script

Total time: 60 seconds. Use a fresh browser window or incognito window.
Use only fictional SPECIMEN files from `samples/packets/pack_01_clean/`.
Have `marksheet.pdf` and `income.pdf` ready in the file picker.

Before recording:
- Set `frontend/.env.local` to mock mode (`VITE_USE_MOCK=1`) or connect the real backend.
- Check that the report shows the father name mismatch (R8).
- Run `python eval/score.py samples/packets results` once the backend results exist and write down the real numbers. Do not quote numbers you did not measure.
- The "Delete session" button and the 15-minute idle expiry are built. It is safe to show Delete session at the end. Do not wait 15 minutes on camera for expiry; just say it exists.
- Record a fallback video.

| Time | What you show | What you say |
|---|---|---|
| 0-8s | Welcome screen | "One mismatched name can cost a scholarship application. FormGuard checks your packet before you submit." |
| 8-20s | Click **Try demo** (demo answers are loaded), then pick `marksheet.pdf` and `income.pdf` from `samples/packets/pack_01_clean/`. Show the Upload screen with both slots marked Added. | "The student adds their Class XII marksheet and family income certificate. The demo uses fictional SPECIMEN documents." |
| 20-40s | Click **Continue to confirm values**. Click the Father's name field so the highlight sits on the marksheet. Confirm the fields and click **Run check**. On the Report, open the R8 finding. In Evidence, show the two compared values, the highlighted box on the marksheet, the "What to do" step and the official source link (Official FAQ, Q15(a)). | "FormGuard compares the name the student typed with the name read from the marksheet. The rule number, the exact place on the document and the next step are all on one screen." |
| 40-50s | Click **Correct a value**, show the Confirm screen, then run the check again and return to the report. If the real backend clears the warning after the fix, show that. If you are in mock mode, say so honestly: the mock returns a fixed result, so the R8 row stays. Then show what the screen really does. | "When the student corrects a value and confirms it, the old results are marked out of date and the check can run again." Do not claim a warning cleared if it did not clear on screen. |
| 50-60s | Click **Delete session** in the header. Welcome shows "Session deleted. Nothing was kept." Show the privacy card and disclaimer. Show the measured numbers only if you ran the scorer. | "You can delete the session at any time, and it expires after 15 minutes of no activity. Nothing is kept. Documents are read on our own server and are not sent to an AI service. FormGuard is not an official verification; the institute and state decide. [Read the measured result from `eval/score.py`, with the sample size.]" |

## Honest fallback lines

- If the backend is not connected: "This recording runs on mock responses, so the extracted values and result are fixtures."
- If the rerun does not clear the finding: "In this build the mock result is fixed. The correction and rerun flow is wired; the live rule engine will decide the new result."
- If the measured results are not ready: "We have not yet measured the rule engine on the held-out packets, so we are not quoting accuracy numbers."
- Never say "guaranteed approval", "100% valid", "official verification", or an accuracy number that was not measured.

## Demo path in the current mock build

1. Welcome -> **Try demo** (loads fictional answers for ASHA SPECIMEN KUMARI) -> Upload.
2. Upload `samples/packets/pack_01_clean/marksheet.pdf` and `income.pdf`.
3. **Continue to confirm values** -> Confirm (two fields; Annual income needs review).
4. **Confirm all clear fields**, then **Confirm Annual income (Rs)** -> **Run check** -> Report.
5. Open finding **R8 Father's name differs from the marksheet** -> Evidence.
6. **Correct a value** -> Confirm -> edit/confirm -> **Run check** -> back to Report.
7. **Delete session** in the header -> Welcome shows "Session deleted. Nothing was kept."
