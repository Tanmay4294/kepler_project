from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from ..field_models import (
    DocumentReviewRecord, DocumentReviewUpdate, DocumentSelection, SelectionRecord,
)
from ..models import APIError, DocumentCategory
from ..rules.rulepack import RulepackUnavailable
from ..services.field_service import FieldService
from ..services.report_pdf import build_review_pdf
from ..services.rule_service import RuleService, VerificationInputsChanged
from .sessions import SESSION_ERRORS, Token


router = APIRouter(
    prefix="/sessions/{session_id}", tags=["verification"],
    responses={
        **SESSION_ERRORS,
        409: {"model": APIError, "description": "Inputs changed during verification"},
        503: {"model": APIError, "description": "Rulepack or local storage unavailable"},
    },
)


def get_review_service(request: Request) -> FieldService:
    return request.app.state.fields


Review = Annotated[FieldService, Depends(get_review_service)]


@router.post("/check")
def run_check(session_id: UUID, token: Token, request: Request) -> JSONResponse:
    service: RuleService = request.app.state.rules
    try:
        result = service.check(session_id, token)
    except VerificationInputsChanged:
        return JSONResponse(
            {
                "detail": "The session inputs changed during the check. Run the check again.",
                "code": "verification_inputs_changed",
            },
            status_code=409,
        )
    except RulepackUnavailable:
        return JSONResponse(
            {
                "detail": "Scholarship verification is unavailable because no supported rulepack is loaded.",
                "code": "rulepack_unavailable",
            },
            status_code=503,
        )
    headers = {"X-FormGuard-Input-Revision": str(result["input_revision"])}
    headers["X-FormGuard-Rulepack-Version"] = str(result["rulepack"]["version"])
    if result.get("deadline_revision"):
        headers["X-FormGuard-Deadline-Revision"] = str(result["deadline_revision"])
    return JSONResponse(result, headers=headers)


@router.post(
    "/report.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_report_pdf(session_id: UUID, token: Token, request: Request) -> Response:
    service: RuleService = request.app.state.rules
    try:
        result = service.check(session_id, token)
    except VerificationInputsChanged:
        return JSONResponse(
            {
                "detail": "The session inputs changed while generating the report. Try again.",
                "code": "verification_inputs_changed",
            },
            status_code=409,
        )
    except RulepackUnavailable:
        return JSONResponse(
            {
                "detail": "Scholarship verification is unavailable because no supported rulepack is loaded.",
                "code": "rulepack_unavailable",
            },
            status_code=503,
        )
    pdf_bytes = build_review_pdf(result)
    headers = {
        "Content-Disposition": 'attachment; filename="formguard-review-report.pdf"',
        "X-FormGuard-Input-Revision": str(result["input_revision"]),
        "X-FormGuard-Rulepack-Version": str(result["rulepack"]["version"]),
    }
    if result.get("deadline_revision"):
        headers["X-FormGuard-Deadline-Revision"] = str(result["deadline_revision"])
    return Response(pdf_bytes, media_type="application/pdf", headers=headers)


@router.get("/selections")
def list_selections(session_id: UUID, token: Token, review: Review) -> list[SelectionRecord]:
    return [
        SelectionRecord.model_validate(item)
        for item in review.list_selections(session_id, token)
    ]


@router.put("/selections/{category}")
def put_selection(
    session_id: UUID, category: DocumentCategory, token: Token,
    selection: DocumentSelection, review: Review,
) -> SelectionRecord:
    record = review.put_selection(session_id, token, category, selection.document_id)
    return SelectionRecord.model_validate(record)


@router.get("/document-reviews")
def list_document_reviews(session_id: UUID, token: Token, review: Review) -> list[DocumentReviewRecord]:
    return review.list_reviews(session_id, token)


@router.put("/documents/{document_id}/review")
def put_document_review(
    session_id: UUID, document_id: UUID, token: Token,
    update: DocumentReviewUpdate, review: Review,
) -> DocumentReviewRecord:
    return review.put_review(session_id, token, document_id, update)
