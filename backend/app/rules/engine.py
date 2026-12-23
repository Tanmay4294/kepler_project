from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..field_models import DocumentField, FieldKey
from ..models import Document, DocumentCategory, ExtractionStatus
from .rulepack import Rulepack, SourceRecord


RULE_ORDER = tuple(f"R{number}" for number in range(1, 12))
STATUS_KEYS = (
    "passed", "needs_attention", "manual_review", "insufficient_information", "not_applicable",
)
ALLOWED_BENEFIT_STAGES = {"none", "applied_only", "receiving", "unsure"}
COVERED_BENEFIT_TYPES = {"merit_or_state_scholarship", "fee_waiver_or_reimbursement"}
OTHER_BENEFIT_TYPES = {"other_welfare", "mixed_or_unsure"}
BENEFIT_LABELS = {
    "merit_or_state_scholarship": "another merit or state scholarship",
    "fee_waiver_or_reimbursement": "a fee waiver or reimbursement",
    "other_welfare": "another welfare benefit",
    "mixed_or_unsure": "one or more benefits whose type is unclear",
}
MONTH_NAMES = (
    "", "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
DECLARED_INCOME = re.compile(r"\d+(?:\.\d{1,2})?")
JS_SAFE_INTEGER = 9_007_199_254_740_991
INR = "INR"


@dataclass
class DocumentReviewRecord:
    document_id: str
    type_confirmed: bool | None
    legibility: str


@dataclass
class Snapshot:
    session_id: str
    expires_at: datetime
    input_revision: int
    answers: dict[str, Any]
    documents: list[Document]
    fields: list[DocumentField]
    selections: dict[str, str] = field(default_factory=dict)
    reviews: dict[str, DocumentReviewRecord] = field(default_factory=dict)


@dataclass
class ReviewedField:
    usable: bool
    reason: str | None
    value: str | None = None          # comparison text (original candidate text or attested correction)
    normalized: str | None = None     # normalized value for amounts and ISO dates
    evidence: dict[str, Any] | None = None


def _nfc_simple_case(value: str) -> str:
    text = unicodedata.normalize("NFC", value)
    folded = "".join(ch.casefold() if len(ch.casefold()) == 1 else ch for ch in text)
    return " ".join(folded.split())


def compare_names(left: str, right: str) -> bool:
    return _nfc_simple_case(left) == _nfc_simple_case(right)


def compare_rolls(left: str, right: str) -> bool:
    return left.strip() == right.strip()


def parse_declared_income(value: Any) -> Decimal | None:
    """Accept an exact INR decimal string or a legacy whole-rupee safe integer."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        if 0 <= value <= JS_SAFE_INTEGER:
            return Decimal(value)
        return None
    if isinstance(value, str):
        text = value.strip()
        if not DECLARED_INCOME.fullmatch(text):
            return None
        try:
            amount = Decimal(text)
        except InvalidOperation:
            return None
        return amount if amount >= 0 else None
    return None


def parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_decimal(value: str | None) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _tz(name: str) -> timezone | ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        if name == "Asia/Kolkata":
            return timezone(timedelta(hours=5, minutes=30), name="IST")
        return timezone.utc


def _format_date(value: date) -> str:
    return f"{value.day} {MONTH_NAMES[value.month]} {value.year}"


def _display_value(value: Any) -> Any:
    if isinstance(value, (str, bool, int, float)) or value is None:
        return value
    return str(value)


class Evaluator:
    def __init__(self, snapshot: Snapshot, rulepack: Rulepack, now: datetime) -> None:
        self.snapshot = snapshot
        self.rulepack = rulepack
        self.now = now.astimezone(UTC)
        self.answers = snapshot.answers
        self.findings: list[dict[str, Any]] = []
        self.documents = snapshot.documents
        self.fields = snapshot.fields

    # ---------- evidence helpers ----------

    def questionnaire(self, key: str, label: str, value: Any = ...) -> dict[str, Any]:
        if value is ...:
            value = self.answers.get(key)
        return {"kind": "questionnaire", "key": key, "label": label, "value": _display_value(value)}

    def candidate_location(self, field: DocumentField, index: int) -> dict[str, Any] | None:
        if index < 0 or index >= len(field.candidates):
            return None
        candidate = field.candidates[index]
        evidence = candidate.evidence
        geometry = None
        document = self.document(str(field.document_id))
        if document is not None:
            page = next((item for item in document.pages if item.page_number == evidence.page_number), None)
            if page is not None and page.page_width and page.page_height:
                geometry = {
                    "bbox": [float(value) for value in evidence.bbox],
                    "page_width": float(page.page_width),
                    "page_height": float(page.page_height),
                }
        return {
            "document_id": str(field.document_id),
            "field_id": str(field.id),
            "field_key": str(field.key),
            "candidate_index": index,
            "original_value": candidate.original_value,
            "candidate_normalized_value": candidate.normalized_value,
            "page_number": evidence.page_number,
            "geometry": geometry,
            "extraction_method": str(evidence.extraction_method),
            "ocr_confidence": evidence.ocr_confidence,
        }

    def document_status(self, document: Document, page_number: int | None = None) -> dict[str, Any]:
        return {
            "kind": "document_status",
            "document_id": str(document.id),
            "category": str(document.category),
            "extraction_status": str(document.extraction_status),
            "page_number": page_number,
        }

    def document_review(self, document: Document) -> dict[str, Any] | None:
        review = self.snapshot.reviews.get(str(document.id))
        if review is None:
            return None
        return {
            "kind": "applicant_document_review",
            "document_id": str(document.id),
            "category": str(document.category),
            "type_confirmed": review.type_confirmed,
            "legibility": review.legibility,
        }

    def reviewed_field(
        self, field: DocumentField | None, label: str, *, require_attestation: bool = True
    ) -> ReviewedField:
        if field is None:
            return ReviewedField(False, "field_missing")
        review = field.review
        if review is None or field.status in {"missing", "pending", "ambiguous"}:
            return ReviewedField(False, "field_review_pending")
        if review.action == "manual":
            evidence = {
                "kind": "manual_value", "field_id": str(field.id), "field_key": str(field.key),
                "label": label, "applicant_entered_value": review.value or "",
            }
            return ReviewedField(False, "manual_value", evidence=evidence)
        if review.action == "confirm":
            index = review.candidate_index
            location = self.candidate_location(field, index) if index is not None else None
            if location is None:
                return ReviewedField(False, "invalid_candidate_link")
            candidate = field.candidates[index]
            if candidate.normalized_value is None:
                return ReviewedField(False, "candidate_unnormalized")
            evidence = {
                "kind": "confirmed_candidate", "label": label,
                "reviewed_value": candidate.original_value, "candidate": location,
            }
            return ReviewedField(
                True, None, value=candidate.original_value,
                normalized=candidate.normalized_value, evidence=evidence,
            )
        # Corrected value. It needs a valid candidate link and an explicit attestation
        # before it can support a document-backed decision.
        index = review.candidate_index
        location = self.candidate_location(field, index) if index is not None and index < len(field.candidates) else None
        evidence = {
            "kind": "corrected_candidate", "label": label,
            "applicant_corrected_value": review.value or "",
            "transcription_attested": bool(review.transcription_attested),
            "original_candidate": location,
        }
        if location is None:
            return ReviewedField(False, "invalid_candidate_link", evidence=evidence)
        if require_attestation and not review.transcription_attested:
            return ReviewedField(False, "unattested_correction", evidence=evidence)
        if review.normalized_value is None or not review.value:
            return ReviewedField(False, "correction_invalid", evidence=evidence)
        return ReviewedField(
            True, None, value=review.value, normalized=review.normalized_value, evidence=evidence,
        )

    # ---------- lookup helpers ----------

    def document(self, document_id: str) -> Document | None:
        return next((item for item in self.documents if str(item.id) == document_id), None)

    def documents_in(self, category: str) -> list[Document]:
        return [item for item in self.documents if str(item.category) == category]

    def select_document(self, category: str) -> tuple[Document | None, str | None]:
        docs = self.documents_in(category)
        if not docs:
            return None, "missing"
        if len(docs) == 1:
            return docs[0], None
        selected = self.snapshot.selections.get(category)
        if selected:
            match = next((item for item in docs if str(item.id) == selected), None)
            if match is not None:
                return match, None
        return None, "competing"

    def field_for(self, document: Document, key: FieldKey) -> DocumentField | None:
        return next(
            (item for item in self.fields
             if str(item.document_id) == str(document.id) and item.key == key),
            None,
        )

    # ---------- finding helpers ----------

    def add(
        self, rule_id: str, check_key: str, status: str, reason_code: str, title: str,
        message: str, next_step: str, source_ids: list[str],
        evidence: list[dict[str, Any]] | None = None,
    ) -> None:
        self.findings.append({
            "id": str(uuid4()),
            "rule_id": rule_id,
            "check_key": check_key,
            "status": status,
            "reason_code": reason_code,
            "title": title,
            "message": message,
            "next_step": next_step,
            "source_ids": list(source_ids),
            "evidence": [item for item in (evidence or []) if item is not None],
        })

    # ---------- scope gate ----------

    def scope_state(self) -> str:
        track = self.answers.get("application_track")
        ay = self.answers.get("application_ay")
        if track is None or ay is None:
            return "missing"
        if track == self.rulepack.application_track and ay == self.rulepack.academic_year:
            return "in_scope"
        if track in {"unsure", "", None} or ay in {"unsure", "", None}:
            return "missing"
        return "outside"

    def scope_findings(self, state: str) -> None:
        titles = {rule: rule_title(rule) for rule in RULE_ORDER}
        sources = {rule: rule_sources(rule) for rule in RULE_ORDER}
        for rule in RULE_ORDER:
            evidence = [
                self.questionnaire("application_track", "Application track", self.answers.get("application_track")),
                self.questionnaire("application_ay", "Academic year", self.answers.get("application_ay")),
            ]
            if state == "missing":
                self.add(
                    rule, "scope", "insufficient_information", "scope_missing",
                    f"Application scope is needed for {titles[rule]}",
                    "Tell FormGuard whether this is a fresh application for AY 2026-27. "
                    "This rulepack covers fresh applications for that year only.",
                    "Confirm the application track and academic year, then run the check again.",
                    sources[rule][:1], evidence,
                )
            else:
                self.add(
                    rule, "scope", "not_applicable", "outside_rulepack_scope",
                    f"{titles[rule]} is outside this rulepack's scope",
                    "This rulepack covers fresh applications for AY 2026-27 only. "
                    "It does not evaluate renewal or other cycles.",
                    "Use the official scheme rules for your application cycle.",
                    sources[rule][:1], evidence,
                )

    # ---------- rules ----------

    def rule_r1(self) -> None:
        value = self.answers.get("board_list")
        if value == "yes":
            reason, message = "reported_listed", (
                "You reported that you are above the 80th percentile for your board and stream. "
                "Raw marks or percentage do not establish placement on a board merit list."
            )
        elif value == "no":
            reason, message = "reported_not_listed", (
                "You reported that you are not on the qualifying board list. "
                "This is a self-report only. Check the official list for your board, stream and year."
            )
        elif value == "unsure":
            reason, message = "reported_unsure", (
                "You reported that you are not sure about your board percentile. "
                "The 80th percentile is not the same as 80% marks."
            )
        else:
            reason, message = "not_declared", (
                "You have not reported your board percentile. "
                "FormGuard cannot confirm the 80th percentile requirement from marks or percentage."
            )
        evidence = [self.questionnaire("board_list", "Above 80th percentile (self-report)", value)]
        for key, label in (("board", "Board"), ("stream", "Stream"), ("class_xii_completion_ay", "Class XII completion year")):
            if self.answers.get(key) not in (None, ""):
                evidence.append(self.questionnaire(key, label))
        self.add(
            "R1", "board_percentile", "manual_review", reason,
            "Check your board percentile on the official list",
            message,
            "Check the official qualifying list for your Class XII board, stream and year. "
            "If board details are absent, identify them first. Ask the board or its nodal officer "
            "if the relevant list is unavailable.",
            ["G-4-i", "F-Q10a", "F-Q1"], evidence,
        )

    def rule_r2(self) -> None:
        course = self.answers.get("course")
        course_text = course.strip().lower() if isinstance(course, str) else ""
        evidence = [self.questionnaire("course", "Course type declared", course)]
        if course_text == "regular":
            self.add(
                "R2", "regular_degree", "passed", "declared_regular",
                "Regular degree course declared",
                "Your declared course type is a regular degree. This checks your declaration only.",
                "Confirm the course details in NSP.", ["G-4-ii", "F-Q1"], evidence,
            )
        elif course_text in {"distance", "correspondence", "diploma"}:
            self.add(
                "R2", "regular_degree", "needs_attention", f"declared_{course_text}",
                "Declared course is not a regular degree",
                "You declared a distance, correspondence or diploma course. The scheme is for regular degree courses.",
                "Verify the selection with your institute and check the scheme guidelines.",
                ["G-4-ii", "F-Q1"], evidence,
            )
        else:
            self.add(
                "R2", "regular_degree", "insufficient_information", "course_unknown",
                "Course type needs confirmation",
                "Confirm whether your course is a regular degree, distance/correspondence or a diploma.",
                "Confirm whether your course is a regular degree, distance/correspondence or a diploma.",
                ["G-4-ii", "F-Q1"], evidence,
            )

    def rule_r3(self) -> None:
        keys = ("gap_year", "first_year_admission", "admission_ay", "class_xii_completion_ay", "board_session")
        evidence = [
            self.questionnaire(key, {
                "gap_year": "Gap year after Class XII",
                "first_year_admission": "First year of current course",
                "admission_ay": "Admission academic year",
                "class_xii_completion_ay": "Class XII completion year",
                "board_session": "Class XII board session",
            }[key])
            for key in keys if self.answers.get(key) not in (None, "")
        ]
        gap = self.answers.get("gap_year")
        first = self.answers.get("first_year_admission")
        admission = self.answers.get("admission_ay")
        completion = self.answers.get("class_xii_completion_ay")
        session = self.answers.get("board_session")
        sources = ["F-Q1", "F-Q10a", "F-Q24"]
        if gap not in {"yes", "no"} or first not in {"yes", "no"} or not admission or not completion:
            self.add(
                "R3", "gap_and_fresh_pathway", "insufficient_information", "timing_missing",
                "Provide your admission and Class XII timing",
                "The gap-year and fresh-pathway check needs the gap answer, first-year status, "
                "admission academic year and Class XII completion year.",
                "Provide or reconcile the admission and completion details, including the board session where relevant.",
                sources, evidence,
            )
            return
        if session in {"unusual", "compartment", "unsure"}:
            self.add(
                "R3", "gap_and_fresh_pathway", "manual_review", "board_calendar_review",
                "Confirm the gap-year and sector rules with NSP",
                "Your board session is not an ordinary session. A calendar year printed on a marksheet "
                "cannot establish the academic cycle by itself.",
                "Confirm the treatment of your session with NSP or your institute.",
                sources, evidence,
            )
            return
        mapping = self.rulepack.policies.r3_approved_mapping
        if not mapping:
            self.add(
                "R3", "gap_and_fresh_pathway", "manual_review", "policy_unconfirmed",
                "Confirm the gap-year and fresh-pathway rules with NSP",
                "The older FAQ describes a gap-free first-year pathway. Current AY 2026-27 cohort and "
                "exception policy is not confirmed in this rulepack, so FormGuard cannot pass or fail this check.",
                "Confirm the treatment of your session with NSP or your institute.",
                sources, evidence,
            )
            return
        meets = gap == "no" and first == "yes"
        if meets:
            self.add(
                "R3", "gap_and_fresh_pathway", "passed", "pathway_meets_approved_policy",
                "Declared timeline meets the configured pathway",
                "Your declared answers meet the configured fresh pathway policy.",
                "Confirm the portal's fresh application details.", sources, evidence,
            )
        else:
            self.add(
                "R3", "gap_and_fresh_pathway", "needs_attention", "pathway_conflicts_approved_policy",
                "Declared timeline conflicts with the configured pathway",
                "Your declared timeline conflicts with the configured fresh pathway policy.",
                "Verify the record and seek clarification before submitting.", sources, evidence,
            )

    def rule_r4(self) -> None:
        limit = Decimal(self.rulepack.income_limit_inr)
        self.add(*self._r4_result(limit))  # type: ignore[arg-type]

    def _r4_result(self, limit: Decimal) -> tuple:
        sources = ["G-4-v", "F-Q19", "F-Q1"]
        raw_declaration = self.answers.get("income")
        declaration = parse_declared_income(raw_declaration)
        evidence: list[dict[str, Any]] = [
            self.questionnaire("income", "Declared gross annual family income (INR)", raw_declaration)
        ]
        if "income_basis_confirmed" in self.answers:
            evidence.append(self.questionnaire(
                "income_basis_confirmed", "Certificate is for my family and shows gross annual income",
                self.answers.get("income_basis_confirmed"),
            ))
        document, state = self.select_document("income_certificate")
        if state == "competing":
            return (
                "R4", "income", "manual_review", "competing_documents",
                "Select the income certificate to compare",
                "More than one income certificate is uploaded and none is selected. "
                "FormGuard does not choose the newest upload or the highest score.",
                "Check which certificate and annual family income basis apply. Select the relevant document or consult the issuer.",
                sources, evidence,
            )
        if declaration is None:
            return (
                "R4", "income", "insufficient_information", "declaration_missing_or_invalid",
                "Enter your gross annual family income",
                "Enter an exact nonnegative rupee amount for one year, with up to two decimal places. "
                "Floating-point values are not accepted.",
                "Supply the declaration and review the annual gross family income on the certificate. "
                "R7 reports any missing upload separately.",
                sources, evidence,
            )
        if document is None:
            return (
                "R4", "income", "insufficient_information", "certificate_missing",
                "Review the annual income on your certificate",
                "No family income certificate is uploaded.",
                "Supply the declaration and review the annual gross family income on the certificate. "
                "R7 reports any missing upload separately.",
                sources, evidence,
            )
        income_field = self.field_for(document, FieldKey.ANNUAL_FAMILY_INCOME)
        reviewed = self.reviewed_field(income_field, "Annual family income")
        evidence.append(self.document_status(document, None))
        if reviewed.evidence is not None:
            evidence.append(reviewed.evidence)
        if not reviewed.usable:
            messages = {
                "manual_value": (
                    "The income amount was entered manually. A manual entry cannot satisfy a reviewed "
                    "document-field requirement.",
                ),
                "unattested_correction": (
                    "The corrected income amount is not attested. Tick the attestation to cite the "
                    "highlighted place on the certificate.",
                ),
                "invalid_candidate_link": "The corrected income amount is not linked to a usable extracted candidate.",
                "candidate_unnormalized": "The extracted income amount is ambiguous and needs an explicit correction.",
            }
            return (
                "R4", "income", "insufficient_information", f"income_{reviewed.reason}",
                "The certificate income needs review",
                messages.get(reviewed.reason, "Review the annual gross family income on the certificate."),
                "Supply the declaration and review the annual gross family income on the certificate. "
                "R7 reports any missing upload separately.",
                sources, evidence,
            )
        reviewed_amount = _parse_decimal(reviewed.normalized)
        if reviewed_amount is None:
            return (
                "R4", "income", "insufficient_information", "income_value_invalid",
                "The reviewed income amount is not usable",
                "The reviewed certificate amount is not a valid rupee amount.",
                "Review the annual gross family income on the certificate or correct it.",
                sources, evidence,
            )
        basis = self.answers.get("income_basis_confirmed")
        if basis != "yes":
            return (
                "R4", "income", "manual_review", "basis_or_family_unconfirmed",
                "Check the certificate basis and family linkage",
                "FormGuard needs confirmation that the selected certificate is for your family and shows "
                "gross annual income on a comparable basis for the same period. Monthly or net-only "
                "amounts are not converted or annualized.",
                "Check which certificate and annual family income basis apply. Select the relevant document or consult the issuer.",
                sources, evidence,
            )
        if declaration != reviewed_amount:
            extra = (
                " The reviewed certificate amount is also above INR 450000."
                if reviewed_amount > limit else ""
            )
            return (
                "R4", "income", "needs_attention", "declared_reviewed_disagree",
                "Declared income differs from the certificate",
                f"Your declared income is {INR} {declaration} and the reviewed certificate shows "
                f"{INR} {reviewed_amount}.{extra}",
                "Recheck both against the certificate and correct the wrong value.",
                sources, evidence,
            )
        if reviewed_amount > limit:
            return (
                "R4", "income", "needs_attention", "above_income_limit",
                "Family income is above the published limit",
                f"Your declared and reviewed annual family income is {INR} {reviewed_amount}, "
                f"above the published limit of {INR} {limit}.",
                "Verify the figure and consult the official scheme guidance.",
                sources, evidence,
            )
        return (
            "R4", "income", "passed", "within_income_limit",
            "Family income agrees and is within the limit",
            f"Your declared and reviewed annual family income agree at {INR} {reviewed_amount}, "
            f"at or below the published limit of {INR} {limit}.",
            "Keep the official certificate for submission.",
            sources, evidence,
        )

    def rule_r5(self) -> None:
        sources = ["G-4-iv", "F-Q1", "F-Q28", "A-Q3"]
        stage = self.answers.get("other_benefit_stage")
        received = self.answers.get("received_benefit_type")
        received = received if isinstance(received, str) and received else None
        evidence = [self.questionnaire("other_benefit_stage", "Other scholarship or benefit status", stage)]
        if received is not None:
            evidence.append(self.questionnaire("received_benefit_type", "Benefit being received", received))
        if not isinstance(stage, str) or stage not in ALLOWED_BENEFIT_STAGES:
            legacy = self.answers.get("other_scholarship")
            message = (
                "The older yes/no answer does not distinguish applying for a benefit from receiving one."
                if legacy is not None else "Tell FormGuard whether you are receiving, applied for, or not using another benefit."
            )
            self.add(
                "R5", "other_benefits", "insufficient_information",
                "legacy_benefit_answer" if legacy is not None else "benefit_stage_missing",
                "Complete the other scholarship and fee benefit answer",
                message,
                "Complete the declaration and distinguish applying from receiving or using a benefit.",
                sources, evidence,
            )
            return
        if stage == "receiving" and received not in COVERED_BENEFIT_TYPES | OTHER_BENEFIT_TYPES:
            self.add(
                "R5", "other_benefits", "insufficient_information", "received_type_missing",
                "Tell us what benefit you are receiving",
                "You reported that you are receiving a benefit. State the type of benefit you receive.",
                "Complete the declaration and distinguish applying from receiving or using a benefit.",
                sources, evidence,
            )
            return
        if stage != "receiving" and received is not None:
            self.add(
                "R5", "other_benefits", "insufficient_information", "received_type_without_receiving",
                "Benefit type conflicts with the benefit status",
                "You supplied a received benefit type but did not report that you are receiving it.",
                "Complete the declaration and distinguish applying from receiving or using a benefit.",
                sources, evidence,
            )
            return
        if stage == "receiving" and received in COVERED_BENEFIT_TYPES:
            self.add(
                "R5", "other_benefits", "needs_attention", "covered_benefit_reported",
                "You reported another scholarship or fee benefit",
                f"You reported that you are receiving {BENEFIT_LABELS[received]}. The CSSS guidelines "
                "list other scholarships and fee benefits as a condition to review.",
                "Review the identified benefit with the scheme authority.",
                sources, evidence,
            )
            return
        if stage == "receiving" or stage == "unsure":
            self.add(
                "R5", "other_benefits", "manual_review", "benefit_type_or_receipt_unclear",
                "Check whether your other benefit affects CSSS",
                "Your benefit type or receipt status needs a scheme-specific review. "
                "Applying for a benefit is not the same as receiving it.",
                "Verify the benefit type, timing and scheme-specific compatibility with the scheme authority.",
                sources, evidence,
            )
            return
        self.add(
            "R5", "other_benefits", "passed", "no_overlapping_receipt",
            "No other benefit receipt reported",
            "You reported that you are not receiving another scholarship or fee benefit."
            + (" Applying only is not receiving." if stage == "applied_only" else ""),
            "Follow NSP's separate rules about how many applications you may submit.",
            sources, evidence,
        )

    def rule_r6(self) -> None:
        evidence = []
        for key, label in (("institute_name", "Institute name"), ("aishe_code", "AISHE code")):
            if self.answers.get(key) not in (None, ""):
                evidence.append(self.questionnaire(key, label))
        self.add(
            "R6", "institute_recognition", "manual_review", "external_lookup_required",
            "Check your institute's recognition and AISHE status",
            "FormGuard cannot verify your institute's recognition by the applicable regulator or its "
            "AISHE status. A self-reported code or active listing is not proof.",
            "Check recognition with the applicable regulator and confirm your institute's exact AISHE "
            "record and status. Ask your institute if either result is unclear.",
            ["G-4-iii", "F-Q18", "F-Q29", "I-AISHE"], evidence,
        )

    def rule_r7(self) -> None:
        self._r7_baseline("marksheet", "Class XII marksheet", ["G-4-v", "F-Q19"])
        self._r7_baseline("income_certificate", "Family income certificate", ["G-4-v", "F-Q19"])
        mapping = self.rulepack.policies.conditional_documents

        category_map = mapping.get("category_certificate", {})
        category = self.answers.get("category")
        category_value = str(category).lower() if isinstance(category, str) else ""
        condition = category_map.get(category_value)
        category_evidence = [self.questionnaire("category", "Category declared", category)] if category is not None else []
        self._r7_conditional(
            "category_certificate", "Category certificate", condition, category_evidence,
            ["F-Q19"],
            disclosure="Tell us which reservation basis you intend to claim, if any.",
        )

        disability_map = mapping.get("disability_certificate", {})
        disability = self.answers.get("has_disability")
        if disability is True:
            disability_condition = disability_map.get("true", "manual_review")
        elif disability is False:
            disability_condition = disability_map.get("false", "not_applicable")
        else:
            disability_condition = None
        disability_evidence = (
            [self.questionnaire("has_disability", "Disability declared", disability)]
            if disability is not None else []
        )
        self._r7_conditional(
            "disability_certificate", "Disability certificate", disability_condition,
            disability_evidence, ["F-Q19", "N-UDID"],
            disclosure="Tell us whether you claim a disability reservation basis on NSP.",
            manual_message=(
                "Current CSSS instructions for disability certificates and UDID consent must be "
                "confirmed. Disability consent and uploading a certificate are separate steps."
            ),
        )

    def _r7_baseline(self, category: str, label: str, sources: list[str]) -> None:
        document, state = self.select_document(category)
        key = f"document_{category}"
        if state == "missing":
            self.add(
                "R7", key, "needs_attention", "document_missing",
                f"{label} is missing",
                f"A fresh CSSS application needs a {label.lower()}, and none is uploaded.",
                "Add the document or confirm the correct official workflow for your circumstances.",
                sources, [],
            )
            return
        if state == "competing":
            self.add(
                "R7", key, "manual_review", "select_document",
                f"Choose the {label.lower()} to check",
                f"More than one {label.lower()} is uploaded. FormGuard does not choose automatically.",
                "Inspect the preview and keep one clear copy of this document.",
                sources, [self.document_status(doc, None) for doc in self.documents_in(category)],
            )
            return
        assert document is not None
        evidence = [self.document_status(document, None)]
        review = self.document_review(document)
        if review:
            evidence.append(review)
        status, reason, title, message, next_step = self._r7_outcome(document)
        self.add("R7", key, status, reason, f"{label}: {title}", message, next_step, sources, evidence)

    def _r7_conditional(
        self, category: str, label: str, condition: str | None,
        evidence: list[dict[str, Any]], sources: list[str], *, disclosure: str,
        manual_message: str | None = None,
    ) -> None:
        key = f"document_{category}"
        if condition == "not_applicable":
            self.add(
                "R7", key, "not_applicable", "document_not_required",
                f"{label} does not apply to your answer",
                f"This conditional upload is not required for the answer you gave. Update the answer if your claim changes.",
                "Update the answer if the claim changes.",
                sources, evidence,
            )
            return
        if condition is None:
            self.add(
                "R7", key, "insufficient_information", "applicability_unknown",
                f"{label} applicability needs an answer",
                disclosure,
                disclosure, sources, evidence,
            )
            return
        if condition == "manual_review":
            self.add(
                "R7", key, "manual_review", "applicability_policy_unconfirmed",
                f"Confirm the {label.lower()} instructions",
                manual_message or f"Confirm current CSSS instructions for the {label.lower()}.",
                "Confirm the current CSSS instructions for this claim.",
                sources, evidence,
            )
            return
        # Required from this point.
        document, state = self.select_document(category)
        base_evidence = list(evidence)
        if state == "missing":
            self.add(
                "R7", key, "needs_attention", "document_missing",
                f"{label} is missing",
                f"You declared a claim that needs a {label.lower()}, and none is uploaded.",
                "Add the document or confirm the correct official workflow for your circumstances.",
                sources, base_evidence,
            )
            return
        if state == "competing":
            self.add(
                "R7", key, "manual_review", "select_document",
                f"Choose the {label.lower()} to check",
                f"More than one {label.lower()} is uploaded. FormGuard does not choose automatically.",
                "Inspect the preview and keep one clear copy of this document.",
                sources, base_evidence + [self.document_status(doc, None) for doc in self.documents_in(category)],
            )
            return
        assert document is not None
        base_evidence.append(self.document_status(document, None))
        review = self.document_review(document)
        if review:
            base_evidence.append(review)
        status, reason, title, message, next_step = self._r7_outcome(document)
        self.add("R7", key, status, reason, f"{label}: {title}", message, next_step, sources, base_evidence)

    def _r7_outcome(self, document: Document) -> tuple[str, str, str, str, str]:
        review = self.snapshot.reviews.get(str(document.id))
        if review is not None:
            if review.legibility == "unreadable":
                return (
                    "needs_attention", "document_illegible", "The document is unreadable",
                    "You marked this document as unreadable.",
                    "Replace it with a clearer, complete copy.",
                )
            if review.type_confirmed is False:
                return (
                    "manual_review", "document_identity_unclear",
                    "The document identity is unclear",
                    "You did not confirm that this file is the correct document type.",
                    "Inspect the preview. Confirm the correct readable document, supply a clearer copy, or retry processing.",
                )
            if review.legibility == "readable" and review.type_confirmed is True:
                return (
                    "passed", "document_readable",
                    "A readable copy is present",
                    "You confirmed the document type and that the relevant content is readable.",
                    "Follow the NSP upload and verification instructions.",
                )
        status = document.extraction_status
        if status == ExtractionStatus.EXTRACTED:
            return (
                "passed", "document_readable",
                "A readable copy is present",
                "Text was read from every page. This shows readability only, not authenticity.",
                "Follow the NSP upload and verification instructions.",
            )
        if status == ExtractionStatus.UNREADABLE:
            return (
                "needs_attention", "document_illegible",
                "The document appears unreadable",
                "No usable text could be read from this copy. An OCR failure alone does not prove unreadability, "
                "so inspect the preview before replacing it.",
                "Replace it with a clearer, complete copy.",
            )
        return (
            "manual_review", "processing_or_identity_unclear",
            "Inspect this document before you rely on it",
            "Processing was partial, OCR was unavailable, or the document identity or legibility is not confirmed.",
            "Inspect the preview. Confirm the correct readable document, supply a clearer copy, or retry processing.",
        )

    def rule_r8(self) -> None:
        sources = ["F-Q15a"]
        document, state = self.select_document("marksheet")
        checks = (
            ("student_name", "application_student_name", "Student name", FieldKey.STUDENT_NAME),
            ("father_name", "application_father_name", "Father's name", FieldKey.FATHER_NAME),
            ("roll_number", "application_roll_number", "Roll number", FieldKey.ROLL_NUMBER),
        )
        if state == "competing":
            for check_key, app_key, label, _ in checks:
                self.add(
                    "R8", check_key, "manual_review", "select_marksheet",
                    f"Select the marksheet to compare {label.lower()}",
                    "More than one plausible marksheet is uploaded and none is selected. "
                    "FormGuard does not guess which one applies.",
                    "Select the marksheet for this application before comparing the recorded details.",
                    sources,
                    [self.questionnaire(app_key, label, self.answers.get(app_key))],
                )
            return
        for check_key, app_key, label, field_key in checks:
            intended = self.answers.get(app_key)
            intended_evidence = self.questionnaire(app_key, f"Intended {label.lower()}", intended)
            if document is None:
                self.add(
                    "R8", check_key, "insufficient_information", "marksheet_missing",
                    f"{label} cannot be checked without a marksheet",
                    "No Class XII marksheet is uploaded, so FormGuard cannot compare this value.",
                    "Enter the intended value, then review the matching field on your marksheet. "
                    "If you only have a roll card, consult NSP about its use.",
                    sources, [intended_evidence],
                )
                continue
            if not isinstance(intended, str) or not intended.strip():
                self.add(
                    "R8", check_key, "insufficient_information", "intended_value_missing",
                    f"{label} is not entered",
                    "Enter the value exactly as you intend to submit it in the application.",
                    "Enter the intended value, then review the matching field on your marksheet. "
                    "If you only have a roll card, consult NSP about its use.",
                    sources, [intended_evidence],
                )
                continue
            field = self.field_for(document, field_key)
            reviewed = self.reviewed_field(field, label)
            evidence = [intended_evidence]
            if reviewed.evidence is not None:
                evidence.append(reviewed.evidence)
            if reviewed.usable and reviewed.value is not None:
                same = (
                    compare_rolls(intended, reviewed.value) if field_key == FieldKey.ROLL_NUMBER
                    else compare_names(intended, reviewed.value)
                )
                if same:
                    self.add(
                        "R8", check_key, "passed", "values_match",
                        f"{label} matches the marksheet",
                        f"Your intended {label.lower()} agrees with the reviewed marksheet value under "
                        "FormGuard's local comparison. This does not establish official verification.",
                        "Confirm the exact value when applying.",
                        sources, evidence,
                    )
                else:
                    hint = ""
                    if field_key != FieldKey.ROLL_NUMBER:
                        ratio = SequenceMatcher(
                            None, _nfc_simple_case(intended), _nfc_simple_case(reviewed.value)
                        ).ratio()
                        if ratio >= 0.85:
                            hint = " The two values are similar. This may be a scanning misread, please look."
                    self.add(
                        "R8", check_key, "needs_attention", "values_differ",
                        f"{label} differs from the marksheet",
                        f"Your intended {label.lower()} differs from the reviewed marksheet value. "
                        f"Check both before editing or submitting.{hint}",
                        "Check both values. If the marksheet value was misread, correct it and attest that "
                        "you read the correction from the highlighted place. If your application entry is "
                        "wrong, correct it and run the check again.",
                        sources, evidence,
                    )
                continue
            messages = {
                "unattested_correction": (
                    "The correction to this marksheet value is not attested. Tick the attestation "
                    "to confirm that you read the correction from the highlighted place."
                ),
                "manual_value": (
                    "This value was entered manually. A manual entry cannot satisfy a requirement "
                    "that depends on a reviewed marksheet field."
                ),
                "invalid_candidate_link": "The correction is not linked to a usable extracted candidate.",
            }
            self.add(
                "R8", check_key, "insufficient_information",
                f"marksheet_{reviewed.reason}",
                f"Review the {label.lower()} on the marksheet",
                messages.get(reviewed.reason, f"The marksheet {label.lower()} is not reviewed yet."),
                "Enter the intended value, then review the matching field on your marksheet. "
                "If you only have a roll card, consult NSP about its use.",
                sources, evidence,
            )

    def rule_r9(self) -> None:
        sources = ["F-Q15e-f"]
        for check_key, left_key, right_key, subject in (
            ("student_name", "name_aadhaar", "name_otr", "Student name"),
            ("father_name", "father_aadhaar", "father_name_otr", "Father's name"),
        ):
            left = self.answers.get(left_key)
            right = self.answers.get(right_key)
            evidence = [
                self.questionnaire(left_key, f"{subject} on Aadhaar (self-reported)", left),
                self.questionnaire(right_key, f"{subject} in OTR (self-reported)", right),
            ]
            if not isinstance(left, str) or not left.strip() or not isinstance(right, str) or not right.strip():
                self.add(
                    "R9", check_key, "insufficient_information", "declaration_missing",
                    f"{subject} declarations are incomplete",
                    f"Enter the {subject.lower()} from both Aadhaar and OTR to compare these declarations.",
                    "Enter the corresponding details from each source.",
                    sources, evidence,
                )
            elif compare_names(left, right):
                self.add(
                    "R9", check_key, "passed", "names_match",
                    f"{subject} agrees between Aadhaar and OTR",
                    "The two self-reported values agree under FormGuard's comparison. "
                    "This covers self-reported details only and does not verify identity.",
                    "Check the details in NSP and follow the official OTR correction process if needed.",
                    sources, evidence,
                )
            else:
                self.add(
                    "R9", check_key, "needs_attention", "names_differ",
                    f"{subject} differs between Aadhaar and OTR",
                    "The Aadhaar and OTR declarations differ. Check the records before submitting.",
                    "Check the records and follow the official OTR correction process if needed.",
                    sources, evidence,
                )

        evidence = [
            self.questionnaire("dob_aadhaar", "Date of birth on Aadhaar (self-reported)", self.answers.get("dob_aadhaar")),
            self.questionnaire("dob_otr", "Date of birth in OTR (self-reported)", self.answers.get("dob_otr")),
        ]
        document, state = self.select_document("marksheet")
        if state == "competing":
            self.add(
                "R9", "date_of_birth", "manual_review", "select_marksheet",
                "Select the marksheet to compare dates of birth",
                "More than one plausible marksheet is uploaded and none is selected.",
                "Select the relevant marksheet before comparing dates.",
                sources, evidence,
            )
            return
        dob_aadhaar = parse_iso_date(self.answers.get("dob_aadhaar"))
        dob_otr = parse_iso_date(self.answers.get("dob_otr"))
        if dob_aadhaar is None or dob_otr is None or not isinstance(self.answers.get("dob_aadhaar"), str) \
                or not isinstance(self.answers.get("dob_otr"), str):
            self.add(
                "R9", "date_of_birth", "insufficient_information", "date_missing_or_invalid",
                "Enter both dates of birth in YYYY-MM-DD format",
                "The date-of-birth check needs explicit calendar dates from Aadhaar and OTR. "
                "Ambiguous dates are not reinterpreted.",
                "Enter the corresponding details from each source. For DOB, enter explicit ISO dates "
                "and resolve the marksheet value on the page.",
                sources, evidence,
            )
            return
        if document is None:
            self.add(
                "R9", "date_of_birth", "insufficient_information", "marksheet_missing",
                "The marksheet date of birth needs review",
                "No Class XII marksheet is uploaded, so FormGuard cannot compare dates of birth.",
                "Enter the corresponding details from each source. For DOB, enter explicit ISO dates "
                "and resolve the marksheet value on the page.",
                sources, evidence,
            )
            return
        field = self.field_for(document, FieldKey.DATE_OF_BIRTH)
        reviewed = self.reviewed_field(field, "Date of birth on the marksheet")
        if reviewed.evidence is not None:
            evidence.append(reviewed.evidence)
        reviewed_date = parse_iso_date(reviewed.normalized) if reviewed.usable else None
        if reviewed_date is None:
            self.add(
                "R9", "date_of_birth", "insufficient_information", "marksheet_date_not_reviewed",
                "Review the date of birth on the marksheet",
                "The marksheet date of birth is missing, ambiguous or not reviewed with an explicit ISO date.",
                "Enter the corresponding details from each source. For DOB, enter explicit ISO dates "
                "and resolve the marksheet value on the page.",
                sources, evidence,
            )
            return
        if dob_aadhaar == dob_otr == reviewed_date:
            self.add(
                "R9", "date_of_birth", "passed", "dates_match",
                "Dates of birth agree across the declarations and marksheet",
                "The declared Aadhaar date of birth, OTR date of birth and reviewed marksheet date agree. "
                "One source is a reviewed document value.",
                "Check the details in NSP and follow the official OTR correction process if needed.",
                sources, evidence,
            )
        else:
            self.add(
                "R9", "date_of_birth", "needs_attention", "dates_differ",
                "Date of birth differs across the records",
                "The Aadhaar declaration, OTR declaration and reviewed marksheet date of birth do not all agree.",
                "Check the records and follow the official OTR correction process if needed.",
                sources, evidence,
            )

    def rule_r10(self) -> None:
        evidence = []
        if self.answers.get("bank_seeding_status") not in (None, ""):
            evidence.append(self.questionnaire("bank_seeding_status", "Aadhaar seeding status (self-report)"))
        self.add(
            "R10", "bank_seeding", "manual_review", "external_self_check_required",
            "Check Aadhaar seeding of your bank account",
            "FormGuard cannot check whether your bank account is Aadhaar-seeded. "
            "Ordinary bank linking does not establish the required mapping for DBT.",
            "Verify Aadhaar mapping yourself with NPCI BASE or your bank before relying on payment readiness.",
            ["G-8", "F-Q6-9", "B-BASE"], evidence,
        )

    def rule_r11(self) -> None:
        defaults = {
            "submission": ("Student application", "Submit the application on NSP and keep the acknowledgement."),
            "defective_application": ("Defective application verification", "Check NSP for any defective-application action."),
            "institute_verification": ("Institute verification (L1)", "Follow up with your institute to complete verification."),
            "state_l2_verification": ("DNO/SNO/MNO verification (L2)", "Follow up with your state nodal authority to complete verification."),
        }
        sources = ["N-SCHEME-LIST", "G-6", "F-Q24"]
        for stage, (default_label, next_step) in defaults.items():
            deadline = self.rulepack.schedule.stages.get(stage)
            if deadline is None:
                self.add(
                    "R11", stage, "manual_review", "deadline_unavailable",
                    f"{default_label}: no confirmed current deadline",
                    "FormGuard has no verified current deadline for this stage.",
                    "Check the current stage deadline and status in NSP.",
                    sources, [],
                )
                continue
            zone = _tz(deadline.timezone)
            today = self.now.astimezone(zone).date()
            label = deadline.label or default_label
            date_text = _format_date(deadline.local_date)
            evidence = [{
                "kind": "official_deadline",
                "stage": stage,
                "deadline": {
                    "precision": "date", "local_date": deadline.local_date.isoformat(),
                    "timezone": deadline.timezone,
                },
                "source_id": deadline.source_id,
            }]
            if today < deadline.local_date:
                self.add(
                    "R11", stage, "manual_review", "deadline_upcoming",
                    f"{label}: {date_text}",
                    f"The published NSP date for {label.lower()} is {date_text}. This date has not "
                    "passed yet at the date-only precision shown. FormGuard does not confirm that the portal is open.",
                    next_step, sources + [deadline.source_id], evidence,
                )
            else:
                self.add(
                    "R11", stage, "manual_review", "deadline_reached",
                    f"{label}: {date_text}",
                    f"The published NSP date for {label.lower()} is {date_text}. The date is today or has passed. "
                    "Check NSP for status, extensions or instructions. A local reminder cannot determine the application's outcome.",
                    "Check NSP for status, extensions or instructions.",
                    sources + [deadline.source_id], evidence,
                )

    # ---------- valid_until and response ----------

    def valid_until(self) -> str | None:
        points: list[datetime] = [self.snapshot.expires_at.astimezone(UTC)]
        for deadline in self.rulepack.schedule.stages.values():
            zone = _tz(deadline.timezone)
            local_now = self.now.astimezone(zone)
            next_midnight = datetime.combine(
                local_now.date() + timedelta(days=1), datetime.min.time(), tzinfo=zone
            )
            points.append(next_midnight.astimezone(UTC))
        return min(points).isoformat().replace("+00:00", "Z")

    def response(self) -> dict[str, Any]:
        scope = self.scope_state()
        if scope != "in_scope":
            self.scope_findings(scope)
        else:
            for rule in (
                self.rule_r1, self.rule_r2, self.rule_r3, self.rule_r4, self.rule_r5, self.rule_r6,
                self.rule_r7, self.rule_r8, self.rule_r9, self.rule_r10, self.rule_r11,
            ):
                rule()
        counts = {key: 0 for key in STATUS_KEYS}
        for finding in self.findings:
            counts[finding["status"]] += 1
        used = {source_id for finding in self.findings for source_id in finding["source_ids"]}
        sources = [source.model_dump(mode="json") for source in self.rulepack.sources if source.id in used]
        return {
            "schema_version": self.rulepack.schema_version,
            "session_id": self.snapshot.session_id,
            "verification_id": str(uuid4()),
            "verified_at": self.now.isoformat().replace("+00:00", "Z"),
            "input_revision": self.snapshot.input_revision,
            "rulepack": {
                "id": self.rulepack.id,
                "version": self.rulepack.version,
                "academic_year": self.rulepack.academic_year,
                "application_track": self.rulepack.application_track,
            },
            "deadline_revision": self.rulepack.deadline_revision(),
            "valid_until": self.valid_until(),
            "sources": sources,
            "findings": self.findings,
            "status_counts": counts,
        }


def rule_title(rule: str) -> str:
    return {
        "R1": "board percentile", "R2": "regular degree course", "R3": "gap and fresh pathway",
        "R4": "family income", "R5": "other scholarships and fee benefits",
        "R6": "institute recognition and AISHE", "R7": "document readiness",
        "R8": "application details against the marksheet",
        "R9": "identity and date-of-birth consistency",
        "R10": "Aadhaar-seeded bank account readiness",
        "R11": "submission and verification reminders",
    }[rule]


def rule_sources(rule: str) -> list[str]:
    return {
        "R1": ["G-4-i", "F-Q10a", "F-Q1"],
        "R2": ["G-4-ii", "F-Q1"],
        "R3": ["F-Q1", "F-Q10a", "F-Q24"],
        "R4": ["G-4-v", "F-Q19", "F-Q1"],
        "R5": ["G-4-iv", "F-Q1", "F-Q28", "A-Q3"],
        "R6": ["G-4-iii", "F-Q18", "F-Q29", "I-AISHE"],
        "R7": ["G-4-v", "F-Q19"],
        "R8": ["F-Q15a"],
        "R9": ["F-Q15e-f"],
        "R10": ["G-8", "F-Q6-9", "B-BASE"],
        "R11": ["N-SCHEME-LIST", "G-6", "F-Q24"],
    }[rule]


def evaluate(
    snapshot: Snapshot, rulepack: Rulepack, *, now: datetime | None = None
) -> dict[str, Any]:
    evaluator = Evaluator(snapshot, rulepack, now or datetime.now(UTC))
    return evaluator.response()
