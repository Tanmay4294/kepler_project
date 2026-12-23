from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

from .models import DocumentCategory, ExtractionMethod


class FieldKey(StrEnum):
    STUDENT_NAME = "student_name"
    FATHER_NAME = "father_name"
    MOTHER_NAME = "mother_name"
    ROLL_NUMBER = "roll_number"
    DATE_OF_BIRTH = "date_of_birth"
    BOARD = "board"
    PASSING_YEAR = "passing_year"
    STREAM = "stream"
    OBTAINED_MARKS = "obtained_marks"
    MAXIMUM_MARKS = "maximum_marks"
    APPLICANT_NAME = "applicant_name"
    PARENT_GUARDIAN_NAME = "parent_guardian_name"
    ANNUAL_FAMILY_INCOME = "annual_family_income"
    CERTIFICATE_NUMBER = "certificate_number"
    ISSUE_DATE = "issue_date"
    ISSUING_AUTHORITY = "issuing_authority"


class FieldEvidence(BaseModel):
    document_id: UUID
    page_number: int
    bbox: tuple[FiniteFloat, FiniteFloat, FiniteFloat, FiniteFloat]
    text: str
    extraction_method: ExtractionMethod
    ocr_confidence: Annotated[FiniteFloat, Field(ge=0, le=100)] | None = None
    block_indices: list[int]


class FieldCandidate(BaseModel):
    original_value: str
    normalized_value: str | None
    punctuation_repaired: bool = False
    evidence: FieldEvidence


ReviewAction = Literal["confirm", "correct", "manual"]
FieldStatus = Literal["missing", "pending", "ambiguous", "confirmed", "corrected", "manual"]
FieldValue = Annotated[str, StringConstraints(min_length=1, max_length=300)]
CandidateIndex = Annotated[int, Field(strict=True, ge=0)]


class FieldUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: ReviewAction
    candidate_index: CandidateIndex | None = None
    value: FieldValue | None = None
    transcription_attested: bool = False


class FieldReview(BaseModel):
    action: ReviewAction
    candidate_index: CandidateIndex | None = None
    value: str | None = None
    normalized_value: str | None
    transcription_attested: bool = False


class DocumentField(BaseModel):
    id: UUID
    document_id: UUID
    category: DocumentCategory
    key: FieldKey
    status: FieldStatus
    candidates: list[FieldCandidate]
    review: FieldReview | None


AnswerKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
AnswerValue = bool | int | FiniteFloat | Annotated[str, StringConstraints(max_length=500)] | None


class ApplicantAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    answers: Annotated[dict[AnswerKey, AnswerValue], Field(max_length=80)]


class DocumentSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID


class SelectionRecord(BaseModel):
    category: DocumentCategory
    document_id: UUID


class DocumentReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type_confirmed: bool | None = None
    legibility: Literal["readable", "unreadable", "unknown"] = "unknown"


class DocumentReviewRecord(BaseModel):
    document_id: UUID
    type_confirmed: bool | None
    legibility: Literal["readable", "unreadable", "unknown"]
