import sqlite3
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from httpx import Response
from PIL import Image

from backend.app.config import Settings
from backend.app.extraction import ocr
from backend.app.extraction.field_values import normalize_value
from backend.app.field_models import FieldKey
from backend.app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, database_path=tmp_path / "test.sqlite3", storage_dir=tmp_path / "uploads")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def new_session(client: TestClient) -> tuple[str, dict[str, str]]:
    session = client.post("/sessions").raise_for_status().json()
    return f"/sessions/{session['id']}", {"Authorization": f"Bearer {session['access_token']}"}


def make_pdf(*pages: str) -> bytes:
    with pymupdf.open() as pdf:
        for text in pages:
            pdf.new_page().insert_text((30, 60), text)
        return pdf.tobytes()


def upload(
    client: TestClient, url: str, auth: dict[str, str], content: bytes,
    category: str = "marksheet", filename: str = "fictional.pdf",
) -> dict:
    response = client.post(
        f"{url}/documents", headers=auth, data={"category": category}, files={"file": (filename, content)},
    )
    assert response.status_code == 201, response.text
    return response.json()


def fields_by_key(client: TestClient, url: str, auth: dict[str, str]) -> dict:
    response = client.get(url, headers=auth)
    assert response.status_code == 200, response.text
    return {field["key"]: field for field in response.json()}


def test_extract_all_marksheet_fields_and_native_evidence(client: TestClient) -> None:
    url, auth = new_session(client)
    document = upload(client, url, auth, make_pdf(
        "Student Name:\nFictional Student\nFather's Name: Sample Father\nMother's Name: Sample Mother\n"
        "Roll No.: 000123\nDOB: 2008-04-27\nBoard: Fictional School Board\n"
        "Passing Year: 2026\nStream: Science\nTotal Marks: 420 / 500",
    ))
    fields = fields_by_key(client, f"{url}/documents/{document['id']}/fields", auth)
    expected = {
        "student_name": "Fictional Student", "father_name": "Sample Father", "mother_name": "Sample Mother",
        "roll_number": "000123", "date_of_birth": "2008-04-27", "board": "Fictional School Board",
        "passing_year": "2026", "stream": "Science", "obtained_marks": "420", "maximum_marks": "500",
    }
    assert set(fields) == set(expected)
    for key, field in fields.items():
        candidate, = field["candidates"]
        assert field["status"] == "pending" and field["review"] is None
        assert candidate["original_value"] == candidate["normalized_value"] == expected[key]
        evidence = candidate["evidence"]
        assert evidence["document_id"] == document["id"]
        assert evidence["page_number"] == 1 and evidence["extraction_method"] == "native_pdf"
        assert evidence["ocr_confidence"] is None
        block_index, = evidence["block_indices"]
        assert evidence["bbox"] == document["blocks"][block_index]["bbox"]
    assert fields_by_key(client, f"{url}/fields", auth) == fields


def test_grouped_ocr_value_uses_original_word_boxes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("backend.app.services.document_service.discover_tesseract", lambda _: "mock")
    monkeypatch.setattr(ocr.pytesseract, "image_to_osd", lambda *args, **kwargs: {"rotate": 90, "orientation_conf": 20})
    tsv = (
        "block_num\tpar_num\tline_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "1\t1\t1\t20\t30\t45\t12\t95\tApplicant\n"
        "1\t1\t1\t70\t30\t27\t12\t94\tName:\n"
        "1\t1\t1\t101\t30\t45\t12\t44.5\tFictional\n"
        "1\t1\t1\t150\t30\t30\t12\t86\tPerson\n"
        "1\t1\t2\t20\t65\t42\t12\t93\tAnnual\n"
        "1\t1\t2\t66\t65\t42\t12\t93\tIncome\n"
        "1\t1\t2\t113\t65\t68\t12\t82\t₹1,20,000\n"
    )
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", lambda *args, **kwargs: tsv)
    buffer = BytesIO()
    Image.new("L", (240, 400), "white").save(buffer, format="PNG")
    url, auth = new_session(client)
    document = upload(client, url, auth, buffer.getvalue(), "income_certificate", "scan.png")
    fields = fields_by_key(client, f"{url}/fields", auth)
    candidate, = fields["applicant_name"]["candidates"]
    assert candidate["original_value"] == "Fictional Person"
    evidence = candidate["evidence"]
    assert evidence["block_indices"] == [2, 3]
    assert evidence["bbox"] == [30, 220, 42, 299]
    assert evidence["ocr_confidence"] == 44.5
    assert evidence["extraction_method"] == "ocr"
    assert [document["blocks"][i]["bbox"] for i in evidence["block_indices"]] == [
        [30, 254, 42, 299], [30, 220, 42, 250],
    ]
    income, = fields["annual_family_income"]["candidates"]
    assert income["original_value"] == "₹1,20,000" and income["normalized_value"] == "120000"
    assert income["evidence"]["block_indices"] == [6]


