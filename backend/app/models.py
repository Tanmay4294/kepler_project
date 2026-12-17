from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, FiniteFloat


class DocumentCategory(StrEnum):
    MARKSHEET = "marksheet"
    INCOME_CERTIFICATE = "income_certificate"
    CATEGORY_CERTIFICATE = "category_certificate"
    DISABILITY_CERTIFICATE = "disability_certificate"


class ExtractionStatus(StrEnum):
    EXTRACTED = "extracted"
    PARTIAL = "partial"
    UNREADABLE = "unreadable"
    OCR_UNAVAILABLE = "ocr_unavailable"
    PROCESSING_FAILED = "processing_failed"
    # Previously stored Phase 1 documents can still have this status.
    OCR_REQUIRED = "ocr_required"


class ExtractionMethod(StrEnum):
    NATIVE_PDF = "native_pdf"
    OCR = "ocr"


class DocumentType(StrEnum):
    PDF = "pdf"
    JPEG = "jpg"
    PNG = "png"


class ProcessingIssue(StrEnum):
    OCR_BUSY = "ocr_busy"
    OCR_TIMEOUT = "ocr_timeout"
    OCR_BUDGET_EXCEEDED = "ocr_budget_exceeded"
    OCR_ERROR = "ocr_error"
    PDF_PAGE_ERROR = "pdf_page_error"


class APIError(BaseModel):
    detail: str


class Session(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    status: Literal["open"]


class CreatedSession(Session):
    access_token: str


class TextBlock(BaseModel):
    page_number: int
    text: str
    bbox: tuple[FiniteFloat, FiniteFloat, FiniteFloat, FiniteFloat]
    page_width: FiniteFloat
    page_height: FiniteFloat
    extraction_method: ExtractionMethod = ExtractionMethod.NATIVE_PDF
    ocr_confidence: Annotated[FiniteFloat, Field(ge=0, le=100)] | None = None


class OCRLine(BaseModel):
    text: str
    bbox: tuple[FiniteFloat, FiniteFloat, FiniteFloat, FiniteFloat]
    word_indices: list[int]


class PageExtraction(BaseModel):
    page_number: int
    page_width: FiniteFloat | None = None
    page_height: FiniteFloat | None = None
    extraction_method: ExtractionMethod | None = None
    extraction_status: ExtractionStatus
    issue: ProcessingIssue | None = None
    ocr_lines: list[OCRLine] = Field(default_factory=list)


class Document(BaseModel):
    id: UUID
    category: DocumentCategory
    original_filename: str
    size_bytes: int
    page_count: int
    uploaded_at: datetime
    extraction_status: ExtractionStatus
    blocks: list[TextBlock]
    file_type: DocumentType = DocumentType.PDF
    pages: list[PageExtraction] = Field(default_factory=list)
