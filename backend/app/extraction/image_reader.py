import time
from io import BytesIO

from PIL import Image, ImageOps

from ..config import MAX_IMAGE_EDGE, MAX_IMAGE_PIXELS, OCR_DOCUMENT_TIMEOUT
from ..models import DocumentType, ExtractionStatus, PageExtraction
from .ocr import PageResult, read_ocr_page


class InvalidImage(ValueError):
    pass


class ImageSizeLimit(ValueError):
    pass


def decode_oriented_image(content: bytes, file_type: DocumentType) -> Image.Image:
    expected_format = "JPEG" if file_type == DocumentType.JPEG else "PNG"
    try:
        with Image.open(BytesIO(content), formats=[expected_format]) as source:
            if max(source.size) > MAX_IMAGE_EDGE or source.width * source.height > MAX_IMAGE_PIXELS:
                raise ImageSizeLimit
            if getattr(source, "is_animated", False):
                raise InvalidImage("Upload a single-frame image")
            source.verify()
        # verify() invalidates the decoder. Reopen and fully decode to detect truncated pixels.
        with Image.open(BytesIO(content), formats=[expected_format]) as source:
            source.load()
            display = ImageOps.exif_transpose(source)
            if "A" in display.getbands() or "transparency" in display.info:
                rgba = display.convert("RGBA")
                display = Image.new("RGB", rgba.size, "white")
                display.paste(rgba, mask=rgba.getchannel("A"))
    except (ImageSizeLimit, InvalidImage):
        raise
    except Image.DecompressionBombError:
        raise ImageSizeLimit from None
    except (OSError, SyntaxError, ValueError):
        raise InvalidImage("File must contain a valid image matching its extension") from None
    return display


def read_image(content: bytes, file_type: DocumentType, executable: str | None) -> PageResult:
    display = decode_oriented_image(content, file_type)
    page = PageExtraction(
        page_number=1, page_width=display.width, page_height=display.height,
        extraction_status=ExtractionStatus.PROCESSING_FAILED,
    )
    return read_ocr_page(
        lambda: (display, lambda box: box), page, executable,
        time.monotonic() + OCR_DOCUMENT_TIMEOUT,
    )
