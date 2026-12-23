from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


SourceBasis = Literal[
    "scheme_guideline", "prior_cycle_guidance", "current_cycle_notice", "operational_reference"
]


class RulepackUnavailable(RuntimeError):
    """Raised when the versioned rulepack cannot be loaded or is invalid."""


class SourceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    issuer: str
    url: str
    locator: str
    document_ay: str | None = None
    applicable_from_ay: str | None = None
    applicable_to_ay: str | None = None
    basis: SourceBasis
    checked_at: datetime

    @field_validator("id", "title", "issuer", "url", "locator")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Source fields must not be empty")
        return value

    @field_validator("url")
    @classmethod
    def official_https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("Source URLs must use HTTPS")
        return value


class DeadlineRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    local_date: date
    timezone: str = "Asia/Kolkata"
    source_id: str


class Schedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: str
    checked_at: datetime
    stages: dict[str, DeadlineRecord] = Field(default_factory=dict)


class Policies(BaseModel):
    model_config = ConfigDict(extra="forbid")

    r3_approved_mapping: bool = False
    conditional_documents: dict[str, dict[str, str]] = Field(default_factory=dict)


class Rulepack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: str
    academic_year: str
    application_track: str
    schema_version: str = "1"
    income_limit_inr: str = "450000"
    sources: list[SourceRecord]
    schedule: Schedule
    policies: Policies = Field(default_factory=lambda: Policies())

    @field_validator("income_limit_inr")
    @classmethod
    def valid_limit(cls, value: str) -> str:
        try:
            amount = int(value)
        except ValueError as error:
            raise ValueError("income_limit_inr must be a whole number of rupees") from error
        if amount < 0:
            raise ValueError("income_limit_inr must not be negative")
        return value

    def sources_by_id(self) -> dict[str, SourceRecord]:
        return {source.id: source for source in self.sources}

    def deadline_revision(self) -> str | None:
        return self.schedule.revision if self.schedule.stages else None

    def validate_references(self) -> None:
        known = self.sources_by_id()
        if len(known) != len(self.sources):
            raise RulepackUnavailable("Rulepack source IDs must be unique")
        for stage, deadline in self.schedule.stages.items():
            if deadline.source_id not in known:
                raise RulepackUnavailable(f"Deadline {stage} cites an unknown source")


DEFAULT_RULEPACK = "backend/rulepacks/pm-usp-csss-2026-27.yaml"


def load_rulepack(path: Path | str) -> Rulepack:
    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        rulepack = Rulepack.model_validate(raw)
        rulepack.validate_references()
    except (OSError, yaml.YAMLError, ValueError) as error:
        raise RulepackUnavailable(f"No supported rulepack can be loaded: {error}") from None
    return rulepack
