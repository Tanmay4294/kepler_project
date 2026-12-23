"""Exercise the current FormGuard API with synthetic packets.

For each packet folder with expected.json:
  POST /sessions, PUT /answers, upload documents by filename prefix,
  confirm single unambiguous candidates, run POST /check, validate the
  report envelope and sources, then DELETE the session.

If expected.json has a "correction" entry, the runner first records the
report, applies the correction through PUT /fields/{id} (with attestation),
and runs the check again. Results are written to --out/<packet id>.json.

Run: python tools/run_packets.py --api http://127.0.0.1:8000 --split development
"""
import argparse
import json
import sys
from pathlib import Path

import requests

STATUSES = ("passed", "needs_attention", "manual_review", "insufficient_information", "not_applicable")
CATEGORIES = {
    "marksheet": "marksheet",
    "income": "income_certificate",
    "category": "category_certificate",
    "disability": "disability_certificate",
}
EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg")
EVIDENCE_KINDS = {
    "questionnaire", "confirmed_candidate", "corrected_candidate", "manual_value",
    "document_status", "applicant_document_review", "official_deadline",
}


class ContractError(ValueError):
    pass


def check_box(geometry, where):
    if geometry is None:
        return []
    bbox = geometry.get("bbox")
    width, height = geometry.get("page_width"), geometry.get("page_height")
    if (not isinstance(bbox, list) or len(bbox) != 4
            or not all(isinstance(value, (int, float)) for value in bbox)
            or not isinstance(width, (int, float)) or not isinstance(height, (int, float))
            or width <= 0 or height <= 0):
        return [f"{where}: invalid geometry"]
    x0, y0, x1, y1 = bbox
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        return [f"{where}: box is empty or outside the page"]
    return []


def validate_fields(fields):
    problems = []
    for field in fields:
        where = f"field {field.get('id', '?')}"
        for key in ("id", "document_id", "category", "key", "status", "candidates", "review"):
            if key not in field:
                problems.append(f"{where}: missing {key}")
        if field.get("status") not in ("missing", "pending", "ambiguous", "confirmed", "corrected", "manual"):
            problems.append(f"{where}: invalid status {field.get('status')!r}")
        for index, candidate in enumerate(field.get("candidates", [])):
            if not isinstance(candidate.get("original_value"), str):
                problems.append(f"{where}: candidate {index} missing original_value")
            evidence = candidate.get("evidence") or {}
            if not evidence.get("document_id") or not isinstance(evidence.get("page_number"), int):
                problems.append(f"{where}: candidate {index} missing evidence location")
    return problems


def validate_report(report):
    problems = []
    for key in ("schema_version", "session_id", "verification_id", "verified_at",
                "input_revision", "rulepack", "valid_until", "sources", "findings", "status_counts"):
        if key not in report:
            problems.append(f"report missing {key}")
    if not isinstance(report.get("input_revision"), int):
        problems.append("input_revision must be an integer")
    if not isinstance(report.get("rulepack"), dict) or not report["rulepack"].get("version"):
        problems.append("rulepack missing version")
    sources = {source.get("id") for source in report.get("sources", [])}
    findings = report.get("findings", [])
    if not isinstance(findings, list) or not findings:
        problems.append("findings must be a non-empty list")
        return problems
    seen_ids, seen_keys = set(), set()
    counts = {key: 0 for key in STATUSES}
    for finding in findings:
        where = f"{finding.get('rule_id')}:{finding.get('check_key')}"
        for key in ("id", "rule_id", "check_key", "status", "reason_code",
                    "title", "message", "next_step", "source_ids", "evidence"):
            if key not in finding:
                problems.append(f"{where}: missing {key}")
        if finding.get("id") in seen_ids:
            problems.append(f"{where}: duplicate finding id")
        seen_ids.add(finding.get("id"))
        pair = (finding.get("rule_id"), finding.get("check_key"))
        if pair in seen_keys:
            problems.append(f"{where}: duplicate (rule_id, check_key)")
        seen_keys.add(pair)
        status = finding.get("status")
        if status not in STATUSES:
            problems.append(f"{where}: invalid status {status!r}")
        else:
            counts[status] += 1
        if not isinstance(finding.get("title"), str) or not finding["title"].strip():
            problems.append(f"{where}: missing title")
        if status in ("needs_attention", "manual_review", "passed"):
            for key in ("message", "next_step"):
                if not isinstance(finding.get(key), str) or not finding[key].strip():
                    problems.append(f"{where}: missing {key}")
        source_ids = finding.get("source_ids")
        if not isinstance(source_ids, list) or not source_ids:
            problems.append(f"{where}: source_ids must be non-empty")
        else:
            for source_id in source_ids:
                if source_id not in sources:
                    problems.append(f"{where}: unresolved source {source_id}")
        if "blocks_eligibility" in finding:
            problems.append(f"{where}: eligibility flag must not be present in real reports")
        for evidence in finding.get("evidence", []):
            kind = evidence.get("kind") if isinstance(evidence, dict) else None
            if kind not in EVIDENCE_KINDS:
                problems.append(f"{where}: invalid evidence kind {kind!r}")
                continue
            if kind == "confirmed_candidate":
                problems.extend(check_box(evidence.get("candidate", {}).get("geometry"), where))
            elif kind == "corrected_candidate":
                problems.extend(check_box(
                    (evidence.get("original_candidate") or {}).get("geometry"), where
                ))
            elif kind == "official_deadline":
                if evidence.get("source_id") not in sources:
                    problems.append(f"{where}: unresolved deadline source")
    if report.get("status_counts") != counts:
        problems.append(f"status_counts mismatch: {report.get('status_counts')} != {counts}")
    if sum(counts.values()) != len(findings):
        problems.append("status_counts do not sum to findings")
    return problems


