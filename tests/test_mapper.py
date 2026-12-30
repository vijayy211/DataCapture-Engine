import json

from datacapture.mapping.mapper import map_rows
from datacapture.models import ParseSpec, SourceKind
from datacapture.parsers import registry


def rows_of(payload):
    return registry.parse(SourceKind.JSON_API, json.dumps(payload).encode(),
                          ParseSpec(root="data"))


def test_primary_locator_is_used_when_present(ter_source, payload_ok):
    result = map_rows(ter_source, rows_of(payload_ok))
    assert result.ok
    assert result.resolved["TER"] == "R_TER"
    assert float(result.rows[0]["TER"]) == 1.25


def test_declared_synonym_absorbs_a_rename(ter_source, payload_renamed):
    """No code change, no repair step: the alternative name was anticipated."""
    result = map_rows(ter_source, rows_of(payload_renamed))
    assert result.ok
    assert result.resolved["TER"] == "R_TotalTER"
    assert float(result.rows[1]["TER"]) == 2.50


def test_unknown_field_is_reported_not_silently_null(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "Alpha",
                         "SomethingElse": "1.25"}]}
    result = map_rows(ter_source, rows_of(payload))
    assert "TER" in result.unresolved
    assert result.coverage["TER"] == 0.0


def test_overrides_force_a_locator(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "A", "mystery": "3.3"}]}
    result = map_rows(ter_source, rows_of(payload), overrides={"TER": "mystery"})
    assert float(result.rows[0]["TER"]) == 3.3


def test_coverage_is_reported_per_column(ter_source):
    payload = {"data": [{"SchemeCode": "A1", "Scheme_Name": "A", "R_TER": "1.0"},
                        {"SchemeCode": "A2", "Scheme_Name": "B", "R_TER": None}]}
    result = map_rows(ter_source, rows_of(payload))
    assert result.coverage["TER"] == 0.5
    assert result.coverage["Code"] == 1.0


def test_empty_payload_reports_required_fields(ter_source):
    result = map_rows(ter_source, [])
    assert "Code" in result.unresolved and "Name" in result.unresolved
