"""Build the FormGuard First Orbit presentation from real screenshots.

Run from the repository root: python tools/build_presentation.py
Needs: pip install python-pptx pillow
Output: docs/presentation/FormGuard_First_Orbit.pptx
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "docs/assets"
OUT = ROOT / "docs/presentation/FormGuard_First_Orbit.pptx"

NAVY = RGBColor(0x14, 0x28, 0x3A)
TEAL = RGBColor(0x0A, 0x62, 0x5A)
TEAL_DARK = RGBColor(0x08, 0x4C, 0x46)
MINT = RGBColor(0xE7, 0xF2, 0xEE)
BG = RGBColor(0xF4, 0xF7, 0xF5)
TEXT = RGBColor(0x22, 0x34, 0x42)
MUTED = RGBColor(0x52, 0x61, 0x6D)
LINE = RGBColor(0xD4, 0xDF, 0xDB)
AMBER = RGBColor(0x80, 0x50, 0x13)
AMBER_BG = RGBColor(0xF9, 0xEF, 0xDE)
RED = RGBColor(0x96, 0x2F, 0x30)
RED_BG = RGBColor(0xFB, 0xEC, 0xEC)
GREEN = RGBColor(0x17, 0x61, 0x3E)
GREEN_BG = RGBColor(0xE8, 0xF3, 0xEB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

TITLE_FONT = "Georgia"
BODY_FONT = "Segoe UI"
SLIDES = 12
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
TMP = Path(tempfile.mkdtemp(prefix="fg-pptx-"))


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def add_rect(slide, x, y, w, h, fill, line=None, radius=True, line_width=1):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
    shape.shadow.inherit = False
    if radius:
        try:
            shape.adjustments[0] = 0.08
        except Exception:  # noqa: BLE001
            pass
    return shape


def add_text(slide, x, y, w, h, text, size=16, color=TEXT, bold=False, font=BODY_FONT,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0, italic=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.02)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    lines = text.split("\n")
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = spacing
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.name = font
        run.font.color.rgb = color
    return box


def add_bullets(slide, x, y, w, h, items, size=15, color=TEXT, spacing=1.12, gap=8):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0.02)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.line_spacing = spacing
        paragraph.space_after = Pt(gap)
        if isinstance(item, tuple):
            lead, rest = item
            run = paragraph.add_run()
            run.text = "•  "
            run.font.size = Pt(size)
            run.font.name = BODY_FONT
            run.font.color.rgb = TEAL
            run.font.bold = True
            run = paragraph.add_run()
            run.text = lead
            run.font.size = Pt(size)
            run.font.name = BODY_FONT
            run.font.color.rgb = color
            run.font.bold = True
            run = paragraph.add_run()
            run.text = rest
            run.font.size = Pt(size)
            run.font.name = BODY_FONT
            run.font.color.rgb = color
        else:
            run = paragraph.add_run()
            run.text = f"•  {item}"
            run.font.size = Pt(size)
            run.font.name = BODY_FONT
            run.font.color.rgb = color
    return box


def add_picture_cover(slide, path: Path, x, y, w, h, focus="top"):
    """Crop an image to the target aspect ratio (without distortion) and place it."""
    target = w / h
    with Image.open(path) as image:
        width, height = image.size
        current = width / height
        if current > target:
            new_w = int(height * target)
            left = (width - new_w) // 2
            box = (left, 0, left + new_w, height)
        else:
            new_h = int(width / target)
            top = 0 if focus == "top" else max(0, (height - new_h) // 2)
            box = (0, top, width, top + new_h)
        cropped = image.convert("RGB").crop(box)
        temp = TMP / f"{path.stem}-{x}-{y}.jpg"
        cropped.save(temp, quality=92)
    return slide.shapes.add_picture(str(temp), Inches(x), Inches(y), Inches(w), Inches(h))


def new_slide(title: str, eyebrow: str | None = None, number: int | None = None):
    slide = prs.slides.add_slide(BLANK)
    add_rect(slide, 0, 0, 13.333, 7.5, BG, radius=False)
    add_rect(slide, 0, 0, 13.333, 0.09, TEAL, radius=False)
    if eyebrow:
        add_text(slide, 0.62, 0.34, 9.0, 0.3, eyebrow.upper(), size=10.5, color=TEAL, bold=True)
        add_text(slide, 0.62, 0.62, 12.1, 0.7, title, size=27, color=NAVY, bold=True, font=TITLE_FONT)
    else:
        add_text(slide, 0.62, 0.55, 12.1, 0.8, title, size=28, color=NAVY, bold=True, font=TITLE_FONT)
    # footer
    add_rect(slide, 0.62, 7.03, 12.1, 0.012, LINE, radius=False)
    add_text(slide, 0.62, 7.1, 9.4, 0.26,
             "FormGuard · First Orbit — Build using Kepler · synthetic SPECIMEN demo data only · not an official verification",
             size=8.5, color=MUTED)
    if number is not None:
        add_text(slide, 11.9, 7.1, 0.82, 0.26, f"{number} / {SLIDES}", size=8.5, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def card(slide, x, y, w, h, title, body, accent=TEAL, fill=WHITE, title_size=14.5, body_size=12.5):
    add_rect(slide, x, y, w, h, fill, line=LINE)
    add_rect(slide, x, y, 0.07, h, accent, radius=False)
    add_text(slide, x + 0.22, y + 0.14, w - 0.36, 0.34, title, size=title_size, color=NAVY, bold=True)
    add_text(slide, x + 0.22, y + 0.52, w - 0.36, h - 0.62, body, size=body_size, color=MUTED, spacing=1.05)


def stat(slide, x, y, w, h, value, label, color=TEAL, fill=MINT):
    add_rect(slide, x, y, w, h, fill, line=LINE)
    add_text(slide, x + 0.15, y + 0.12, w - 0.3, 0.55, value, size=26, color=color, bold=True, font=TITLE_FONT)
    add_text(slide, x + 0.15, y + 0.72, w - 0.3, h - 0.78, label, size=11.5, color=MUTED, spacing=1.0)


# ---------- 1. Title ----------
slide = prs.slides.add_slide(BLANK)
add_rect(slide, 0, 0, 13.333, 7.5, NAVY, radius=False)
add_rect(slide, 0, 0, 0.16, 7.5, TEAL, radius=False)
add_rect(slide, 0.85, 1.0, 0.52, 0.52, TEAL, line=None)
add_text(slide, 0.85, 1.0, 0.52, 0.52, "✓", size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(slide, 0.85, 1.8, 8.6, 0.4, "FIRST ORBIT — BUILD USING KEPLER · 2026", size=12, color=RGBColor(0x9F, 0xD3, 0xC7), bold=True)
add_text(slide, 0.85, 2.25, 11.4, 1.9, "FormGuard", size=66, color=WHITE, bold=True, font=TITLE_FONT)
add_text(slide, 0.85, 3.58, 10.6, 0.9, "Check the scholarship packet before you submit.", size=30, color=WHITE, font=TITLE_FONT)
add_text(slide, 0.85, 4.65, 8.9, 1.0,
         "A local pre-submission checker for fresh PM-USP CSSS applications, AY 2026–27.\n"
         "Questionnaire → document review → R1–R11 findings → evidence and correction.",
         size=16, color=RGBColor(0xD7, 0xE4, 0xE8), spacing=1.2)
add_rect(slide, 0.85, 5.95, 4.7, 0.5, TEAL, line=None)
add_text(slide, 0.85, 5.95, 4.7, 0.5, "Not an official verification. The institute and state decide.",
         size=11.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(slide, 6.2, 6.05, 6.5, 0.4, "Fictional SPECIMEN data only · local build · December 2026",
         size=12, color=RGBColor(0x9F, 0xB9, 0xC4), align=PP_ALIGN.RIGHT)
notes(slide, "FormGuard is a pre-submission checker for fresh PM-USP CSSS applications for AY 2026-27. "
             "It does not approve or reject anyone. It helps a student find avoidable mismatches and missing documents before they submit. "
             "All demo data is fictional SPECIMEN data.")

# ---------- 2. Problem ----------
slide = new_slide("One mismatch can stop a scholarship application.", "The problem", 2)
add_text(slide, 0.62, 1.5, 6.0, 0.7, "Applying for CSSS means matching a long rule set against many small details.",
         size=17, color=MUTED)
card(slide, 0.62, 2.35, 3.88, 1.75, "Small mismatches are costly",
     "A spelling difference, a roll number with a separator change, or a wrong date of birth can stall an application.",
     accent=RED)
card(slide, 4.74, 2.35, 3.88, 1.75, "Rules are spread out",
     "Scheme guidelines, an older FAQ, and current NSP notices each cover part of the picture. Dates change every cycle.",
     accent=AMBER)
card(slide, 8.86, 2.35, 3.88, 1.75, "Students cannot see the evidence",
     "A generic error message does not show where a value came from or what to fix first.",
     accent=TEAL)
add_rect(slide, 0.62, 4.5, 12.12, 2.1, WHITE, line=LINE)
add_text(slide, 0.9, 4.7, 11.6, 0.4, "What FormGuard does about it", size=16, color=NAVY, bold=True)
add_bullets(slide, 0.9, 5.15, 11.5, 1.3, [
    ("Shows the place: ", "the original extracted value is highlighted on the page it came from."),
    ("Shows the rule: ", "R1–R11 findings cite stable source IDs with document year and locator."),
    ("Stays honest: ", "uncertain policies and external checks become manual review, not a guessed pass or fail."),
], size=13.5)
notes(slide, "We are not claiming official eligibility. The problem is narrower and real: an applicant can make an avoidable data mistake, "
             "or not know which official rule applies. FormGuard gives a local checklist with the rule, the place on the document, and the next step.")

# ---------- 3. What it does ----------
slide = new_slide("From answers to an evidence-backed report.", "The product", 3)
steps = [
    ("1", "Questionnaire", "5 short sections:\nscope, timing, family support, application identity, Aadhaar/OTR details."),
    ("2", "Documents", "Upload marksheet and income certificate; conditional category/disability slots."),
    ("3", "Review", "Compare extracted values with the page. Confirm, correct with attestation, or enter missing values."),
    ("4", "Check", "POST /check runs R1–R11 on one consistent snapshot. Five canonical statuses."),
    ("5", "Evidence & fix", "Open a finding, see the highlighted source, correct the value, rerun when stale."),
]
for index, (number, title, body) in enumerate(steps):
    x = 0.62 + index * 2.47
    add_rect(slide, x, 1.75, 2.27, 0.42, TEAL, line=None)
    add_text(slide, x, 1.75, 2.27, 0.42, f"STEP {number}", size=11, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    card(slide, x, 2.18, 2.27, 2.5, title, body, title_size=14, body_size=11.8)
add_rect(slide, 0.62, 5.0, 12.12, 1.55, MINT, line=None)
add_text(slide, 0.88, 5.15, 11.6, 0.35, "Five canonical statuses — counts always include all five", size=14.5, color=NAVY, bold=True)
badges = [
    ("Needs attention", RED, RED_BG), ("Manual review", AMBER, AMBER_BG),
    ("Missing information", AMBER, AMBER_BG), ("Passed", GREEN, GREEN_BG), ("Not applicable", MUTED, WHITE),
]
for index, (label, color, fill) in enumerate(badges):
    bx = 0.88 + index * 2.35
    add_rect(slide, bx, 5.64, 2.15, 0.52, fill, line=LINE)
    add_text(slide, bx, 5.64, 2.15, 0.52, label, size=11.5, color=color, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(slide, 0.62, 6.68, 9.0, 0.3, "A missing input is a finding inside a successful report, not an error page.",
         size=11.5, color=MUTED, italic=True)
notes(slide, "The journey is linear. The applicant answers questions, uploads documents, confirms what the extractor read, and runs the check. "
             "Findings can point back to evidence on the page. Correction requires an attestation when it changes a document-backed value. "
             "If anything changes after a check, the report is marked stale until it is rerun.")

# ---------- 4. Meera scenario ----------
slide = new_slide("Demo scenario: the form says Meera, the marksheet says Mira.", "Real backend walkthrough", 4)
add_picture_cover(slide, ASSETS / "screenshots/06-evidence-mismatch.png", 0.62, 1.55, 6.0, 4.55)
add_picture_cover(slide, ASSETS / "screenshots/08-report-after-correction.png", 6.78, 1.55, 5.96, 2.6, focus="top")
add_rect(slide, 6.78, 4.3, 5.96, 1.8, WHITE, line=LINE)
add_bullets(slide, 6.96, 4.42, 5.62, 1.6, [
    ("Before: ", "R8 student name = needs_attention. Counts: 10 passed, 1 needs attention, 8 manual, 0 missing, 2 N/A."),
    ("Evidence: ", "highlight sits on “Name: Mira Sen”; source FAQ Q15(a), AY 2025–26, labelled prior-cycle guidance."),
    ("After attested correction: ", "0 needs attention, 11 passed. The original “Mira Sen” stays labelled in the evidence."),
], size=10.8, gap=3, spacing=1.0)
add_text(slide, 0.62, 6.25, 6.0, 0.4, "Left: mismatch evidence. Right: refreshed report after correction.", size=11.5, color=MUTED, italic=True)
notes(slide, "This is the Meera Sen scenario, run through the real FastAPI backend with fictional PDFs. "
             "The application says Meera Sen. The marksheet prints Mira Sen. R8 flags the student name. "
             "The evidence screen shows the two values and highlights the original text on the marksheet. "
             "The applicant enters a correction and ticks the attestation. The old report becomes stale. "
             "After rerunning, R8 passes and the original value is still shown as the original extracted value.")

# ---------- 5. Demo script map ----------
slide = new_slide("Live demo in four minutes.", "Demo flow", 5)
timeline = [
    ("0:00–0:30", "Welcome and problem", "Show the real-mode app and the one-line pitch."),
    ("0:30–1:15", "Questionnaire", "Enter Meera Sen's fictional answers across five sections."),
    ("1:15–1:50", "Upload and review", "Upload the two SPECIMEN PDFs; confirm extracted fields; point out Mira Sen."),
    ("1:50–2:30", "Run check and open evidence", "Show counts and open R8; highlight on the page; official source and label."),
    ("2:30–3:20", "Correct and rerun", "Save attested correction, show stale banner, rerun, show cleared R8."),
    ("3:20–4:00", "Privacy, delete, limits", "Delete session → 404; what is manual; OCR note; close."),
]
for index, (time, title, detail) in enumerate(timeline):
    y = 1.55 + index * 0.82
    add_rect(slide, 0.62, y, 1.5, 0.62, TEAL, line=None)
    add_text(slide, 0.62, y, 1.5, 0.62, time, size=11.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_rect(slide, 2.12, y, 7.55, 0.62, WHITE, line=LINE)
    add_text(slide, 2.3, y + 0.05, 7.2, 0.26, title, size=12.5, color=NAVY, bold=True)
    add_text(slide, 2.3, y + 0.31, 7.2, 0.26, detail, size=10.5, color=MUTED)
add_rect(slide, 9.95, 1.55, 2.79, 4.72, MINT, line=None)
add_text(slide, 10.15, 1.75, 2.4, 0.4, "Files for the demo", size=14, color=NAVY, bold=True)
add_bullets(slide, 10.15, 2.2, 2.45, 3.9, [
    "samples/meera_sen/marksheet.pdf",
    "samples/meera_sen/income.pdf",
    "Silent recording: docs/assets/demo/formguard-meera-demo.webm (47 s)",
    "Full talk track: docs/demo_script.md",
], size=10.5, gap=8, spacing=1.0)
notes(slide, "Use the four-minute live script. The included WebM is a real, silent screen recording of the same flow. "
             "Do not wait 15 minutes for idle expiry on stage; explain it. "
             "The question about the 31 January 2027 L2 date is in the rule overview: the official NSP row shows 31 January, a Sunday; no official source for 30 January was found, and the date is displayed as a manual reminder.")

# ---------- 6. Architecture ----------
slide = new_slide("Local-first architecture with a pure rule engine.", "Architecture", 6)
add_picture_cover(slide, ASSETS / "architecture.png", 0.62, 1.5, 12.12, 5.35)
notes(slide, "The React frontend talks to FastAPI with a per-session Bearer token. The backend stores sessions and documents locally in SQLite and a local uploads directory. "
             "POST /check takes one consistent snapshot with input_revision, pins the rulepack, and runs pure Python evaluation. "
             "No report payload is written to the database. No applicant document leaves the server, and no external AI service is used.")

# ---------- 7. R1-R11 ----------
slide = new_slide("The R1–R11 rule engine.", "Rule coverage", 7)
rows = [
    ("R1", "Board percentile (class XII, stream, board)", "Manual review — official board list required"),
    ("R2", "Regular degree course", "Pass if declared regular; attention / missing otherwise"),
    ("R3", "Gap year and fresh pathway", "Manual review — AY 2026–27 mapping not confirmed"),
    ("R4", "Family income limit INR 4,50,000", "Exact decimal compare; disagreement or excess → attention"),
    ("R5", "Other scholarship / fee benefit", "Covered benefit → attention; applied only → pass; unsure → manual"),
    ("R6", "Institute recognition and AISHE", "Manual review — external check"),
    ("R7", "Document readiness", "Marksheet + income; conditional category / disability"),
    ("R8", "Application vs marksheet", "Student name, father's name, roll number"),
    ("R9", "Aadhaar / OTR declarations", "Two name pairs + DOB against reviewed marksheet date"),
    ("R10", "Aadhaar seeding for DBT", "Manual review — check NPCI BASE / bank"),
    ("R11", "Submission and verification dates", "4 manual reminders with dated official sources"),
]
table = slide.shapes.add_table(len(rows) + 1, 3, Inches(0.62), Inches(1.5), Inches(12.12), Inches(4.8)).table
table.columns[0].width = Inches(0.72)
table.columns[1].width = Inches(4.25)
table.columns[2].width = Inches(7.15)
for col, heading in enumerate(("Rule", "What FormGuard checks", "How the result is reached")):
    cell = table.cell(0, col)
    cell.fill.solid()
    cell.fill.fore_color.rgb = NAVY
    cell.text = heading
    for paragraph in cell.text_frame.paragraphs:
        for run in paragraph.runs:
            run.font.size = Pt(11.5)
            run.font.bold = True
            run.font.color.rgb = WHITE
            run.font.name = BODY_FONT
for row_index, (rule, check, outcome) in enumerate(rows, start=1):
    fill = WHITE if row_index % 2 else RGBColor(0xEE, 0xF4, 0xF2)
    for col, value in enumerate((rule, check, outcome)):
        cell = table.cell(row_index, col)
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
        cell.text = value
        cell.margin_top = Inches(0.035)
        cell.margin_bottom = Inches(0.035)
        for paragraph in cell.text_frame.paragraphs:
            for run in paragraph.runs:
                run.font.size = Pt(10.5)
                run.font.name = BODY_FONT
                run.font.color.rgb = TEAL if col == 0 else TEXT
                run.font.bold = col == 0
add_text(slide, 0.62, 6.45, 12.1, 0.4,
         "Sources: Guidelines G §4/§6/§8; FAQ F Q1/Q10(a)/Q15/Q19/Q24/Q28/Q29 (AY 2025–26); NSP AY 2026–27 notices; AISHE; BASE. "
         "Uncertain policies stay conservative.",
         size=9.8, color=MUTED, italic=True)
notes(slide, "Every rule is deterministic and documented. R1, R6 and R10 are always manual because they depend on external lists or systems. "
             "R3 stays manual because the current-year cohort and exception policy is not confirmed. R4 uses Decimal, not floats, and accepts up to two fractional digits. "
             "R5 separates applying from receiving. R8 compares names with case and whitespace normalization only, and rolls exactly. "
             "R9 has three subchecks. R11 uses the configured NSP dates and never asserts that the portal is open.")

# ---------- 8. Trust ----------
slide = new_slide("Designed to show its evidence — and its limits.", "Trust and provenance", 8)
card(slide, 0.62, 1.6, 3.88, 2.3, "Evidence with provenance",
     "Findings carry structured evidence: questionnaire values, confirmed or corrected candidates with page geometry, document status, or an official deadline.\n"
     "Manual entries never get a highlight.", accent=TEAL)
card(slide, 4.74, 1.6, 3.88, 2.3, "Conservative decisions",
     "Name comparison ignores case and extra spaces only. No fuzzy match, initials expansion or accent folding can pass.\n"
     "Unattested corrections cannot support a document-backed pass.", accent=AMBER)
card(slide, 8.86, 1.6, 3.88, 2.3, "Honest sources",
     "Every source has issuer, URL, locator, document year, basis and checked date.\n"
     "Prior-cycle FAQ guidance is labelled AY 2025–26 and never settles an unknown current-cycle policy.", accent=NAVY)
add_rect(slide, 0.62, 4.15, 12.12, 2.4, WHITE, line=LINE)
add_text(slide, 0.9, 4.32, 11.5, 0.35, "Freshness, concurrency and failure behaviour", size=15, color=NAVY, bold=True)
add_bullets(slide, 0.9, 4.75, 5.6, 1.7, [
    "Each real mutation bumps input_revision.",
    "Check pins one snapshot; a race returns 409 verification_inputs_changed.",
    "Reports carry valid_until (next deadline boundary or session expiry).",
], size=12, gap=7, spacing=1.05)
add_bullets(slide, 6.75, 4.75, 5.7, 1.7, [
    "No rulepack loaded → 503 rulepack_unavailable, never mock findings.",
    "Frontend marks results stale on mutation, focus/revision change or valid_until.",
    "Reports and findings are generated on demand and never persisted.",
], size=12, gap=7, spacing=1.05)
notes(slide, "This slide is the core engineering argument. A finding is only as good as its evidence and its policy basis. "
             "Each value is traceable to a document candidate or to the questionnaire. Corrections need a candidate link and an attestation to count. "
             "The backend checks the session revision again after evaluation so a concurrent change cannot produce a mixed report.")

# ---------- 9. Verification evidence ----------
slide = new_slide("What was measured on 23 December 2026.", "Verification evidence", 9)
stat(slide, 0.62, 1.6, 2.92, 1.55, "110", "backend tests passed, including 3 real Tesseract 5.5.6 OCR tests; 0 skipped", color=TEAL, fill=MINT)
stat(slide, 3.72, 1.6, 2.92, 1.55, "12", "frontend contract tests passed; lint 0 errors; production build OK", color=TEAL, fill=MINT)
stat(slide, 6.82, 1.6, 2.92, 1.55, "12 / 12", "planted issues matched on 10 development packets (100%); 0 of 3 clean packets raised a false needs-attention warning", color=GREEN, fill=GREEN_BG)
stat(slide, 9.92, 1.6, 2.82, 1.55, "13", "real-API browser acceptance steps passed with headless Chrome", color=GREEN, fill=GREEN_BG)
add_rect(slide, 0.62, 3.4, 7.5, 3.15, WHITE, line=LINE)
add_text(slide, 0.88, 3.56, 7.0, 0.35, "Browser acceptance covered the real path", size=14.5, color=NAVY, bold=True)
add_bullets(slide, 0.88, 3.98, 7.0, 2.45, [
    "Manual 5-section questionnaire to real backend; wrapped answers, ISO DOBs, benefit stage.",
    "Meera Sen PDFs uploaded; extracted values reviewed against real page previews.",
    "First check: 1 needs attention (R8 student name); evidence highlight aligned on “Mira Sen”.",
    "Attested correction saved; stale banner shown; rerun produced 0 needs attention, 11 passed.",
    "External revision bump on focus marked the report stale; rerun worked.",
    "Delete session showed the notice; API returned 404 for session and check.",
    "Tesseract 5.5.6 (eng + osd): 3/3 OCR tests passed; 3 blurry images gave R7 needs_attention, 1 clear rotated image passed.",
], size=10.8, gap=3, spacing=1.0)
add_rect(slide, 8.32, 3.4, 4.42, 3.15, AMBER_BG, line=LINE)
add_text(slide, 8.56, 3.56, 3.95, 0.35, "How to read these numbers", size=14.5, color=AMBER, bold=True)
add_bullets(slide, 8.56, 3.98, 3.95, 2.45, [
    "10 development packets only; the held-out set was not inspected.",
    "Synthetic SPECIMEN data, not real applicants.",
    "OCR is measured on synthetic images only; the browser run covered the OCR-unavailable path before Tesseract was installed.",
    "No usability sessions have been run yet; the record is a blank template.",
], size=10.8, gap=5, spacing=1.0)
notes(slide, "Report only what was measured. Backend 110 passed, including three real Tesseract 5.5.6 OCR integration tests. Frontend 12 tests, lint and build pass. "
             "The ten development packets matched all 12 planted expectations with no false needs-attention warning on the three clean packets. "
             "Image packets were measured with Tesseract 5.5.6: blurry images become R7 needs_attention and the clear rotated image passes. "
             "The browser acceptance used Chrome against the real FastAPI and Vite servers before Tesseract was installed, so it covered the OCR-unavailable path.")

# ---------- 10. Privacy ----------
slide = new_slide("Private by default, local by design.", "Privacy and controls", 10)
card(slide, 0.62, 1.6, 3.88, 2.1, "No external AI", "Documents are parsed on the local FastAPI server. No applicant values or files are sent to an AI service.", accent=TEAL)
card(slide, 4.74, 1.6, 3.88, 2.1, "Session-scoped access", "Each session has a Bearer token; only its hash is stored. Every session route and PNG preview checks the token and expiry.", accent=TEAL)
card(slide, 8.86, 1.6, 3.88, 2.1, "Deletion and expiry", "Delete session removes rows and files (204). Idle browser expiry is 15 minutes; server TTL is 24 hours by default.", accent=TEAL)
add_rect(slide, 0.62, 4.0, 12.12, 2.55, NAVY, line=None)
add_text(slide, 0.92, 4.2, 11.5, 0.4, "What the browser does when a session ends", size=16, color=WHITE, bold=True)
add_bullets(slide, 0.92, 4.7, 11.5, 1.65, [
    "Clears answers, document metadata, fields, findings, credentials and preview object URLs from memory.",
    "Shows “Nothing was kept” on Welcome for manual deletion, idle expiry or a 404 session.",
    "Does not write reports or credentials to persistent browser storage; a reload starts over.",
], size=13, color=RGBColor(0xD7, 0xE4, 0xE8), gap=8, spacing=1.08)
add_text(slide, 0.62, 6.65, 11.8, 0.3, "All screenshots and packets in this deck are fictional SPECIMEN records generated for testing.",
         size=10.5, color=MUTED, italic=True)
notes(slide, "Privacy is part of the product, not an afterthought. The session token is kept in memory and sent as a Bearer header. "
             "Deleting a session returns 204 and removes data; later access returns 404. The frontend clears in-memory state when deletion, expiry, or a 404 occurs.")

# ---------- 11. Limits ----------
slide = new_slide("What is not done yet.", "Limits and next steps", 11)
add_rect(slide, 0.62, 1.55, 5.9, 4.95, WHITE, line=LINE)
add_text(slide, 0.9, 1.72, 5.3, 0.35, "Known limits", size=15, color=NAVY, bold=True)
add_bullets(slide, 0.9, 2.15, 5.3, 4.15, [
    "Tesseract 5.5.6 is installed and tested on synthetic images. Real scans, photos, handwriting and other languages are not evaluated.",
    "No public deployment yet; tested locally on 127.0.0.1. Production security review is still required before hosting.",
    "R3 and conditional category/disability policies stay manual where AY 2026–27 guidance is unconfirmed.",
    "English only; marksheet and income extraction only.",
    "No PDF report export; no usability sessions with real participants yet.",
], size=11.8, gap=9, spacing=1.06)
add_rect(slide, 6.82, 1.55, 5.92, 4.95, MINT, line=None)
add_text(slide, 7.1, 1.72, 5.35, 0.35, "Next steps", size=15, color=TEAL_DARK, bold=True)
add_bullets(slide, 7.1, 2.15, 5.35, 4.15, [
    "Test OCR on harder synthetic images and other languages; current OCR evidence covers four synthetic English images.",
    "Run the 5-person usability study and record real timings and failures.",
    "Review a hosted deployment's security and privacy before sharing public links.",
    "Track AY 2026–27 policy updates and replace prior-cycle guidance when official mappings appear.",
    "Keep the held-out packet set untouched for an independent evaluation.",
], size=11.8, gap=10, spacing=1.06)
notes(slide, "We are explicit about what is missing. OCR was measured with Tesseract 5.5.6 on synthetic images: the integration tests pass and the image packets behave correctly. Real-world scans and handwriting remain untested. The app still behaves safely when OCR is missing: it reports OCR unavailable and asks for a manual review. Hosting needs a security review first. Usability tests must be real, so the template remains blank.")

# ---------- 12. Close ----------
slide = prs.slides.add_slide(BLANK)
add_rect(slide, 0, 0, 13.333, 7.5, NAVY, radius=False)
add_rect(slide, 0, 0, 0.16, 7.5, TEAL, radius=False)
add_text(slide, 0.85, 1.15, 11.5, 0.4, "FORMGUARD · FIRST ORBIT — BUILD USING KEPLER", size=12, color=RGBColor(0x9F, 0xD3, 0xC7), bold=True)
add_text(slide, 0.85, 1.7, 11.6, 1.4, "Find the mistake before\nthe scholarship officer does.", size=38, color=WHITE, bold=True, font=TITLE_FONT, spacing=1.02)
add_text(slide, 0.85, 3.55, 11.0, 0.6, "Questionnaire → documents → evidence → R1–R11 check → correction → report.",
         size=17, color=RGBColor(0xD7, 0xE4, 0xE8))
for index, (heading, value) in enumerate([
    ("Repository", "github.com/Tanmay4294/kepler_project"),
    ("Demo video", "docs/assets/demo/formguard-meera-demo.webm"),
    ("Docs", "README.md · docs/rule_engine_overview.md · docs/testing_evidence.md"),
]):
    x = 0.85 + index * 4.05
    add_rect(slide, x, 4.55, 3.8, 1.15, RGBColor(0x1C, 0x3A, 0x4D), line=None)
    add_text(slide, x + 0.22, 4.68, 3.4, 0.28, heading.upper(), size=9.5, color=RGBColor(0x9F, 0xD3, 0xC7), bold=True)
    add_text(slide, x + 0.22, 5.02, 3.4, 0.5, value, size=11, color=WHITE, spacing=1.0)
add_rect(slide, 0.85, 6.15, 6.1, 0.48, TEAL, line=None)
add_text(slide, 0.85, 6.15, 6.1, 0.48, "Not an official verification. The institute and state decide.",
         size=11.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(slide, 7.25, 6.22, 5.3, 0.35, "Fictional SPECIMEN demo data only", size=11, color=RGBColor(0x9F, 0xB9, 0xC4), align=PP_ALIGN.RIGHT)
notes(slide, "Close on the promise and the boundary: FormGuard helps a student find and fix avoidable packet errors before submitting. "
             "It is not an official verification and does not guarantee approval. Invite viewers to try the Meera Sen demo and read the testing evidence.")

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
shutil.rmtree(TMP, ignore_errors=True)
print(f"Wrote {OUT} ({OUT.stat().st_size} bytes, {len(prs.slides)} slides)")
