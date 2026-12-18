from io import BytesIO

import pymupdf
from PIL import Image

from ..models import DocumentType
from .image_reader import ImageSizeLimit, InvalidImage, decode_oriented_image
from .pdf_reader import open_pdf, pdf_lock


MAX_PREVIEW_EDGE = 1800
MAX_PREVIEW_SCALE = 2.0


class PreviewUnavailable(ValueError):
    pass


def render_preview(content: bytes, file_type: DocumentType, page_number: int) -> bytes:
    """Render one page as a PNG whose axes match the stored evidence boxes.

    PDF previews ignore the page rotation, because PDF boxes use the unrotated page.
    Image previews apply EXIF orientation, because image boxes use the oriented image.
    """
    if file_type == DocumentType.PDF:
        return render_pdf_page(content, page_number)
    return render_image(content, file_type)


def render_pdf_page(content: bytes, page_number: int) -> bytes:
    try:
        with open_pdf(content) as pdf:
            with pdf_lock:
                if not 1 <= page_number <= pdf.page_count:
                    raise PreviewUnavailable("Page not found")
                page = pdf[page_number - 1]
                page.set_rotation(0)
                scale = min(MAX_PREVIEW_SCALE, MAX_PREVIEW_EDGE / max(page.rect.width, page.rect.height))
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                return pixmap.tobytes("png")
    except PreviewUnavailable:
        raise
    except (RuntimeError, ValueError):
        raise PreviewUnavailable("Preview could not be created") from None


def render_image(content: bytes, file_type: DocumentType) -> bytes:
    try:
        display = decode_oriented_image(content, file_type)
    except (InvalidImage, ImageSizeLimit):
        raise PreviewUnavailable("Preview could not be created") from None
    display.thumbnail((MAX_PREVIEW_EDGE, MAX_PREVIEW_EDGE), Image.Resampling.LANCZOS)
    # Copy only pixels so the preview does not retain EXIF or other source metadata.
    pixels = Image.new("RGB", display.size)
    pixels.paste(display)
    output = BytesIO()
    pixels.save(output, format="PNG")
    return output.getvalue()
