# FormGuard API contract

Version 0.1.0 runs locally at `http://127.0.0.1:8000`. The default browser origin is `http://localhost:5173`. Set `FORMGUARD_CORS_ORIGINS` to a JSON array of allowed origins when developing from another address.

Start the API from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

The API reads environment variables and an optional repository-root `.env` file. See `.env.example` for the supported settings. The default SQLite database and uploads are stored under `.formguard/`. Use a directory dedicated to FormGuard for uploads because cleanup removes unreferenced FormGuard-style UUID filenames there.

## Install and configure Tesseract

Install Tesseract 5 with English (`eng`) data and, for automatic orientation detection, `osd` data. On Windows, use the installer linked in the official installation guide. On Debian or Ubuntu, install `tesseract-ocr`, `tesseract-ocr-eng`, and `tesseract-ocr-osd` through the package manager. [Tesseract installation guide](https://github.com/tesseract-ocr/tessdoc/blob/main/Installation.md)

With no override, the server checks PATH first and the standard Windows install directory second. To select an executable explicitly, set `TESSERACT_CMD` in the process environment or `.env` to its path, for example:

```dotenv
TESSERACT_CMD='C:/Program Files/Tesseract-OCR/tesseract.exe'
```

Use the selected executable with `--version` and `--list-langs` to verify the installation. OCR pages return `ocr_unavailable` when the chosen executable or required English data is missing. Pages with usable embedded text still work.

## Authorization and expiry

`POST /sessions` returns a session ID and an access token. Keep the token on the client and send it in the header `Authorization: Bearer <access_token>` for every path containing a session ID. The token is only included in the create response, and the server stores its hash. A token from one session cannot access another. Session-specific responses and the create response include `Cache-Control: no-store`.

New sessions have processing status `open`, which means they are available for review. Sessions expire 24 hours after creation by default. Access stops at expiry. The server removes expired sessions and their files on startup and every 60 seconds by default while running.

## Implemented endpoints

### GET /

Send an empty request without a token. The server returns `200 OK` with this body.

```json
{"name":"FormGuard API","version":"0.1.0","docs":"/docs"}
```

### GET /health

No request body or token. A running API returns `200 OK` with `{"status":"ok"}`.

### GET /docs, GET /redoc, GET /openapi.json

No request body or token. These routes return Swagger UI HTML, ReDoc HTML, and the OpenAPI JSON document respectively. For example, `GET /openapi.json` returns `200 OK` with an `info` object containing `{"title":"FormGuard API","version":"0.1.0"}` and a `paths` map. The documentation HTML loads UI assets from a CDN.

### POST /sessions

Send an empty request with no token. The server returns `201 Created` with a response like this one.

```json
{
  "id": "b7485dfa-7a86-4627-b0fd-fe1ce9cc7885",
  "created_at": "2026-12-18T09:00:00Z",
  "expires_at": "2026-12-19T09:00:00Z",
  "status": "open",
  "access_token": "<session access token>"
}
```

### GET /sessions/{session_id}

Send the Bearer header with no request body. The server returns `200 OK` with a response like this one.

```json
{
  "id": "b7485dfa-7a86-4627-b0fd-fe1ce9cc7885",
  "created_at": "2026-12-18T09:00:00Z",
  "expires_at": "2026-12-19T09:00:00Z",
  "status": "open"
}
```

### POST /sessions/{session_id}/documents

Send the Bearer header and a `multipart/form-data` body with one `file` and one `category` field. When using browser `FormData`, let the browser set the Content-Type header with its multipart boundary.

```powershell
curl.exe -X POST "http://127.0.0.1:8000/sessions/<session_id>/documents" `
  -H "Authorization: Bearer <access_token>" `
  -F "category=marksheet" `
  -F "file=@fictional-marksheet.pdf;type=application/pdf"
```

The file must have a `.pdf`, `.jpg`, `.jpeg`, or `.png` extension that matches its content. PDFs must be unencrypted and images must be single-frame. Limits are 10 MiB (10,485,760 bytes) per file, five files per session, and 30 total pages per session. Each image counts as one page and must fit within 8,000 pixels per side and 20 million total pixels. The multipart body also has a 64 KiB allowance for framing and form metadata beyond the file limit.

A `201 Created` response includes the saved document and its synchronous extraction result, including when that result is partial or unsuccessful. This example shows a PDF with native text on the first page and OCR on the second.

```json
{
  "id": "a02d845f-ab20-4da4-abb2-6be326e8edc0",
  "category": "marksheet",
  "original_filename": "fictional-marksheet.pdf",
  "size_bytes": 95833,
  "file_type": "pdf",
  "page_count": 2,
  "uploaded_at": "2026-12-18T09:01:00Z",
  "extraction_status": "extracted",
  "pages": [
    {
      "page_number": 1,
      "page_width": 300.0,
      "page_height": 400.0,
      "extraction_method": "native_pdf",
      "extraction_status": "extracted",
      "issue": null
    },
    {
      "page_number": 2,
      "page_width": 300.0,
      "page_height": 400.0,
      "extraction_method": "ocr",
      "extraction_status": "extracted",
      "issue": null
    }
  ],
  "blocks": [
    {
      "page_number": 1,
      "text": "Fictional Student\n",
      "bbox": [30.0, 38.2, 115.0, 53.3],
      "page_width": 300.0,
      "page_height": 400.0,
      "extraction_method": "native_pdf",
      "ocr_confidence": null
    },
    {
      "page_number": 2,
      "text": "Marksheet",
      "bbox": [32.4, 45.6, 102.0, 60.0],
      "page_width": 300.0,
      "page_height": 400.0,
      "extraction_method": "ocr",
      "ocr_confidence": 86.2
    }
  ]
}
```

Render `original_filename` and block text as plain text. Block text may include line breaks.

### GET /sessions/{session_id}/documents

Send the Bearer header with no request body. A `200 OK` response contains an array of document objects with the same shape as the upload response, ordered by upload time. For a session with no uploaded documents, the response is `[]`.

### DELETE /sessions/{session_id}

Send the Bearer header with no request body. A successful deletion removes the session, its document records, and its stored files. The response is `204 No Content` with an empty body. Access to the deleted session subsequently returns `404`.

## Document categories and extraction

| Category value | Applicant document |
| --- | --- |
| `marksheet` | Marksheet |
| `income_certificate` | Income certificate |
| `category_certificate` | Category certificate |
| `disability_certificate` | Disability certificate |

| Extraction status | Meaning |
| --- | --- |
| `extracted` | Every page of a Phase 2 document yielded text. At page level, that page yielded at least one usable block. |
| `partial` | At least one page yielded text and at least one did not. Document-level only. |
| `unreadable` | Processing ran but yielded no usable text. A document has this status when every page is unreadable. |
| `ocr_unavailable` | The OCR executable or required language data is unavailable. At document level, no page yielded text and OCR availability prevented extraction from at least one page. A processing failure takes precedence if both occur. |
| `processing_failed` | Processing failed. At document level, no page yielded text and at least one failed to process. |
| `ocr_required` | Legacy Phase 1 status. Previously stored image-only PDFs retain it until they are uploaded again. |

The added `file_type` values are `pdf`, `jpg` (including `.jpeg`), and `png`. The `pages` array gives dimensions and an outcome for each page, including pages absent from `blocks`. `extraction_method` is `native_pdf` or `ocr`, or `null` if processing failed before selection. Dimensions can be `null` when the PDF page geometry cannot be read. Stored Phase 1 documents have `pages: []` and retain their original extraction status, including the original meaning of `extracted`.

A failed page can provide an `issue` value of `ocr_timeout`, `ocr_budget_exceeded`, `ocr_busy`, `ocr_error`, or `pdf_page_error`. For example, a document with one extracted page and one `processing_failed` page whose issue is `ocr_timeout` returns `partial` with the first page's blocks.

Native blocks retain the text and bounding boxes from PyMuPDF. OCR blocks contain one recognized word each. `ocr_confidence` is Tesseract's raw word score on a 0–100 scale, or `null` where unavailable and for native text. The score is an engine estimate. Low-confidence words are returned for review.

Page numbers start at 1. Every `bbox` is `[x0, y0, x1, y1]` with the origin at the top left, x increasing right and y increasing down.

- For PDFs, dimensions and boxes are in the unrotated crop box, measured in PDF points (72 points per inch). Apply the PDF page rotation when overlaying boxes on a rotated preview. [PyMuPDF coordinate mapping](https://pymupdf.readthedocs.io/en/latest/grounding.html)
- For JPEG and PNG, dimensions and boxes are in pixels of the full original image after applying EXIF orientation. Display the image with EXIF orientation applied and scale the boxes to the displayed dimensions. OCR-specific orientation correction and resizing are reversed before reporting coordinates.

OCR targets 300 DPI on scanned PDFs and caps its input at 3,500 pixels per side and 10 million total pixels. It uses one worker per API process, with bounded waiting for a busy worker, up to 15 seconds of orientation and recognition per page and a 90-second OCR budget per document. A page with usable native text uses that text alone. An image embedded alongside usable native text on the same PDF page is outside this extraction policy.

## Error responses

Endpoint errors contain a string `detail` field, for example `{"detail":"Session not found"}`. Use the HTTP status for response handling.

| Status | When |
| --- | --- |
| `400 Bad Request` | Malformed multipart upload. |
| `401 Unauthorized` | Missing or invalid Bearer scheme. Includes `WWW-Authenticate: Bearer`. |
| `404 Not Found` | Unknown, expired, or deleted session, or a token that does not match the session. |
| `409 Conflict` | The session already contains five documents. |
| `413 Content Too Large` | The file, multipart body, image dimension, or cumulative page limit was exceeded. |
| `415 Unsupported Media Type` | Wrong request encoding, unsupported extension, mismatched or invalid content, encrypted PDF, or animated image. |
| `422 Unprocessable Content` | Invalid path UUID, missing file field, or missing or unsupported category. |
| `503 Service Unavailable` | Local storage is temporarily unavailable. If file deletion fails after access is revoked, cleanup retries automatically. |

## Planned endpoints

The routes, payloads, and behavior for applicant answers, field confirmation, rule evaluation, and evidence-backed findings will be specified in a future phase.
