from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.app.config import Settings
from backend.app.extraction.field_values import normalize_value, suggest_income_repair
from backend.app.extraction.fields import LABELS, labeled_values
from backend.app.field_models import FieldKey
from backend.app.main import create_app
from backend.app.models import DocumentCategory


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, database_path=tmp_path / "t.sqlite3", storage_dir=tmp_path / "uploads")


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
    category: str = "marksheet", filename: str = "f.pdf",
) -> dict[str, Any]:
    response = client.post(
        f"{url}/documents", headers=auth, data={"category": category}, files={"file": (filename, content)},
    )
    assert response.status_code == 201, response.text
    return response.json()


def keyed(client: TestClient, url: str, auth: dict[str, str]) -> dict[str, dict[str, Any]]:
    response = client.get(f"{url}/fields", headers=auth).raise_for_status()
    return {field["key"]: field for field in response.json()}


@pytest.mark.parametrize(("raw", "expected"), [
    ("03/04/2008", None), ("17-03-2006", "2006-03-17"), ("12-25-2006", "2006-12-25"),
    ("31/02/2006", None), ("2006-03-17", "2006-03-17"),
])
def test_only_unambiguous_dates_normalize(raw: str, expected: str | None) -> None:
    assert normalize_value(FieldKey.DATE_OF_BIRTH, raw) == expected


@pytest.mark.parametrize(("raw", "normalized", "repair"), [
    ("Rs 3,65.000", None, "365000"),
    ("Rs 2,05.000", None, "205000"),
    ("Rs. 1,20,000/-", "120000", None),
    ("₹120,000.50", "120000.5", None),
    ("INR 1.25 lakh per annum", "125000", None),
    ("Rs 120.000", None, None),
    ("Rs 1,234.567", None, None),
    ("Rs 1,23,456.789", None, None),
    ("INR 3,65.000 lakh", None, None),
    ("INR 1.250 lakh per annum", None, None),
])
def test_income_punctuation(raw: str, normalized: str | None, repair: str | None) -> None:
    assert normalize_value(FieldKey.ANNUAL_FAMILY_INCOME, raw) == normalized
    assert suggest_income_repair(raw) == repair


def test_income_repair_requires_selecting_candidate_or_entering_correction(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf("Annual Family Income: Rs 3,65.000"), "income_certificate")
    field = keyed(client, url, auth)["annual_family_income"]
    candidate, = field["candidates"]
    assert field["status"] == "ambiguous"
    assert candidate["original_value"] == "Rs 3,65.000"
    assert candidate["evidence"]["text"] == "Annual Family Income: Rs 3,65.000"
    assert candidate["normalized_value"] == "365000" and candidate["punctuation_repaired"] is True
    field_url = f"{url}/fields/{field['id']}"
    assert client.put(field_url, headers=auth, json={"action": "confirm"}).status_code == 422
    correction = {"action": "correct", "value": "Rs 3,65.000"}
    assert client.put(field_url, headers=auth, json=correction).status_code == 422
    reviewed = client.put(
        field_url, headers=auth, json={"action": "confirm", "candidate_index": 0},
    ).raise_for_status().json()
    assert reviewed["status"] == "confirmed"
    assert reviewed["review"]["normalized_value"] == "365000"
    assert reviewed["candidates"] == [candidate]


def test_ambiguous_issue_date_requires_explicit_date(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf("Date of Issue: 03/04/2026"), "income_certificate")
    field = keyed(client, url, auth)["issue_date"]
    assert field["status"] == "ambiguous" and field["candidates"][0]["normalized_value"] is None
    field_url = f"{url}/fields/{field['id']}"
    assert client.put(
        field_url, headers=auth, json={"action": "confirm", "candidate_index": 0},
    ).status_code == 422
    reviewed = client.put(
        field_url, headers=auth, json={"action": "correct", "value": "2026-03-04"},
    ).raise_for_status().json()
    assert reviewed["review"]["normalized_value"] == "2026-03-04"
    assert reviewed["candidates"][0]["original_value"] == "03/04/2026"


