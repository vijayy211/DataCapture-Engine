import json

from datacapture.mapping.mapper import map_rows
from datacapture.models import ParseSpec, SourceKind
from datacapture.parsers import registry
from datacapture.validation.validator import is_blocking, validate


def check(source, payload):
    rows = registry.parse(SourceKind.JSON_API, json.dumps(payload).encode(),
                          ParseSpec(root="data"))
    mapping = map_rows(source, rows)
    return mapping, validate(source, mapping)


def codes(issues):
    return {i.code for i in issues}


def test_clean_payload_raises_nothing(ter_source, payload_ok):
    _, issues = check(ter_source, payload_ok)
    assert issues == []
    assert not is_blocking(issues)


def test_missing_column_blocks_publication(ter_source):
    _, issues = check(ter_source, {"data": [{"SchemeCode": "A", "Scheme_Name": "B"}]})
    assert "FIELD_MISSING" in codes(issues)
    assert is_blocking(issues)


def test_empty_payload_blocks_on_row_count(ter_source):
    _, issues = check(ter_source, {"data": []})
    assert "ROW_COUNT_LOW" in codes(issues)
    assert is_blocking(issues)


def test_duplicate_key_warns_but_does_not_block(ter_source):
    """A duplicate is a data-quality warning; it does not mean the extraction
    went to the wrong column."""
    payload = {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "x", "R_TER": "1", "TER_Date": "2026-12-01"},
        {"SchemeCode": "A1", "Scheme_Name": "y", "R_TER": "2", "TER_Date": "2026-12-01"}]}
    _, issues = check(ter_source, payload)
    assert "DUPLICATE_KEY" in codes(issues)
    assert not is_blocking(issues)


def test_out_of_range_warns_but_does_not_block(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "x", "R_TER": "99",
                         "TER_Date": "2026-12-01"}]}
    _, issues = check(ter_source, payload)
    assert "OUT_OF_RANGE" in codes(issues)
    assert not is_blocking(issues)


def test_required_column_with_nulls_blocks(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": None, "R_TER": "1",
                         "TER_Date": "2026-12-01"},
                        {"SchemeCode": "A2", "Scheme_Name": "y", "R_TER": "1",
                         "TER_Date": "2026-12-01"}]}
    _, issues = check(ter_source, payload)
    assert is_blocking(issues)


def test_issue_message_names_the_column(ter_source):
    _, issues = check(ter_source, {"data": [{"SchemeCode": "A", "Scheme_Name": "B"}]})
    assert any(i.field == "TER" for i in issues)
    assert "TER" in str([str(i) for i in issues])


def test_per_field_null_tolerance_overrides_the_source_default():
    """A legitimately sparse column must not force the whole source's limit
    loose -- that would stop the limit guarding its neighbours."""
    from dataclasses import replace
    from datacapture.models import FieldSpec, FieldType

    def source_with(tolerance):
        from conftest import ter_source as _  # noqa: F401
        return tolerance

    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "a", "R_TER": "1",
                         "TER_Date": "2026-12-01"},
                        {"SchemeCode": "A2", "Scheme_Name": "b", "R_TER": None,
                         "TER_Date": "2026-12-01"}]}
    from datacapture.models import (FetchSpec, ParseSpec, Source, SourceKind,
                                    ValidationSpec)
    fields = (FieldSpec(target="Code", source="SchemeCode", required=True),
              FieldSpec(target="TER", source="R_TER", type=FieldType.DECIMAL,
                        max_null_ratio=0.9))
    src = Source(key="t", name="t", kind=SourceKind.JSON_API,
                 fetch=FetchSpec(url="https://x.test"), parse=ParseSpec(root="data"),
                 fields=fields, validation=ValidationSpec(max_null_ratio=0.0))
    _, issues = check(src, payload)
    assert "NULL_RATIO_HIGH" not in codes(issues)
