from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, FiniteFloat


class DocumentCategory(StrEnum):
    MARKSHEET = "marksheet"
    INCOME_CERTIFICATE = "income_certificate"
    CATEGORY_CERTIFICATE = "category_certificate"
    DISABILITY_CERTIFICATE = "disability_certificate"


class ExtractionStatus(StrEnum):
    EXTRACTED = "extracted"
    OCR_REQUIRED = "ocr_required"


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


class Document(BaseModel):
    id: UUID
    category: DocumentCategory
    original_filename: str
    size_bytes: int
    page_count: int
    uploaded_at: datetime
    extraction_status: ExtractionStatus
    blocks: list[TextBlock]
