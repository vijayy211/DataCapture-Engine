"""The bridge to the real capture engine in ../src/datacapture.

Every demo runs `pipeline.run_source`, the function the daily run uses. Only two
things are replaced, and only while a demo runs:

    the network    pages come from a `Site`, a dictionary of made-up addresses
    Claude         answers come from services/assistant.py, fixed rules, offline

Everything else is the engine: reading, checking, comparing, testing a repair,
writing the settings file, the log. Files go to runtime/, never to ../configs or
../data.
"""
from __future__ import annotations

import difflib
import os
import shutil
import sys
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Iterator
from urllib.parse import urlencode

HOME = Path(__file__).resolve().parents[1]
PROJECT = HOME.parent
RUNTIME = HOME / "runtime"
if str(PROJECT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT / "src"))

from datacapture import settings                                      # noqa: E402
from datacapture.config.loader import load_source, parse_source       # noqa: E402
from datacapture.fetchers import registry                             # noqa: E402
from datacapture.fetchers.base import FetchError                      # noqa: E402
from datacapture.models import FetchResult, Source                    # noqa: E402
from datacapture.pipeline import change_for, run_source               # noqa: E402
from datacapture.repair.config_heal import ConfigHealer               # noqa: E402
from datacapture.repair.synonym_repair import SynonymRepairer         # noqa: E402
from datacapture.store import capture, config_writer, fixlog          # noqa: E402

from . import assistant                                               # noqa: E402

NOT_FOUND = b"<html><body><h1>404</h1><p>Page not found</p></body></html>"
_FOLDERS = ("SOURCE_DIR", "OUTPUT_DIR", "RAW_DIR", "QUARANTINE_DIR", "LOG_DIR",
            "CONFIG_HISTORY_DIR", "LAST_GOOD_DIR", "MEMORY_DIR", "DRAFT_DIR")
# The engine keeps its folders in module variables, so one demo runs at a time.
_LOCK = threading.RLock()


@dataclass
class Site:
    """A made-up website: address -> bytes, or a number for an HTTP error."""
    pages: dict[str, bytes | int]

    def get(self, url: str) -> tuple[int, bytes]:
        page = self.pages.get(url, 404)
        if isinstance(page, int):
            return page, NOT_FOUND
        return 200, page


@dataclass
class Report:
    """One run, as plain values that a page can show."""
    outcome: str
    rows: list[dict[str, str]]
    issues: list[tuple[str, str, str]]          # code, column, message
    repairs: list[dict[str, Any]]
    notes: list[str]
    yaml_before: str
    yaml_after: str
    seconds: float
    questions: list[str]                        # what the assistant was asked
    url: str = ""
    seen: dict[str, str] = field(default_factory=dict)

    @property
    def delivered(self) -> bool:
        return self.outcome in ("published", "held_for_approval")

    @property
    def codes(self) -> set[str]:
        return {code for code, _, _ in self.issues}

    @property
    def changes(self) -> list[str]:
        """Lines of the settings file that changed, '-' old and '+' new."""
        lines = difflib.unified_diff(self.yaml_before.splitlines(),
                                     self.yaml_after.splitlines(), lineterm="", n=0)
        return [line for line in lines
                if line[:1] in "+-" and line[:3] not in ("+++", "---")]


def _patient(step: Callable) -> Callable:
    """Windows can lock a new file for a moment (virus scan). Try again, three times."""
    @wraps(step)
    def run(*args: Any, **kwargs: Any) -> Any:
        for wait in (0.1, 0.3, 0.6):
            try:
                return step(*args, **kwargs)
            except PermissionError:
                time.sleep(wait)
        return step(*args, **kwargs)
    return run


class _SiteFetcher:
    name = "direct"

    def __init__(self, site: Site) -> None:
        self.site = site

    def available(self) -> tuple[bool, str]:
        return True, "made-up website"

    def fetch(self, source: Source, url: str = "", params: dict | None = None,
              **_: Any) -> FetchResult:
        url = url or source.fetch.url
        if not isinstance(self.site, Site):             # a real website, services/live.py
            # the engine looks around with one try; the source itself has more
            status, content = self.site.get(url, params, fresh=source.fetch.retries > 1)
            return FetchResult(source.key, url, status, content, "direct", 0.0)
        paged = f"{url}?{urlencode(params)}" if params else url
        status, content = self.site.get(paged if paged in self.site.pages else url)
        if status == 503:
            raise FetchError(f"{url} did not answer: the site is down (HTTP 503)")
        return FetchResult(source.key, url, status, content, "direct", 0.0)


class _Silent:
    def notify(self, result: Any) -> None:
        pass


