import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException

from ..config import MAX_FILE_BYTES, MAX_FILES, MAX_PAGES
from ..extraction.pdf_reader import InvalidPDF, PDFPageLimit, read_pdf
from ..models import Document, DocumentCategory, ExtractionStatus
from .session_service import SessionService, document_path


class DocumentService:
    def __init__(self, sessions: SessionService) -> None:
        self.sessions = sessions

    def upload(
        self, session_id: UUID, token: str, category: DocumentCategory,
        filename: str, content: bytes,
    ) -> Document:
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(413, "File exceeds 10 MiB")
        # Keep the basename for display only. The document ID determines the disk path.
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(415, "Filename must end in .pdf")
        try:
            pdf = read_pdf(content)
        except InvalidPDF as error:
            raise HTTPException(415, str(error)) from None
        except PDFPageLimit:
            raise HTTPException(413, "Session cannot exceed 30 PDF pages") from None

        document = Document(
            id=uuid4(), category=category, original_filename=filename, size_bytes=len(content),
            page_count=pdf.page_count, uploaded_at=datetime.now(UTC), blocks=pdf.blocks,
            extraction_status=ExtractionStatus.EXTRACTED if pdf.blocks else ExtractionStatus.OCR_REQUIRED,
        )
        path = document_path(self.sessions.storage_dir, document.id)
        created_file = False
        try:
            with self.sessions.database.transaction(write=True) as connection:
                self.sessions.authorize(connection, session_id, token)
                counts = connection.execute(
                    """SELECT COUNT(*) AS files, COALESCE(SUM(page_count), 0) AS pages
                       FROM documents WHERE session_id = ?""",
                    (str(session_id),),
                ).fetchone()
                if counts["files"] >= MAX_FILES:
                    raise HTTPException(409, "Session already contains five files")
                if counts["pages"] + pdf.page_count > MAX_PAGES:
                    raise HTTPException(413, "Session cannot exceed 30 PDF pages")

                with path.open("xb") as file:
                    created_file = True
                    file.write(content)
                connection.execute(
                    """INSERT INTO documents
                       (id, session_id, original_filename, category, size_bytes, page_count,
                        extraction_status, blocks_json, uploaded_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        str(document.id), str(session_id), document.original_filename,
                        document.category, document.size_bytes, document.page_count,
                        document.extraction_status,
                        json.dumps([block.model_dump() for block in document.blocks]),
                        document.uploaded_at.timestamp(),
                    ),
                )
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
        return [
            Document(
                id=row["id"], category=row["category"], original_filename=row["original_filename"],
                size_bytes=row["size_bytes"], page_count=row["page_count"],
                uploaded_at=datetime.fromtimestamp(row["uploaded_at"], UTC),
                extraction_status=row["extraction_status"], blocks=json.loads(row["blocks_json"]),
            )
            for row in rows
        ]

    def cleanup_orphans(self) -> None:
        # Serialize with upload transactions so a file being written cannot be mistaken for an orphan.
        with self.sessions.database.transaction(write=True) as connection:
            for path in self.sessions.storage_dir.glob("*.pdf"):
                try:
                    document_id = UUID(path.stem)
                except ValueError:
                    continue
                if path != document_path(self.sessions.storage_dir, document_id):
                    continue
                row = connection.execute(
                    "SELECT 1 FROM documents WHERE id = ?", (str(document_id),)
                ).fetchone()
                if row is None:
                    path.unlink(missing_ok=True)
