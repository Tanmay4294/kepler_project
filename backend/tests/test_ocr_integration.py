from functools import partial
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from backend.app.config import Settings
from backend.app.extraction import ocr
from backend.app.main import create_app


def synthetic_upload(extension: str) -> bytes:
    image = Image.new("L", (1000, 600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=55)
    draw.text((70, 75), "FICTIONAL MARKSHEET", font=font, fill="black")
    draw.text((70, 180), "SAMPLE CANDIDATE", font=font, fill="black")
    draw.text((70, 285), "ENGLISH SCORE 92", font=font, fill="black")
    encoded = BytesIO()
    image.save(encoded, format="JPEG" if extension == "jpg" else "PNG")
    if extension != "pdf":
        return encoded.getvalue()
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=240, height=144)
        page.insert_image(page.rect, stream=encoded.getvalue())
        return pdf.tobytes()


@pytest.mark.parametrize("extension", ["pdf", "jpg", "png"])
def test_real_tesseract_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extension: str,
) -> None:
    executable = ocr.discover_tesseract(Settings().tesseract_cmd)
    if executable is None:
        pytest.skip("Tesseract executable unavailable")
    work = tmp_path / "ocr-work"
    work.mkdir()
    monkeypatch.setattr(
        ocr.pytesseract.pytesseract, "NamedTemporaryFile", partial(NamedTemporaryFile, dir=work),
    )
    settings = Settings(
        _env_file=None, database_path=tmp_path / "db.sqlite3",
        storage_dir=tmp_path / "uploads", TESSERACT_CMD=executable,
    )
    with TestClient(create_app(settings)) as client:
        session = client.post("/sessions").json()
        url = f"/sessions/{session['id']}/documents"
        token = {"Authorization": f"Bearer {session['access_token']}"}
        response = client.post(
            url, headers=token, data={"category": "marksheet"},
            files={"file": (f"synthetic.{extension}", synthetic_upload(extension))},
        )
        assert response.status_code == 201, response.text
        document = response.json()
        if document["extraction_status"] == "ocr_unavailable":
            pytest.skip("Tesseract English language data unavailable")
        assert document["extraction_status"] == "extracted", document["pages"]
        assert document["pages"][0]["extraction_method"] == "ocr"
        lines = document["pages"][0]["ocr_lines"]
        assert any(line["text"].casefold() == "fictional marksheet" for line in lines)
        assert sorted(index for line in lines for index in line["word_indices"]) == list(
            range(len(document["blocks"]))
        )
        mark = next(block for block in document["blocks"] if block["text"].casefold() == "marksheet")
        assert mark["ocr_confidence"] is not None
        # The first line is drawn near the top, to the right of the 70px left margin.
        scale = 0.24 if extension == "pdf" else 1.0
        x0, y0, x1, y1 = mark["bbox"]
        assert 70 * scale < x0 < x1 < 950 * scale
        assert 75 * scale <= y0 < y1 < 155 * scale
        assert client.get(url, headers=token).json() == [document]
        assert list(work.iterdir()) == []
