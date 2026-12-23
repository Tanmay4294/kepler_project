import sqlite3
import time
from collections.abc import Iterator
from datetime import datetime
from functools import partial
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from httpx import Response
from packaging.version import Version
from PIL import Image

from backend.app.config import MAX_FILE_BYTES, Settings
from backend.app.extraction import ocr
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
    rotated: bool = False, scanned_pages: tuple[int, ...] = (),
) -> bytes:
    with pymupdf.open() as pdf:
        for page_number in range(1, pages + 1):
            page = pdf.new_page(width=300, height=400)
            if scanned or page_number in scanned_pages:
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
    assert upload(client, url, wrong_headers, image_bytes(), "sample.png").status_code == 404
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


@pytest.fixture
def mock_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("backend.app.services.document_service.discover_tesseract", lambda _: "mock")
    monkeypatch.setattr(
        ocr.pytesseract, "image_to_osd", lambda *args, **kwargs: {"rotate": 0, "orientation_conf": 0},
    )
    monkeypatch.setattr(
        ocr.pytesseract, "image_to_data",
        lambda *args, **kwargs: "left\ttop\twidth\theight\tconf\ttext\n50\t75\t100\t25\t28.5\tFictional\n",
    )


def image_bytes(file_format: str = "PNG", size: tuple[int, int] = (200, 150), *, orientation: int = 1) -> bytes:
    buffer = BytesIO()
    image = Image.new("L", size, "white")
    exif = image.getexif()
    exif[274] = orientation
    image.save(buffer, format=file_format, exif=exif)
    return buffer.getvalue()


def test_image_only_pdf_is_processed_by_ocr(client: TestClient, mock_ocr: None) -> None:
    url, headers = create_session(client)
    response = upload(client, url, headers, pdf_bytes(scanned=True), category="income_certificate")
    assert response.status_code == 201
    document = response.json()
    assert document["extraction_status"] == "extracted"
    assert document["pages"][0]["extraction_method"] == "ocr"
    block, = document["blocks"]
    assert block["ocr_confidence"] == 28.5
    assert block["bbox"] == pytest.approx([12, 18, 36, 24])
    assert client.get(f"{url}/documents", headers=headers).json() == [document]


def test_mixed_pdf_keeps_native_and_ocr_pages(client: TestClient, mock_ocr: None) -> None:
    url, headers = create_session(client)
    response = upload(client, url, headers, pdf_bytes(pages=2, scanned_pages=(2,), rotated=True))
    assert response.status_code == 201
    result = response.json()
    assert result["extraction_status"] == "extracted"
    assert [page["extraction_method"] for page in result["pages"]] == ["native_pdf", "ocr"]
    assert result["pages"][0]["ocr_lines"] == []
    assert result["pages"][1]["ocr_lines"][0]["word_indices"] == [0]
    native, scanned = result["blocks"]
    assert native["ocr_confidence"] is None
    assert scanned["page_number"] == 2
    assert scanned["bbox"] == pytest.approx([18, 364, 24, 388])


@pytest.mark.parametrize(("extension", "fmt"), [("jpg", "JPEG"), ("jpeg", "JPEG"), ("png", "PNG")])
def test_image_upload_and_deletion(
    client: TestClient, settings: Settings, mock_ocr: None, extension: str, fmt: str,
) -> None:
    url, headers = create_session(client)
    response = upload(client, url, headers, image_bytes(fmt), f"sample.{extension}")
    assert response.status_code == 201
    result = response.json()
    assert result["page_count"] == 1
    assert result["blocks"][0]["bbox"] == [50, 75, 150, 100]
    assert result["file_type"] == ("jpg" if fmt == "JPEG" else "png")
    assert client.delete(url, headers=headers).status_code == 204
    assert_empty_storage(settings)