def slim(findings):
    return [
        {"rule_id": f["rule_id"], "check_key": f["check_key"], "status": f["status"],
         "reason_code": f["reason_code"]}
        for f in findings
    ]


def run_packet(api, folder, packet):
    problems = []
    base_api = api.rstrip("/")
    with requests.Session() as client:
        def call(method, path, timeout=60, **kwargs):
            response = client.request(method, base_api + path, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response

        created = call("POST", "/sessions").json()
        sid = created.get("id")
        token = created.get("access_token")
        if not isinstance(sid, str) or not sid or not isinstance(token, str):
            raise ContractError("POST /sessions: missing id or access_token")
        client.headers["Authorization"] = f"Bearer {token}"
        base = f"/sessions/{sid}"
        docs, fields, result = [], [], {}
        try:
            call("PUT", base + "/answers", json={"answers": packet["answers"]})
            for path in sorted(folder.iterdir()):
                if path.suffix.lower() not in EXTENSIONS:
                    continue
                category = CATEGORIES.get(path.stem.lower())
                if not category:
                    problems.append(f"{path.name}: unknown document prefix")
                    continue
                with path.open("rb") as stream:
                    doc = call("POST", base + "/documents", timeout=120,
                               data={"category": category},
                               files={"file": (path.name, stream)}).json()
                if (not isinstance(doc, dict) or not doc.get("id") or doc.get("category") != category
                        or doc.get("original_filename") != path.name
                        or not isinstance(doc.get("page_count"), int) or doc["page_count"] < 1
                        or not doc.get("extraction_status")):
                    problems.append(f"{path.name}: invalid upload receipt")
                else:
                    docs.append(doc)

            fields = call("GET", base + "/fields").json()
            if not isinstance(fields, list):
                raise ContractError("GET /fields: expected a list")
            problems.extend(validate_fields(fields))

            for field in fields:
                candidates = field.get("candidates", [])
                if (field.get("status") == "pending" and len(candidates) == 1
                        and candidates[0].get("normalized_value") is not None
                        and not candidates[0].get("punctuation_repaired")):
                    saved = call("PUT", base + f"/fields/{field['id']}",
                                 json={"action": "confirm", "candidate_index": 0}).json()
                    if saved.get("status") != "confirmed":
                        problems.append(f"field {field['id']}: confirm did not persist")

            before = slim(call("POST", base + "/check", timeout=120).json().get("findings", []))

            correction = packet.get("correction")
            if correction:
                fields = call("GET", base + "/fields").json()
                target = next((f for f in fields if f.get("category") == correction["category"]
                               and f.get("key") == correction["key"]), None)
                if target is None:
                    problems.append(f"correction target not found: {correction['category']}/{correction['key']}")
                else:
                    body = {key: correction[key] for key in
                            ("action", "value", "transcription_attested") if key in correction}
                    body["candidate_index"] = 0
                    saved = call("PUT", base + f"/fields/{target['id']}", json=body).json()
                    if saved.get("status") != "corrected":
                        problems.append("correction did not persist")

            report = call("POST", base + "/check", timeout=120).json()
            problems.extend(validate_report(report))
            findings = slim(report.get("findings", []))
            result = {
                "findings": findings,
                "status_counts": report.get("status_counts"),
                "input_revision": report.get("input_revision"),
                "verification_id": report.get("verification_id"),
                "rulepack": report.get("rulepack"),
            }
            if correction:
                result["initial_findings"] = before
        except (requests.RequestException, ValueError) as error:
            problems.append(str(error))
        finally:
            try:
                deleted = call("DELETE", base)
                if deleted.status_code != 204 or deleted.content:
                    problems.append("DELETE: expected an empty HTTP 204")
            except requests.RequestException as error:
                problems.append(f"session cleanup failed: {error}")
    return result, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--packets", type=Path, default=Path("samples/packets"))
    parser.add_argument("--meera", type=Path, default=Path("samples/meera_sen"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--split", choices=("development", "demo", "all"), default="all")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    folders = list(args.packets.glob("*/expected.json"))
    if args.split in ("demo", "all") and (args.meera / "expected.json").is_file():
        folders.append(args.meera / "expected.json")
    count = total = 0
    for path in sorted(folders):
        try:
            packet = json.loads(path.read_text(encoding="utf-8"))
            if args.split != "all" and packet["split"] != args.split:
                continue
            count += 1
            output = args.out / (packet["id"] + ".json")
            if output.exists():
                raise ContractError(f"{output} already exists. Choose a fresh output directory.")
            result, problems = run_packet(args.api, path.parent, packet)
            if not problems:
                output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        except (OSError, KeyError, ValueError, requests.RequestException) as error:
            problems = [str(error)]
        total += len(problems)
        print(f"{path.parent.name}: " + ("OK" if not problems else "\n  " + "\n  ".join(problems)))
    if not count:
        print(f"No {args.split} packets found", file=sys.stderr)
        return 1
    print(f"Contract problems: {total}")
    return int(total > 0)


if __name__ == "__main__":
    sys.exit(main())
