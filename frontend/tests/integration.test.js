import assert from "node:assert/strict";
import test from "node:test";
import { ApiError, createRealApi, isMockMode } from "../src/api/realApi.js";
import { DOCUMENT_CATEGORIES, missingSlots, validateFile } from "../src/lib/docs.js";
import {
  adaptField, adaptFindings, candidateBox, evidenceBox, isReviewed, reportFromResult, reviewUpdate,
} from "../src/lib/review.js";

const session = { id: "test-session", access_token: "test-token", expires_at: "2026-12-19T00:00:00Z" };

function serve(...responses) {
  const calls = [];
  const api = createRealApi("http://127.0.0.1:8000/", async (url, options) => {
    calls.push({ url, ...options });
    assert.ok(responses.length, "unexpected HTTP request");
    const next = responses.shift();
    if (next instanceof Error) throw next;
    return next;
  });
  return { api, calls };
}

test("session creation keeps tokens private and sends wrapped, authenticated answers", async () => {
  const { api, calls } = serve(Response.json(session, { status: 201 }), Response.json({ answers: {} }));
  assert.deepEqual(await api.createSession(), { id: session.id, expiresAt: session.expires_at });
  await api.saveAnswers(session.id, { name_aadhaar: "FICTIONAL SPECIMEN", has_disability: false });
  assert.equal(calls[0].headers.has("Authorization"), false);
  assert.equal(calls[1].url, "http://127.0.0.1:8000/sessions/test-session/answers");
  assert.equal(calls[1].headers.get("Authorization"), "Bearer test-token");
  assert.equal(calls[1].method, "PUT");
  assert.deepEqual(JSON.parse(calls[1].body), { answers: { name_aadhaar: "FICTIONAL SPECIMEN", has_disability: false } });
});

test("all upload slots send the backend category and retain the upload metadata", async () => {
  const expected = ["marksheet", "income_certificate", "category_certificate", "disability_certificate"];
  const documents = expected.map((category, index) => ({
    id: `doc-${index}`, category, original_filename: "specimen.pdf", page_count: 1,
    extraction_status: "extracted", pages: [{ page_number: 1 }],
  }));
  const { api, calls } = serve(Response.json(session), ...documents.map((doc) => Response.json(doc, { status: 201 })));
  await api.createSession();
  const file = new File(["fictional"], "specimen.pdf", { type: "application/octet-stream" });
  assert.equal(validateFile(file), null);
  for (const [index, slot] of Object.keys(DOCUMENT_CATEGORIES).entries()) {
    assert.deepEqual(await api.uploadDocument(session.id, slot, file), documents[index]);
    const call = calls[index + 1];
    assert.deepEqual([...call.body.keys()], ["category", "file"]);
    assert.equal(call.body.get("category"), expected[index]);
    assert.equal(call.body.get("file").name, file.name);
    assert.equal(call.headers.get("Authorization"), "Bearer test-token");
    assert.equal(call.headers.has("Content-Type"), false);
  }
  assert.deepEqual(missingSlots([{ slot: "income" }, { slot: "disability" }], documents.slice(0, 2)), [
    { slot: "disability" },
  ]);
});

test("individual deletion and authenticated image preview use the actual routes", async () => {
  const { api, calls } = serve(Response.json(session), new Response("PNG data", {
    headers: { "Content-Type": "image/png" },
  }), new Response(null, { status: 204 }));
  await api.createSession();
  const png = await api.previewPage(session.id, "document", 2);
  assert.equal(png.type, "image/png");
  assert.equal(await api.deleteDocument(session.id, "document"), null);
  assert.ok(calls[1].url.endsWith("/documents/document/pages/2.png"));
  assert.ok(calls[2].url.endsWith("/documents/document"));
  assert.equal(calls[2].method, "DELETE");
  for (const call of calls.slice(1)) {
    assert.equal(call.headers.get("Authorization"), "Bearer test-token");
    assert.equal(call.cache, "no-store");
  }
});

test("resource 404 preserves authorization while confirmed session loss clears it", async () => {
  const { api, calls } = serve(
    Response.json(session),
    Response.json({ detail: "Document not found" }, { status: 404 }),
    Response.json({ detail: "Not Found" }, { status: 404 }),
    Response.json({ detail: "Session not found" }, { status: 404 }),
  );
  await api.createSession();
  await assert.rejects(api.deleteDocument(session.id, "absent"), { status: 404, sessionGone: false });
  await assert.rejects(api.getFields(session.id), { status: 404, sessionGone: false });
  await assert.rejects(api.getSession(session.id), { status: 404, sessionGone: true });
  await assert.rejects(api.listDocuments(session.id), { status: 401, sessionGone: true });
  assert.equal(calls.length, 4);
  assert.equal(calls[3].headers.get("Authorization"), "Bearer test-token");
});

