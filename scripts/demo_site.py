"""The small website that demo_ceo.py and the tests read, and the folders they write to.

Not a demo by itself. The pages are in samples/; open them in a browser to compare.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler
from pathlib import Path

from datacapture import settings
from datacapture.store import capture

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
PAGE = (SAMPLES / "complex_page.html").read_text(encoding="utf-8")
PROSE = (SAMPLES / "sentence_page.html").read_text(encoding="utf-8")


def swap(*pairs, page=PAGE):
    for old, new in pairs:
        assert old in page, old
        page = page.replace(old, new)
    return page


class Site(BaseHTTPRequestHandler):
    page = PAGE

    def do_GET(self):
        body = Site.page.encode()
        self.send_response(200 if self.path == "/" else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Quiet:
    def notify(self, result):
        pass


def folders(root: Path) -> None:
    for name in ("SOURCE_DIR", "OUTPUT_DIR", "RAW_DIR", "QUARANTINE_DIR", "LOG_DIR",
                 "CONFIG_HISTORY_DIR", "LAST_GOOD_DIR", "MEMORY_DIR", "DRAFT_DIR"):
        setattr(settings, name, root / name.lower())
    settings.FIXLOG_PATH = root / "fix_log.jsonl"
    capture.CAPTURE_DIR = root / "capture"
    settings.SOURCE_DIR.mkdir(parents=True)