def test_image_exif_and_osd_mapping(
    client: TestClient, mock_ocr: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    url, headers = create_session(client)
    monkeypatch.setattr(
        ocr.pytesseract, "image_to_osd", lambda *args, **kwargs: {"rotate": 90, "orientation_conf": 20},
    )
    response = upload(client, url, headers, image_bytes("JPEG", orientation=6), "exif.jpg")
    assert response.status_code == 201
    block, = response.json()["blocks"]
    assert (block["page_width"], block["page_height"]) == (150, 200)
    assert block["bbox"] == [75, 50, 100, 150]


def test_ocr_groups_upright_lines_and_preserves_original_evidence(
    client: TestClient, settings: Settings, mock_ocr: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ocr.pytesseract, "image_to_osd", lambda *args, **kwargs: {"rotate": 90, "orientation_conf": 20},
    )
    tsv = (
        "block_num\tpar_num\tline_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "1\t1\t1\t82\t32\t40\t12\t92\tName\n"
        "1\t1\t1\t20\t30\t55\t14\t87\tStudent\n"
        "1\t1\t1\t260\t31\t60\t14\t90\tColumn\n"
        "1\t1\t2\t20\t60\t42\t14\t84\tScore\n"
        "2\t1\t1\t125\t31\t45\t14\t80\tOther\n"
    )
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", lambda *args, **kwargs: tsv)
    url, headers = create_session(client)
    response = upload(client, url, headers, image_bytes(size=(240, 400)), "sideways.png")
    assert response.status_code == 201
    document = response.json()
    page, = document["pages"]
    assert [line["text"] for line in page["ocr_lines"]] == ["Student Name", "Column", "Score", "Other"]
    assert page["ocr_lines"][0] == {
        "text": "Student Name", "bbox": [30, 278, 44, 380], "word_indices": [1, 0],
    }
    assert page["ocr_lines"][1]["word_indices"] == [2]
    assert [block["text"] for block in document["blocks"]] == ["Name", "Student", "Column", "Score", "Other"]
    assert document["blocks"][0]["bbox"] == [32, 278, 44, 318]
    assert document["blocks"][1]["bbox"] == [30, 325, 44, 380]
    assert document["blocks"][1]["ocr_confidence"] == 87
    route = f"{url}/documents"
    assert client.get(route, headers=headers).json() == [document]

    # Phase 2 documents saved before line grouping remain readable without rerunning OCR.
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute("UPDATE documents SET pages_json = json_remove(pages_json, '$[0].ocr_lines')")
    saved, = client.get(route, headers=headers).json()
    assert saved["blocks"] == document["blocks"]
    assert saved["pages"][0]["ocr_lines"] == []


def test_ocr_resize_preserves_image_coordinates(client: TestClient, mock_ocr: None) -> None:
    url, headers = create_session(client)
    response = upload(client, url, headers, image_bytes(size=(7000, 500)), "wide.png")
    assert response.status_code == 201
    block, = response.json()["blocks"]
    assert block["bbox"] == [100, 150, 300, 200]
    assert (block["page_width"], block["page_height"]) == (7000, 500)


@pytest.mark.parametrize(("filename", "content", "status"), [
    ("bad.png", b"broken", 415),
    ("mismatch.jpg", image_bytes(), 415),
    ("truncated.jpg", image_bytes("JPEG")[:-10], 415),
    ("too-wide.png", image_bytes(size=(8001, 1)), 413),
    ("too-many-pixels.png", image_bytes(size=(5000, 5000)), 413),
], ids=["bad-png", "mismatch-jpg", "truncated-jpg", "too-wide", "too-many-pixels"])
def test_invalid_images(
    client: TestClient, settings: Settings, filename: str, content: bytes, status: int,
) -> None:
    url, headers = create_session(client)
    assert upload(client, url, headers, content, filename).status_code == status
    assert list(settings.storage_dir.iterdir()) == []


def test_missing_tesseract_is_reported(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("backend.app.services.document_service.discover_tesseract", lambda _: None)
    url, headers = create_session(client)
    response = upload(client, url, headers, image_bytes(), "unavailable.png")
    assert response.status_code == 201
    result = response.json()
    assert result["extraction_status"] == result["pages"][0]["extraction_status"] == "ocr_unavailable"
    assert result["blocks"] == []


def test_ocr_timeout_and_unreadable_page(
    client: TestClient, mock_ocr: None, monkeypatch: pytest.MonkeyPatch,
) -> None:
    def timeout(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Tesseract process timeout")

    url, headers = create_session(client)
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", timeout)
    response = upload(client, url, headers, pdf_bytes(pages=2, scanned_pages=(2,)))
    assert response.status_code == 201
    result = response.json()
    assert result["extraction_status"] == "partial"
    assert result["pages"][1]["extraction_status"] == "processing_failed"
    assert result["pages"][1]["issue"] == "ocr_timeout"
    assert [block["page_number"] for block in result["blocks"]] == [1]

    monkeypatch.setattr(ocr.pytesseract, "image_to_data", lambda *args, **kwargs: "")
    response = upload(client, url, headers, image_bytes(), "blank.png")
    assert response.status_code == 201
    result = response.json()
    assert result["extraction_status"] == result["pages"][0]["extraction_status"] == "unreadable"
    assert result["blocks"] == []


def test_ocr_temporary_files_removed_on_timeout(
    client: TestClient, mock_ocr: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    work = tmp_path / "ocr-work"
    work.mkdir()
    wrapper = ocr.pytesseract.pytesseract
    monkeypatch.setattr(wrapper, "NamedTemporaryFile", partial(NamedTemporaryFile, dir=work))
    monkeypatch.setattr(wrapper, "get_tesseract_version", lambda **kwargs: Version("5.4.0"))
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", wrapper.image_to_data)

    def timeout(**kwargs: str) -> None:
        assert Path(kwargs["input_filename"]).is_file()
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(wrapper, "run_tesseract", timeout)
    url, headers = create_session(client)
    response = upload(client, url, headers, image_bytes(), "timeout.png")
    assert response.status_code == 201
    assert response.json()["pages"][0]["issue"] == "ocr_timeout"
    assert list(work.iterdir()) == []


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


def test_phase_one_storage_migrates_without_reprocessing(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        url, headers = create_session(client)
        response = upload(client, url, headers, pdf_bytes())
        assert response.status_code == 201
        document_id = response.json()["id"]

    with sqlite3.connect(settings.database_path) as connection:
        connection.execute("ALTER TABLE documents DROP COLUMN file_type")
        connection.execute("ALTER TABLE documents DROP COLUMN pages_json")
        connection.execute(
            """UPDATE documents
               SET blocks_json = json_remove(blocks_json, '$[0].ocr_confidence', '$[0].extraction_method')"""
        )

    with TestClient(create_app(settings)) as client:
        document, = client.get(f"{url}/documents", headers=headers).json()
        assert document["id"] == document_id
        assert document["file_type"] == "pdf"
        assert document["pages"] == []
        assert document["blocks"][0]["extraction_method"] == "native_pdf"
        assert document["blocks"][0]["ocr_confidence"] is None
        assert client.delete(url, headers=headers).status_code == 204
    assert_empty_storage(settings)
