import re
from datetime import date, datetime
from decimal import Decimal

from ..field_models import FieldKey


NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}|[0-9]+)(?:\.[0-9]{1,2})?"
INCOME = re.compile(
    rf"(?:₹|INR\b|Rs\.?\s*)?\s*(?P<number>{NUMBER})"
    r"(?:\s*(?P<scale>lakh[s]?|lac[s]?|crore[s]?))?"
    r"(?:\s*/-|\s+(?:rupees?|INR))?(?:\s+(?:per\s+annum|per\s+year|annually|p\.?a\.?))?",
    re.IGNORECASE,
)
MONTHLY = re.compile(r"\bmonthly\b|\bper\s+month\b|/\s*(?:month|mo)\b|\bp\.?\s*m\.?$", re.IGNORECASE)
MISREAD_INCOME_GROUP = re.compile(
    r"(?<![0-9,.])(?P<prefix>[0-9]{1,3}(?:,[0-9]{2,3})+)\.(?=[0-9]{3}(?![0-9.,]))"
)


def decimal_string(value: Decimal) -> str:
    result = format(value, "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def normalize_date(value: str) -> str | None:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    numeric = re.fullmatch(r"([0-9]{1,2})([-/.])([0-9]{1,2})\2([0-9]{4})", value)
    if numeric:
        first, second, year = (int(numeric[index]) for index in (1, 3, 4))
        if first <= 12 and second <= 12 and first != second:
            return None
        day, month = (second, first) if second > 12 else (first, second)
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return None
    for pattern in ("%d %B %Y", "%d %b %Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def normalize_value(key: FieldKey, original: str) -> str | None:
    value = " ".join(original.split())
    if not value:
        return None
    if key in (FieldKey.DATE_OF_BIRTH, FieldKey.ISSUE_DATE):
        return normalize_date(value)
    if key == FieldKey.PASSING_YEAR:
        return value if re.fullmatch(r"[12][0-9]{3}", value) else None
    if key in (FieldKey.OBTAINED_MARKS, FieldKey.MAXIMUM_MARKS):
        if re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", value):
            return decimal_string(Decimal(value))
        return None
    if key == FieldKey.ANNUAL_FAMILY_INCOME:
        match = INCOME.fullmatch(value)
        if not match:
            return None
        digits = match["number"].replace(",", "")
        if len(digits.partition(".")[0]) > 15:
            return None
        scale = (match["scale"] or "").lower()
        multiplier = 10_000_000 if scale.startswith("crore") else 100_000 if scale else 1
        return decimal_string(Decimal(digits) * multiplier)
    return value


def suggest_income_repair(original: str) -> str | None:
    """Suggest a missing grouping comma only when existing commas support it."""
    value = " ".join(original.split())
    group = MISREAD_INCOME_GROUP.search(value)
    # A valid prefix could already be followed by a decimal point.
    if group is None or re.fullmatch(NUMBER, group["prefix"]):
        return None
    dot = group.end() - 1
    repaired = value[:dot] + "," + value[dot + 1:]
    match = INCOME.fullmatch(repaired)
    if match is None or match["scale"] or "." in match["number"]:
        return None
    return normalize_value(FieldKey.ANNUAL_FAMILY_INCOME, repaired)