def test_labels_survive_ocr_quote_marks_and_missing_colons(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf(
        "Name' HARSH SPECIMEN AGARWAL\nFather's name' MUKESH SPECIMEN AGARWAL\n"
        "Roll no: SP-001418\nName of Board: Fictional Board",
    ))
    fields = keyed(client, url, auth)
    assert fields["student_name"]["candidates"][0]["normalized_value"] == "HARSH SPECIMEN AGARWAL"
    assert fields["father_name"]["candidates"][0]["normalized_value"] == "MUKESH SPECIMEN AGARWAL"
    assert fields["board"]["candidates"][0]["normalized_value"] == "Fictional Board"


def test_bare_name_without_colon_is_read_but_longer_labels_are_not(client: TestClient) -> None:
    url, auth = new_session(client)
    upload(client, url, auth, make_pdf("Name ROHAN SPECIMEN VERMA\nName of Examination Fictional"), "income_certificate")
    fields = keyed(client, url, auth)
    assert [c["normalized_value"] for c in fields["applicant_name"]["candidates"]] == ["ROHAN SPECIMEN VERMA"]


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
def test_local_cors_preflight_allows_authenticated_preview(client: TestClient, origin: str) -> None:
    response = client.options("/sessions/example/documents/example/pages/1.png", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "Authorization" in response.headers["access-control-allow-headers"]


def test_default_session_lifetime_remains_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FORMGUARD_SESSION_TTL_SECONDS", raising=False)
    assert Settings(_env_file=None).session_ttl_seconds == 86400
    monkeypatch.setenv("FORMGUARD_SESSION_TTL_SECONDS", "7200")
    assert Settings(_env_file=None).session_ttl_seconds == 7200


def test_delete_document_removes_record_fields_and_file(client: TestClient, settings: Settings) -> None:
    url, auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Fictional Student"))
    field_id = keyed(client, url, auth)["student_name"]["id"]
    field_url = f"{url}/fields/{field_id}"
    client.put(field_url, headers=auth, json={"action": "confirm"}).raise_for_status()
    assert len(list(settings.storage_dir.iterdir())) == 1
    assert client.delete(f"{url}/documents/{document['id']}", headers=auth).status_code == 204
    assert client.get(f"{url}/documents", headers=auth).json() == []
    assert client.get(f"{url}/fields", headers=auth).json() == []
    assert list(settings.storage_dir.iterdir()) == []
    assert client.delete(f"{url}/documents/{document['id']}", headers=auth).status_code == 404
    assert client.get(f"{url}/documents/{document['id']}/pages/1.png", headers=auth).status_code == 404
    assert client.put(field_url, headers=auth, json={"action": "confirm"}).status_code == 404
    replacement = upload(client, url, auth, make_pdf("Student Name: Replacement Specimen"))
    assert replacement["id"] != document["id"]
    field = keyed(client, url, auth)["student_name"]
    assert field["id"] != field_id and field["review"] is None
    assert field["candidates"][0]["original_value"] == "Replacement Specimen"


def test_orphan_cleanup_retries_a_failed_document_unlink(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch,
) -> None:
    url, auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Fictional Student"))
    stored = settings.storage_dir / f"{document['id']}.pdf"
    unlink = Path.unlink

    def denied(path: Path, missing_ok: bool = False) -> None:
        if path == stored:
            raise PermissionError("Simulated file lock")
        unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "unlink", denied)
        assert client.delete(f"{url}/documents/{document['id']}", headers=auth).status_code == 204
    assert stored.exists()
    assert client.get(f"{url}/documents/{document['id']}/pages/1.png", headers=auth).status_code == 404
    with TestClient(create_app(settings)):
        assert not stored.exists()


def test_delete_document_is_scoped_to_its_session(client: TestClient) -> None:
    url_a, auth_a = new_session(client)
    url_b, auth_b = new_session(client)
    document = upload(client, url_a, auth_a, make_pdf("Student Name: Fictional Student"))
    assert client.delete(f"{url_b}/documents/{document['id']}", headers=auth_b).status_code == 404
    assert client.delete(f"{url_a}/documents/{document['id']}", headers=auth_b).status_code == 404
    assert len(client.get(f"{url_a}/documents", headers=auth_a).json()) == 1


