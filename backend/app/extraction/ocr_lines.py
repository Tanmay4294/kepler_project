from collections.abc import Iterator
from dataclasses import dataclass

from ..models import OCRLine, TextBlock
from .preprocessing import Box


LineID = tuple[str, str, str]


@dataclass(frozen=True)
class PositionedWord:
    evidence: TextBlock
    raster_box: Box
    line_id: LineID | None


def adjacent_words(left: Box, right: Box) -> bool:
    left_height = left[3] - left[1]
    right_height = right[3] - right[1]
    height = max(left_height, right_height)
    horizontal_gap = right[0] - left[2]
    vertical_overlap = min(left[3], right[3]) - max(left[1], right[1])
    center_delta = abs((left[1] + left[3]) - (right[1] + right[3])) / 2
    return horizontal_gap <= 4 * height and (
        vertical_overlap >= 0.45 * min(left_height, right_height) or center_delta <= 0.65 * height
    )


def spatial_runs(indices: list[int], words: list[PositionedWord]) -> Iterator[list[int]]:
    ordered = sorted(indices, key=lambda index: words[index].raster_box[0])
    run = [ordered[0]]
    for index in ordered[1:]:
        if not adjacent_words(words[run[-1]].raster_box, words[index].raster_box):
            yield run
            run = []
        run.append(index)
    yield run


def group_ocr_lines(words: list[PositionedWord]) -> list[OCRLine]:
    # Group in the upright OCR raster. Evidence boxes may be rotated in the original page.
    # Tesseract's block and paragraph IDs keep separate columns and repeated line IDs apart.
    groups: dict[LineID | int, list[int]] = {}
    for index, word in enumerate(words):
        groups.setdefault(word.line_id if word.line_id is not None else index, []).append(index)

    lines = []
    for indices in groups.values():
        for run in spatial_runs(indices, words):
            evidence = [words[index].evidence for index in run]
            lines.append(OCRLine(
                text=" ".join(word.text for word in evidence),
                bbox=(
                    min(word.bbox[0] for word in evidence), min(word.bbox[1] for word in evidence),
                    max(word.bbox[2] for word in evidence), max(word.bbox[3] for word in evidence),
                ),
                word_indices=run,
            ))
    return lines
