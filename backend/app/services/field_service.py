from __future__ import annotations

import json
import sqlite3
import time
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException

from ..extraction.field_values import normalize_value
from ..extraction.fields import candidate_status
from ..field_models import (
    ApplicantAnswers, DocumentField, DocumentReviewRecord, DocumentReviewUpdate, FieldCandidate,
    FieldReview, FieldStatus, FieldUpdate,
)
from ..models import DocumentCategory
from ..rules.engine import DocumentReviewRecord as ReviewState, Snapshot
from .session_service import SessionService


FIELD_QUERY = """
SELECT f.*, d.category FROM document_fields f JOIN documents d ON f.document_id = d.id
WHERE d.session_id = ?
"""
REVIEW_STATUS: dict[str, FieldStatus] = {"confirm": "confirmed", "correct": "corrected", "manual": "manual"}


def insert_fields(connection: sqlite3.Connection, fields: list[DocumentField]) -> None:
    connection.executemany(
        """INSERT INTO document_fields (id, document_id, field_key, candidates_json)
           VALUES (?, ?, ?, ?)""",
        [
            (str(field.id), str(field.document_id), field.key,
             json.dumps([candidate.model_dump(mode="json") for candidate in field.candidates]))
            for field in fields
        ],
    )


def read_field(row: sqlite3.Row) -> DocumentField:
    candidates = [FieldCandidate.model_validate(candidate) for candidate in json.loads(row["candidates_json"])]
    review = FieldReview.model_validate_json(row["review_json"]) if row["review_json"] is not None else None
    return DocumentField(
        id=row["id"], document_id=row["document_id"], key=row["field_key"], category=row["category"],
        candidates=candidates, review=review,
        status=REVIEW_STATUS[review.action] if review else candidate_status(candidates),
    )


def apply_review(field: DocumentField, update: FieldUpdate) -> FieldReview:
    index = update.candidate_index
    if index is not None and index >= len(field.candidates):
        raise HTTPException(422, "Candidate index is out of range")
    if update.transcription_attested and update.action != "correct":
        raise HTTPException(422, "Transcription attestation applies only to a correction")
    if update.action == "confirm":
        if update.value is not None or not field.candidates:
            raise HTTPException(422, "Confirmation requires an extracted candidate and no entered value")
        if index is None:
            if candidate_status(field.candidates) != "pending":
                raise HTTPException(422, "Select a candidate to confirm an ambiguous field")
            index = 0
        normalized = field.candidates[index].normalized_value
        if normalized is None:
            raise HTTPException(422, "Enter a correction for a candidate without a normalized value")
        return FieldReview(action="confirm", candidate_index=index, normalized_value=normalized)

    if update.value is None:
        raise HTTPException(422, "An entered value is required")
    if update.action == "manual" and (field.candidates or index is not None):
        raise HTTPException(422, "Manual entry requires a field without candidates")
    if update.action == "correct" and not field.candidates:
        raise HTTPException(422, "Use manual entry for a field without candidates")
    if update.transcription_attested and index is None:
        raise HTTPException(422, "Attestation needs a linked extracted candidate")
    normalized = normalize_value(field.key, update.value)
    if normalized is None:
        raise HTTPException(422, "Value is not valid for this field")
    return FieldReview(
        action=update.action, candidate_index=index, value=update.value, normalized_value=normalized,
        transcription_attested=update.transcription_attested,
    )


