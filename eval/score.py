"""Score packet results against expected findings.

Run from the project root:
    python eval/score.py samples/packets results

Result format: results/<packet id>.json
    {"findings": [{"rule_id": "R8", "check_key": "father_name",
                   "status": "needs_attention"}, ...]}
Expected format: expected.json has "expected_findings" keyed by
"RULE:check_key" (or a plain "RULE" when the rule has one finding) with
the canonical status: passed, needs_attention, manual_review,
insufficient_information or not_applicable.

Prints planted issues caught, false needs_attention warnings on clean
packets, a breakdown by split and rule, and the full list of misses and
false alarms.
"""
import json
import pathlib
import sys
from collections import defaultdict

CANONICAL = {"passed", "needs_attention", "manual_review", "insufficient_information", "not_applicable"}


def load_results(path):
    data = json.loads(path.read_text())
    findings = data["findings"] if isinstance(data, dict) else data
    by_key, by_rule = {}, defaultdict(set)
    for item in findings:
        status = item["status"]
        if status not in CANONICAL:
            raise ValueError(f"non-canonical status {status!r}")
        rule = item["rule_id"]
        by_rule[rule].add(status)
        if item.get("check_key"):
            by_key[f"{rule}:{item['check_key']}"] = status
    return by_key, by_rule


def load_expected(exp):
    for key, status in exp["expected_findings"].items():
        if status not in CANONICAL:
            raise ValueError(f"{exp['id']}: non-canonical expected status {status!r} for {key}")
    return exp["expected_findings"]


def actual_for(key, by_key, by_rule):
    if ":" in key:
        return by_key.get(key)
    statuses = by_rule.get(key)
    if not statuses:
        return None
    if len(statuses) == 1:
        return next(iter(statuses))
    return "multiple:" + ",".join(sorted(statuses))


def rule_key(rule_id):
    digits = "".join(ch for ch in rule_id if ch.isdigit())
    letters = "".join(ch for ch in rule_id if not ch.isdigit())
    return (letters, int(digits) if digits else 0)


def score(expected_dir, results_dir):
    expected_files = sorted(pathlib.Path(expected_dir).glob("*/expected.json"))
    results_dir = pathlib.Path(results_dir)

    planted = caught = clean_packs = false_alarms = 0
    missing, malformed, misses, false_alarm_details = [], [], [], []
    per_rule = defaultdict(lambda: [0, 0])  # rule -> [caught, planted]
    per_split = defaultdict(lambda: {"planted": 0, "caught": 0, "clean": 0, "false_alarms": 0})

    for f in expected_files:
        exp = json.loads(f.read_text())
        pid = exp["id"]
        split = exp.get("split", "unknown")
        expected = load_expected(exp)
        issues = {k: s for k, s in expected.items() if s != "passed"}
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

        for key, expected_status in issues.items():
            rule = key.split(":")[0]
            per_rule[rule][1] += 1
            actual = "no result" if got is None else actual_for(key, *got)
            if got is not None and actual == expected_status:
                caught += 1
                per_split[split]["caught"] += 1
                per_rule[rule][0] += 1
            else:
                misses.append(f"{pid} {key}: expected {expected_status}, got {actual}")

        if not issues and got is not None:
            fix_rules = sorted(rule for rule, statuses in got[1].items() if "needs_attention" in statuses)
            if fix_rules:
                false_alarms += 1
                per_split[split]["false_alarms"] += 1
                false_alarm_details.append(f"{pid}: needs_attention on {', '.join(fix_rules)}")

    total = len(expected_files)
    print(f"Packets scored: {total} (results found: {total - len(missing)}, missing: {len(missing)})")
    if malformed:
        print("Malformed result files:")
        for item in malformed:
            print(f"  {item}")

    rate = f" ({caught * 100 / planted:.1f}%)" if planted else ""
    print(f"Planted issues caught: {caught}/{planted}{rate}")
    print(f"Clean packets with a false needs_attention warning: {false_alarms}/{clean_packs}")

    if per_split:
        print("By split:")
        for split in sorted(per_split):
            d = per_split[split]
            srate = f" ({d['caught'] * 100 / d['planted']:.1f}%)" if d["planted"] else ""
            print(
                f"  {split}: planted caught {d['caught']}/{d['planted']}{srate}; "
                f"clean packets with a false needs_attention warning "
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
    for item in misses or ["  none"]:
        print(f"  {item}" if misses else item)

    print("False needs_attention warnings on clean packets:")
    for item in false_alarm_details or ["  none"]:
        print(f"  {item}" if false_alarm_details else item)

    return {
        "planted": planted, "caught": caught, "clean_packs": clean_packs,
        "false_alarms": false_alarms, "missing": missing,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python eval/score.py <expected_dir> <results_dir>")
        sys.exit(2)
    score(sys.argv[1], sys.argv[2])