@pytest.mark.parametrize(("raw", "normalized"), [
    ("Rs. 1,20,000/-", "120000"), ("INR 1.25 lakh per annum", "125000"),
    ("₹120,000.50", "120000.5"), ("2 crore", "20000000"),
    ("₹10,000 per month", None), ("10,000–12,000", None), ("₹12,00", None), ("USD 5000", None),
])
def test_annual_income_normalization(raw: str, normalized: str | None) -> None:
    assert normalize_value(FieldKey.ANNUAL_FAMILY_INCOME, raw) == normalized


def test_income_certificate_fields_and_no_monthly_inference(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf(
        "Applicant Name: Fictional Applicant\nParent/Guardian Name: Sample Guardian\n"
        "Certificate No.: IN-00021\nDate of Issue: 21 Nov 2026\n"
        "Issued By: Fictional Authority\nMonthly Family Income: Rs 10,000\n"
        "Annual Family Income: Rs 10,000 per month",
    ), "income_certificate")
    fields = fields_by_key(client, f"{url}/fields", auth)
    assert {key: field["candidates"][0]["normalized_value"] for key, field in fields.items() if field["candidates"]} == {
        "applicant_name": "Fictional Applicant", "parent_guardian_name": "Sample Guardian",
        "certificate_number": "IN-00021", "issue_date": "2026-11-21", "issuing_authority": "Fictional Authority",
    }
    assert fields["annual_family_income"]["status"] == "missing"
    assert fields["annual_family_income"]["candidates"] == []


def test_income_requires_an_explicit_annual_period(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf(
        "Family Income: Rs 10,000\nFamily Income: INR 1.2 lakh per annum",
    ), "income_certificate")
    income, = fields_by_key(client, f"{url}/fields", auth)["annual_family_income"]["candidates"]
    assert income["original_value"] == "INR 1.2 lakh per annum"
    assert income["normalized_value"] == "120000"


def test_review_ambiguity_confirmation_correction_and_manual_entry(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf(
        "Student Name: Fictional Student\nDate of Birth: 03/04/2008\nRoll Number: 0011",
        "Roll Number: 0022\nStream: N/A",
    ))
    fields_url = f"{url}/fields"
    fields = fields_by_key(client, fields_url, auth)
    roll = fields["roll_number"]
    assert roll["status"] == fields["date_of_birth"]["status"] == "ambiguous"
    assert [choice["evidence"]["page_number"] for choice in roll["candidates"]] == [1, 2]
    assert fields["date_of_birth"]["candidates"][0]["normalized_value"] is None
    assert fields["stream"]["status"] == "missing"

    def update(key: str, payload: dict) -> Response:
        return client.put(f"{fields_url}/{fields[key]['id']}", headers=auth, json=payload)

    assert update("roll_number", {"action": "confirm"}).status_code == 422
    assert update("roll_number", {"action": "confirm", "candidate_index": 3}).status_code == 422
    assert update("date_of_birth", {"action": "confirm", "candidate_index": 0}).status_code == 422
    assert update("date_of_birth", {"action": "correct", "value": "2008-02-31"}).status_code == 422
    assert update("student_name", {"action": "manual", "value": "Different"}).status_code == 422
    assert update("board", {"action": "correct", "value": "Fictional Board"}).status_code == 422
    assert update("student_name", {"action": "confirm"}).raise_for_status().json()["status"] == "confirmed"
    selected = update("roll_number", {"action": "confirm", "candidate_index": 1}).raise_for_status().json()
    assert selected["status"] == "confirmed" and selected["review"]["normalized_value"] == "0022"
    corrected = update("roll_number", {"action": "correct", "candidate_index": 1, "value": " 0033 "}).raise_for_status().json()
    assert corrected["status"] == "corrected" and corrected["candidates"] == roll["candidates"]
    assert corrected["review"] == {
        "action": "correct", "candidate_index": 1, "value": " 0033 ", "normalized_value": "0033",
        "transcription_attested": False,
    }
    manual = update("board", {"action": "manual", "value": "Fictional Board"}).raise_for_status().json()
    assert manual["status"] == "manual" and manual["candidates"] == []
    assert manual["review"]["normalized_value"] == "Fictional Board"
    assert fields_by_key(client, fields_url, auth)["roll_number"] == corrected


