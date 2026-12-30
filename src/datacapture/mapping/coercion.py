"""Source text -> typed value.

Deliberately strict. A value that cannot be converted becomes None and is
counted as missing, never silently coerced to 0 -- a zero TER or a zero NAV
reads as real data downstream and is far more dangerous than a gap.

Indian market files bring a specific set of habits, all handled here:
    "1,23,456.78"   lakh-grouped digits
    "(1.23)"        parentheses for negative
    "-" / "NA"      not a number, a placeholder for absent
    "1.23%"         trailing unit
    "Rs. 1,234"     leading unit
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from ..models import FieldSpec, FieldType

NULL_TOKENS = {"", "-", "--", "n/a", "na", "nil", "null", "none", "nav", "#n/a"}

_DEFAULT_DATE_FORMATS = (
    "%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%b-%y",
    "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y",
    "%Y/%m/%d", "%m/%d/%Y", "%d.%m.%Y", "%d-%B-%Y",
)

# Pull the number OUT of the text rather than deleting what is not a number.
# Deleting fails on a unit that contains punctuation: "Rs. 1,234" loses the
# letters but keeps the full stop, and 1,234 silently becomes 0.1234.
_NUMBER_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?")


def is_null(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in NULL_TOKENS
    return False


def to_decimal(value: Any) -> Decimal | None:
    if is_null(value):
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))

    text = str(value).strip()
    match = _NUMBER_TOKEN.search(text)
    if not match:
        return None

    digits = match.group().replace(",", "").replace(" ", "").rstrip(".")
    if not digits or digits == ".":
        return None
    try:
        number = Decimal(digits)
    except InvalidOperation:
        return None

    before = text[:match.start()]
    after = text[match.end():]

    # "10 20" must not become 1020, and "1 234.5" must not become 1. Space-
    # separated digits are ambiguous, so refuse the value and let validation
    # report it as missing. A refused value is visible; a guessed one is not.
    if re.match(r"\s+\d", after):
        return None
    negative = (
        before.rstrip().endswith("-")                 # -1.23, Rs. -1.23
        or after.lstrip().startswith("-")             # 1.23-  (trailing sign)
        or ("(" in before and ")" in after)           # (1.23) accounting style
    )
    return -number if negative else number


def to_integer(value: Any) -> int | None:
    number = to_decimal(value)
    if number is None:
        return None
    try:
        return int(number)
    except (ValueError, OverflowError):
        return None


def to_date(value: Any, formats: tuple[str, ...] = ()) -> date | None:
    if is_null(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = str(value).strip()

    # ISO-8601, with or without a time and a 'Z'. JSON APIs return this far
    # more often than any d-m-Y form, and a strptime list will never match it.
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        pass

    # Sites that render dates without separators ("Ason31stAugust2026") and
    # ordinal suffixes both break strptime; strip them before trying.
    text = re.sub(r"(\d+)(st|nd|rd|th)", r"\1", text, flags=re.I)
    for fmt in (*formats, *_DEFAULT_DATE_FORMATS):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def to_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in NULL_TOKENS:
        return None
    return " ".join(text.split())


def clean(value: Any, spec: FieldSpec) -> Any:
    """The raw value with what this column says about it applied: the site's
    own words for 'no value', and the part of the text that is ours."""
    if value is None or not (spec.null_values or spec.extract):
        return value
    text = str(int(value) if isinstance(value, float) and value.is_integer() else value).strip()
    if text in spec.null_values:
        return None
    if spec.extract:
        found = re.search(spec.extract, text, re.I)
        return found.group(1) if found else None
    return value


def coerce(value: Any, ftype: FieldType,
           date_formats: tuple[str, ...] = ()) -> Any:
    if ftype is FieldType.DECIMAL:
        return to_decimal(value)
    if ftype is FieldType.INTEGER:
        return to_integer(value)
    if ftype is FieldType.DATE:
        return to_date(value, date_formats)
    return to_string(value)
