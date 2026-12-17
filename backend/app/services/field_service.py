import json
import sqlite3
from uuid import UUID

from fastapi import HTTPException

from ..extraction.field_values import normalize_value
from ..extraction.fields import candidate_status
from ..field_models import (
    ApplicantAnswers, DocumentField, FieldCandidate, FieldReview, FieldStatus, FieldUpdate,
)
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
    normalized = normalize_value(field.key, update.value)
    if normalized is None:
        raise HTTPException(422, "Value is not valid for this field")
    return FieldReview(
        action=update.action, candidate_index=index, value=update.value, normalized_value=normalized,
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
            connection.execute(
                "UPDATE document_fields SET review_json = ? WHERE id = ?",
                (review.model_dump_json(), str(field_id)),
            )
        return field.model_copy(update={"review": review, "status": REVIEW_STATUS[review.action]})

    def get_answers(self, session_id: UUID, token: str) -> ApplicantAnswers:
        with self.sessions.database.transaction() as connection:
            self.sessions.authorize(connection, session_id, token)
            row = connection.execute(
                "SELECT answers_json FROM applicant_answers WHERE session_id = ?", (str(session_id),),
            ).fetchone()
        return ApplicantAnswers.model_validate_json(row["answers_json"]) if row else ApplicantAnswers(answers={})

    def put_answers(self, session_id: UUID, token: str, answers: ApplicantAnswers) -> ApplicantAnswers:
        with self.sessions.database.transaction(write=True) as connection:
            self.sessions.authorize(connection, session_id, token)
            connection.execute(
                """INSERT INTO applicant_answers (session_id, answers_json) VALUES (?, ?)
                   ON CONFLICT(session_id) DO UPDATE SET answers_json = excluded.answers_json""",
                (str(session_id), answers.model_dump_json()),
            )
        return answers
