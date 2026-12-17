import sqlite3
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from httpx import Response

from backend.app.config import MAX_FILE_BYTES, Settings
from backend.app.main import create_app


ENDPOINT = "/sessions"
FICTIONAL_TEXT = "Fictional Student - Sample Marksheet"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_path=tmp_path / "test.sqlite3",
        storage_dir=tmp_path / "uploads",
        cors_origins=["http://localhost:5173"],
        session_ttl_seconds=86400,
        cleanup_interval_seconds=60,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def create_session(client: TestClient) -> tuple[str, dict[str, str]]:
    response = client.post(ENDPOINT)
    assert response.status_code == 201
    data = response.json()
    return f"{ENDPOINT}/{data['id']}", {"Authorization": f"Bearer {data['access_token']}"}


def pdf_bytes(
    pages: int = 1, *, scanned: bool = False, password: str | None = None,
    rotated: bool = False,
) -> bytes:
    with pymupdf.open() as pdf:
        for _ in range(pages):
            page = pdf.new_page(width=300, height=400)
            if scanned:
                with pymupdf.open() as source:
                    source_page = source.new_page(width=300, height=400)
                    source_page.insert_text((30, 50), FICTIONAL_TEXT)
                    page.insert_image(page.rect, pixmap=source_page.get_pixmap())
            else:
                page.insert_text((30, 50), FICTIONAL_TEXT)
            if rotated:
                page.set_rotation(90)
        if password is not None:
            return pdf.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="fictional-owner", user_pw=password,
            )
        return pdf.tobytes()


def upload(
    client: TestClient, url: str, headers: dict[str, str], content: bytes,
    filename: str = "sample.pdf", category: str = "marksheet",
) -> Response:
    return client.post(
        f"{url}/documents", headers=headers,
        data={"category": category}, files={"file": (filename, content, "application/pdf")},
    )


def expire(settings: Settings, url: str) -> None:
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute(
            "UPDATE sessions SET expires_at = ? WHERE id = ?",
            (time.time() - 1, url.rsplit("/", 1)[1]),
        )


