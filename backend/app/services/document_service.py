import json
import sqlite3
from datetime import UTC, datetime
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from fastapi import HTTPException

from ..config import MAX_FILE_BYTES, MAX_FILES, MAX_PAGES
from ..extraction.fields import LABELS, extract_fields
from ..extraction.image_reader import ImageSizeLimit, InvalidImage, read_image
from ..extraction.ocr import discover_tesseract
from ..extraction.pdf_reader import InvalidPDF, PDFPageLimit, read_pdf
from ..extraction.preview import PreviewUnavailable, render_preview
from ..models import Document, DocumentCategory, DocumentType, ExtractionStatus, PageExtraction
from .field_service import insert_fields
from .session_service import SessionService, document_path


EXTENSIONS = {
    ".pdf": DocumentType.PDF, ".jpg": DocumentType.JPEG,
    ".jpeg": DocumentType.JPEG, ".png": DocumentType.PNG,
}


def extraction_status(pages: list[PageExtraction]) -> ExtractionStatus:
    statuses = {page.extraction_status for page in pages}
    if len(statuses) == 1:
        return statuses.pop()
    if ExtractionStatus.EXTRACTED in statuses:
        return ExtractionStatus.PARTIAL
    if ExtractionStatus.PROCESSING_FAILED in statuses:
        return ExtractionStatus.PROCESSING_FAILED
    return ExtractionStatus.OCR_UNAVAILABLE


def read_document(row: sqlite3.Row) -> Document:
    return Document(
        id=row["id"], category=row["category"], original_filename=row["original_filename"],
        size_bytes=row["size_bytes"], page_count=row["page_count"],
        uploaded_at=datetime.fromtimestamp(row["uploaded_at"], UTC),
        extraction_status=row["extraction_status"], blocks=json.loads(row["blocks_json"]),
        file_type=row["file_type"], pages=json.loads(row["pages_json"]),
    )


