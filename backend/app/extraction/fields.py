import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import uuid4

from ..field_models import DocumentField, FieldCandidate, FieldEvidence, FieldKey, FieldStatus
from ..models import Document, DocumentCategory, ExtractionMethod, TextBlock
from .field_values import MONTHLY, normalize_value, suggest_income_repair


MARKSHEET = {
    FieldKey.STUDENT_NAME: r"(?:student|candidate)(?:['’]s)?\s+name|name\s+of\s+(?:the\s+)?(?:student|candidate)|name",
    FieldKey.FATHER_NAME: r"father(?:['’]s|s)?\s+name|name\s+of\s+(?:the\s+)?father",
    FieldKey.MOTHER_NAME: r"mother(?:['’]s|s)?\s+name|name\s+of\s+(?:the\s+)?mother",
    FieldKey.ROLL_NUMBER: r"(?:exam\s+)?roll\s*(?:number|no\.?)|roll\s*#",
    FieldKey.DATE_OF_BIRTH: r"date\s+of\s+birth|birth\s+date|d\.?o\.?b\.?",
    FieldKey.BOARD: r"(?:exam(?:ination)?\s+)?board(?:\s+name)?|name\s+of\s+(?:the\s+)?board",
    FieldKey.PASSING_YEAR: r"(?:year\s+of\s+(?:passing|examination)|passing\s+year|(?:exam(?:ination)?|result)\s+year)",
    FieldKey.STREAM: r"(?:academic\s+)?stream",
    FieldKey.OBTAINED_MARKS: r"(?:(?:total\s+)?(?:marks|score)\s+(?:obtained|secured)|obtained\s+marks|total\s+marks\s+scored)",
    FieldKey.MAXIMUM_MARKS: r"(?:(?:total\s+)?max(?:imum)?\.?\s+marks|marks\s+possible|full\s+marks)",
}
INCOME_CERTIFICATE = {
    FieldKey.APPLICANT_NAME: r"(?:applicant|beneficiary)(?:['’]s)?\s+name|name\s+of\s+(?:the\s+)?(?:applicant|beneficiary)|name",
    FieldKey.PARENT_GUARDIAN_NAME: r"(?:(?:parent\s+or\s+guardian|parent\s*/\s*guardian|parent|guardian|father|mother)(?:['’]s|s)?\s+name|name\s+of\s+(?:the\s+)?(?:parent|guardian|father|mother))",
    FieldKey.ANNUAL_FAMILY_INCOME: r"(?:(?:gross\s+)?annual\s+(?:family\s+)?income|(?:total\s+)?family\s+income\s+per\s+annum|yearly\s+(?:family\s+)?income)",
    FieldKey.CERTIFICATE_NUMBER: r"(?:(?:income\s+)?certificate\s*(?:number|no\.?|#)|cert\.?\s*(?:number|no\.?|#))",
    FieldKey.ISSUE_DATE: r"(?:date\s+of\s+issue|issue\s+date|issued\s+on)",
    FieldKey.ISSUING_AUTHORITY: r"(?:issuing\s+authority|issued\s+by|certifying\s+authority)",
}


# A label ends with a colon or equals sign. OCR often reads the colon as a quote mark.
SEPARATOR = """[:：=’‘“”'"`]"""
# Words that show a bare leading "Name" starts a longer label such as "Name of Board".
LABEL_CONTINUATION = re.compile(r"\s*(?:(?:of|and|as|in|on)\b|&)", re.IGNORECASE)


@dataclass(frozen=True)
class Labels:
    keys: tuple[FieldKey, ...]
    explicit: re.Pattern[str]
    at_start: re.Pattern[str]


def compile_labels(patterns: dict[FieldKey, str], *, marksheet: bool = False) -> Labels:
    labels = {}
    if marksheet:
        labels["marks_fraction"] = (
            r"(?:marks\s+obtained\s*/\s*max(?:imum)?\.?\s+marks|grand\s+total(?:\s+marks)?"
            r"|total\s+marks(?!\s+(?:obtained|secured|scored)))"
        )
    labels.update({key.value: pattern for key, pattern in patterns.items()})
    if FieldKey.ANNUAL_FAMILY_INCOME in patterns:
        labels["family_income"] = r"(?:total\s+)?family\s+income"
    alternatives = "|".join(f"(?P<{key}>{pattern})" for key, pattern in labels.items())
    return Labels(
        tuple(patterns),
        re.compile(rf"(?<!\w)(?:{alternatives})\s*{SEPARATOR}", re.IGNORECASE),
        re.compile(rf"^\s*(?:{alternatives})(?:\s*[-–]\s*|\s+)", re.IGNORECASE),
    )


LABELS = {
    DocumentCategory.MARKSHEET: compile_labels(MARKSHEET, marksheet=True),
    DocumentCategory.INCOME_CERTIFICATE: compile_labels(INCOME_CERTIFICATE),
}
FRACTION = re.compile(r"(?P<obtained>[0-9]{1,9}(?:\.[0-9]{1,2})?)\s*(?:/|out\s+of)\s*(?P<maximum>[0-9]{1,9}(?:\.[0-9]{1,2})?)", re.IGNORECASE)
ANNUAL_PERIOD = re.compile(r"\b(?:per\s+annum|per\s+year|annually|p\.?a\.?)$", re.IGNORECASE)


