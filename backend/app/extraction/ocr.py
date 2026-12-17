import csv
import os
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

import cv2
import pytesseract
from PIL import Image

from ..config import OCR_PAGE_TIMEOUT
from ..models import ExtractionMethod, ExtractionStatus, PageExtraction, ProcessingIssue, TextBlock
from .ocr_lines import PositionedWord, group_ocr_lines
from .preprocessing import Box, PreparedImage, prepare_image


# The executable setting is process-global. This also bounds concurrent OCR to one.
ocr_lock = Lock()


def discover_tesseract(override: str | None) -> str | None:
    if override and override.strip():
        return shutil.which(os.path.expanduser(override.strip()))
    executable = shutil.which("tesseract")
    if executable is None and os.name == "nt":
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        executable = shutil.which(str(program_files / "Tesseract-OCR" / "tesseract.exe"))
    return executable


@dataclass
class PageResult:
    page: PageExtraction
    blocks: list[TextBlock]


def read_ocr_page(
    rasterize: Callable[[], tuple[Image.Image, Callable[[Box], Box]]],
    page: PageExtraction, executable: str | None, deadline: float,
) -> PageResult:
    page.extraction_method = ExtractionMethod.OCR
    if executable is None:
        page.extraction_status = ExtractionStatus.OCR_UNAVAILABLE
        return PageResult(page, [])

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        page.issue = ProcessingIssue.OCR_BUDGET_EXCEEDED
        return PageResult(page, [])
    if not ocr_lock.acquire(timeout=min(remaining, 2.0)):
        page.issue = ProcessingIssue.OCR_BUSY
        return PageResult(page, [])

    previous_command = pytesseract.pytesseract.tesseract_cmd
    try:
        pytesseract.pytesseract.tesseract_cmd = executable
        image, map_box = rasterize()
        prepared = prepare_image(image)
        page_deadline = min(deadline, time.monotonic() + OCR_PAGE_TIMEOUT)
        orient_image(prepared, min(3.0, page_deadline - time.monotonic()))
        remaining = page_deadline - time.monotonic()
        if remaining <= 0:
            page.issue = ProcessingIssue.OCR_TIMEOUT
            return PageResult(page, [])
        data = pytesseract.image_to_data(
            prepared.image, lang="eng", config="--dpi 300 --psm 3",
            output_type=pytesseract.Output.STRING, timeout=remaining,
        )
        words = []
        for row in csv.DictReader(data.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
            word = row["text"].strip()
            if not word:
                continue
            left, top = int(row["left"]), int(row["top"])
            right = left + int(row["width"])
            bottom = top + int(row["height"])
            if not (0 <= left < right <= prepared.image.width and 0 <= top < bottom <= prepared.image.height):
                continue
            confidence = float(row["conf"])
            box = (left, top, right, bottom)
            evidence = TextBlock(
                page_number=page.page_number, text=word,
                bbox=map_box(prepared.original_box(box)),
                page_width=page.page_width, page_height=page.page_height,
                extraction_method=ExtractionMethod.OCR,
                ocr_confidence=confidence if 0 <= confidence <= 100 else None,
            )
            block_id, paragraph_id, line_id = row.get("block_num"), row.get("par_num"), row.get("line_num")
            hierarchy = (block_id, paragraph_id, line_id) if block_id and paragraph_id and line_id else None
            words.append(PositionedWord(evidence, box, hierarchy))
        page.ocr_lines = group_ocr_lines(words)
        blocks = [word.evidence for word in words]
        page.extraction_status = ExtractionStatus.EXTRACTED if blocks else ExtractionStatus.UNREADABLE
        return PageResult(page, blocks)
    except (pytesseract.TesseractNotFoundError, pytesseract.TSVNotSupported, SystemExit):
        page.extraction_status = ExtractionStatus.OCR_UNAVAILABLE
    except pytesseract.TesseractError as error:
        if "Failed loading language" in str(error) or "Error opening data file" in str(error):
            page.extraction_status = ExtractionStatus.OCR_UNAVAILABLE
        else:
            page.issue = ProcessingIssue.OCR_ERROR
    except RuntimeError as error:
        page.issue = (
            ProcessingIssue.OCR_TIMEOUT if str(error) == "Tesseract process timeout"
            else ProcessingIssue.OCR_ERROR
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError, cv2.error, csv.Error):
        page.issue = ProcessingIssue.OCR_ERROR
    finally:
        pytesseract.pytesseract.tesseract_cmd = previous_command
        ocr_lock.release()
    return PageResult(page, [])


def orient_image(prepared: PreparedImage, timeout: float) -> None:
    if timeout <= 0:
        return
    try:
        orientation = pytesseract.image_to_osd(
            prepared.image, config="--dpi 300", output_type=pytesseract.Output.DICT, timeout=timeout,
        )
        if orientation["orientation_conf"] >= 15:
            prepared.orient(orientation["rotate"])
    except (pytesseract.TesseractError, ValueError):
        # Short pages and systems without OSD data can still use the current orientation.
        pass
    except RuntimeError as error:
        if str(error) != "Tesseract process timeout":
            raise
