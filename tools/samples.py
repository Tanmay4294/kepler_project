"""Generate fictional SPECIMEN packets and expected results.

30 packets: 10 for development, 20 held out.
Cases: clean, father/name mismatch, missing document, unreadable (blurry)
photo, rotated clear photo, and packets with several issues.

Run from the project root: python tools/samples.py
Needs: pip install pymupdf reportlab pillow
"""
import argparse
import json
import pathlib
import shutil

import pymupdf  # PyMuPDF
from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = pathlib.Path(__file__).resolve().parent.parent / "samples/packets"

# Each student is fictional. "SPECIMEN" is part of every name on purpose.
# (name, father, roll no, date of birth, yearly income, issued on)
STUDENTS = [
    ("ASHA SPECIMEN KUMARI", "RAMESH SPECIMEN KUMAR", "SP-000123", "01-01-2006", "3,20,000", "01-06-2026"),
    ("VIKRAM SPECIMEN PATIL", "SURESH SPECIMEN PATIL", "SP-000214", "14-03-2006", "2,80,000", "12-06-2026"),
    ("MEERA SPECIMEN IYER", "KRISHNAN SPECIMEN IYER", "SP-000305", "22-07-2005", "4,10,000", "03-06-2026"),
    ("ARJUN SPECIMEN DESHMUKH", "PRAKASH SPECIMEN DESHMUKH", "SP-000416", "09-11-2006", "1,90,000", "18-06-2026"),
    ("SNEHA SPECIMEN REDDY", "NARESH SPECIMEN REDDY", "SP-000527", "27-02-2006", "4,45,000", "21-06-2026"),
    ("ROHAN SPECIMEN VERMA", "DINESH SPECIMEN VERMA", "SP-000638", "05-05-2006", "3,65,000", "25-06-2026"),
    ("KAVYA SPECIMEN MENON", "ANIL SPECIMEN MENON", "SP-000741", "16-08-2005", "2,25,000", "28-06-2026"),
    ("ISHAN SPECIMEN BOSE", "SUBIR SPECIMEN BOSE", "SP-000852", "30-10-2006", "4,30,000", "02-07-2026"),
    ("PRIYA SPECIMEN JOSHI", "MAHESH SPECIMEN JOSHI", "SP-000963", "11-12-2005", "2,75,000", "05-07-2026"),
    ("ADITYA SPECIMEN KULKARNI", "VIJAY SPECIMEN KULKARNI", "SP-001074", "19-04-2006", "1,50,000", "08-07-2026"),
]

# Packet plan: 10 development, 20 held out.
# 10 clean, 15 with one issue, 5 with several issues.
# "marksheet"/"income": "pdf", "rotated_png", "blurry_png" or None (missing).
# "category_answer" adds the answer key; "category_cert" adds the certificate PDF.
PACKETS = [
    # Development (10)
    {"id": "pack_01_clean", "split": "development", "case": "clean", "student": 1,
     "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_02_father_name_mismatch", "split": "development", "case": "father_name_mismatch", "student": 2,
     "father": "SURESH S. PATIL", "expected": {"R8": "FIX"}},
    {"id": "pack_03_missing_income", "split": "development", "case": "missing_income", "student": 3,
     "income": None, "expected": {"R7": "FIX"}},
    {"id": "pack_04_blurry_income", "split": "development", "case": "unreadable_income", "student": 4,
     "income": "blurry_png", "expected": {"R4": "CHECK"}},
    {"id": "pack_05_category_certificate", "split": "development", "case": "clean_category", "student": 5,
     "category_answer": "obc", "category_cert": "OBC-NCL", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_06_rotated_income", "split": "development", "case": "clean_rotated", "student": 6,
     "income": "rotated_png", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_07_missing_category", "split": "development", "case": "missing_category", "student": 7,
     "category_answer": "obc", "expected": {"R7": "FIX"}},
    {"id": "pack_08_blurry_marksheet", "split": "development", "case": "unreadable_marksheet", "student": 8,
     "marksheet": "blurry_png", "expected": {"R8": "CHECK"}},
    {"id": "pack_09_mismatch_missing_income", "split": "development", "case": "multiple", "student": 9,
     "father": "M. JOSHI", "income": None, "expected": {"R7": "FIX", "R8": "FIX"}},
    {"id": "pack_10_mismatch_blurry_income", "split": "development", "case": "multiple", "student": 10,
     "father": "V. KULKARNI", "income": "blurry_png", "expected": {"R4": "CHECK", "R8": "FIX"}},
]