def test_questionnaire_replace_persist_and_authorize(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        url, auth = new_session(client)
        other_url, other_auth = new_session(client)
        assert client.get(f"{url}/answers", headers=auth).json() == {"answers": {}}
        first = {"answers": {"applicant_state": "Fictional State", "has_certificate": False, "attempt_count": 2}}
        assert client.put(f"{url}/answers", headers=auth, json=first).raise_for_status().json() == first
        replacement = {"answers": {"applicant_state": "Another State", "optional_detail": None}}
        assert client.put(f"{url}/answers", headers=auth, json=replacement).raise_for_status().json() == replacement
        assert client.put(f"{url}/answers", headers=auth, json={"answers": {"nest": {"x": 1}}}).status_code == 422
        assert client.get(f"{other_url}/answers", headers=other_auth).json() == {"answers": {}}
        assert client.get(f"{url}/answers", headers=other_auth).status_code == 404
        assert client.put(f"{url}/answers", headers=other_auth, json=first).status_code == 404
    with TestClient(create_app(settings)) as client:
        assert client.get(f"{url}/answers", headers=auth).raise_for_status().json() == replacement


def test_field_routes_and_cross_session_access(client: TestClient) -> None:
    url, auth = new_session(client)
    other_url, other_auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Fictional Student"))
    doc_id = document["id"]
    field_id = fields_by_key(client, f"{url}/fields", auth)["student_name"]["id"]
    operations = [
        ("GET", "/fields", None), ("GET", f"/documents/{doc_id}/fields", None),
        ("PUT", f"/fields/{field_id}", {"action": "confirm"}),
        ("GET", "/answers", None), ("PUT", "/answers", {"answers": {}}),
    ]
    for method, path, payload in operations:
        assert client.request(method, url + path, json=payload).status_code == 401
        assert client.request(method, url + path, headers=other_auth, json=payload).status_code == 404
    assert client.get(f"{other_url}/documents/{doc_id}/fields", headers=other_auth).status_code == 404
    assert client.put(f"{other_url}/fields/{field_id}", headers=other_auth, json={"action": "confirm"}).status_code == 404

    schema = client.get("/openapi.json").raise_for_status().json()["paths"]
    assert len([(path, method) for path, methods in schema.items() for method in methods]) == 19
    assert set(schema["/sessions/{session_id}/answers"]) == {"get", "put"}
    document_path = "/sessions/{session_id}/documents/{document_id}"
    assert set(schema[document_path]) == {"delete"}
    preview = schema[document_path + "/pages/{page_number}.png"]["get"]
    assert set(preview["responses"]["200"]["content"]) == {"image/png"}
    assert client.options(
        f"{url}/answers", headers={
            "Origin": "http://localhost:5173", "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    ).status_code == 200


@pytest.mark.parametrize("expired", [False, True])
def test_session_lifecycle_removes_fields_and_answers(client: TestClient, settings: Settings, expired: bool) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf("Name: Fictional Student"))
    assert client.put(f"{url}/answers", headers=auth, json={"answers": {"has_certificate": True}}).status_code == 200
    if expired:
        with sqlite3.connect(settings.database_path) as connection:
            connection.execute("UPDATE sessions SET expires_at = 0")
        assert client.get(f"{url}/fields", headers=auth).status_code == 404
        assert client.get(f"{url}/answers", headers=auth).status_code == 404
        assert client.app.state.sessions.cleanup_expired() == 1
    else:
        assert client.delete(url, headers=auth).status_code == 204
    with sqlite3.connect(settings.database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM document_fields").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM applicant_answers").fetchone() == (0,)
    assert list(settings.storage_dir.iterdir()) == []


def test_startup_migrates_existing_documents_without_changing_evidence(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        url, auth = new_session(client)
        document = upload(client, url, auth, make_pdf("Name: Fictional Student"))
    with sqlite3.connect(settings.database_path) as connection:
        connection.executescript("DROP TABLE document_fields; DROP TABLE applicant_answers;")
    with TestClient(create_app(settings)) as client:
        fields = fields_by_key(client, f"{url}/fields", auth)
        assert fields["student_name"]["candidates"][0]["original_value"] == "Fictional Student"
        assert client.get(f"{url}/documents", headers=auth).json() == [document]
        assert client.get(f"{url}/answers", headers=auth).json() == {"answers": {}}
        selected = client.put(
            f"{url}/fields/{fields['student_name']['id']}", headers=auth, json={"action": "confirm"},
        ).raise_for_status().json()
    with TestClient(create_app(settings)) as client:
        assert fields_by_key(client, f"{url}/fields", auth)["student_name"] == selected
