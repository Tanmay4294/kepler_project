"""Make 30 fictional SPECIMEN packets and expected results.

30 packets: 10 for development, 20 held out.
Cases: clean, father/name mismatch, missing document, unreadable (blurry)
photo, rotated clear photo, and packets with several issues.

Run from the project root: python tools/samples.py
Needs: pip install pymupdf reportlab pillow
"""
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
    ("TANVI SPECIMEN SHAH", "NILESH SPECIMEN SHAH", "SP-001185", "08-09-2006", "3,90,000", "10-07-2026"),
    ("NIKHIL SPECIMEN CHATTERJEE", "SANJAY SPECIMEN CHATTERJEE", "SP-001296", "23-01-2006", "3,10,000", "12-07-2026"),
    ("RITIKA SPECIMEN NANDA", "BIREN SPECIMEN NANDA", "SP-001307", "02-06-2006", "2,05,000", "15-07-2026"),
    ("HARSH SPECIMEN AGARWAL", "MUKESH SPECIMEN AGARWAL", "SP-001418", "17-03-2006", "4,60,000", "18-07-2026"),
    ("DIVYA SPECIMEN PILLAI", "RAMAN SPECIMEN PILLAI", "SP-001529", "29-07-2005", "2,40,000", "20-07-2026"),
    ("MANAV SPECIMEN THAKUR", "RAJESH SPECIMEN THAKUR", "SP-001630", "06-12-2006", "1,75,000", "22-07-2026"),
    ("ANANYA SPECIMEN GHOSH", "DEBASISH SPECIMEN GHOSH", "SP-001741", "12-04-2006", "3,50,000", "25-07-2026"),
    ("DEV SPECIMEN MALHOTRA", "SANJEEV SPECIMEN MALHOTRA", "SP-001852", "26-09-2006", "4,05,000", "27-07-2026"),
    ("SANYA SPECIMEN KAUR", "HARJIT SPECIMEN SINGH", "SP-001963", "15-02-2006", "2,95,000", "29-07-2026"),
    ("YASH SPECIMEN TRIVEDI", "KETAN SPECIMEN TRIVEDI", "SP-002074", "03-08-2006", "2,60,000", "01-08-2026"),
    ("NAISHA SPECIMEN BORA", "DHRUBA SPECIMEN BORA", "SP-002185", "21-05-2006", "1,85,000", "03-08-2026"),
    ("KARAN SPECIMEN SOLANKI", "VIKRAM SPECIMEN SOLANKI", "SP-002296", "09-10-2005", "4,20,000", "05-08-2026"),
    ("SIMRAN SPECIMEN GILL", "GURMEET SPECIMEN GILL", "SP-002307", "18-01-2006", "3,35,000", "08-08-2026"),
    ("OM SPECIMEN DUBEY", "ARUN SPECIMEN DUBEY", "SP-002418", "07-07-2006", "2,15,000", "10-08-2026"),
    ("KIARA SPECIMEN DSOUZA", "ROY SPECIMEN DSOUZA", "SP-002529", "24-03-2006", "3,80,000", "12-08-2026"),
    ("VEDANT SPECIMEN SHUKLA", "ALOK SPECIMEN SHUKLA", "SP-002630", "13-11-2006", "1,45,000", "15-08-2026"),
    ("IRA SPECIMEN MISHRA", "VIVEK SPECIMEN MISHRA", "SP-002741", "01-06-2005", "3,00,000", "17-08-2026"),
    ("AYAN SPECIMEN QURESHI", "IMRAN SPECIMEN QURESHI", "SP-002852", "20-09-2006", "2,50,000", "20-08-2026"),
    ("MIRA SPECIMEN BHATTACHARYA", "SOUMYA SPECIMEN BHATTACHARYA", "SP-002963", "04-04-2006", "4,40,000", "22-08-2026"),
    ("REYAN SPECIMEN CHANDRA", "TAPAS SPECIMEN CHANDRA", "SP-003074", "28-12-2005", "1,70,000", "25-08-2026"),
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
    # Held out (20)
    {"id": "pack_11_clean", "split": "held_out", "case": "clean", "student": 11,
     "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_12_clean_category", "split": "held_out", "case": "clean_category", "student": 12,
     "category_answer": "sc", "category_cert": "SC", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_13_clean_rotated_income", "split": "held_out", "case": "clean_rotated", "student": 13,
     "income": "rotated_png", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_14_clean_rotated_marksheet", "split": "held_out", "case": "clean_rotated", "student": 14,
     "marksheet": "rotated_png", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_15_clean", "split": "held_out", "case": "clean", "student": 15,
     "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_16_clean_category", "split": "held_out", "case": "clean_category", "student": 16,
     "category_answer": "st", "category_cert": "ST", "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_17_clean", "split": "held_out", "case": "clean", "student": 17,
     "expected": {"R7": "PASS", "R8": "PASS"}},
    {"id": "pack_18_father_name_mismatch", "split": "held_out", "case": "father_name_mismatch", "student": 18,
     "father": "S. MALHOTRA", "expected": {"R8": "FIX"}},
    {"id": "pack_19_father_initial_mismatch", "split": "held_out", "case": "father_name_mismatch", "student": 19,
     "father": "H. SINGH", "expected": {"R8": "FIX"}},
    {"id": "pack_20_missing_income", "split": "held_out", "case": "missing_income", "student": 20,
     "income": None, "expected": {"R7": "FIX"}},
    {"id": "pack_21_missing_marksheet", "split": "held_out", "case": "missing_marksheet", "student": 21,
     "marksheet": None, "expected": {"R7": "FIX"}},
    {"id": "pack_22_missing_category", "split": "held_out", "case": "missing_category", "student": 22,
     "category_answer": "st", "expected": {"R7": "FIX"}},
    {"id": "pack_23_blurry_income", "split": "held_out", "case": "unreadable_income", "student": 23,
     "income": "blurry_png", "expected": {"R4": "CHECK"}},
    {"id": "pack_24_unreadable_income_rotated", "split": "held_out", "case": "unreadable_income", "student": 24,
     "income": "blurry_png", "expected": {"R4": "CHECK"}},
    {"id": "pack_25_blurry_marksheet", "split": "held_out", "case": "unreadable_marksheet", "student": 25,
     "marksheet": "blurry_png", "expected": {"R8": "CHECK"}},
    {"id": "pack_26_father_name_mismatch", "split": "held_out", "case": "father_name_mismatch", "student": 26,
     "father": "A. KUMAR", "expected": {"R8": "FIX"}},
    {"id": "pack_27_missing_income", "split": "held_out", "case": "missing_income", "student": 27,
     "income": None, "expected": {"R7": "FIX"}},
    {"id": "pack_28_mismatch_blurry_income", "split": "held_out", "case": "multiple", "student": 28,
     "father": "I. QURESHI", "income": "blurry_png", "expected": {"R4": "CHECK", "R8": "FIX"}},
    {"id": "pack_29_missing_category_blurry_income", "split": "held_out", "case": "multiple", "student": 29,
     "category_answer": "obc", "income": "blurry_png", "expected": {"R4": "CHECK", "R7": "FIX"}},
    {"id": "pack_30_mismatch_missing_category", "split": "held_out", "case": "multiple", "student": 30,
     "father": "T. CHANDRA", "category_answer": "obc", "expected": {"R7": "FIX", "R8": "FIX"}},
]


def make_doc(path, title, rows):
    c = canvas.Canvas(str(path), pagesize=A4)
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


def build_packet(p):
    pid = p["id"]
    s = normalize_student(STUDENTS[p["student"] - 1])
    d = ROOT / pid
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

    answers = {"name": s["name"], "father": s["father"], "roll": s["roll"]}
    if p.get("category_answer"):
        answers["category"] = p["category_answer"]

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
    if ROOT.exists():
        shutil.rmtree(ROOT)
    for p in PACKETS:
        build_packet(p)
    print(f"Done: {len(PACKETS)} packets in {ROOT}")


if __name__ == "__main__":
    main()
