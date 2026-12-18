"""Make mock page images for the frontend mock mode (VITE_USE_MOCK=1).

These images are used only in mock mode. Their text sits inside the box
coordinates in frontend/src/api/fixtures.json so highlights line up.
They are fictional SPECIMEN pages. Run from the project root:

    python tools/mock_pages.py
Needs: pip install pymupdf reportlab
"""
import pathlib

import pymupdf
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = pathlib.Path(__file__).resolve().parent.parent / "frontend/public/samples"


def make_page(name, title, rows):
    """rows: list of (text, x_fraction, y_top_fraction, font_size)."""
    OUT.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT / f"{name}.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=A4)
    w, h = A4
    c.saveState()
    c.setFillGray(0.88)
    c.setFont("Helvetica-Bold", 90)
    c.translate(w / 2, h / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, "SPECIMEN")
    c.restoreState()
    c.setFillGray(0.1)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 60, title)
    for text, x_frac, y_frac, size in rows:
        c.setFont("Helvetica", size)
        c.drawString(w * x_frac, h * (1 - y_frac) - size * 0.8, text)
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, 40, "Fictional document for software testing. Not valid.")
    c.save()

    doc = pymupdf.open(str(pdf_path))
    doc[0].get_pixmap(dpi=120).save(str(OUT / f"{name}-1.png"))
    doc.close()
    pdf_path.unlink()


make_page(
    "marksheet",
    "CLASS XII MARKSHEET (SPECIMEN)",
    [
        ("Name: ASHA SPECIMEN KUMARI", 0.12, 0.22, 12),
        ("Father's name: RAMESH S. KUMAR", 0.12, 0.322, 11),
        ("Roll no: SP-000123", 0.12, 0.42, 12),
        ("Date of birth: 01-01-2006", 0.12, 0.50, 12),
    ],
)
make_page(
    "income",
    "INCOME CERTIFICATE (SPECIMEN)",
    [
        ("Name: ASHA SPECIMEN KUMARI", 0.20, 0.38, 12),
        ("Annual family income:", 0.20, 0.49, 12),
        ("Rs 3,20,000", 0.20, 0.522, 12),
        ("Issued on: 01-06-2026", 0.20, 0.66, 12),
    ],
)
print("Done:", sorted(p.name for p in OUT.glob("*.png")))
