# FormGuard API contract

Version 0.1.0 runs locally at `http://127.0.0.1:8000`. The default browser origin is `http://localhost:5173`. Set `FORMGUARD_CORS_ORIGINS` to a JSON array of allowed origins when developing from another address.

Start the API from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

The API reads environment variables and an optional repository-root `.env` file. See `.env.example` for the supported settings. The default SQLite database and uploaded PDFs are stored under `.formguard/`. Use a directory dedicated to FormGuard for uploads because cleanup removes unreferenced FormGuard-style UUID filenames there.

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

The file must have a `.pdf` extension and parse as a valid, unencrypted PDF. Limits are 10 MiB (10,485,760 bytes) per file, five files per session, and 30 PDF pages in total per session. The multipart body also has a 64 KiB allowance for framing and form metadata beyond the file limit.

A `201 Created` response includes the saved document and its synchronous extraction result.

```json
{
  "id": "a02d845f-ab20-4da4-abb2-6be326e8edc0",
  "category": "marksheet",
  "original_filename": "fictional-marksheet.pdf",
  "size_bytes": 833,
  "page_count": 1,
  "uploaded_at": "2026-12-18T09:01:00Z",
  "extraction_status": "extracted",
  "blocks": [
    {
      "page_number": 1,
      "text": "Fictional Student\n",
      "bbox": [30.0, 38.2, 115.0, 53.3],
      "page_width": 300.0,
      "page_height": 400.0
    }
  ]
}
```

Render `original_filename` and block text as plain text. Block text may include line breaks.

### GET /sessions/{session_id}/documents

Send the Bearer header with no request body. A `200 OK` response contains an array of document objects with the same shape as the upload response, ordered by upload time. For a session with no uploaded documents, the response is `[]`.

### DELETE /sessions/{session_id}

Send the Bearer header with no request body. A successful deletion removes the session, its document records, and its stored PDFs. The response is `204 No Content` with an empty body. Access to the deleted session subsequently returns `404`.

## Document categories and extraction

| Category value | Applicant document |
| --- | --- |
| `marksheet` | Marksheet |
| `income_certificate` | Income certificate |
| `category_certificate` | Category certificate |
| `disability_certificate` | Disability certificate |

| Extraction status | Meaning |
| --- | --- |
| `extracted` | At least one non-whitespace embedded text block was found. A mixed PDF can still contain pages without text blocks. |
| `ocr_required` | No usable embedded text was found anywhere in the PDF. The upload is retained and `blocks` is empty. |

Page numbers start at 1. Coordinates use PyMuPDF's unrotated page space within the crop box, with the origin at the top left, x increasing to the right and y increasing down. All coordinates and dimensions use PDF points (72 points per inch). Each `bbox` is `[x0, y0, x1, y1]`, paired with the unrotated page width and height. An overlay on a rotated view must apply the corresponding page rotation. Only blocks with embedded text have coordinates and blank pages do not contribute blocks.

## Error responses

Endpoint errors contain a string `detail` field, for example `{"detail":"Session not found"}`. Use the HTTP status for response handling.

| Status | When |
| --- | --- |
| `400 Bad Request` | Malformed multipart upload. |
| `401 Unauthorized` | Missing or invalid Bearer scheme. Includes `WWW-Authenticate: Bearer`. |
| `404 Not Found` | Unknown, expired, or deleted session, or a token that does not match the session. |
| `409 Conflict` | The session already contains five documents. |
| `413 Content Too Large` | The file, multipart body, or cumulative PDF page limit was exceeded. |
| `415 Unsupported Media Type` | Wrong request encoding, missing PDF extension, invalid or damaged PDF, or encrypted PDF. |
| `422 Unprocessable Content` | Invalid path UUID, missing file field, or missing or unsupported category. |
| `503 Service Unavailable` | Local storage is temporarily unavailable. If file deletion fails after access is revoked, cleanup retries automatically. |

## Planned endpoints

The routes, payloads, and behavior for applicant answers, field confirmation, rule evaluation, and evidence-backed findings will be specified in a future phase.
