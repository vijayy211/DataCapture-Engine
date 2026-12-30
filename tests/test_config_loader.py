"""A bad config must fail at review time, not at 06:00 in a scheduled job."""
import pytest

from datacapture.config.loader import ConfigError, load_all, load_source

GOOD = """
key: demo
name: Demo
kind: json_api
fetch: {url: "https://example.test/api"}
parse: {root: data}
fields:
  - {target: Code, source: SchemeCode, required: true}
  - {target: TER, source: R_TER, type: decimal, synonyms: [R_TotalTER]}
validation:
  unique_key: [Code]
  numeric_ranges: {TER: [0, 5]}
"""


def write(tmp_path, text, name="demo.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_a_good_config(tmp_path):
    source = load_source(write(tmp_path, GOOD))
    assert source.key == "demo"
    assert source.target_columns == ("Code", "TER")
    assert source.field_by_target("TER").locators() == ("R_TER", "R_TotalTER")
    assert source.validation.numeric_ranges["TER"] == (0.0, 5.0)


@pytest.mark.parametrize("mutation,fragment", [
    ("kind: json_api\n",            "kind"),            # kind removed
    ('fetch: {url: "https://example.test/api"}\n', "fetch"),
])
def test_missing_required_block_is_rejected(tmp_path, mutation, fragment):
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, GOOD.replace(mutation, "")))
    assert fragment in str(exc.value)


def test_unknown_kind_lists_the_valid_ones(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, GOOD.replace("kind: json_api", "kind: carrier_pigeon")))
    assert "json_api" in str(exc.value)


def test_unknown_field_type_is_rejected(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, GOOD.replace("type: decimal", "type: money")))
    assert "money" in str(exc.value)


def test_duplicate_target_columns_are_rejected(tmp_path):
    text = GOOD.replace("- {target: TER, source: R_TER, type: decimal, synonyms: [R_TotalTER]}",
                        "- {target: Code, source: Other}")
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, text))
    assert "duplicate" in str(exc.value).lower()


def test_validation_referring_to_an_unknown_column_is_rejected(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, GOOD.replace("unique_key: [Code]", "unique_key: [Nope]")))
    assert "Nope" in str(exc.value)


def test_html_source_must_declare_a_row_selector(tmp_path):
    text = GOOD.replace("kind: json_api", "kind: html")
    with pytest.raises(ConfigError) as exc:
        load_source(write(tmp_path, text))
    assert "row_selector" in str(exc.value)


def test_shipped_configs_all_load():
    """The repo's own configs are part of the test suite."""
    sources = load_all()
    assert sources, "no configs found"
    for key, source in sources.items():
        assert source.fields, f"{key} declares no fields"
