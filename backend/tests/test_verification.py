from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.rules.engine import evaluate
from backend.app.rules.rulepack import load_rulepack


BASE_ANSWERS: dict[str, Any] = {
    "application_track": "fresh",
    "application_ay": "2026-27",
    "course": "regular",
    "gap_year": "no",
    "first_year_admission": "yes",
    "admission_ay": "2026-27",
    "class_xii_completion_ay": "2026",
    "board_session": "regular",
    "board_list": "yes",
    "income": "320000",
    "income_basis_confirmed": "yes",
    "other_benefit_stage": "none",
    "category": "general",
    "has_disability": False,
    "application_student_name": "Meera Sen",
    "application_father_name": "Rajesh Sen",
    "application_roll_number": "MS-000101",
    "name_aadhaar": "Meera Sen",
    "father_aadhaar": "Rajesh Sen",
    "dob_aadhaar": "2006-05-12",
    "name_otr": "Meera Sen",
    "father_name_otr": "Rajesh Sen",
    "dob_otr": "2006-05-12",
}
MARKSHEET_TEXT = (
    "Student Name: Meera Sen\nFather's Name: Rajesh Sen\n"
    "Roll Number: MS-000101\nDate of Birth: 2006-05-12"
)
INCOME_TEXT = (
    "Applicant Name: Meera Sen\nAnnual Family Income: Rs 3,20,000\n"
    "Issued on: 01-06-2026"
)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None, database_path=tmp_path / "test.sqlite3", storage_dir=tmp_path / "uploads",
        session_ttl_seconds=86400, cleanup_interval_seconds=60,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def new_session(client: TestClient) -> tuple[str, dict[str, str]]:
    data = client.post("/sessions").raise_for_status().json()
    return f"/sessions/{data['id']}", {"Authorization": f"Bearer {data['access_token']}"}


def make_pdf(text: str, *, width: float = 400, height: float = 500) -> bytes:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=width, height=height)
        page.insert_text((30, 60), text)
        return pdf.tobytes()


