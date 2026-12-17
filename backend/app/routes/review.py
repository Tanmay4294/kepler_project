from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from ..field_models import ApplicantAnswers, DocumentField, FieldUpdate
from ..models import APIError
from ..services.field_service import FieldService
from .sessions import SESSION_ERRORS, Token


router = APIRouter(
    prefix="/sessions/{session_id}", tags=["applicant review"],
    responses={**SESSION_ERRORS, 404: {"model": APIError, "description": "Session, document, or field not found"}},
)


def get_review_service(request: Request) -> FieldService:
    return request.app.state.fields


Review = Annotated[FieldService, Depends(get_review_service)]


@router.get("/fields")
def list_fields(session_id: UUID, token: Token, review: Review) -> list[DocumentField]:
    return review.list(session_id, token)


@router.get("/documents/{document_id}/fields")
def list_document_fields(session_id: UUID, document_id: UUID, token: Token, review: Review) -> list[DocumentField]:
    return review.list(session_id, token, document_id)


@router.put("/fields/{field_id}")
def update_field(session_id: UUID, field_id: UUID, update: FieldUpdate, token: Token, review: Review) -> DocumentField:
    return review.update(session_id, token, field_id, update)


@router.get("/answers")
def get_answers(session_id: UUID, token: Token, review: Review) -> ApplicantAnswers:
    return review.get_answers(session_id, token)


@router.put("/answers")
def put_answers(session_id: UUID, answers: ApplicantAnswers, token: Token, review: Review) -> ApplicantAnswers:
    return review.put_answers(session_id, token, answers)
