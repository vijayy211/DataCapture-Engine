"""The download fetcher, and the capture report.

Neither test touches the network: the index page is handed in as bytes and the
file GET is stubbed.
"""
import pytest

from datacapture.fetchers.base import FetchError
from datacapture.fetchers.download_fetcher import DownloadFetcher
from datacapture.models import (FetchResult, FetchSpec, FieldSpec, ParseSpec,
                                Source, SourceKind, ValidationSpec)
from datacapture.parsers.base import DictRow
from datacapture.store import capture

INDEX_HTML = b"""<html><body>
  <a href="/help">Back to top</a>
  <div class="views-row"><a href="/files/AAUM_Nov_2026.xls">November 2026</a></div>
  <div class="views-row"><a href="/files/AAUM_Oct_2026.xls">October 2026</a></div>
</body></html>"""


def _source(**download):
    cfg = {"link_selector": "div.views-row a", "base_url": "https://x.test/"}
    cfg.update(download)
    return Source(key="dl", name="Download demo", kind=SourceKind.EXCEL,
                  fetch=FetchSpec(url="https://x.test/index", download=cfg),
                  parse=ParseSpec(), fields=(), validation=ValidationSpec())


@pytest.fixture
def patched(monkeypatch):
    """Serve INDEX_HTML for the page and a caller-chosen body for the file."""
    def go(body=b"\xd0\xcf\x11\xe0fake-xls", status=200):
        monkeypatch.setattr(
            "datacapture.fetchers.registry.get_fetcher",
            lambda name=None: type("F", (), {"fetch": staticmethod(
                lambda *a, **k: FetchResult(source_key="dl", url="https://x.test/index",
                                            status_code=200, content=INDEX_HTML,
                                            fetcher="direct", elapsed_s=0.0))})())
        class R:
            content, status_code = body, status
        monkeypatch.setattr("requests.get", lambda *a, **k: R())
    return go


def test_picks_the_first_matching_link(patched):
    patched()
    res = DownloadFetcher().fetch(_source(match=r"\.xlsx?$"))
    # "Back to top" is an anchor too, and would be picked without the filter.
    assert res.url == "https://x.test/files/AAUM_Nov_2026.xls"


def test_pick_last_takes_the_oldest(patched):
    patched()
    res = DownloadFetcher().fetch(_source(match=r"\.xlsx?$", pick="last"))
    assert res.url.endswith("AAUM_Oct_2026.xls")


def test_missing_link_selector_is_refused():
    with pytest.raises(FetchError, match="link_selector"):
        DownloadFetcher().fetch(_source(link_selector=""))


def test_no_matching_link_says_how_many_anchors_there_were(patched):
    patched()
    with pytest.raises(FetchError, match="anchor"):
        DownloadFetcher().fetch(_source(match=r"\.pdf$"))


def test_html_body_is_not_accepted_as_a_file(patched):
    # The classic silent failure: a login wall or soft 404 arrives as HTTP 200
    # with an HTML body, and the Excel parser then blames itself.
    patched(body=b"<!DOCTYPE html><html><body>Please sign in</body></html>")
    with pytest.raises(FetchError, match="returned HTML, not a file"):
        DownloadFetcher().fetch(_source(match=r"\.xlsx?$"))


# --- the capture report ----------------------------------------------------

def test_capture_marks_matched_and_skipped_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "CAPTURE_DIR", tmp_path)
    src = Source(
        key="t", name="Text demo", kind=SourceKind.TEXT,
        fetch=FetchSpec(url="https://x.test/"),
        parse=ParseSpec(to_markdown=True,
                        row_pattern=r"^\|\s*(?P<d>\d{2}-\w{3}-\d{4})\s*\|\s*(?P<v>[\d.]+)\s*\|\s*$"),
        fields=(FieldSpec(target="D", source="d"),), validation=ValidationSpec())
    html = (b"<table><tr><td>23-Apr-2026</td><td>8.64</td></tr>"
            b"<tr><td>22-Dec-2026</td><td>130.65</td><td>131.51</td></tr></table>")
    path = capture.write(src, html, [DictRow({"d": "23-Apr-2026", "v": "8.64"})])
    text = path.read_text(encoding="utf-8")
    assert ">> | 23-Apr-2026 | 8.64 |" in text        # taken
    assert "   | 22-Dec-2026 | 130.65 | 131.51 |" in text   # seen, skipped
    assert "'d': '23-Apr-2026'" in text               # and what came out of it