def make_doc(path, title, rows):
    c = canvas.Canvas(str(path), pagesize=A4, invariant=True)
    w, h = A4
    c.saveState()
    c.setFillGray(0.88)
    c.setFont("Helvetica-Bold", 90)
    c.translate(w / 2, h / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, "SPECIMEN")
    c.restoreState()
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, h - 70, title)
    c.setFont("Helvetica", 12)
    for i, (k, v) in enumerate(rows):
        c.drawString(50, h - 120 - i * 28, f"{k}: {v}")
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, 40, "Fictional document for software testing. Not valid.")
    c.save()


def render_png(pdf, png, rotate=0, blur=0, dpi=90):
    doc = pymupdf.open(str(pdf))
    doc[0].get_pixmap(dpi=dpi).save(str(png))
    doc.close()
    img = Image.open(png)
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor="white")
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    img.save(png)


def marksheet(path, s, father):
    make_doc(
        path,
        "CLASS XII MARKSHEET (SPECIMEN)",
        [
            ("Name", s["name"]),
            ("Father's name", father),
            ("Roll no", s["roll"]),
            ("Date of birth", s["dob"]),
        ],
    )


def income(path, s):
    make_doc(
        path,
        "INCOME CERTIFICATE (SPECIMEN)",
        [
            ("Name", s["name"]),
            ("Annual family income", f"Rs {s['income']}"),
            ("Issued on", s["issued"]),
        ],
    )


def category(path, s, label, cert_no):
    make_doc(
        path,
        "CATEGORY CERTIFICATE (SPECIMEN)",
        [
            ("Name", s["name"]),
            ("Category", f"{label} (SPECIMEN)"),
            ("Certificate no", cert_no),
            ("Issued on", s["issued"]),
        ],
    )


def normalize_student(row):
    return {
        "name": row[0],
        "father": row[1],
        "roll": row[2],
        "dob": row[3],
        "income": row[4],
        "issued": row[5],
    }


def write_from_pdf_or_png(d, base, kind, draw_pdf):
    """Write <base>.pdf, <base>.png (rotated or blurry) or nothing."""
    if kind is None:
        return
    if kind == "pdf":
        draw_pdf(d / f"{base}.pdf")
        return
    src = d / f"{base}_src.pdf"
    draw_pdf(src)
    if kind == "rotated_png":
        render_png(src, d / f"{base}.png", rotate=3, blur=0, dpi=120)
    elif kind == "blurry_png":
        render_png(src, d / f"{base}.png", rotate=2, blur=2.2, dpi=90)
    else:
        raise ValueError(f"Unknown document kind: {kind}")
    src.unlink()


def api_answers(s, p):
    """Answers in the same shape and keys the frontend sends to the backend."""
    return {
        "course": "regular",
        "gap_year": "no",
        "board_list": "yes",
        "income": int(s["income"].replace(",", "")),
        "other_scholarship": "no",
        "category": p.get("category_answer", "general"),
        "has_disability": False,
        "name_aadhaar": s["name"],
        "father_aadhaar": s["father"],
        "dob_aadhaar": s["dob"],
        "roll_typed": s["roll"],
    }


def build_packet(p, students, root):
    pid = p["id"]
    s = normalize_student(students[p["student"] - 1])
    d = root / pid
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)

    father = p.get("father", s["father"])
    write_from_pdf_or_png(
        d, "marksheet", p.get("marksheet", "pdf"),
        lambda path: marksheet(path, s, father),
    )
    write_from_pdf_or_png(
        d, "income", p.get("income", "pdf"),
        lambda path: income(path, s),
    )
    if p.get("category_cert"):
        category(d / "category.pdf", s, p["category_cert"], f"SP-CAT-{p['student']:04d}")

    answers = api_answers(s, p)

    expected = {
        "id": pid,
        "split": p["split"],
        "case": p["case"],
        "answers": answers,
        "expected_findings": p["expected"],
        "expected_fields": {},
    }
    (d / "expected.json").write_text(json.dumps(expected, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held-out", action="store_true", help="regenerate the local reserved split")
    args = parser.parse_args()
    root, students, packets = ROOT, STUDENTS, PACKETS
    if args.held_out:
        root = ROOT.parent / "held_out"
        cases = root / "cases.json"
        if not cases.is_file():
            parser.error("The reserved case definitions are available only on the evaluator's machine.")
        reserved = json.loads(cases.read_text())
        students = STUDENTS + reserved["STUDENTS"]
        packets = reserved["PACKETS"]
    for packet in packets:
        build_packet(packet, students, root)
    print(f"Done: {len(packets)} packets in {root}")


if __name__ == "__main__":
    main()
