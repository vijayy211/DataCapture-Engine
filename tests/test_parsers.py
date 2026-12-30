import json

import pytest

from datacapture.models import ParseSpec, SourceKind
from datacapture.parsers import registry
from datacapture.parsers.base import ParseError, normalise_key


def test_json_walks_a_nested_root():
    body = json.dumps({"result": {"rows": [{"a": 1}]}}).encode()
    rows = registry.parse(SourceKind.JSON_API, body, ParseSpec(root="result.rows"))
    assert rows[0].get("a") == 1


def test_json_bad_path_names_what_was_available():
    body = json.dumps({"data": []}).encode()
    with pytest.raises(ParseError) as exc:
        registry.parse(SourceKind.JSON_API, body, ParseSpec(root="nope"))
    assert "data" in str(exc.value)


def test_non_json_body_reports_the_first_bytes():
    with pytest.raises(ParseError) as exc:
        registry.parse(SourceKind.JSON_API, b"<html>Access Denied</html>", ParseSpec())
    assert "Access Denied" in str(exc.value)


def test_dict_row_lookup_ignores_case_and_punctuation():
    body = json.dumps({"d": [{"Scheme  Name": "Alpha"}]}).encode()
    row = registry.parse(SourceKind.JSON_API, body, ParseSpec(root="d"))[0]
    assert row.get("scheme name") == "Alpha"
    assert normalise_key("Regular Plan - Total TER") == "regular plan total ter"


def test_xls_that_is_really_html_is_parsed_not_rejected():
    """Indian exchange sites serve HTML tables named .xls. Sniffing the bytes
    avoids a misleading 'corrupt workbook' error."""
    body = (b"<html><table><tr><th>Index</th><th>Close</th></tr>"
            b"<tr><td>NIFTY</td><td>26017</td></tr></table></html>")
    rows = registry.parse(SourceKind.EXCEL, body, ParseSpec())
    assert rows[0].as_dict() == {"Index": "NIFTY", "Close": "26017"}


def test_excel_rejects_genuinely_unreadable_content():
    with pytest.raises(ParseError):
        registry.parse(SourceKind.EXCEL, b"\x00\x01binary junk", ParseSpec())


def test_delimited_drops_bare_category_headings():
    """AMFI's NAV file interleaves headings with data; a heading has fewer
    columns than the header and must not become a row with null NAV."""
    body = b"Code;Name;NAV\nOpen Ended Schemes\n1;Alpha;10.5\n2;Beta;11.0"
    rows = registry.parse(SourceKind.DELIMITED, body, ParseSpec(delimiter=";"))
    assert [r.get("Name") for r in rows] == ["Alpha", "Beta"]


def test_html_rows_expose_the_locators_they_offer():
    body = (b"<ul><li class='row'><span class='nm'>NIFTY</span>"
            b"<b class='val'>26017</b></li></ul>")
    rows = registry.parse(SourceKind.HTML, body, ParseSpec(row_selector="li.row"))
    assert rows[0].get(".nm::text") == "NIFTY"
    assert ".val" in rows[0].available_locators()


def test_html_attribute_locator():
    body = b"<div class='r'><a class='lnk' href='/x.pdf'>f</a></div>"
    rows = registry.parse(SourceKind.HTML, body, ParseSpec(row_selector="div.r"))
    assert rows[0].get(".lnk::attr(href)") == "/x.pdf"


def test_class_less_table_still_offers_locators():
    """rbi.org.in style markup: no classes anywhere. Without positional
    locators the repairer would have nothing to work with."""
    body = (b"<table><tr><th>Policy Repo Rate</th><td>: 6.00%</td></tr></table>")
    rows = registry.parse(SourceKind.HTML, body, ParseSpec(row_selector="tr"))
    offered = rows[0].available_locators()
    assert "th:nth-child(1)" in offered
    assert "td:nth-child(2)" in offered
    assert "td" in offered
    assert rows[0].get("th::text") == "Policy Repo Rate"