test("explicit session deletion forgets the credential only after a successful response", async () => {
  const { api, calls } = serve(
    Response.json(session), new Error("offline"), new Response(null, { status: 204 }),
  );
  await api.createSession();
  await assert.rejects(api.deleteSession(session.id), { status: 0, sessionGone: false });
  assert.equal(await api.deleteSession(session.id), null);
  assert.equal(calls[2].headers.get("Authorization"), "Bearer test-token");
  await assert.rejects(api.getSession(session.id), { sessionGone: true });
  assert.equal(calls.length, 3);
});

test("structured validation preserves field paths and omits submitted values", async () => {
  const { api } = serve(Response.json(session), Response.json({
    detail: [{ loc: ["body", "value"], type: "string_too_long", input: "fictional applicant input" }],
  }, { status: 422 }));
  await api.createSession();
  await assert.rejects(api.saveField(session.id, "field", { action: "correct", value: "Example" }), (err) => {
    assert.ok(err instanceof ApiError);
    assert.deepEqual(err.validation, [{ path: ["body", "value"], code: "string_too_long" }]);
    assert.doesNotMatch(err.message, /fictional applicant input/);
    return true;
  });
});

test("ambiguous, corrected and missing fields retain source candidates and review provenance", async () => {
  const evidence = { document_id: "doc", page_number: 2, bbox: [20, 50, 120, 100], ocr_confidence: 84 };
  const field = adaptField({
    id: "field", document_id: "doc", category: "marksheet", key: "date_of_birth",
    status: "ambiguous", candidates: [
      { original_value: "03/04/2008", normalized_value: null, evidence },
      { original_value: "2008-03-04", normalized_value: "2008-03-04", evidence },
    ], review: null,
  });
  assert.equal(field.label, "Date of birth");
  assert.equal(field.candidates[0].evidence.ocr_confidence, 84);
  assert.equal(isReviewed(field), false);
  const update = reviewUpdate(field, { index: 0, value: "2008-04-03" });
  const saved = { ...field, status: "corrected", review: { ...update, normalized_value: "2008-04-03" } };
  const { api, calls } = serve(Response.json(session), Response.json(saved));
  await api.createSession();
  const result = await api.saveField(session.id, field.id, update);
  assert.equal(isReviewed(adaptField(result)), true);
  assert.deepEqual(result.candidates, field.candidates);
  assert.ok(calls[1].url.endsWith("/fields/field"));
  assert.deepEqual(JSON.parse(calls[1].body), { action: "correct", candidate_index: 0, value: "2008-04-03" });
  assert.deepEqual(reviewUpdate(field, { index: 1, confirm: true }), { action: "confirm", candidate_index: 1 });
  assert.deepEqual(reviewUpdate({ status: "missing", candidates: [] }, { value: " Specimen " }), {
    action: "manual", value: "Specimen",
  });
  assert.deepEqual(reviewUpdate(field, { index: 0, value: " Meera Sen ", attested: true }), {
    action: "correct", candidate_index: 0, value: "Meera Sen", transcription_attested: true,
  });
});

test("evidence uses the dimensions of the matching page and leaves absent boxes empty", () => {
  const evidence = { page_number: 2, bbox: [20, 50, 120, 100] };
  const page = { page_number: 2, page_width: 200, page_height: 500 };
  assert.deepEqual(evidenceBox(evidence, page), { x: 0.1, y: 0.1, w: 0.5, h: 0.1 });
  assert.equal(evidenceBox(evidence, { ...page, page_number: 1 }), null);
  assert.equal(evidenceBox(evidence, { ...page, page_height: null }), null);
  assert.equal(evidenceBox(null, page), null);
});

test("check posts to the real endpoint, returns the full report and tracks input revision", async () => {
  const result = {
    schema_version: "1", findings: [], input_revision: 4,
    status_counts: { passed: 0, needs_attention: 1, manual_review: 2, insufficient_information: 3, not_applicable: 4 },
    valid_until: "2026-12-31T18:30:00Z", sources: [], rulepack: { version: "2026.12.1" },
  };
  const { api, calls } = serve(
    Response.json(session, { status: 201 }),
    Response.json(result, { headers: { "X-FormGuard-Input-Revision": "4" } }),
  );
  assert.equal(api.verificationAvailable, true);
  await api.createSession();
  assert.equal(api.revision(session.id), 0);
  assert.deepEqual(await api.check(session.id), result);
  assert.equal(calls[1].url, "http://127.0.0.1:8000/sessions/test-session/check");
  assert.equal(calls[1].method, "POST");
  assert.equal(calls[1].headers.get("Authorization"), "Bearer test-token");
  assert.equal(api.revision(session.id), 4);
  assert.equal(isMockMode("production", "1"), false);
  assert.equal(isMockMode("mock", "0"), false);
  assert.equal(isMockMode("mock", "1"), true);
});

