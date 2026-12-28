"""Tests for downloadable PDF review report export (POST /sessions/{id}/report.pdf)."""
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def _make_pdf(path: Path, lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    for line in lines:
        page.insert_text((60, y), line, fontsize=12)
        y += 24
    data = doc.tobytes()
    doc.close()
    path.write_bytes(data)
    return data


def _client(tmp_path: Path) -> TestClient:
    settings = Settings(
        database_path=tmp_path / "fg.sqlite3",
        storage_dir=tmp_path / "uploads",
        tesseract_cmd=None,
    )
    return TestClient(create_app(settings))


def _seed_session(client: TestClient, tmp_path: Path) -> tuple[str, str, dict[str, str]]:
    created = client.post("/sessions").json()
    sid, token = created["id"], created["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    answers = {
        "application_track": "fresh",
        "application_ay": "2026-27",
        "course": "regular",
        "gap_year": "no",
        "first_year_admission": "yes",
        "admission_ay": "2026-27",
        "class_xii_completion_ay": "2026",
        "board_session": "regular",
        "board": "Fictional State Board",
        "stream": "Science",
        "board_list": "yes",
        "income": "240000",
        "income_basis_confirmed": "yes",
        "other_benefit_stage": "none",
        "category": "general",
        "has_disability": False,
        "application_student_name": "Meera Sen",
        "application_father_name": "Rajesh Sen",
        "application_roll_number": "MS-000101",
        "name_aadhaar": "Meera Sen",
        "father_aadhaar": "Rajesh Sen",
        "dob_aadhaar": "2006-05-22",
        "name_otr": "Meera Sen",
        "father_name_otr": "Rajesh Sen",
        "dob_otr": "2006-05-22",
    }
    assert client.put(f"/sessions/{sid}/answers", headers=headers, json={"answers": answers}).status_code == 200
    marksheet = _make_pdf(tmp_path / "marksheet.pdf", [
        "SPECIMEN - NOT AN OFFICIAL DOCUMENT",
        "Name: Mira Sen",
        "Father's Name: Rajesh Sen",
        "Roll Number: MS-000101",
        "Date of Birth: 22-05-2006",
    ])
    income = _make_pdf(tmp_path / "income.pdf", [
        "SPECIMEN - NOT AN OFFICIAL DOCUMENT",
        "Name: Meera Sen",
        "Father's Name: Rajesh Sen",
        "Annual Family Income: Rs. 240000",
    ])
    assert client.post(
        f"/sessions/{sid}/documents",
        headers=headers,
        data={"category": "marksheet"},
        files={"file": ("marksheet.pdf", marksheet, "application/pdf")},
    ).status_code == 201
    assert client.post(
        f"/sessions/{sid}/documents",
        headers=headers,
        data={"category": "income_certificate"},
        files={"file": ("income.pdf", income, "application/pdf")},
    ).status_code == 201

    fields = client.get(f"/sessions/{sid}/fields", headers=headers).json()
    for field in fields:
        cands = field.get("candidates", [])
        if field.get("status") == "pending" and len(cands) == 1 and cands[0].get("normalized_value") is not None:
            r = client.put(
                f"/sessions/{sid}/fields/{field['id']}",
                headers=headers,
                json={"action": "confirm", "candidate_index": 0},
            )
            assert r.status_code == 200
    return sid, token, headers


def test_report_pdf_requires_auth(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        sid = client.post("/sessions").json()["id"]
        assert client.post(f"/sessions/{sid}/report.pdf").status_code == 401
        assert client.post(
            f"/sessions/{sid}/report.pdf", headers={"Authorization": "Bearer wrong-token"}
        ).status_code == 404


def test_report_pdf_contains_expected_metadata_and_hides_sensitive_ids(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        sid, token, headers = _seed_session(client, tmp_path)
        response = client.post(f"/sessions/{sid}/report.pdf", headers=headers)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/pdf")
        assert response.headers["cache-control"] == "no-store"
        assert 'filename="formguard-review-report.pdf"' in response.headers["content-disposition"]
        assert "x-formguard-input-revision" in response.headers
        assert "x-formguard-rulepack-version" in response.headers
        assert response.content.startswith(b"%PDF")

        doc = pymupdf.open(stream=response.content, filetype="pdf")
        try:
            assert len(doc) >= 1
            text = "\n".join(page.get_text("text") for page in doc)
            # Never embed uploaded document images.
            assert sum(len(page.get_images()) for page in doc) == 0
        finally:
            doc.close()

        assert "FormGuard" in text
        assert "NOT AN OFFICIAL SCHOLARSHIP APPROVAL OR VERIFICATION" in text
        assert "Report ref: FG-" in text
        assert "2026-27" in text
        assert "Rulepack:" in text
        assert "Needs attention" in text
        assert "Manual review" in text
        assert "Passed" in text
        assert "Not applicable" in text
        assert "Missing information" in text
        for rule_id in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11"):
            assert rule_id in text
        assert "Next step:" in text
        assert "Sources:" in text
        assert "Evidence:" in text
        assert "page 1" in text
        assert "No uploaded documents embedded" in text

        # Sensitive identifiers must never appear in the PDF.
        assert token not in text
        assert sid not in text

        # Deleted session returns 404.
        assert client.delete(f"/sessions/{sid}", headers=headers).status_code == 204
        assert client.post(f"/sessions/{sid}/report.pdf", headers=headers).status_code == 404
