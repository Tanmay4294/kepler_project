import hashlib
import logging
import secrets
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException

from ..database import Database
from ..models import CreatedSession, DocumentType, Session


logger = logging.getLogger(__name__)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def document_path(storage_dir: Path, document_id: UUID, file_type: DocumentType) -> Path:
    return storage_dir / f"{document_id}.{file_type}"


class SessionService:
    def __init__(self, database: Database, storage_dir: Path, ttl_seconds: int) -> None:
        self.database = database
        self.storage_dir = storage_dir
        self.ttl_seconds = ttl_seconds

    def create(self) -> CreatedSession:
        session_id = uuid4()
        token = secrets.token_urlsafe(32)
        created_at = time.time()
        expires_at = created_at + self.ttl_seconds
        with self.database.transaction(write=True) as connection:
            connection.execute(
                "INSERT INTO sessions (id, token_hash, created_at, expires_at, status) "
                "VALUES (?, ?, ?, ?, 'open')",
                (str(session_id), token_hash(token), created_at, expires_at),
            )
        return CreatedSession(
            id=session_id,
            access_token=token,
            created_at=datetime.fromtimestamp(created_at, UTC),
            expires_at=datetime.fromtimestamp(expires_at, UTC),
            status="open",
        )

    def authorize(
        self, connection: sqlite3.Connection, session_id: UUID, token: str
    ) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM sessions WHERE id = ?", (str(session_id),)
        ).fetchone()
        if row is None or not secrets.compare_digest(row["token_hash"], token_hash(token)):
            raise HTTPException(404, "Session not found")
        if row["status"] != "open" or row["expires_at"] <= time.time():
            raise HTTPException(404, "Session not found")
        return row

    def get(self, session_id: UUID, token: str) -> Session:
        with self.database.transaction() as connection:
            row = self.authorize(connection, session_id, token)
        return Session(
            id=session_id,
            created_at=datetime.fromtimestamp(row["created_at"], UTC),
            expires_at=datetime.fromtimestamp(row["expires_at"], UTC),
            status=row["status"],
        )

    def bump_revision(self, connection: sqlite3.Connection, session_id: UUID) -> None:
        connection.execute(
            "UPDATE sessions SET input_revision = input_revision + 1 WHERE id = ?",
            (str(session_id),),
        )

    def revision(self, session_id: UUID) -> int | None:
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT input_revision FROM sessions WHERE id = ?", (str(session_id),)
            ).fetchone()
        return row["input_revision"] if row is not None else None

    def delete(self, session_id: UUID, token: str) -> None:
        # Commit the state change first so a file removal failure is recoverable.
        with self.database.transaction(write=True) as connection:
            self.authorize(connection, session_id, token)
            connection.execute(
                "UPDATE sessions SET status = 'deleting' WHERE id = ?", (str(session_id),)
            )
        try:
            self._purge(session_id)
        except OSError:
            raise HTTPException(503, "Session deletion is pending cleanup") from None

    def cleanup_expired(self) -> int:
        with self.database.transaction(write=True) as connection:
            connection.execute(
                "UPDATE sessions SET status = 'deleting' WHERE expires_at <= ? AND status = 'open'",
                (time.time(),),
            )
            pending = connection.execute(
                "SELECT id FROM sessions WHERE status = 'deleting'"
            ).fetchall()
        removed = 0
        for row in pending:
            try:
                removed += self._purge(UUID(row["id"]))
            except OSError:
                logger.warning("Session cleanup will retry after a storage error")
        return removed

    def _purge(self, session_id: UUID) -> bool:
        with self.database.transaction(write=True) as connection:
            documents = connection.execute(
                "SELECT id, file_type FROM documents WHERE session_id = ?", (str(session_id),)
            )
            for document in documents:
                document_path(
                    self.storage_dir, UUID(document["id"]), DocumentType(document["file_type"])
                ).unlink(missing_ok=True)
            result = connection.execute(
                "DELETE FROM sessions WHERE id = ? AND status = 'deleting'", (str(session_id),)
            )
        return result.rowcount == 1
