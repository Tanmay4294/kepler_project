"""Exercise the FormGuard frontend contract against a running backend."""
import argparse
import json
import sys
from pathlib import Path

import requests


SLOTS = ("marksheet", "income", "category", "disability")
FIELD_KEYS = {"id", "document", "page", "key", "label", "value", "confidence",
              "needs_review", "confirmed"}


class ContractError(ValueError):
    pass


def items(response, key):
    data = response.json()
    rows = data.get(key) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ContractError(f"{key}: expected a list of objects")
    return rows


def check_box(box, where):
    if box is None:
        return []
    if not isinstance(box, dict) or not all(
        type(box.get(k)) in (int, float) and 0 <= box[k] <= 1 for k in ("x", "y", "w", "h")
    ):
        return [f"{where}: expected normalized x, y, w, h"]
    if (box["w"] <= 0 or box["h"] <= 0 or box["x"] + box["w"] > 1.000001
            or box["y"] + box["h"] > 1.000001):
        return [f"{where}: box is empty or extends outside the page"]
    return []


def validate_fields(fields):
    problems = []
    for f in fields:
        where = f"field {f.get('id', '?')}"
        missing = FIELD_KEYS - f.keys()
        if missing:
            problems.append(f"{where}: missing {sorted(missing)}")
        for key in ("confirmed", "needs_review"):
            if type(f.get(key)) is not bool:
                problems.append(f"{where}: {key} must be boolean")
        problems.extend(check_box(f.get("box"), where))
    return problems


def validate_findings(findings):
    problems = []
    for f in findings:
        rule = f.get("rule_id")
        status = f.get("status")
        if not isinstance(rule, str) or not rule.strip():
            problems.append("finding missing rule_id")
        if status not in ("FIX", "CHECK", "PASS", "NA"):
            problems.append(f"{rule}: invalid status {status!r}")
        if not f.get("title"):
            problems.append(f"{rule}: missing title")
        values = f.get("values", [])
        if status in ("FIX", "CHECK"):
            for key in ("message", "next_step"):
                if not isinstance(f.get(key), str) or not f[key].strip():
                    problems.append(f"{rule}: missing {key}")
            if not isinstance(f.get("source"), dict) or not f["source"].get("url"):
                problems.append(f"{rule}: missing source.url")
            if "values" not in f:
                problems.append(f"{rule}: missing values")
        if not isinstance(values, list):
            problems.append(f"{rule}: expected values list")
            continue
        for value in values:
            if isinstance(value, dict):
                problems.extend(check_box(value.get("box"), rule))
            else:
                problems.append(f"{rule}: expected a value object")
    return problems


def run_packet(api, folder, answers):
    problems = []
    with requests.Session() as client:
        def call(method, path, timeout=30, **kwargs):
            response = client.request(method, api.rstrip("/") + path, timeout=timeout, **kwargs)
            response.raise_for_status()
            return response

        created = call("POST", "/sessions").json()
        if not isinstance(created, dict):
            raise ContractError("POST /sessions: expected an object with session_id")
        sid = created.get("session_id")
        if not sid and created.get("id") and created.get("access_token"):
            # Continue probing this known backend variant and retire its session.
            problems.append("POST /sessions: returned id instead of session_id")
            sid = created["id"]
        if not isinstance(sid, str) or not sid:
            raise ContractError("POST /sessions: missing session_id")
        if created.get("access_token"):
            client.headers["Authorization"] = "Bearer " + created["access_token"]
        base = f"/sessions/{sid}"
        findings = []
        try:
            call("PUT", base + "/answers", json=answers)
            for slot in SLOTS:
                for path in sorted(folder.glob(slot + ".*")):
                    with path.open("rb") as stream:
                        doc = call("POST", base + "/documents", timeout=120, data={"slot": slot},
                                   files={"file": (path.name, stream)}).json()
                    if (not isinstance(doc, dict) or doc.get("slot") != slot
                            or doc.get("filename") != path.name or type(doc.get("pages")) is not int
                            or doc["pages"] < 1):
                        problems.append(f"{path.name}: invalid upload receipt")
            fields = items(call("GET", base + "/fields", timeout=60), "fields")
            problems.extend(validate_fields(fields))
            for field in fields:
                field["confirmed"] = field.get("needs_review") is False
            call("PUT", base + "/fields", json=fields)
            findings = items(call("POST", base + "/check", timeout=120), "findings")
            problems.extend(validate_findings(findings))
        except (requests.RequestException, ValueError) as error:
            problems.append(str(error))
        finally:
            try:
                deleted = call("DELETE", base)
                if deleted.status_code != 204 or deleted.content:
                    problems.append("DELETE: expected an empty HTTP 204")
            except requests.RequestException as error:
                problems.append(f"session cleanup failed: {error}")
    return findings, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--packets", type=Path, default=Path("samples/packets"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--split", choices=("development", "held_out", "all"), default="all")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    count = total = 0
    for path in sorted(args.packets.glob("*/expected.json")):
        try:
            packet = json.loads(path.read_text(encoding="utf-8"))
            if args.split != "all" and packet["split"] != args.split:
                continue
            count += 1
            output = args.out / (path.parent.name + ".json")
            if output.exists():
                raise ContractError(f"{output} already exists. Choose a fresh output directory.")
            findings, problems = run_packet(args.api, path.parent, packet["answers"])
            if not problems:
                slim = [{k: row[k] for k in ("rule_id", "status")} for row in findings]
                output.write_text(json.dumps({"findings": slim}, indent=2), encoding="utf-8")
        except (OSError, KeyError, ValueError, requests.RequestException) as error:
            problems = [str(error)]
        total += len(problems)
        print(f"{path.parent.name}: " + ("OK" if not problems else "\n  " + "\n  ".join(problems)))
    if not count:
        print(f"No {args.split} packets found in {args.packets}", file=sys.stderr)
        return 1
    print(f"Contract problems: {total}")
    return int(total > 0)


if __name__ == "__main__":
    sys.exit(main())
