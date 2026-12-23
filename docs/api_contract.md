# FormGuard API contract

Version 0.1.0 runs locally at `http://127.0.0.1:8000`. The default browser origins are `http://localhost:5173` and `http://127.0.0.1:5173`. Set `FORMGUARD_CORS_ORIGINS` to a JSON array of allowed origins when developing from another address.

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

A per-user Windows install works too. Set `TESSERACT_CMD` to that install path, for example `C:/Users/<you>/AppData/Local/Programs/Tesseract-OCR/tesseract.exe`.

Use the selected executable with `--version` and `--list-langs` to verify the installation. OCR pages return `ocr_unavailable` when the chosen executable or required English data is missing. Pages with usable embedded text still work.

## Authorization and expiry

`POST /sessions` returns a session ID and an access token. Keep the token on the client and send it in the header `Authorization: Bearer <access_token>` for every path containing a session ID. The token is only included in the create response, and the server stores its hash. A token from one session cannot access another. Session-specific responses and the create response include `Cache-Control: no-store`.

New sessions have processing status `open`, which means they are available for review. Sessions expire 24 hours after creation by default. Configure the lifetime in seconds with `FORMGUARD_SESSION_TTL_SECONDS`. Access stops at expiry. The server removes expired sessions and their files on startup and every 60 seconds by default while running.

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
      "issue": null,
      "ocr_lines": []
    },
    {
      "page_number": 2,
      "page_width": 300.0,
      "page_height": 400.0,
      "extraction_method": "ocr",
      "extraction_status": "extracted",
      "issue": null,
      "ocr_lines": [
        {"text": "Marksheet", "bbox": [32.4, 45.6, 102.0, 60.0], "word_indices": [0]}
      ]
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

After upload, marksheet and income certificate fields are available through the field endpoints below. A successful upload saves the document and its field records in the same transaction. The upload response retains its existing shape.

### GET /sessions/{session_id}/documents

Send the Bearer header with no request body. A `200 OK` response contains an array of document objects with the same shape as the upload response, ordered by upload time. For a session with no uploaded documents, the response is `[]`.

### GET /sessions/{session_id}/documents/{document_id}/pages/{page_number}.png

Send the session Bearer header with no request body. The response is a PNG with `Content-Type: image/png` and `Cache-Control: no-store`. Fetch it with the Authorization header before displaying it in the browser. The longest side is at most 1,800 pixels. PDF previews use the unrotated crop box and photo previews apply EXIF orientation. Source image metadata is omitted from the PNG.

Overlay evidence using the page's `page_width` and `page_height`. Scale each x coordinate by the displayed preview width divided by the page width, and each y coordinate by the displayed height divided by the page height. Page numbers start at 1, and images have one page. A cross-session document, out-of-range page, missing file, or unreadable page returns `404`. A noninteger page number returns `422`.

### DELETE /sessions/{session_id}/documents/{document_id}

Send the session Bearer header with no request body. The response is `204 No Content`. Deletion removes the document record, its field candidates and reviews, and releases the document and page quota for a replacement upload. Questionnaire answers belong to the session and are preserved. If the stored file cannot be removed immediately, it becomes inaccessible through the API and storage cleanup retries deletion. A cross-session or already deleted document returns `404`.

### DELETE /sessions/{session_id}

Send the Bearer header with no request body. A successful deletion removes the session, document records, stored files, field candidates, applicant reviews, and questionnaire answers. Expiry cleanup removes the same data. The response is `204 No Content` with an empty body. Access to the deleted session subsequently returns `404`.

### GET /sessions/{session_id}/fields

Send the session Bearer header with no request body. The `200 OK` response is an array of reviewable fields across the session's supported documents. Use the field's `id` for updates and `document_id` to locate its source document. The same field key can occur on multiple documents with distinct IDs. A new session returns `[]`.

### GET /sessions/{session_id}/documents/{document_id}/fields

Send the session Bearer header with no request body. The `200 OK` response has the same shape as the session field list and contains only the specified document's fields. A document in another session returns `404`. Documents with a category outside the field extraction set return `[]`.

Both endpoints return records like this one inside the array.

```json
{
  "id": "89760e79-ff37-4c89-8d4c-b3640b8211ae",
  "document_id": "c6866665-f5d1-4b9b-ac26-a931a2a4dfcb",
  "category": "income_certificate",
  "key": "annual_family_income",
  "status": "pending",
  "candidates": [
    {
      "original_value": "₹1,20,000",
      "normalized_value": "120000",
      "punctuation_repaired": false,
      "evidence": {
        "document_id": "c6866665-f5d1-4b9b-ac26-a931a2a4dfcb",
        "page_number": 1,
        "bbox": [100, 44, 176, 56],
        "text": "Annual Family Income: ₹1,20,000",
        "extraction_method": "ocr",
        "ocr_confidence": 87.5,
        "block_indices": [3]
      }
    }
  ],
  "review": null
}
```

### PUT /sessions/{session_id}/fields/{field_id}

Send the session Bearer header and a JSON object selecting one of these actions. The `200 OK` response is the updated field record. Every action replaces the previous applicant review for that field. Extracted candidates and evidence stay intact.

| Action | Example request | Result |
| --- | --- | --- |
| `confirm` | `{"action":"confirm","candidate_index":0}` | Explicitly accepts the normalized candidate. The index is zero-based in the field's `candidates` array and may be omitted for a `pending` field. |
| `correct` | `{"action":"correct","candidate_index":0,"value":"125000"}` | Records a replacement value for a field with extracted candidates. The candidate index is optional. |
| `manual` | `{"action":"manual","value":"125000"}` | Fills a field with no extracted candidates. The review has no candidate index or evidence. |

For the correction example, the field status becomes `corrected` and its `review` contains:

```json
{
  "action": "correct",
  "candidate_index": 0,
  "value": "125000",
  "normalized_value": "125000",
  "transcription_attested": false
}
```

`review.value` holds the applicant's input for corrections and manual entries. It is `null` for confirmations, where `candidate_index` identifies the original candidate. An unnormalizable candidate requires an explicit correction. Invalid actions, out-of-range indices, and values that cannot be normalized return `422`.

For `correct`, send `"transcription_attested": true` only after the applicant confirms that they read the replacement value from the highlighted place on the page. A document-backed rule can use an attested correction linked to a real candidate; an unattested correction or a manual value cannot support a pass. Confirm and correction actions are available only on fields with candidates; `manual` is for fields with no candidates.

### GET /sessions/{session_id}/answers

Send the session Bearer header with no request body. The `200 OK` response contains the questionnaire answers last saved for this session. Before the first save, it returns `{"answers":{}}`.

### PUT /sessions/{session_id}/answers

Send the session Bearer header and an `answers` JSON object. The `200 OK` response returns the saved object. Each PUT replaces the whole answer set. Send an empty object as `answers` to clear it. The backend accepts up to 80 question keys, each starting with a lowercase letter and containing up to 64 lowercase letters, digits, or underscores. Values may be booleans, finite numbers, strings of up to 500 characters, or `null`. Example question keys below illustrate the storage contract. The endpoint applies no scholarship eligibility rules; the check endpoint applies the rulepack.

```json
{
  "answers": {
    "applicant_state": "Fictional State",
    "has_income_certificate": true,
    "extra_notes": null
  }
}
```

## Structured fields and evidence

| Document category | Field keys |
| --- | --- |
| `marksheet` | `student_name`, `father_name`, `mother_name`, `roll_number`, `date_of_birth`, `board`, `passing_year`, `stream`, `obtained_marks`, `maximum_marks` |
| `income_certificate` | `applicant_name`, `parent_guardian_name`, `annual_family_income`, `certificate_number`, `issue_date`, `issuing_authority` |

| Field status | Meaning |
| --- | --- |
| `missing` | No usable labeled candidate matched. The applicant may enter a value manually. |
| `pending` | Candidates normalize to one value and still require applicant review. |
| `ambiguous` | Candidates disagree, at least one cannot be normalized, or an income candidate has a suggested punctuation repair. Show the candidates and their evidence. |
| `confirmed` | The applicant selected an extracted value. |
| `corrected` | The applicant entered a replacement for an extracted field. |
| `manual` | The applicant supplied a missing value. |

All normalized field values are strings or `null`. Dates normalize to ISO date strings. A numeric date such as `03/04/2008` remains unnormalized because both day and month are plausible. To resolve it, use `correct` with an explicit ISO date such as `2008-04-03` if that is the date shown. Marks and income use decimal strings, and roll and certificate identifiers preserve leading zeros. Annual family income requires an explicitly annual label or period. Monthly amounts are never converted to annual income.

Extracted income retains its original text and evidence. When existing commas support a grouping repair, the extractor can suggest a value such as `365000` for `Rs 3,65.000`, flagged with `punctuation_repaired: true`. The applicant must explicitly confirm the candidate index or enter a correction. A value such as `Rs 120.000` or `Rs 1,234.567` stays unnormalized. Entered values use strict number parsing.

For OCR candidates, evidence references the original word blocks and encloses only the words that contain the value. The evidence confidence is the lowest available Tesseract word score among those words. Native PDF candidates use the original containing block box and have `ocr_confidence: null`. In candidate evidence, `block_indices` are zero-based indices into the document's full `blocks` array. This differs from the page-local `ocr_lines.word_indices`. Bounding boxes and page numbers follow the existing document coordinate conventions.

On startup, marksheets and income certificates without field records are backfilled from stored text and OCR lines where available. Existing field records and reviews are preserved. Older OCR uploads that lack stored lines may show missing fields that applicants can fill manually. The extractor recognizes labeled values, including some cases where OCR drops leading label punctuation or reads a colon as a quote. Unlabeled table cells require manual entry.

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

Each newly processed OCR page includes `ocr_lines` for line-based field extraction. Lines follow Tesseract's layout groups, with spatial checks for large gaps and vertically separated words. Within a line, words are ordered left to right in the upright OCR raster. The line bounding box encloses its word boxes in the original evidence coordinate space. `word_indices` are zero-based indices into the OCR blocks for that page in their original `blocks` order. Filter by `page_number` and `extraction_method: "ocr"` before looking up an index. Use those word blocks for precise highlighting and confidence scores. Native pages, pages without OCR words, and previously stored pages without line data return an empty `ocr_lines` array.

Page numbers start at 1. Every `bbox` is `[x0, y0, x1, y1]` with the origin at the top left, x increasing right and y increasing down.

- For PDFs, dimensions and boxes are in the unrotated crop box, measured in PDF points (72 points per inch). The PNG preview uses those same axes. Apply the PDF page rotation if you render a rotated page yourself. [PyMuPDF coordinate mapping](https://pymupdf.readthedocs.io/en/latest/grounding.html)
- For JPEG and PNG, dimensions and boxes are in pixels of the full original image after applying EXIF orientation. Display the image with EXIF orientation applied and scale the boxes to the displayed dimensions. OCR-specific orientation correction and resizing are reversed before reporting coordinates.

OCR targets 300 DPI on scanned PDFs and caps its input at 3,500 pixels per side and 10 million total pixels. It uses one worker per API process, with bounded waiting for a busy worker, up to 15 seconds of orientation and recognition per page and a 90-second OCR budget per document. A page with usable native text uses that text alone. An image embedded alongside usable native text on the same PDF page is outside this extraction policy.

## Error responses

Endpoint errors contain a string `detail` field, for example `{"detail":"Session not found"}`. Use the HTTP status for response handling.

| Status | When |
| --- | --- |
| `400 Bad Request` | Malformed multipart upload. |
| `401 Unauthorized` | Missing or invalid Bearer scheme. Includes `WWW-Authenticate: Bearer`. |
| `404 Not Found` | Unknown, expired, or deleted session, a token that does not match the session, or a document or field outside the session. |
| `409 Conflict` | The session already contains five documents. |
| `413 Content Too Large` | The file, multipart body, image dimension, or cumulative page limit was exceeded. |
| `415 Unsupported Media Type` | Wrong request encoding, unsupported extension, mismatched or invalid content, encrypted PDF, or animated image. |
| `422 Unprocessable Content` | Invalid path UUID, missing file field, missing or unsupported category, invalid review action or value, or invalid questionnaire payload. |
| `503 Service Unavailable` | Local storage is temporarily unavailable. Session deletion can return this status after access is revoked and files are queued for cleanup. |

## Verification, selections and document reviews (implemented)

All routes below require the session Bearer header and use the same `401`/`404` session error semantics. They bump the session `input_revision` on real changes. `GET /sessions/{session_id}` and every mutating response include `X-FormGuard-Input-Revision`.

### POST /sessions/{session_id}/check

Send no request body. The server reads one consistent snapshot of the saved answers, documents, fields, reviews, selections and document reviews; pins the rulepack version and deadline revision; and evaluates R1–R11. Response is `200 OK` with `Cache-Control: no-store` and the full CheckResponse schema in [rule_engine_spec.md](rule_engine_spec.md): `schema_version`, `session_id`, `verification_id`, `verified_at`, `input_revision`, `rulepack`, `deadline_revision`, `valid_until`, `sources`, `findings`, and `status_counts` (all five canonical statuses, counted by finding). Findings contain `id`, `rule_id`, `check_key`, `status`, `reason_code`, `title`, `message`, `next_step`, `source_ids` and `evidence`; there is no official eligibility field. The server generates findings on demand and does not write report payloads or history to the database, files or logs.

Headers on a successful check:

- `X-FormGuard-Input-Revision` — session revision evaluated.
- `X-FormGuard-Rulepack-Version` — version string from the YAML rulepack.
- `X-FormGuard-Deadline-Revision` — schedule revision (for example `nsp-2026-12-23`) when configured.

Errors:

- `409 Conflict` with `{"detail": "...", "code": "verification_inputs_changed"}` when the session changes during evaluation. Run the check again.
- `503 Service Unavailable` with `{"detail": "...", "code": "rulepack_unavailable"}` when no supported rulepack is loaded. The server never falls back to mock findings.
- `401`, `404` and `422` as for other session routes.

A missing rule input is a finding inside a successful report, not an HTTP error. See [rule_engine_overview.md](rule_engine_overview.md) for the rules, canonical statuses, evidence kinds and policy fallbacks.

### GET /sessions/{session_id}/selections and PUT /sessions/{session_id}/selections/{category}

Use these routes when more than one document of the same category is uploaded. `GET` returns `[{"category": "marksheet", "document_id": "<uuid>"}]`. `PUT` takes `{"document_id": "<uuid>"}` and selects that document for the category. A wrong-category, deleted or foreign document is rejected without storing the selection. Deleting a selected document clears its selection. The check returns `manual_review` (competing documents) until a selection exists; it does not pick the newest upload.

### GET /sessions/{session_id}/document-reviews and PUT /sessions/{session_id}/documents/{document_id}/review

A document review records the applicant's own confirmation of document identity and legibility, separately from extraction status. `PUT` takes `{"type_confirmed": true | false | null, "legibility": "readable" | "unreadable" | "unknown"}`. R7 uses this evidence: applicant-marked unreadable → `needs_attention`; type not confirmed → `manual_review`; readable + type confirmed → `passed`; otherwise extraction status decides. `GET /document-reviews` returns the stored records.

### Schedules, sources and privacy

The rulepack source of truth is `backend/rulepacks/pm-usp-csss-2026-27.yaml`. It contains source records with issuer, official HTTPS URL, locator, document AY and basis, the schedule (with `revision` and `checked_at`), the income limit and conservative policy mappings. AY 2026–27 dates and the 30 vs 31 January question are documented in [scholarship_sources.md](scholarship_sources.md) and [rule_engine_overview.md](rule_engine_overview.md).

Default CORS allows `http://localhost:5173` and `http://127.0.0.1:5173` and exposes `X-FormGuard-Input-Revision`, `X-FormGuard-Rulepack-Version` and `X-FormGuard-Deadline-Revision`. Applicant values, Bearer tokens, document bytes and credentials never enter findings, logs or public URLs. Report results are generated on demand; no report history is persisted. Deleting a session removes its answers, documents, fields, reviews, selections and files.

## Related documents

- [Rule engine overview](rule_engine_overview.md) — rules, statuses, evidence and policy fallbacks.
- [Rule engine specification](rule_engine_spec.md) — frozen schema baseline.
- [Rule engine test plan](rule_engine_test_plan.md) — case matrix.
- [Scholarship sources](scholarship_sources.md) — official links and schedule register.
- [Testing evidence](testing_evidence.md) — measured results.