def test_page_image_matches_pdf_page_size_and_needs_authorization(client: TestClient) -> None:
    url, auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Fictional Student"))
    page = document["pages"][0]
    response = client.get(f"{url}/documents/{document['id']}/pages/1.png", headers=auth)
    assert response.status_code == 200 and response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "no-store"
    image = Image.open(BytesIO(response.content))
    assert abs(image.width / image.height - page["page_width"] / page["page_height"]) < 0.01
    assert client.get(f"{url}/documents/{document['id']}/pages/2.png", headers=auth).status_code == 404
    assert client.get(f"{url}/documents/{document['id']}/pages/1.png").status_code == 401


def test_preview_rejects_access_from_another_session(client: TestClient) -> None:
    url, auth = new_session(client)
    other_url, other_auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Fictional Student"))
    suffix = f"/documents/{document['id']}/pages/1.png"
    assert client.get(url + suffix, headers=other_auth).status_code == 404
    assert client.get(other_url + suffix, headers=other_auth).status_code == 404


@pytest.mark.parametrize(("page_number", "status"), [("0", 404), ("-1", 404), ("3", 404), ("bad", 422)])
def test_preview_rejects_invalid_page_numbers(client: TestClient, page_number: str, status: int) -> None:
    url, auth = new_session(client)
    document = upload(client, url, auth, make_pdf("Student Name: Page One", "Student Name: Page Two"))
    response = client.get(f"{url}/documents/{document['id']}/pages/{page_number}.png", headers=auth)
    assert response.status_code == status and response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_page_image_ignores_pdf_rotation_so_boxes_line_up(client: TestClient, rotation: int) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=400)
        page.insert_text((30, 60), "Student Name: Fictional Student")
        page.set_cropbox(pymupdf.Rect(10, 20, 290, 380))
        page.set_rotation(rotation)
        content = pdf.tobytes()
    url, auth = new_session(client)
    document = upload(client, url, auth, content)
    meta = document["pages"][0]
    response = client.get(f"{url}/documents/{document['id']}/pages/1.png", headers=auth).raise_for_status()
    assert (meta["page_width"], meta["page_height"]) == (280, 360)
    bbox = keyed(client, url, auth)["student_name"]["candidates"][0]["evidence"]["bbox"]
    with Image.open(BytesIO(response.content)) as image:
        assert image.size == (560, 720)
        evidence_box = tuple(round(value * 2) for value in bbox)
        assert image.crop(evidence_box).convert("L").getextrema()[0] < 32
        assert image.crop((0, image.height // 2, image.width, image.height)).convert("L").getextrema() == (255, 255)


def test_page_image_for_a_photo_applies_exif_orientation(client: TestClient) -> None:
    image = Image.new("RGB", (400, 200), "white")
    ImageDraw.Draw(image).rectangle((0, 0, 99, 49), fill="black")
    exif = Image.Exif()
    exif[274] = 6  # rotate 90 clockwise for display
    exif[270] = "Synthetic metadata"
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    url, auth = new_session(client)
    document = upload(client, url, auth, buffer.getvalue(), category="income_certificate", filename="photo.jpg")
    shown = Image.open(BytesIO(client.get(f"{url}/documents/{document['id']}/pages/1.png", headers=auth).content))
    assert (shown.width, shown.height) == (200, 400)
    assert shown.getpixel((175, 30))[0] < 32 and shown.getpixel((25, 30))[0] > 223
    assert not shown.getexif()
    assert (document["pages"][0]["page_width"], document["pages"][0]["page_height"]) == (200, 400)


@pytest.mark.parametrize("line", [
    "Father's name\u2019 MUKESH SPECIMEN AGARWAL", "Father\u2019s name\u2018 MUKESH SPECIMEN AGARWAL",
    "Father's name: MUKESH SPECIMEN AGARWAL",
    'Father\'s name" MUKESH SPECIMEN AGARWAL',
    "Father's name MUKESH SPECIMEN AGARWAL",
])
def test_ocr_curly_quote_in_place_of_a_colon_still_finds_the_value(line: str) -> None:
    found = [(key, line[s:e]) for key, s, e in labeled_values(line, LABELS[DocumentCategory.MARKSHEET])]
    assert found == [(FieldKey.FATHER_NAME, "MUKESH SPECIMEN AGARWAL")]