def assert_empty_storage(settings: Settings) -> None:
    assert list(settings.storage_dir.iterdir()) == []
    with sqlite3.connect(settings.database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM documents").fetchone() == (0,)


def test_health_docs_and_cors(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").json() == {"name": "FormGuard API", "version": "0.1.0", "docs": "/docs"}
    assert "Swagger UI" in client.get("/docs").text
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/sessions/{session_id}/documents"]["post"]
    assert "multipart/form-data" in operation["requestBody"]["content"]
    assert operation["security"] == [{"HTTPBearer": []}]
    for origin, expected in [("http://localhost:5173", 200), ("https://example.com", 400)]:
        response = client.options(
            "/sessions", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        assert response.status_code == expected


def test_create_and_retrieve(client: TestClient, settings: Settings) -> None:
    response = client.post(ENDPOINT)
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert UUID(data["id"]).version == 4
    expires = datetime.fromisoformat(data["expires_at"])
    created = datetime.fromisoformat(data["created_at"])
    assert (expires - created).total_seconds() == 86400
    token = data.pop("access_token")
    assert len(token) == 43
    with sqlite3.connect(settings.database_path) as connection:
        stored_hash, = connection.execute("SELECT token_hash FROM sessions").fetchone()
    assert len(stored_hash) == 64 and token != stored_hash
    response = client.get(f"{ENDPOINT}/{data['id']}", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == data


def test_missing_and_cross_session_auth(client: TestClient) -> None:
    url, headers = create_session(client)
    _, wrong_headers = create_session(client)
    missing = client.get(url)
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Bearer"
    assert client.get(url, headers=wrong_headers).status_code == 404
    assert client.delete(url, headers=wrong_headers).status_code == 404
    assert client.get(f"{url}/documents", headers=wrong_headers).status_code == 404
    assert upload(client, url, wrong_headers, pdf_bytes()).status_code == 404
    assert client.get(url, headers=headers).status_code == 200


def test_digital_pdf_upload_and_extraction(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    assert client.get(f"{url}/documents", headers=headers).json() == []
    pdf = pdf_bytes(pages=2, rotated=True)
    response = upload(client, url, headers, pdf, "../../fictional.pdf")
    assert response.status_code == 201
    document = response.json()
    assert document["original_filename"] == "fictional.pdf"
    assert document["category"] == "marksheet"
    assert document["page_count"] == 2
    assert document["size_bytes"] == len(pdf)
    assert document["extraction_status"] == "extracted"
    assert [block["page_number"] for block in document["blocks"]] == [1, 2]
    for block in document["blocks"]:
        assert FICTIONAL_TEXT in block["text"]
        x0, y0, x1, y1 = block["bbox"]
        assert 0 <= x0 < x1 <= block["page_width"] == 300
        assert 0 <= y0 < y1 <= block["page_height"] == 400
    assert list(settings.storage_dir.iterdir()) == [settings.storage_dir / f"{document['id']}.pdf"]
    assert client.get(f"{url}/documents", headers=headers).json() == [document]


def test_image_only_pdf_requires_ocr(client: TestClient) -> None:
    url, headers = create_session(client)
    response = upload(client, url, headers, pdf_bytes(scanned=True), category="income_certificate")
    assert response.status_code == 201
    assert response.json()["extraction_status"] == "ocr_required"
    assert response.json()["blocks"] == []


@pytest.mark.parametrize("kind", ["fake", "corrupted", "encrypted", "empty-password", "extension"])
def test_reject_invalid_pdf(client: TestClient, settings: Settings, kind: str) -> None:
    url, headers = create_session(client)
    content = pdf_bytes()
    filename = "sample.pdf"
    match kind:
        case "fake":
            content = b"I am not a PDF"
        case "corrupted":
            content = content[:content.index(b"xref")]
        case "encrypted":
            content = pdf_bytes(password="fictional-password")
        case "empty-password":
            content = pdf_bytes(password="")
        case "extension":
            filename = "sample.png"
    assert upload(client, url, headers, content, filename).status_code == 415
    assert client.get(f"{url}/documents", headers=headers).json() == []
    assert list(settings.storage_dir.iterdir()) == []


@pytest.mark.parametrize("extra_bytes", [1, 128 * 1024])
def test_size_limit(client: TestClient, settings: Settings, extra_bytes: int) -> None:
    url, headers = create_session(client)
    assert upload(client, url, headers, b"x" * (MAX_FILE_BYTES + extra_bytes)).status_code == 413
    assert list(settings.storage_dir.iterdir()) == []


def test_page_limit_is_cumulative(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    assert upload(client, url, headers, pdf_bytes(pages=31)).status_code == 413
    assert upload(client, url, headers, pdf_bytes(pages=19)).status_code == 201
    assert upload(client, url, headers, pdf_bytes(pages=11)).status_code == 201
    assert upload(client, url, headers, pdf_bytes()).status_code == 413
    assert len(list(settings.storage_dir.iterdir())) == 2


def test_file_limit(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    content = pdf_bytes()
    for _ in range(5):
        assert upload(client, url, headers, content).status_code == 201
    assert upload(client, url, headers, content).status_code == 409
    assert len(list(settings.storage_dir.iterdir())) == 5


def test_failed_document_insert_removes_file(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    with sqlite3.connect(settings.database_path) as connection:
        connection.executescript(
            """CREATE TRIGGER fail_document_insert BEFORE INSERT ON documents
               BEGIN SELECT RAISE(ABORT, 'test write failure'); END;"""
        )
    assert upload(client, url, headers, pdf_bytes()).status_code == 503
    assert client.get(f"{url}/documents", headers=headers).json() == []
    assert list(settings.storage_dir.iterdir()) == []


def test_expired_session_and_cleanup(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    content = pdf_bytes()
    assert upload(client, url, headers, content).status_code == 201
    expire(settings, url)
    assert client.get(url, headers=headers).status_code == 404
    assert client.get(f"{url}/documents", headers=headers).status_code == 404
    assert upload(client, url, headers, content).status_code == 404
    assert client.delete(url, headers=headers).status_code == 404
    assert client.app.state.sessions.cleanup_expired() == 1
    assert client.app.state.sessions.cleanup_expired() == 0
    assert_empty_storage(settings)


def test_delete_session(client: TestClient, settings: Settings) -> None:
    url, headers = create_session(client)
    assert upload(client, url, headers, pdf_bytes()).status_code == 201
    response = client.delete(url, headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(url, headers=headers).status_code == 404
    assert_empty_storage(settings)


def test_startup_purges_expired_sessions_and_orphans(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        url, headers = create_session(client)
        assert upload(client, url, headers, pdf_bytes()).status_code == 201
        expire(settings, url)
    (settings.storage_dir / f"{uuid4()}.pdf").write_bytes(pdf_bytes())
    with TestClient(create_app(settings)):
        assert_empty_storage(settings)