test("check rejects a malformed report and keeps safe server error details", async () => {
  const { api } = serve(
    Response.json(session, { status: 201 }),
    Response.json({ findings: [] }),
    Response.json({ detail: "Scholarship verification is unavailable because no supported rulepack is loaded.", code: "rulepack_unavailable" }, { status: 503 }),
  );
  await api.createSession();
  await assert.rejects(api.check(session.id), { status: 502 });
  await assert.rejects(api.check(session.id), (err) => {
    assert.equal(err.status, 503);
    assert.equal(err.code, "rulepack_unavailable");
    assert.match(err.message, /rulepack is loaded/);
    return true;
  });
});

test("report normalization keeps five counts and candidate geometry maps to a preview box", () => {
  const { findings, report } = reportFromResult({
    findings: [
      { id: "a", rule_id: "R8", status: "needs_attention" },
      { id: "b", rule_id: "R7", status: "passed" },
    ],
    input_revision: 3,
    valid_until: "2026-12-31T18:30:00Z",
    rulepack: { version: "2026.12.1" },
    sources: [{ id: "G-1" }],
  });
  assert.deepEqual(findings.map((finding) => [finding.status, finding.canonical_status]), [
    ["FIX", "needs_attention"], ["PASS", "passed"],
  ]);
  assert.deepEqual(report.statusCounts, {
    needs_attention: 1, manual_review: 0, insufficient_information: 0,
    passed: 1, not_applicable: 0,
  });
  assert.equal(report.inputRevision, 3);
  assert.equal(report.rulepack.version, "2026.12.1");
  assert.deepEqual(candidateBox({
    geometry: { bbox: [100, 50, 300, 100], page_width: 1000, page_height: 500 },
  }), { x: 0.1, y: 0.1, w: 0.2, h: 0.1 });
  assert.equal(candidateBox({ geometry: null }), null);
  assert.equal(candidateBox({}), null);
});

test("future findings map statuses while preserving separate IDs for a shared rule", () => {
  const statuses = ["passed", "needs_attention", "manual_review", "insufficient_information", "not_applicable"];
  const result = adaptFindings({ findings: statuses.map((status, id) => ({ status, id, rule_id: "R8" })) });
  assert.deepEqual(result.map((finding) => finding.status), ["PASS", "FIX", "CHECK", "CHECK", "NA"]);
  assert.deepEqual(result.map((finding) => finding.id), [0, 1, 2, 3, 4]);
  assert.ok(result.every((finding) => finding.rule_id === "R8"));
});

test("downloadReportPdf posts with Bearer auth and validates application/pdf response", async () => {
  const calls = [];
  const api = createRealApi("http://api.test", async (url, options) => {
    calls.push({ url, options });
    if (url.endsWith("/sessions")) {
      return new Response(JSON.stringify({ id: "s1", access_token: "tok-1", expires_at: "2026-12-29T00:00:00Z" }), {
        status: 201, headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(new Uint8Array([37, 80, 68, 70]), {
      status: 200,
      headers: { "Content-Type": "application/pdf", "X-FormGuard-Input-Revision": "4" },
    });
  });
  const session = await api.createSession();
  const blob = await api.downloadReportPdf(session.id);
  assert.equal(blob.type, "application/pdf");
  assert.equal(blob.size, 4);
  assert.equal(calls[1].url, "http://api.test/sessions/s1/report.pdf");
  assert.equal(calls[1].options.method, "POST");
  assert.equal(calls[1].options.headers.get("Authorization"), "Bearer tok-1");
  assert.equal(api.revision("s1"), 4);

  const badApi = createRealApi("http://api.test", async (url) => {
    if (url.endsWith("/sessions")) {
      return new Response(JSON.stringify({ id: "s2", access_token: "tok-2", expires_at: "2026-12-29T00:00:00Z" }), {
        status: 201, headers: { "Content-Type": "application/json" },
      });
    }
    return new Response("not pdf", { status: 200, headers: { "Content-Type": "text/plain" } });
  });
  const s2 = await badApi.createSession();
  await assert.rejects(() => badApi.downloadReportPdf(s2.id), (err) => err.status === 502);
});