class FieldService:
    def __init__(self, sessions: SessionService) -> None:
        self.sessions = sessions

    def list(self, session_id: UUID, token: str, document_id: UUID | None = None) -> list[DocumentField]:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            if document_id is None:
                rows = connection.execute(FIELD_QUERY + " ORDER BY d.uploaded_at, d.id, f.rowid", (str(session_id),)).fetchall()
            else:
                scope = (str(session_id), str(document_id))
                if connection.execute("SELECT 1 FROM documents WHERE session_id = ? AND id = ?", scope).fetchone() is None:
                    raise HTTPException(404, "Document not found")
                rows = connection.execute(FIELD_QUERY + " AND d.id = ? ORDER BY f.rowid", scope).fetchall()
        return [read_field(row) for row in rows]

    def update(self, session_id: UUID, token: str, field_id: UUID, update: FieldUpdate) -> DocumentField:
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            row = connection.execute(FIELD_QUERY + " AND f.id = ?", (str(session_id), str(field_id))).fetchone()
            if row is None:
                raise HTTPException(404, "Field not found")
            field = read_field(row)
            review = apply_review(field, update)
            serialized = review.model_dump_json()
            if row["review_json"] != serialized:
                connection.execute(
                    "UPDATE document_fields SET review_json = ? WHERE id = ?",
                    (serialized, str(field_id)),
                )
                self.sessions.bump_revision(connection, session_id)
        return field.model_copy(update={"review": review, "status": REVIEW_STATUS[review.action]})

    def get_answers(self, session_id: UUID, token: str) -> ApplicantAnswers:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            row = connection.execute(
                "SELECT answers_json FROM applicant_answers WHERE session_id = ?", (str(session_id),),
            ).fetchone()
        return ApplicantAnswers.model_validate_json(row["answers_json"]) if row else ApplicantAnswers(answers={})

    def put_answers(self, session_id: UUID, token: str, answers: ApplicantAnswers) -> ApplicantAnswers:
        serialized = answers.model_dump_json()
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            existing = connection.execute(
                "SELECT answers_json FROM applicant_answers WHERE session_id = ?", (str(session_id),),
            ).fetchone()
            if existing is None or existing["answers_json"] != serialized:
                connection.execute(
                    """INSERT INTO applicant_answers (session_id, answers_json) VALUES (?, ?)
                       ON CONFLICT(session_id) DO UPDATE SET answers_json = excluded.answers_json""",
                    (str(session_id), serialized),
                )
                self.sessions.bump_revision(connection, session_id)
        return answers

    def list_selections(self, session_id: UUID, token: str) -> list[dict[str, str]]:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            rows = connection.execute(
                "SELECT category, document_id FROM document_selections WHERE session_id = ? ORDER BY category",
                (str(session_id),),
            ).fetchall()
        return [{"category": row["category"], "document_id": row["document_id"]} for row in rows]

    def put_selection(
        self, session_id: UUID, token: str, category: DocumentCategory, document_id: UUID,
    ) -> dict[str, str]:
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            document = connection.execute(
                "SELECT category FROM documents WHERE id = ? AND session_id = ?",
                (str(document_id), str(session_id)),
            ).fetchone()
            if document is None:
                raise HTTPException(404, "Document not found")
            if document["category"] != category:
                raise HTTPException(422, "Document category does not match the selection")
            existing = connection.execute(
                "SELECT document_id FROM document_selections WHERE session_id = ? AND category = ?",
                (str(session_id), category),
            ).fetchone()
            if existing is None or existing["document_id"] != str(document_id):
                connection.execute(
                    """INSERT INTO document_selections (session_id, category, document_id)
                       VALUES (?, ?, ?)
                       ON CONFLICT(session_id, category) DO UPDATE SET document_id = excluded.document_id""",
                    (str(session_id), category, str(document_id)),
                )
                self.sessions.bump_revision(connection, session_id)
        return {"category": str(category), "document_id": str(document_id)}

    def list_reviews(self, session_id: UUID, token: str) -> list[DocumentReviewRecord]:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            rows = connection.execute(
                """SELECT r.document_id, r.type_confirmed, r.legibility
                   FROM document_reviews r JOIN documents d ON d.id = r.document_id
                   WHERE d.session_id = ? ORDER BY d.uploaded_at, d.id""",
                (str(session_id),),
            ).fetchall()
        return [read_review(row) for row in rows]

    def put_review(
        self, session_id: UUID, token: str, document_id: UUID, update: DocumentReviewUpdate,
    ) -> DocumentReviewRecord:
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            document = connection.execute(
                "SELECT 1 FROM documents WHERE id = ? AND session_id = ?",
                (str(document_id), str(session_id)),
            ).fetchone()
            if document is None:
                raise HTTPException(404, "Document not found")
            existing = connection.execute(
                "SELECT type_confirmed, legibility FROM document_reviews WHERE document_id = ?",
                (str(document_id),),
            ).fetchone()
            stored_type = None if update.type_confirmed is None else int(update.type_confirmed)
            if existing is None or existing["type_confirmed"] != stored_type or existing["legibility"] != update.legibility:
                connection.execute(
                    """INSERT INTO document_reviews (document_id, type_confirmed, legibility, reviewed_at)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(document_id) DO UPDATE SET
                         type_confirmed = excluded.type_confirmed,
                         legibility = excluded.legibility,
                         reviewed_at = excluded.reviewed_at""",
                    (str(document_id), stored_type, update.legibility, time.time()),
                )
                self.sessions.bump_revision(connection, session_id)
        return DocumentReviewRecord(
            document_id=document_id, type_confirmed=update.type_confirmed, legibility=update.legibility,
        )

    def snapshot(self, session_id: UUID, token: str) -> Snapshot:
        """Read one consistent server-side snapshot of every check input."""
        from .document_service import read_document

        with self.sessions.database.transaction() as connection:
            session = self.sessions.authorize(connection, session_id, token)
            answers_row = connection.execute(
                "SELECT answers_json FROM applicant_answers WHERE session_id = ?", (str(session_id),),
            ).fetchone()
            document_rows = connection.execute(
                "SELECT * FROM documents WHERE session_id = ? ORDER BY uploaded_at, id", (str(session_id),),
            ).fetchall()
            field_rows = connection.execute(
                FIELD_QUERY + " ORDER BY d.uploaded_at, d.id, f.rowid", (str(session_id),),
            ).fetchall()
            selections = connection.execute(
                "SELECT category, document_id FROM document_selections WHERE session_id = ?",
                (str(session_id),),
            ).fetchall()
            reviews = connection.execute(
                """SELECT r.document_id, r.type_confirmed, r.legibility
                   FROM document_reviews r JOIN documents d ON d.id = r.document_id
                   WHERE d.session_id = ?""",
                (str(session_id),),
            ).fetchall()
        answers = json.loads(answers_row["answers_json"]).get("answers", {}) if answers_row else {}
        return Snapshot(
            session_id=str(session_id),
            expires_at=datetime.fromtimestamp(session["expires_at"], UTC),
            input_revision=session["input_revision"],
            answers=answers,
            documents=[read_document(row) for row in document_rows],
            fields=[read_field(row) for row in field_rows],
            selections={row["category"]: row["document_id"] for row in selections},
            reviews={
                row["document_id"]: ReviewState(
                    document_id=row["document_id"],
                    type_confirmed=None if row["type_confirmed"] is None else bool(row["type_confirmed"]),
                    legibility=row["legibility"],
                )
                for row in reviews
            },
        )


def read_review(row: sqlite3.Row) -> DocumentReviewRecord:
    return DocumentReviewRecord(
        document_id=row["document_id"],
        type_confirmed=None if row["type_confirmed"] is None else bool(row["type_confirmed"]),
        legibility=row["legibility"],
    )