class DocumentService:
    def __init__(self, sessions: SessionService, tesseract_cmd: str | None) -> None:
        self.sessions = sessions
        self.tesseract_cmd = tesseract_cmd

    def remaining_pages(self, connection: sqlite3.Connection, session_id: UUID, token: str) -> int:
        self.sessions.authorize(connection, session_id, token)
        counts = connection.execute(
            """SELECT COUNT(*) AS files, COALESCE(SUM(page_count), 0) AS pages
               FROM documents WHERE session_id = ?""",
            (str(session_id),),
        ).fetchone()
        if counts["files"] >= MAX_FILES:
            raise HTTPException(409, "Session already contains five files")
        return MAX_PAGES - counts["pages"]

    def upload(
        self, session_id: UUID, token: str, category: DocumentCategory,
        filename: str, content: bytes,
    ) -> Document:
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(413, "File exceeds 10 MiB")
        # Keep the basename for display only. The document ID determines the disk path.
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        file_type = EXTENSIONS.get(PurePosixPath(filename).suffix.lower())
        if file_type is None:
            raise HTTPException(415, "Filename must end in .pdf, .jpg, .jpeg, or .png")
        with self.sessions.database.transaction() as connection:
            allowed_pages = self.remaining_pages(connection, session_id, token)
        if allowed_pages < 1:
            raise HTTPException(413, "Session cannot exceed 30 document pages")
        executable = discover_tesseract(self.tesseract_cmd)
        try:
            if file_type == DocumentType.PDF:
                results = read_pdf(content, executable, allowed_pages)
            else:
                results = [read_image(content, file_type, executable)]
        except (InvalidPDF, InvalidImage) as error:
            raise HTTPException(415, str(error)) from None
        except PDFPageLimit:
            raise HTTPException(413, "Session cannot exceed 30 document pages") from None
        except ImageSizeLimit:
            raise HTTPException(413, "Image dimensions exceed the upload limit") from None

        pages = [result.page for result in results]
        document = Document(
            id=uuid4(), category=category, original_filename=filename, size_bytes=len(content),
            page_count=len(pages), uploaded_at=datetime.now(UTC),
            blocks=[block for result in results for block in result.blocks],
            extraction_status=extraction_status(pages), file_type=file_type, pages=pages,
        )
        fields = extract_fields(document)
        path = document_path(self.sessions.storage_dir, document.id, file_type)
        created_file = False
        try:
            with self.sessions.database.transaction(write=True) as connection:
                if document.page_count > self.remaining_pages(connection, session_id, token):
                    raise HTTPException(413, "Session cannot exceed 30 document pages")

                with path.open("xb") as file:
                    created_file = True
                    file.write(content)
                connection.execute(
                    """INSERT INTO documents
                       (id, session_id, original_filename, category, size_bytes, page_count,
                        extraction_status, blocks_json, uploaded_at, file_type, pages_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        str(document.id), str(session_id), document.original_filename,
                        document.category, document.size_bytes, document.page_count,
                        document.extraction_status,
                        json.dumps([block.model_dump() for block in document.blocks]),
                        document.uploaded_at.timestamp(), document.file_type,
                        json.dumps([page.model_dump() for page in document.pages]),
                    ),
                )
                insert_fields(connection, fields)
                self.sessions.bump_revision(connection, session_id)
        except BaseException:
            if created_file:
                path.unlink(missing_ok=True)
            raise
        return document

    def list(self, session_id: UUID, token: str) -> list[Document]:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            rows = connection.execute(
                "SELECT * FROM documents WHERE session_id = ? ORDER BY uploaded_at, id",
                (str(session_id),),
            ).fetchall()
        return [read_document(row) for row in rows]

    def delete(self, session_id: UUID, token: str, document_id: UUID) -> None:
        """Remove one document, its fields and its stored file so a student can replace it."""
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            row = connection.execute(
                "DELETE FROM documents WHERE id = ? AND session_id = ? RETURNING file_type",
                (str(document_id), str(session_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(404, "Document not found")
            self.sessions.bump_revision(connection, session_id)
        # The record is already gone. If the file cannot be removed now, the cleanup loop retries.
        try:
            document_path(self.sessions.storage_dir, document_id, DocumentType(row["file_type"])).unlink(
                missing_ok=True
            )
        except OSError:
            pass

    def page_image(self, session_id: UUID, token: str, document_id: UUID, page_number: int) -> bytes:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            row = connection.execute(
                "SELECT file_type, page_count FROM documents WHERE id = ? AND session_id = ?",
                (str(document_id), str(session_id)),
            ).fetchone()
        if row is None or not 1 <= page_number <= row["page_count"]:
            raise HTTPException(404, "Page not found")
        file_type = DocumentType(row["file_type"])
        try:
            content = document_path(self.sessions.storage_dir, document_id, file_type).read_bytes()
            return render_preview(content, file_type, page_number)
        except (FileNotFoundError, PreviewUnavailable):
            raise HTTPException(404, "Page not found") from None

    def backfill_fields(self) -> None:
        # Reuse persisted evidence from earlier versions without reopening applicant files.
        with self.sessions.database.transaction(write=True) as connection:
            rows = connection.execute(
                """SELECT d.* FROM documents d JOIN sessions s ON s.id = d.session_id
                   WHERE d.category IN (?, ?) AND s.status = 'open'
                   AND NOT EXISTS (SELECT 1 FROM document_fields f WHERE f.document_id = d.id)""",
                tuple(LABELS),
            )
            for row in rows:
                extracted = extract_fields(read_document(row))
                if extracted:
                    insert_fields(connection, extracted)
                    self.sessions.bump_revision(connection, UUID(row["session_id"]))

    def cleanup_orphans(self) -> None:
        # Serialize with upload transactions so a file being written cannot be mistaken for an orphan.
        with self.sessions.database.transaction(write=True) as connection:
            for path in self.sessions.storage_dir.iterdir():
                try:
                    document_id = UUID(path.stem)
                    file_type = DocumentType(path.suffix[1:])
                except ValueError:
                    continue
                if path.name != document_path(self.sessions.storage_dir, document_id, file_type).name:
                    continue
                row = connection.execute(
                    "SELECT 1 FROM documents WHERE id = ? AND file_type = ?",
                    (str(document_id), file_type),
                ).fetchone()
                if row is None:
                    path.unlink(missing_ok=True)
