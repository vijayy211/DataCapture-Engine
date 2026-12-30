"""Text/Markdown extraction: the PDF-style approach applied to a web page."""
import pytest

from datacapture.models import ParseSpec, SourceKind
from datacapture.parsers import registry
from datacapture.parsers.base import ParseError
from datacapture.parsers.text_parser import to_markdown

PAGE = b"""<html><body>
  <div class="accordionContent"><table>
    <tr><th>Policy Repo Rate</th><td>:
        6.00%</td></tr>
    <tr><th>91 day T-bills</th><td>: 6.1342%*</td></tr>
  </table></div>
</body></html>"""

ROW = r'^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$'


def test_markdown_keeps_label_and_value_on_one_line():
    """The reason a plain text dump fails: lxml puts the label, the colon and
    the value on three separate lines, and nothing then ties them together."""
    md = to_markdown(PAGE)
    assert "| Policy Repo Rate | : 6.00% |" in md
    assert "| 91 day T-bills | : 6.1342%* |" in md


def test_named_groups_become_locators():
    rows = registry.parse(SourceKind.TEXT, PAGE, ParseSpec(row_pattern=ROW))
    assert len(rows) == 2
    assert rows[0].get("label") == "Policy Repo Rate"
    assert rows[0].get("value") == "6.00%"
    assert set(rows[0].available_locators()) == {"label", "value"}


def test_a_label_starting_with_a_digit_is_not_dropped():
    """A regex encodes assumptions a selector never needed. Requiring the label
    to START with a letter silently lost 8 of RBI's 29 rows."""
    rows = registry.parse(SourceKind.TEXT, PAGE, ParseSpec(row_pattern=ROW))
    assert [r.get("label") for r in rows] == ["Policy Repo Rate", "91 day T-bills"]

    strict = r'^\|\s*(?P<label>[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$'
    fewer = registry.parse(SourceKind.TEXT, PAGE, ParseSpec(row_pattern=strict))
    assert len(fewer) == 1, "this is the bug the loose pattern avoids"


def test_markup_changes_that_break_a_selector_do_not_break_text():
    restyled = PAGE.replace(b"<th>", b"<td>").replace(b"</th>", b"</td>")
    renamed = restyled.replace(b"accordionContent", b"ratesPanel")
    rows = registry.parse(SourceKind.TEXT, renamed, ParseSpec(row_pattern=ROW))
    assert [r.get("label") for r in rows] == ["Policy Repo Rate", "91 day T-bills"]


def test_losing_the_table_tags_defeats_text_extraction_too():
    """The honest limit: flattening needs a row to BE a row. Without <tr>, the
    label and value separate again and no regex can pair them."""
    import re
    flattened = re.sub(rb"</?(table|tbody|tr|th|td)[^>]*>", b"<div>", PAGE)
    assert registry.parse(SourceKind.TEXT, flattened, ParseSpec(row_pattern=ROW)) == []


def test_a_text_source_without_a_pattern_is_refused():
    with pytest.raises(ParseError, match="row_pattern"):
        registry.parse(SourceKind.TEXT, PAGE, ParseSpec())


def test_a_pattern_with_no_named_groups_is_refused():
    with pytest.raises(ParseError, match="named groups"):
        registry.parse(SourceKind.TEXT, PAGE, ParseSpec(row_pattern=r"^\|.*\|$"))
