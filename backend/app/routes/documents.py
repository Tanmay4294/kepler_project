from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from python_multipart.exceptions import FormParserError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ..config import MAX_FILE_BYTES
from ..models import APIError, Document, DocumentCategory
from ..services.document_service import DocumentService
from .sessions import SESSION_ERRORS, Sessions, Token


router = APIRouter(
    prefix="/sessions/{session_id}/documents", tags=["documents"], responses=SESSION_ERRORS
)
MAX_MULTIPART_BYTES = MAX_FILE_BYTES + 64 * 1024


class UploadBodyTooLarge(MultiPartException):
    pass


async def bounded_body(request: Request) -> AsyncGenerator[bytes, None]:
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_MULTIPART_BYTES:
            raise UploadBodyTooLarge("Multipart request exceeds the upload limit")
        yield chunk


@router.post(
    "", status_code=201,
    responses={
        400: {"model": APIError, "description": "Malformed multipart upload"},
        409: {"model": APIError, "description": "Session file limit reached"},
        413: {"model": APIError, "description": "Upload size or page limit exceeded"},
        415: {"model": APIError, "description": "Unsupported upload format"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["category", "file"],
                        "properties": {
                            "category": {
                                "type": "string",
                                "enum": [category.value for category in DocumentCategory],
                            },
                            "file": {"type": "string", "format": "binary"},
                        },
                    }
                }
            },
        }
    },
)
async def upload_document(
    request: Request, session_id: UUID, token: Token, sessions: Sessions,
) -> Document:
    # Authorize before reading the body, then recheck inside the write transaction.
    await run_in_threadpool(sessions.get, session_id, token)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type != "multipart/form-data":
        raise HTTPException(415, "Use multipart/form-data")

    parser = MultiPartParser(
        request.headers, bounded_body(request), max_files=1, max_fields=1, max_part_size=128
    )
    try:
        form = await parser.parse()
    except UploadBodyTooLarge:
        raise HTTPException(413, "Multipart request exceeds the upload limit") from None
    except (MultiPartException, FormParserError):
        raise HTTPException(400, "Malformed multipart upload") from None

    try:
        file = form.get("file")
        if not isinstance(file, UploadFile) or not file.filename:
            raise HTTPException(422, "A file field with a filename is required")
        try:
            category = DocumentCategory(form.get("category"))
        except ValueError:
            raise HTTPException(422, "A supported document category is required") from None
        content = await file.read(MAX_FILE_BYTES + 1)
        service: DocumentService = request.app.state.documents
        return await run_in_threadpool(service.upload, session_id, token, category, file.filename, content)
    finally:
        await form.close()


@router.get("")
def list_documents(request: Request, session_id: UUID, token: Token) -> list[Document]:
    service: DocumentService = request.app.state.documents
    return service.list(session_id, token)


@router.delete(
    "/{document_id}", status_code=204, responses={404: {"model": APIError, "description": "Document not found"}},
)
def delete_document(request: Request, session_id: UUID, document_id: UUID, token: Token) -> Response:
    service: DocumentService = request.app.state.documents
    service.delete(session_id, token, document_id)
    return Response(status_code=204)


@router.get(
    "/{document_id}/pages/{page_number}.png",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}, 404: {"model": APIError, "description": "Page not found"}},
)
def page_image(request: Request, session_id: UUID, document_id: UUID, page_number: int, token: Token) -> Response:
    service: DocumentService = request.app.state.documents
    png = service.page_image(session_id, token, document_id, page_number)
    return Response(png, media_type="image/png")