@dataclass(frozen=True)
class SourceLine:
    text: str
    blocks: list[tuple[int, TextBlock]]

    def evidence(self, document: Document, start: int, end: int) -> FieldEvidence:
        first = self.blocks[0][1]
        selected = self.blocks
        if first.extraction_method == ExtractionMethod.OCR:
            selected = []
            offset = 0
            for index, word in self.blocks:
                word_end = offset + len(word.text)
                if start < word_end and end > offset:
                    selected.append((index, word))
                offset = word_end + 1
        boxes = [block.bbox for _, block in selected]
        confidence = [block.ocr_confidence for _, block in selected if block.ocr_confidence is not None]
        return FieldEvidence(
            document_id=document.id, page_number=first.page_number, text=self.text,
            bbox=(min(box[0] for box in boxes), min(box[1] for box in boxes),
                  max(box[2] for box in boxes), max(box[3] for box in boxes)),
            extraction_method=first.extraction_method,
            ocr_confidence=min(confidence) if confidence else None,
            block_indices=[index for index, _ in selected],
        )


def source_lines(document: Document, labels: Labels) -> Iterator[SourceLine]:
    ocr_words: dict[int, list[tuple[int, TextBlock]]] = defaultdict(list)
    for index, block in enumerate(document.blocks):
        if block.extraction_method == ExtractionMethod.NATIVE_PDF:
            lines = block.text.splitlines()
            for line_index, line in enumerate(lines):
                if labels.explicit.fullmatch(line.strip()) and line_index + 1 < len(lines):
                    following = lines[line_index + 1].strip()
                    if following and not labels.explicit.search(following) and not labels.at_start.match(following):
                        line = f"{line}\n{following}"
                yield SourceLine(line, [(index, block)])
        else:
            ocr_words[block.page_number].append((index, block))
    for page in document.pages:
        words = ocr_words[page.page_number]
        for line in page.ocr_lines:
            if line.word_indices and all(0 <= index < len(words) for index in line.word_indices):
                selected = [words[index] for index in line.word_indices]
                if line.text == " ".join(word.text for _, word in selected):
                    yield SourceLine(line.text, selected)


def labeled_values(line: str, labels: Labels) -> Iterator[tuple[FieldKey, int, int]]:
    matches = list(labels.explicit.finditer(line))
    # Also accept a leading descriptive label when OCR drops its punctuation.
    prefix_end = matches[0].start() if matches else len(line)
    leading = labels.at_start.match(line, 0, prefix_end)
    if leading:
        # OCR can drop the colon after "Name", so accept it unless a longer label follows.
        bare_name = leading[leading.lastgroup].casefold() == "name"
        if not bare_name or not LABEL_CONTINUATION.match(line, leading.end()):
            matches.insert(0, leading)
    for index, match in enumerate(matches):
        if match.lastgroup is None:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(line)
        raw = line[match.end():end]
        value = raw.strip(" \t\r\n;|")
        if len(value) > 300 or value.casefold() in {"", "-", "–", "—", "n/a", "not available"}:
            continue
        start = match.end() + raw.index(value)
        fraction = FRACTION.fullmatch(value)
        if fraction and match.lastgroup in ("marks_fraction", "obtained_marks"):
            for key, group in ((FieldKey.OBTAINED_MARKS, "obtained"), (FieldKey.MAXIMUM_MARKS, "maximum")):
                yield key, start + fraction.start(group), start + fraction.end(group)
        elif match.lastgroup == "family_income":
            if ANNUAL_PERIOD.search(value) and not MONTHLY.search(value):
                yield FieldKey.ANNUAL_FAMILY_INCOME, start, start + len(value)
        elif match.lastgroup != "marks_fraction":
            key = FieldKey(match.lastgroup)
            if key != FieldKey.ANNUAL_FAMILY_INCOME or not MONTHLY.search(value):
                yield key, start, start + len(value)


def candidate_status(candidates: list[FieldCandidate]) -> FieldStatus:
    if not candidates:
        return "missing"
    if any(candidate.normalized_value is None or candidate.punctuation_repaired for candidate in candidates):
        return "ambiguous"
    values = {candidate.normalized_value for candidate in candidates}
    return "pending" if len(values) == 1 else "ambiguous"


def extract_fields(document: Document) -> list[DocumentField]:
    labels = LABELS.get(document.category)
    if labels is None:
        return []
    candidates: dict[FieldKey, list[FieldCandidate]] = defaultdict(list)
    for line in source_lines(document, labels):
        for key, start, end in labeled_values(line.text, labels):
            value = line.text[start:end]
            normalized = normalize_value(key, value)
            repair = None
            if normalized is None and key == FieldKey.ANNUAL_FAMILY_INCOME:
                repair = suggest_income_repair(value)
            candidates[key].append(FieldCandidate(
                original_value=value, normalized_value=normalized if repair is None else repair,
                punctuation_repaired=repair is not None,
                evidence=line.evidence(document, start, end),
            ))
    return [
        DocumentField(
            id=uuid4(), document_id=document.id, category=document.category, key=key,
            candidates=candidates[key], status=candidate_status(candidates[key]), review=None,
        )
        for key in labels.keys
    ]