class Box:
    """A private copy of everything the engine writes, for one demo."""

    def __init__(self, name: str, session: str = "default") -> None:
        self.root = RUNTIME / session / name
        self.site = Site({})

    def reset(self) -> None:
        if RUNTIME in self.root.parents:
            for _ in range(5):
                shutil.rmtree(self.root, ignore_errors=True)
                if not self.root.exists():
                    break
                time.sleep(0.1)
        self.site = Site({})

    @contextmanager
    def open(self, auto_apply: bool = True) -> Iterator[None]:
        """Point the engine at this box, and put everything back afterwards."""
        site = self.site
        env = {"LLM_ENABLED": "false", "SEMANTIC_SEARCH": "off",
               "DC_AUTO_APPLY": "true" if auto_apply else "false",
               "DC_AUTO_APPLY_MIN_CONFIDENCE": "0.95", "LLM_PICK_MIN_CONFIDENCE": "0.95",
               "LLM_MAX_ATTEMPTS": "2",
               # the stand-in cannot ask for the rest of a long menu, so it gets all of it
               "LLM_MAX_EVIDENCE_CHARS": "4000000", "MAX_YAML_CHANGES": "10"}

        with _LOCK:
            old_env = {k: os.environ.get(k) for k in env}
            old = {n: getattr(settings, n) for n in (*_FOLDERS, "FIXLOG_PATH")}
            old_capture, old_builders = capture.CAPTURE_DIR, dict(registry._BUILDERS)
            try:
                os.environ.update(env)
                for name in _FOLDERS:
                    setattr(settings, name, self.root / name.lower())
                settings.FIXLOG_PATH = self.root / "fix_log.jsonl"
                capture.CAPTURE_DIR = self.root / "capture"
                settings.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
                registry._BUILDERS.update({n: lambda: _SiteFetcher(site)
                                           for n in ("direct", "zyte", "selenium")})
                yield
            finally:
                for name, value in old.items():
                    setattr(settings, name, value)
                capture.CAPTURE_DIR = old_capture
                registry._BUILDERS.clear()
                registry._BUILDERS.update(old_builders)
                for name, value in old_env.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value

    # -- the settings file of a source ---------------------------------------
    @_patient
    def register(self, key: str, text: str) -> Source:
        """Checked by the engine's own loader before it is written."""
        with self.open():
            path = settings.SOURCE_DIR / f"{key}.yaml"
            source = parse_source(text, path)
            path.write_text(text, encoding="utf-8", newline="\n")
        return source

    def yaml(self, key: str) -> str:
        path = self.root / "source_dir" / f"{key}.yaml"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def source(self, key: str) -> Source:
        return load_source(self.root / "source_dir" / f"{key}.yaml")

    def forget_good(self, key: str) -> None:
        """Live demos: the engine may not look up the right address in its own archive."""
        (self.root / "last_good_dir" / f"{key}.yaml").unlink(missing_ok=True)

    # -- running -------------------------------------------------------------
    @_patient
    def run(self, key: str, auto_apply: bool = True) -> Report:
        helper = assistant.Assistant()
        with self.open(auto_apply):
            before, source = self.yaml(key), self.source(key)
            healer = ConfigHealer(client=helper)
            matcher = assistant.ColumnMatcher(helper)
            healer.enabled = matcher.enabled = True
            start = time.perf_counter()
            result = run_source(source, notifier=_Silent(), healer=healer,
                                repairers=[SynonymRepairer(), matcher],
                                ask=helper.pick, judge=helper.judge)
            seconds = time.perf_counter() - start
        return Report(
            outcome=result.outcome.value,
            rows=[{k: "" if v is None else str(v) for k, v in r.items()} for r in result.rows],
            issues=[(i.code, i.field, _plain(i.message)) for i in result.issues],
            repairs=result.repairs, notes=result.notes,
            yaml_before=before, yaml_after=self.yaml(key), seconds=seconds,
            questions=helper.asked, url=result.fetch.url if result.fetch else source.fetch.url,
            seen=result.seen)

    # -- a person decides ----------------------------------------------------
    def pending(self) -> list[dict[str, Any]]:
        with self.open():
            return fixlog.pending_approvals()

    @_patient
    def approve(self, key: str, user: str = "demo user",
                edits: dict[str, Any] | None = None) -> None:
        """Write the waiting change, or `edits` that a person chose instead."""
        with self.open():
            waiting = {e["source"]: e for e in fixlog.pending_approvals()}.get(key)
            proposal = ({"locators": {}, "edits": edits, "by": user} if edits is not None
                        else waiting["proposal"] if waiting else None)
            if proposal is None:
                raise ValueError(f"nothing is waiting for {key}")
            config_writer.update(key, change_for(proposal))
            fixlog.record(key, "repair_approved", {"proposal": proposal, "by_user": user})

    def reject(self, key: str, user: str = "demo user", why: str = "") -> None:
        with self.open():
            fixlog.record(key, "repair_rejected", {"by_user": user, "why": why})

    def restore(self, key: str, text: str, user: str = "demo user", why: str = "") -> None:
        """Put an earlier settings file back."""
        self.register(key, text)
        with self.open():
            fixlog.record(key, "rolled_back", {"by_user": user, "why": why})

    @_patient
    def try_out(self, key: str, edits: dict[str, Any], site: Site | None = None) -> Report:
        """What would happen with these edits? Runs in a copy, changes nothing here."""
        copy = Box(self.root.name + "_try", self.root.parent.name)
        copy.reset()
        shutil.copytree(self.root, copy.root)
        copy.site = site or self.site
        try:
            if edits:
                copy.approve(key, edits=edits)
            return copy.run(key)
        finally:
            copy.reset()

    def log(self) -> list[dict[str, Any]]:
        with self.open():
            return fixlog.read_all()


def _plain(message: str) -> str:
    """The engine names the model it normally asks. Here it was the stand-in."""
    return message.replace("Claude's", "the assistant's").replace("Claude", "the assistant")
