"""Type coercion. Every case here is a format seen in a real Indian feed."""
from datetime import date
from decimal import Decimal

import pytest

from datacapture.mapping.coercion import to_date, to_decimal, to_integer, to_string


@pytest.mark.parametrize("raw,expected", [
    ("1,23,456.78", Decimal("123456.78")),   # lakh grouping
    ("(1.23)", Decimal("-1.23")),            # accounting negative
    ("1.23-", Decimal("-1.23")),             # trailing sign
    ("-1.23", Decimal("-1.23")),
    ("1.23%", Decimal("1.23")),              # trailing unit
    ("12.5 Cr", Decimal("12.5")),
    ("0.00", Decimal("0.00")),
    (5, Decimal("5")),
])
def test_decimal_formats(raw, expected):
    assert to_decimal(raw) == expected


def test_currency_prefix_is_not_a_decimal_point():
    """'Rs. 1,234' must not become 0.1234 -- the full stop belongs to 'Rs.'."""
    assert to_decimal("Rs. 1,234") == Decimal("1234")
    assert to_decimal("Rs. -1,234") == Decimal("-1234")


@pytest.mark.parametrize("raw", ["10 20", "1 234.5"])
def test_space_separated_digits_are_refused_not_guessed(raw):
    """Ambiguous input returns None so validation reports it, rather than
    silently merging or truncating the number."""
    assert to_decimal(raw) is None


@pytest.mark.parametrize("raw", ["-", "--", "NA", "n/a", "", None])
def test_null_tokens(raw):
    assert to_decimal(raw) is None
    assert to_string(raw) is None


def test_text_is_not_a_null_but_is_not_a_number():
    """'abc' is a perfectly good string and a failed decimal -- not the same
    thing as a null token."""
    assert to_string("abc") == "abc"
    assert to_decimal("abc") is None


def test_zero_is_a_value_not_a_null():
    assert to_decimal("0") == Decimal("0")
    assert to_integer("0") == 0


@pytest.mark.parametrize("raw,expected", [
    ("2026-12-01T00:00:00.000Z", date(2026, 12, 1)),   # ISO from a JSON API
    ("15-Dec-2026", date(2026, 12, 15)),
    ("15/12/2026", date(2026, 12, 15)),
    ("2026-12-15", date(2026, 12, 15)),
    ("31st August 2026", date(2026, 8, 31)),           # ordinal suffix
])
def test_date_formats(raw, expected):
    assert to_date(raw) == expected


def test_unparseable_date_is_none():
    assert to_date("not a date") is None


def test_string_collapses_whitespace():
    assert to_string("  Alpha   Fund \n") == "Alpha Fund"
