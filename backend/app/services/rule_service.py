from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ..rules.engine import evaluate
from ..rules.rulepack import Rulepack, RulepackUnavailable
from .field_service import FieldService
from .session_service import SessionService


class VerificationInputsChanged(RuntimeError):
    """The session changed while the check was running."""


class RuleService:
    def __init__(
        self, sessions: SessionService, fields: FieldService, rulepack: Rulepack | None,
        rulepack_error: str | None = None, clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.sessions = sessions
        self.fields = fields
        self.rulepack = rulepack
        self.rulepack_error = rulepack_error
        self.clock = clock

    def check(self, session_id: UUID, token: str) -> dict[str, Any]:
        if self.rulepack is None:
            raise RulepackUnavailable(
                self.rulepack_error or "No supported rulepack can be loaded"
            )
        snapshot = self.fields.snapshot(session_id, token)
        now = self.clock() if self.clock is not None else datetime.now(UTC)
        result = evaluate(snapshot, self.rulepack, now=now)
        with self.sessions.database.transaction() as connection:
            session = self.sessions.authorize(connection, session_id, token)
        if session["input_revision"] != snapshot.input_revision:
            raise VerificationInputsChanged("The session inputs changed during the check")
        return result
