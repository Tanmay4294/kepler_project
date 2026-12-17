from dataclasses import dataclass
from threading import Lock

import pymupdf

from ..config import MAX_PAGES
from ..models import TextBlock


# PyMuPDF calls must not run concurrently in the same process.
pdf_lock = Lock()


class InvalidPDF(ValueError):
    pass


class PDFPageLimit(ValueError):
    pass


@dataclass
class ExtractedPDF:
    page_count: int
    blocks: list[TextBlock]


def read_pdf(content: bytes) -> ExtractedPDF:
    if b"%PDF-" not in content[:1024]:
        raise InvalidPDF("File must contain a valid PDF")

    try:
        with pdf_lock, pymupdf.open(stream=content, filetype="pdf") as pdf:
            if not pdf.is_pdf or pdf.is_repaired:
                raise InvalidPDF("PDF is corrupted")
            if pdf.needs_pass or pdf.is_encrypted or pdf.metadata.get("encryption"):
                raise InvalidPDF("Encrypted PDFs are not accepted")
            if pdf.page_count == 0:
                raise InvalidPDF("PDF must contain at least one page")
            if pdf.page_count > MAX_PAGES:
                raise PDFPageLimit

            blocks = []
            text_flags = pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES
            for page_number, page in enumerate(pdf, start=1):
                bounds = page.rect * page.derotation_matrix
                for x0, y0, x1, y1, text, _, block_type in page.get_text("blocks", flags=text_flags):
                    if block_type == 0 and text.strip():
                        blocks.append(
                            TextBlock(
                                page_number=page_number,
                                text=text,
                                bbox=(x0, y0, x1, y1),
                                page_width=bounds.width,
                                page_height=bounds.height,
                            )
                        )
            return ExtractedPDF(pdf.page_count, blocks)
    except (InvalidPDF, PDFPageLimit):
        raise
    except (RuntimeError, ValueError):
        raise InvalidPDF("File must contain a valid PDF") from None
