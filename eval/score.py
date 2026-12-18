"""Score packet results against expected findings.

Run from the project root:
    python eval/score.py samples/packets results

Result format: results/<packet id>.json
    {"findings": [{"rule_id": "R8", "status": "FIX"}, ...]}
Statuses: FIX, CHECK, PASS, NA.

Prints planted issues caught, false FIX warnings on clean packets, a
breakdown by split and rule, and the full list of misses and false alarms.
"""
import json
import pathlib
import sys
from collections import defaultdict


def load_results(path):
    data = json.loads(path.read_text())
    findings = data["findings"] if isinstance(data, dict) else data
    return {x["rule_id"]: x["status"] for x in findings}


def rule_key(rule_id):
    digits = "".join(ch for ch in rule_id if ch.isdigit())
    letters = "".join(ch for ch in rule_id if not ch.isdigit())
    return (letters, int(digits) if digits else 0)


def score(expected_dir, results_dir):
    expected_files = sorted(pathlib.Path(expected_dir).glob("*/expected.json"))
    results_dir = pathlib.Path(results_dir)

    planted = caught = clean_packs = false_alarms = 0
    missing = []
    malformed = []
    per_rule = defaultdict(lambda: [0, 0])  # rule -> [caught, planted]
    per_split = defaultdict(
        lambda: {"planted": 0, "caught": 0, "clean": 0, "false_alarms": 0}
    )
    misses = []
    false_alarm_details = []

    for f in expected_files:
        exp = json.loads(f.read_text())
        pid = exp["id"]
        split = exp.get("split", "unknown")
        issues = {
            r: s for r, s in exp["expected_findings"].items() if s != "PASS"
        }
        planted += len(issues)
        per_split[split]["planted"] += len(issues)
        if not issues:
            clean_packs += 1
            per_split[split]["clean"] += 1

        res_path = results_dir / f"{pid}.json"
        got = None
        if not res_path.exists():
            missing.append(pid)
        else:
            try:
                got = load_results(res_path)
            except Exception as err:  # noqa: BLE001 - show the bad file to the user
                malformed.append(f"{pid}: {err}")

        for rule_id, expected_status in issues.items():
            per_rule[rule_id][1] += 1
            if got is not None and got.get(rule_id) == expected_status:
                caught += 1
                per_split[split]["caught"] += 1
                per_rule[rule_id][0] += 1
            else:
                actual = "no result" if got is None else got.get(rule_id, "missing")
                misses.append(
                    f"{pid} {rule_id}: expected {expected_status}, got {actual}"
                )

        if not issues and got is not None:
            fix_rules = sorted(r for r, s in got.items() if s == "FIX")
            if fix_rules:
                false_alarms += 1
                per_split[split]["false_alarms"] += 1
                false_alarm_details.append(
                    f"{pid}: FIX on {', '.join(fix_rules)}"
                )

    total = len(expected_files)
    print(
        f"Packets scored: {total} "
        f"(results found: {total - len(missing)}, missing: {len(missing)})"
    )
    if malformed:
        print("Malformed result files:")
        for item in malformed:
            print(f"  {item}")

    rate = f" ({caught * 100 / planted:.1f}%)" if planted else ""
    print(f"Planted issues caught: {caught}/{planted}{rate}")
    print(f"Clean packets with a false FIX warning: {false_alarms}/{clean_packs}")

    if per_split:
        print("By split:")
        for split in sorted(per_split):
            d = per_split[split]
            srate = (
                f" ({d['caught'] * 100 / d['planted']:.1f}%)"
                if d["planted"]
                else ""
            )
            print(
                f"  {split}: planted caught {d['caught']}/{d['planted']}{srate}; "
                f"clean packets with a false FIX warning "
                f"{d['false_alarms']}/{d['clean']}"
            )

    if per_rule:
        print("By rule:")
        for rule_id in sorted(per_rule, key=rule_key):
            c, t = per_rule[rule_id]
            print(f"  {rule_id}: {c}/{t}")

    if missing:
        print("Missing results: " + ", ".join(missing))

    print("Missed planted issues:")
    if misses:
        for item in misses:
            print(f"  {item}")
    else:
        print("  none")

    print("False FIX warnings on clean packets:")
    if false_alarm_details:
        for item in false_alarm_details:
            print(f"  {item}")
    else:
        print("  none")

    return {
        "planted": planted,
        "caught": caught,
        "clean_packs": clean_packs,
        "false_alarms": false_alarms,
        "missing": missing,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python eval/score.py <expected_dir> <results_dir>")
        sys.exit(2)
    score(sys.argv[1], sys.argv[2])
