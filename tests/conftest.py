import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datacapture.models import (FetchSpec, FieldSpec, FieldType, ParseSpec,
                                Source, SourceKind, ValidationSpec)


@pytest.fixture
def ter_source():
    """A JSON source with a renameable field, mirroring the live AMFI feed."""
    return Source(
        key="demo", name="Demo feed", kind=SourceKind.JSON_API,
        fetch=FetchSpec(url="https://example.test/api"),
        parse=ParseSpec(root="data"),
        fields=(
            FieldSpec(target="Code", source="SchemeCode", required=True),
            FieldSpec(target="Name", source="Scheme_Name", required=True,
                      synonyms=("SchemeName",)),
            FieldSpec(target="TER", source="R_TER", type=FieldType.DECIMAL,
                      synonyms=("R_TotalTER",), pattern=r"^r_.*ter$"),
            FieldSpec(target="AsOn", source="TER_Date", type=FieldType.DATE),
        ),
        validation=ValidationSpec(min_rows=1, unique_key=("Code",),
                                  max_null_ratio=0.2,
                                  numeric_ranges={"TER": (0.0, 5.0)}),
    )


@pytest.fixture
def payload_ok():
    return {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "Alpha", "R_TER": "1.25",
         "TER_Date": "2026-12-01T00:00:00.000Z"},
        {"SchemeCode": "A2", "Scheme_Name": "Beta", "R_TER": "2.50",
         "TER_Date": "2026-12-01T00:00:00.000Z"},
    ]}


@pytest.fixture
def payload_renamed():
    """Same feed after the publisher renames R_TER -> R_TotalTER."""
    return {"data": [
        {"SchemeCode": "A1", "Scheme_Name": "Alpha", "R_TotalTER": "1.25",
         "TER_Date": "2026-12-01T00:00:00.000Z"},
        {"SchemeCode": "A2", "Scheme_Name": "Beta", "R_TotalTER": "2.50",
         "TER_Date": "2026-12-01T00:00:00.000Z"},
    ]}


class FakeFetcher:
    """Returns canned bytes; records what it was asked for."""
    name = "fake"

    def __init__(self, content: bytes, status: int = 200):
        self.content, self.status, self.calls = content, status, []

    def available(self):
        return True, "fake"

    def fetch(self, source, url, params=None):
        from datacapture.models import FetchResult
        self.calls.append((url, dict(params or {})))
        return FetchResult(source_key=source.key, url=url, status_code=self.status,
                           content=self.content, fetcher=self.name, elapsed_s=0.0)


@pytest.fixture
def fake_fetcher():
    return FakeFetcher


class CollectingNotifier:
    def __init__(self):
        self.alerts = []

    def notify(self, result):
        self.alerts.append(result)


@pytest.fixture
def notifier():
    return CollectingNotifier()


@pytest.fixture(autouse=True)
def _no_test_artifacts_in_data(tmp_path, monkeypatch):
    """Keep the suite out of the real data folders.

    The capture report and the download fetcher both write to disk, so running
    the tests left a demo.md and two fake .xls files sitting in data/ next to
    real output -- which is exactly the kind of thing someone later mistakes
    for a live run.
    """
    from datacapture import settings
    from datacapture.store import capture
    monkeypatch.setattr(capture, "CAPTURE_DIR", tmp_path / "capture")
    for name in ("RAW_DIR", "OUTPUT_DIR", "QUARANTINE_DIR", "LOG_DIR",
                 "CONFIG_HISTORY_DIR", "LAST_GOOD_DIR", "MEMORY_DIR", "DRAFT_DIR"):
        monkeypatch.setattr(settings, name, tmp_path / name.lower())
    monkeypatch.setattr(settings, "FIXLOG_PATH", tmp_path / "fix_log.jsonl")
    # Set, not deleted: load_env() fills only what is missing, so a real key
    # in .env can never turn a unit test into a billed call.
    monkeypatch.setenv("LLM_ENABLED", "false")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("DC_AUTO_APPLY", "")
    monkeypatch.setenv("SEMANTIC_SEARCH", "off")     # same result on every machine