def upload(
    client: TestClient, url: str, auth: dict[str, str], content: bytes,
    category: str = "marksheet", filename: str = "fictional.pdf",
) -> dict[str, Any]:
    response = client.post(
        f"{url}/documents", headers=auth, data={"category": category},
        files={"file": (filename, content, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def put_answers(client: TestClient, url: str, auth: dict[str, str], **changes: Any) -> dict[str, Any]:
    answers = {**BASE_ANSWERS, **changes}
    answers = {key: value for key, value in answers.items() if value is not None}
    response = client.put(f"{url}/answers", headers=auth, json={"answers": answers})
    assert response.status_code == 200, response.text
    return response.json()


def fields(client: TestClient, url: str, auth: dict[str, str]) -> dict[str, dict[str, Any]]:
    response = client.get(f"{url}/fields", headers=auth)
    assert response.status_code == 200, response.text
    return {field["key"]: field for field in response.json()}


def confirm_all(client: TestClient, url: str, auth: dict[str, str]) -> None:
    for field in client.get(f"{url}/fields", headers=auth).json():
        if field["status"] == "pending" and len(field["candidates"]) == 1:
            response = client.put(
                f"{url}/fields/{field['id']}", headers=auth, json={"action": "confirm"},
            )
            assert response.status_code == 200, response.text


def prepared(
    client: TestClient, *, marksheet_text: str = MARKSHEET_TEXT, income_text: str | None = INCOME_TEXT,
    answers: dict[str, Any] | None = None,
) -> tuple[str, dict[str, str]]:
    url, auth = new_session(client)
    put_answers(client, url, auth, **(answers or {}))
    upload(client, url, auth, make_pdf(marksheet_text), "marksheet")
    if income_text is not None:
        upload(client, url, auth, make_pdf(income_text), "income_certificate", "income.pdf")
    confirm_all(client, url, auth)
    return url, auth


def check(client: TestClient, url: str, auth: dict[str, str]) -> dict[str, Any]:
    response = client.post(f"{url}/check", headers=auth)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def finding(report: dict[str, Any], rule_id: str, check_key: str) -> dict[str, Any]:
    matches = [item for item in report["findings"] if item["rule_id"] == rule_id and item["check_key"] == check_key]
    assert len(matches) == 1, [(item["rule_id"], item["check_key"]) for item in report["findings"]]
    return matches[0]


def test_clean_real_journey_returns_all_rules_and_canonical_counts(client: TestClient) -> None:
    url, auth = prepared(client)
    response = client.post(f"{url}/check", headers=auth)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["schema_version"] == "1"
    assert report["session_id"] == url.rsplit("/", 1)[1]
    assert report["rulepack"] == {
        "id": "pm-usp-csss", "version": "1.0.0", "academic_year": "2026-27",
        "application_track": "fresh",
    }
    assert report["deadline_revision"] == "nsp-2026-12-23"
    assert report["verified_at"].endswith("Z") and report["valid_until"].endswith("Z")
    assert report["input_revision"] == int(response.headers["x-formguard-input-revision"])
    assert response.headers["x-formguard-rulepack-version"] == "1.0.0"
    assert response.headers["x-formguard-deadline-revision"] == "nsp-2026-12-23"

    assert {item["rule_id"] for item in report["findings"]} == {f"R{number}" for number in range(1, 12)}
    assert set(report["status_counts"]) == {
        "passed", "needs_attention", "manual_review", "insufficient_information", "not_applicable",
    }
    assert sum(report["status_counts"].values()) == len(report["findings"])
    assert len({item["id"] for item in report["findings"]}) == len(report["findings"])
    assert len({(item["rule_id"], item["check_key"]) for item in report["findings"]}) == len(report["findings"])

    assert finding(report, "R1", "board_percentile")["status"] == "manual_review"
    assert finding(report, "R2", "regular_degree")["status"] == "passed"
    assert finding(report, "R3", "gap_and_fresh_pathway")["status"] == "manual_review"
    assert finding(report, "R4", "income")["status"] == "passed"
    assert finding(report, "R5", "other_benefits")["status"] == "passed"
    assert finding(report, "R6", "institute_recognition")["status"] == "manual_review"
    assert finding(report, "R7", "document_marksheet")["status"] == "passed"
    assert finding(report, "R7", "document_income_certificate")["status"] == "passed"
    assert finding(report, "R7", "document_category_certificate")["status"] == "not_applicable"
    assert finding(report, "R7", "document_disability_certificate")["status"] == "not_applicable"
    for key in ("student_name", "father_name", "roll_number"):
        assert finding(report, "R8", key)["status"] == "passed"
    assert finding(report, "R9", "student_name")["status"] == "passed"
    assert finding(report, "R9", "father_name")["status"] == "passed"
    assert finding(report, "R9", "date_of_birth")["status"] == "passed"
    assert finding(report, "R10", "bank_seeding")["status"] == "manual_review"
    for stage in ("submission", "defective_application", "institute_verification", "state_l2_verification"):
        assert finding(report, "R11", stage)["status"] == "manual_review"

    source_ids = {item["id"] for item in report["sources"]}
    for item in report["findings"]:
        assert item["source_ids"] and set(item["source_ids"]) <= source_ids
        assert item["title"] and item["message"] and item["next_step"]
        assert item["reason_code"]
    assert "Bearer" not in response.text and "access_token" not in response.text

    # A second check creates new verification and finding IDs and writes nothing to storage.
    second = check(client, url, auth)
    assert second["verification_id"] != report["verification_id"]
    assert {item["id"] for item in second["findings"]}.isdisjoint({item["id"] for item in report["findings"]})
    assert second["input_revision"] == report["input_revision"]


def test_meera_discrepancy_correction_and_rerun(client: TestClient) -> None:
    url, auth = prepared(client, marksheet_text=MARKSHEET_TEXT.replace("Meera Sen", "Mira Sen"))
    report = check(client, url, auth)
    finding_before = finding(report, "R8", "student_name")
    assert finding_before["status"] == "needs_attention"
    assert finding_before["reason_code"] == "values_differ"
    values = {item["kind"]: item for item in finding_before["evidence"]}
    assert values["questionnaire"]["value"] == "Meera Sen"
    candidate = values["confirmed_candidate"]
    assert candidate["reviewed_value"] == "Mira Sen"
    assert candidate["candidate"]["original_value"] == "Mira Sen"
    assert candidate["candidate"]["geometry"]["bbox"] and candidate["candidate"]["geometry"]["page_width"] == 400

    marksheet_field = fields(client, url, auth)["student_name"]
    field_url = f"{url}/fields/{marksheet_field['id']}"
    # A correction without attestation cannot support a document-backed decision.
    corrected = client.put(field_url, headers=auth, json={
        "action": "correct", "candidate_index": 0, "value": "Meera Sen",
    })
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["review"]["transcription_attested"] is False
    after_plain = check(client, url, auth)
    assert finding(after_plain, "R8", "student_name")["status"] == "insufficient_information"
    assert finding(after_plain, "R8", "student_name")["reason_code"].startswith("marksheet_")

    # Attesting the correction changes the saved revision and lets the document-backed check run.
    before_revision = after_plain["input_revision"]
    attested = client.put(field_url, headers=auth, json={
        "action": "correct", "candidate_index": 0, "value": "Meera Sen",
        "transcription_attested": True,
    })
    assert attested.status_code == 200, attested.text
    assert attested.json()["review"]["transcription_attested"] is True
    assert int(attested.headers["x-formguard-input-revision"]) == before_revision + 1
    after = check(client, url, auth)
    assert after["input_revision"] == before_revision + 1
    finding_after = finding(after, "R8", "student_name")
    assert finding_after["status"] == "passed"
    corrected_evidence = next(item for item in finding_after["evidence"] if item["kind"] == "corrected_candidate")
    assert corrected_evidence["applicant_corrected_value"] == "Meera Sen"
    assert corrected_evidence["original_candidate"]["original_value"] == "Mira Sen"
    assert corrected_evidence["original_candidate"]["geometry"]["bbox"]

    # Attestation is valid only with a correction linked to an extracted candidate.
    bad_confirm = client.put(field_url, headers=auth, json={"action": "confirm", "transcription_attested": True})
    assert bad_confirm.status_code == 422
    bad_correction = client.put(field_url, headers=auth, json={
        "action": "correct", "value": "Meera Sen", "transcription_attested": True,
    })
    assert bad_correction.status_code == 422


def test_r8_comparator_names_and_roll_numbers(client: TestClient) -> None:
    url, auth = prepared(client, marksheet_text=(
        "Student Name:  meera   sen \nFather's Name: Rajesh S. Sen\nRoll Number: ms-000101\n"
        "Date of Birth: 2006-05-12"
    ))
    report = check(client, url, auth)
    assert finding(report, "R8", "student_name")["status"] == "passed"  # case and spaces only
    assert finding(report, "R8", "father_name")["status"] == "needs_attention"  # initials never pass
    assert finding(report, "R8", "roll_number")["status"] == "needs_attention"  # case preserved
    hint = finding(report, "R8", "father_name")["message"]
    assert "scanning misread" in hint and "differs" in hint


def test_r4_income_boundaries_decimal_strings_and_unreviewed_inputs(client: TestClient) -> None:
    def income_pdf(amount: str) -> str:
        return INCOME_TEXT.replace("3,20,000", amount)

    for amount, expected in (
        ("450000", "passed"), ("449999.99", "passed"),
        ("450000.01", "needs_attention"), ("460000", "needs_attention"),
    ):
        url, auth = prepared(
            client, income_text=income_pdf(amount), answers={"income": amount},
        )
        result = finding(check(client, url, auth), "R4", "income")
        assert result["status"] == expected, (amount, result)

    url, auth = prepared(client, answers={"income": "325000"})
    report = check(client, url, auth)
    disagree = finding(report, "R4", "income")
    assert disagree["status"] == "needs_attention" and disagree["reason_code"] == "declared_reviewed_disagree"
    assert "INR 320000" in disagree["message"]

    url, auth = prepared(client, income_text=income_pdf("460000"), answers={"income": "455000"})
    disagree_above = finding(check(client, url, auth), "R4", "income")
    assert disagree_above["status"] == "needs_attention"
    assert "also above INR 450000" in disagree_above["message"]

    # More than two fractional digits are rejected without rounding.
    url, auth = prepared(client, answers={"income": "320000.005"})
    assert finding(check(client, url, auth), "R4", "income")["status"] == "insufficient_information"

    # An unconfirmed income field stays insufficient.
    url2, auth2 = new_session(client)
    put_answers(client, url2, auth2)
    upload(client, url2, auth2, make_pdf(MARKSHEET_TEXT), "marksheet")
    upload(client, url2, auth2, make_pdf(INCOME_TEXT), "income_certificate", "income.pdf")
    report2 = check(client, url2, auth2)
    assert finding(report2, "R4", "income")["status"] == "insufficient_information"
    assert finding(report2, "R7", "document_marksheet")["status"] == "passed"


def test_r4_manual_and_unattested_income_messages_are_text(client: TestClient) -> None:
    url, auth = new_session(client)
    put_answers(client, url, auth)
    upload(client, url, auth, make_pdf(MARKSHEET_TEXT), "marksheet")
    upload(client, url, auth, make_pdf("Applicant Name: Meera Sen\nIssued on: 01-06-2026"),
           "income_certificate", "income.pdf")
    income_field = fields(client, url, auth)["annual_family_income"]
    manual = client.put(f"{url}/fields/{income_field['id']}", headers=auth,
                        json={"action": "manual", "value": "320000"})
    assert manual.status_code == 200, manual.text
    manual_result = finding(check(client, url, auth), "R4", "income")
    assert manual_result["reason_code"] == "income_manual_value"
    assert isinstance(manual_result["message"], str) and manual_result["message"]

    url2, auth2 = prepared(client)
    income2 = fields(client, url2, auth2)["annual_family_income"]
    plain = client.put(f"{url2}/fields/{income2['id']}", headers=auth2, json={
        "action": "correct", "candidate_index": 0, "value": "320000",
    })
    assert plain.status_code == 200, plain.text
    unattested = finding(check(client, url2, auth2), "R4", "income")
    assert unattested["reason_code"] == "income_unattested_correction"
    assert isinstance(unattested["message"], str) and "attested" in unattested["message"]


def test_r4_multiple_documents_need_selection_and_basis_confirmation(client: TestClient) -> None:
    url, auth = new_session(client)
    put_answers(client, url, auth)
    upload(client, url, auth, make_pdf(MARKSHEET_TEXT), "marksheet")
    first = upload(client, url, auth, make_pdf(INCOME_TEXT), "income_certificate", "first.pdf")
    upload(client, url, auth, make_pdf(INCOME_TEXT), "income_certificate", "second.pdf")
    confirm_all(client, url, auth)
    report = check(client, url, auth)
    assert finding(report, "R4", "income")["status"] == "manual_review"
    assert finding(report, "R4", "income")["reason_code"] == "competing_documents"
    assert finding(report, "R7", "document_income_certificate")["status"] == "manual_review"
    selected = client.put(
        f"{url}/selections/income_certificate", headers=auth, json={"document_id": first["id"]},
    )
    assert selected.status_code == 200, selected.text
    report = check(client, url, auth)
    assert finding(report, "R4", "income")["status"] == "passed"
    assert finding(report, "R7", "document_income_certificate")["status"] == "passed"
    put_answers(client, url, auth, income_basis_confirmed="unknown")
    report = check(client, url, auth)
    assert finding(report, "R4", "income")["status"] == "manual_review"
    assert finding(report, "R4", "income")["reason_code"] == "basis_or_family_unconfirmed"


def test_r9_identity_and_dob_comparisons_with_iso_fix(client: TestClient) -> None:
    url, auth = prepared(client, answers={"dob_aadhaar": "12-05-2006"})
    report = check(client, url, auth)
    assert finding(report, "R9", "date_of_birth")["status"] == "insufficient_information"  # legacy non-ISO
    put_answers(client, url, auth, dob_aadhaar="2006-05-12", dob_otr="2006-05-13")
    report = check(client, url, auth)
    assert finding(report, "R9", "date_of_birth")["status"] == "needs_attention"
    put_answers(client, url, auth, dob_otr="2006-05-12", name_otr="Meera S. Sen")
    report = check(client, url, auth)
    assert finding(report, "R9", "date_of_birth")["status"] == "passed"
    assert finding(report, "R9", "student_name")["status"] == "needs_attention"


def test_r5_benefit_declarations_and_manual_review_fallbacks(client: TestClient) -> None:
    url, auth = prepared(client)
    cases = [
        ({"other_benefit_stage": "receiving", "received_benefit_type": "fee_waiver_or_reimbursement"},
         "needs_attention"),
        ({"other_benefit_stage": "receiving", "received_benefit_type": "other_welfare"}, "manual_review"),
        ({"other_benefit_stage": "unsure"}, "manual_review"),
        ({"other_benefit_stage": "applied_only"}, "passed"),
        ({"other_benefit_stage": "none", "received_benefit_type": "other_welfare"},
         "insufficient_information"),
        ({"other_benefit_stage": "receiving"}, "insufficient_information"),
    ]
    for changes, expected in cases:
        put_answers(client, url, auth, **changes)
        result = finding(check(client, url, auth), "R5", "other_benefits")
        assert result["status"] == expected, (changes, result)
    put_answers(client, url, auth, other_benefit_stage=None, other_scholarship="yes")
    assert finding(check(client, url, auth), "R5", "other_benefits")["status"] == "insufficient_information"


def test_r7_readiness_reviews_and_conditional_documents(client: TestClient) -> None:
    url, auth = new_session(client)
    put_answers(client, url, auth, category="obc", has_disability=True)
    marksheet = upload(client, url, auth, make_pdf(MARKSHEET_TEXT), "marksheet")
    confirm_all(client, url, auth)
    report = check(client, url, auth)
    assert finding(report, "R7", "document_income_certificate")["status"] == "needs_attention"
    assert finding(report, "R7", "document_category_certificate")["status"] == "needs_attention"
    assert finding(report, "R7", "document_disability_certificate")["status"] == "manual_review"

    review = client.put(
        f"{url}/documents/{marksheet['id']}/review", headers=auth,
        json={"type_confirmed": True, "legibility": "unreadable"},
    )
    assert review.status_code == 200, review.text
    assert finding(check(client, url, auth), "R7", "document_marksheet")["status"] == "needs_attention"
    client.put(
        f"{url}/documents/{marksheet['id']}/review", headers=auth,
        json={"type_confirmed": True, "legibility": "readable"},
    )
    assert finding(check(client, url, auth), "R7", "document_marksheet")["status"] == "passed"

    put_answers(client, url, auth, category="ews", has_disability=False)
    report = check(client, url, auth)
    assert finding(report, "R7", "document_category_certificate")["status"] == "manual_review"
    assert finding(report, "R7", "document_disability_certificate")["status"] == "not_applicable"


def test_r2_r3_policy_fallback_and_injected_approval(client: TestClient) -> None:
    url, auth = prepared(client, answers={"course": "distance", "gap_year": "yes"})
    report = check(client, url, auth)
    assert finding(report, "R2", "regular_degree")["status"] == "needs_attention"
    assert finding(report, "R3", "gap_and_fresh_pathway")["status"] == "manual_review"
    put_answers(client, url, auth, course="regular", gap_year="no")
    assert finding(check(client, url, auth), "R3", "gap_and_fresh_pathway")["status"] == "manual_review"

    rulepack = client.app.state.rules.rulepack.model_copy(deep=True)
    rulepack.policies.r3_approved_mapping = True
    client.app.state.rules.rulepack = rulepack
    assert finding(check(client, url, auth), "R3", "gap_and_fresh_pathway")["status"] == "passed"
    put_answers(client, url, auth, gap_year="yes")
    assert finding(check(client, url, auth), "R3", "gap_and_fresh_pathway")["status"] == "needs_attention"
    put_answers(client, url, auth, gap_year=None, first_year_admission=None)
    assert finding(check(client, url, auth), "R3", "gap_and_fresh_pathway")["status"] == "insufficient_information"


def test_r11_deadlines_use_configured_schedule_and_date_only_calendar(client: TestClient) -> None:
    url, auth = prepared(client)
    client.app.state.rules.clock = lambda: datetime(2026, 12, 23, tzinfo=UTC)
    report = check(client, url, auth)
    submission = finding(report, "R11", "submission")
    assert submission["status"] == "manual_review" and submission["reason_code"] == "deadline_upcoming"
    assert "31 December 2026" in submission["title"]
    assert finding(report, "R11", "state_l2_verification")["evidence"][0]["deadline"] == {
        "precision": "date", "local_date": "2027-01-31", "timezone": "Asia/Kolkata",
    }
    client.app.state.rules.clock = lambda: datetime(2027, 1, 31, tzinfo=UTC)
    reached = finding(check(client, url, auth), "R11", "submission")
    assert reached["status"] == "manual_review" and reached["reason_code"] == "deadline_reached"

    rulepack = client.app.state.rules.rulepack.model_copy(deep=True)
    rulepack.schedule.stages.pop("state_l2_verification")
    client.app.state.rules.rulepack = rulepack
    unavailable = finding(check(client, url, auth), "R11", "state_l2_verification")
    assert unavailable["reason_code"] == "deadline_unavailable" and unavailable["evidence"] == []


def test_scope_gate_missing_and_outside_rulepack(client: TestClient) -> None:
    url, auth = prepared(client, answers={"application_track": None, "application_ay": None})
    report = check(client, url, auth)
    assert len(report["findings"]) == 11
    assert {item["status"] for item in report["findings"]} == {"insufficient_information"}
    assert {item["rule_id"] for item in report["findings"]} == {f"R{number}" for number in range(1, 12)}
    put_answers(client, url, auth, application_track="renewal", application_ay="2026-27")
    report = check(client, url, auth)
    assert len(report["findings"]) == 11
    assert {item["status"] for item in report["findings"]} == {"not_applicable"}


def test_revisions_bump_only_on_changes_and_headers_are_exposed(client: TestClient) -> None:
    url, auth = new_session(client)
    put_answers(client, url, auth)
    initial = int(client.get(url, headers=auth).headers["x-formguard-input-revision"])
    assert client.get(url, headers=auth).headers["x-formguard-rulepack-version"] == "1.0.0"
    assert client.get(url, headers=auth).headers["x-formguard-deadline-revision"] == "nsp-2026-12-23"
    assert int(client.put(f"{url}/answers", headers=auth, json={"answers": BASE_ANSWERS}).headers["x-formguard-input-revision"]) == initial
    changed = client.put(f"{url}/answers", headers=auth, json={"answers": {**BASE_ANSWERS, "course": "diploma"}})
    assert int(changed.headers["x-formguard-input-revision"]) == initial + 1
    document = upload(client, url, auth, make_pdf(MARKSHEET_TEXT), "marksheet")
    after_upload = int(client.get(url, headers=auth).headers["x-formguard-input-revision"])
    assert after_upload == initial + 2
    field = fields(client, url, auth)["student_name"]
    confirmed = client.put(f"{url}/fields/{field['id']}", headers=auth, json={"action": "confirm"})
    assert int(confirmed.headers["x-formguard-input-revision"]) == after_upload + 1
    repeat = client.put(f"{url}/fields/{field['id']}", headers=auth, json={"action": "confirm"})
    assert int(repeat.headers["x-formguard-input-revision"]) == after_upload + 1
    deleted = client.delete(f"{url}/documents/{document['id']}", headers=auth)
    assert deleted.status_code == 204 and int(deleted.headers["x-formguard-input-revision"]) == after_upload + 2
    preflight = client.options(f"{url}/check", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization",
    })
    assert preflight.status_code == 200
    actual = client.get(url, headers={**auth, "Origin": "http://localhost:5173"})
    exposed = actual.headers.get("access-control-expose-headers", "")
    assert "X-FormGuard-Input-Revision" in exposed
    assert "X-FormGuard-Rulepack-Version" in exposed
    assert "X-FormGuard-Deadline-Revision" in exposed


def test_check_auth_cross_session_inputs_changed_and_missing_rulepack(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    url, auth = prepared(client)
    other_url, other_auth = new_session(client)
    assert client.post(f"{url}/check").status_code == 401
    assert client.post(f"{url}/check", headers=other_auth).status_code == 404
    assert client.post(f"{other_url}/check", headers=auth).status_code == 404
    assert client.get(f"{url}/selections", headers=auth).json() == []
    assert client.get(f"{url}/document-reviews", headers=auth).json() == []

    def racing(snapshot: Any, rulepack: Any, *, now: Any = None) -> dict[str, Any]:
        with sqlite3.connect(settings.database_path) as connection:
            connection.execute("UPDATE sessions SET input_revision = input_revision + 1")
        return evaluate(snapshot, rulepack, now=now)

    monkeypatch.setattr("backend.app.services.rule_service.evaluate", racing)
    conflict = client.post(f"{url}/check", headers=auth)
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "verification_inputs_changed" and conflict.json()["detail"]
    monkeypatch.undo()

    missing = Settings(
        _env_file=None, database_path=tmp_path / "missing.sqlite3", storage_dir=tmp_path / "missing",
        rulepack_path=tmp_path / "missing-rulepack.yaml",
    )
    with TestClient(create_app(missing)) as broken:
        broken_url, broken_auth = prepared(broken)
        response = broken.post(f"{broken_url}/check", headers=broken_auth)
        assert response.status_code == 503
        assert response.json()["code"] == "rulepack_unavailable" and response.json()["detail"]


def test_rulepack_loads_and_rejects_unknown_deadline_source(tmp_path: Path) -> None:
    rulepack = load_rulepack("backend/rulepacks/pm-usp-csss-2026-27.yaml")
    assert rulepack.schedule.stages["state_l2_verification"].local_date.isoformat() == "2027-01-31"
    assert rulepack.policies.r3_approved_mapping is False
    bad = tmp_path / "bad.yaml"
    text = Path("backend/rulepacks/pm-usp-csss-2026-27.yaml").read_text(encoding="utf-8")
    bad.write_text(text.replace('source_id: "N-SCHEME-LIST"', 'source_id: "MISSING"', 1), encoding="utf-8")
    from backend.app.rules.rulepack import RulepackUnavailable
    with pytest.raises(RulepackUnavailable):
        load_rulepack(bad)
