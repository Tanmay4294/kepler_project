import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Lock

import pymupdf
from PIL import Image

from ..config import OCR_DOCUMENT_TIMEOUT
from ..models import ExtractionMethod, ExtractionStatus, PageExtraction, ProcessingIssue, TextBlock
from .ocr import PageResult, read_ocr_page
from .preprocessing import Box, bounded_scale


# PyMuPDF calls must not run concurrently in the same process.
pdf_lock = Lock()


class InvalidPDF(ValueError):
    pass


class PDFPageLimit(ValueError):
    pass


@contextmanager
def open_pdf(content: bytes) -> Iterator[pymupdf.Document]:
    if b"%PDF-" not in content[:1024]:
        raise InvalidPDF("File must contain a valid PDF")
    try:
        with pdf_lock:
            pdf = pymupdf.open(stream=content, filetype="pdf")
    except (RuntimeError, ValueError):
        raise InvalidPDF("File must contain a valid PDF") from None
    try:
        yield pdf
    finally:
        with pdf_lock:
            pdf.close()


def read_pdf(content: bytes, executable: str | None, max_pages: int) -> list[PageResult]:
    deadline = time.monotonic() + OCR_DOCUMENT_TIMEOUT
    with open_pdf(content) as pdf:
        with pdf_lock:
            if not pdf.is_pdf or pdf.is_repaired:
                raise InvalidPDF("PDF is corrupted")
            if pdf.needs_pass or pdf.is_encrypted or pdf.metadata.get("encryption"):
                raise InvalidPDF("Encrypted PDFs are not accepted")
            page_count = pdf.page_count
            if page_count == 0:
                raise InvalidPDF("PDF must contain at least one page")
            if page_count > max_pages:
                raise PDFPageLimit
        return [read_page(pdf, index, executable, deadline) for index in range(page_count)]


def usable_text(text: str) -> bool:
    return any(character.isalnum() for character in text) and sum(
        character == "\ufffd" or not (character.isprintable() or character.isspace())
        for character in text
    ) <= len(text) / 5


def read_page(
    pdf: pymupdf.Document, index: int, executable: str | None, deadline: float,
) -> PageResult:
    result = PageExtraction(page_number=index + 1, extraction_status=ExtractionStatus.PROCESSING_FAILED)
    try:
        with pdf_lock:
            page = pdf[index]
            bounds = page.rect * page.derotation_matrix
            result.page_width, result.page_height = bounds.width, bounds.height
            flags = pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES
            blocks = [
                TextBlock(
                    page_number=index + 1, text=text, bbox=(x0, y0, x1, y1),
                    page_width=bounds.width, page_height=bounds.height,
                )
                for x0, y0, x1, y1, text, _, block_type in page.get_text("blocks", flags=flags)
                if block_type == 0 and usable_text(text) and x1 > x0 and y1 > y0
            ]
    except (RuntimeError, ValueError):
        result.issue = ProcessingIssue.PDF_PAGE_ERROR
        return PageResult(result, [])
    if blocks:
        result.extraction_method = ExtractionMethod.NATIVE_PDF
        result.extraction_status = ExtractionStatus.EXTRACTED
        return PageResult(result, blocks)
    return read_ocr_page(lambda: render_page(pdf, index), result, executable, deadline)


def render_page(
    pdf: pymupdf.Document, index: int,
) -> tuple[Image.Image, Callable[[Box], Box]]:
    with pdf_lock:
        page = pdf[index]
        scale = bounded_scale(page.rect.width, page.rect.height, 300 / 72, round_up=True)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY)
        image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)
        offset_x, offset_y = pixmap.x, pixmap.y
        inverse = page.derotation_matrix
        bounds = page.rect * inverse

    def map_box(box: Box) -> Box:
        x0, y0, x1, y1 = box
        rotated = pymupdf.Rect(
            (x0 + offset_x) / scale, (y0 + offset_y) / scale,
            (x1 + offset_x) / scale, (y1 + offset_y) / scale,
        )
        # A fractional last pixel can extend beyond the PDF crop box.
        original = (rotated * inverse) & bounds
        return original.x0, original.y0, original.x1, original.y1

    return image, map_box