def test_capture_never_breaks_a_run(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, "CAPTURE_DIR", tmp_path)
    src = Source(key="t", name="bad", kind=SourceKind.TEXT,
                 fetch=FetchSpec(url="u"),
                 parse=ParseSpec(to_markdown=True, row_pattern="([unclosed"),
                 fields=(), validation=ValidationSpec())
    assert capture.write(src, b"<p>hi</p>", []) is None


def test_run_reports_where_the_capture_went(tmp_path, monkeypatch, ter_source,
                                            payload_ok):
    """A written report nobody is told about is the same as no report.

    This is exactly how it looked broken: the file WAS being written, the run
    said nothing, and the obvious conclusion was that the feature did not work.
    """
    import json
    from datacapture.models import FetchResult
    from datacapture.pipeline import run_source

    monkeypatch.setattr(capture, "CAPTURE_DIR", tmp_path / "capture")

    class F:
        name = "fake"
        def fetch(self, source, url="", params=None, **k):
            return FetchResult(source_key=source.key, url="https://x.test/api",
                               status_code=200,
                               content=json.dumps(payload_ok).encode(),
                               fetcher="fake", elapsed_s=0.0)

    res = run_source(ter_source, fetcher=F(), write_output=False)
    assert res.capture_path, "the run must say where the capture report went"
    assert (tmp_path / "capture" / "demo.md").exists()


def test_a_capture_that_cannot_be_written_is_raised_as_an_issue(
        tmp_path, monkeypatch, ter_source, payload_ok):
    import json
    from datacapture.models import FetchResult
    from datacapture.pipeline import run_source

    # Point the capture dir at a FILE, so mkdir cannot succeed.
    blocker = tmp_path / "blocked"
    blocker.write_text("not a directory")
    monkeypatch.setattr(capture, "CAPTURE_DIR", blocker / "capture")

    class F:
        name = "fake"
        def fetch(self, source, url="", params=None, **k):
            return FetchResult(source_key=source.key, url="u", status_code=200,
                               content=json.dumps(payload_ok).encode(),
                               fetcher="fake", elapsed_s=0.0)

    res = run_source(ter_source, fetcher=F(), write_output=False)
    assert any(i.code == "CAPTURE_NOT_WRITTEN" for i in res.issues)


def test_a_locked_output_file_does_not_kill_the_run(tmp_path, monkeypatch,
                                                    ter_source, payload_ok):
    """A CSV open in Excel is locked on Windows.

    Letting the PermissionError escape killed the whole batch: the sources
    after the locked one never ran. And reporting "published" when no file was
    written is worse than the crash -- it reads as success.
    """
    import json
    from datacapture.models import FetchResult, Outcome
    from datacapture.pipeline import run_source
    from datacapture.store import output

    monkeypatch.setattr(capture, "CAPTURE_DIR", tmp_path / "capture")

    def locked(*a, **k):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(output, "write_csv", locked)

    class F:
        name = "fake"
        def fetch(self, source, url="", params=None, **k):
            return FetchResult(source_key=source.key, url="u", status_code=200,
                               content=json.dumps(payload_ok).encode(),
                               fetcher="fake", elapsed_s=0.0)

    res = run_source(ter_source, fetcher=F())          # must not raise
    assert any(i.code == "OUTPUT_NOT_WRITTEN" for i in res.issues)
    assert res.outcome is not Outcome.PUBLISHED, "nothing was written"
