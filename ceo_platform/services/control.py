"""The control panel's way to the engine in ../src.

    settings   configs/sources/<source>.yaml, changed through the engine's own
               config_writer.update: checked by the loader, old version kept in
               data/config_history, then swapped in one step
    running    the command of run.bat, in the engine's own Python, with its .env

Nothing here reads a website, checks data or repairs. That is all the engine.
"""
from __future__ import annotations

import csv
import difflib
import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import yaml

PROJECT = Path(os.environ.get("ENGINE_PROJECT") or Path(__file__).resolve().parents[2])
TERMINAL_ENV = dict(os.environ)
if str(PROJECT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT / "src"))

from datacapture.config.loader import load_source                     # noqa: E402
from datacapture.models import Source, SourceKind                     # noqa: E402
from datacapture.registration import form                             # noqa: E402
from datacapture.store import config_writer, fixlog, output           # noqa: E402

SOURCES = PROJECT / "configs" / "sources"
DATA = PROJECT / "data"
REGISTER = PROJECT / "register"
TYPES = ("string", "decimal", "integer", "date")
SaveError = config_writer.ConfigWriteError


def python() -> Path:
    given = os.environ.get("ENGINE_PYTHON")
    return Path(given) if given else PROJECT / ".venv" / "Scripts" / "python.exe"


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------

def sources() -> dict[str, Source | str]:
    """Every source by file name. A file that does not load: its error."""
    out: dict[str, Source | str] = {}
    for path in sorted(SOURCES.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        try:
            out[path.stem] = load_source(path)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            out[path.stem] = str(exc)
    return out


def text_of(key: str) -> str:
    return config_writer.read_text(SOURCES / f"{key}.yaml")


def _memory(name: str) -> Any:
    try:
        return json.loads((DATA / "memory" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def site_names(source: Source) -> list[str]:
    """What the website called its fields at the last good run."""
    if source.kind == SourceKind.TEXT and source.parse.row_pattern:
        return list(re.compile(source.parse.row_pattern).groupindex)
    return list(_memory(f"{source.key}.page.json").get("header") or [])


def item_names(source: Source) -> list[str]:
    """Single figures: every name that was on the page at the last good run."""
    return list(_memory(f"{source.key}.json"))


def last_output(source: Source) -> tuple[Path, list[dict[str, str]], datetime | None]:
    path = DATA / "output" / output.path_for(source).name
    try:
        return (path, output._FORMATS[source.output.format][1](path),
                datetime.fromtimestamp(path.stat().st_mtime))
    except (OSError, ValueError, KeyError, csv.Error):
        return path, [], None


def pending(key: str) -> dict[str, Any] | None:
    return next((e for e in fixlog.pending_approvals(DATA / "fix_log.jsonl")
                 if e["source"] == key), None)


def versions(key: str) -> list[Path]:
    """Earlier settings files, newest first."""
    return sorted((DATA / "config_history").glob(f"{key}__*.yaml"), reverse=True)


def version_time(path: Path) -> str:
    stamp = path.stem.rpartition("__")[2]
    try:
        return datetime.strptime(stamp, "%Y%m%d_%H%M%S_%f").strftime("%d %b %Y, %H:%M:%S")
    except ValueError:
        return stamp


def changes(old: str, new: str) -> list[str]:
    lines = difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
    return [x for x in lines if x[:1] in "+-" and x[:3] not in ("+++", "---")]


def engine_env() -> dict[str, str]:
    """What the engine will see: the terminal first, then .env, like settings.load_env."""
    env = dict(TERMINAL_ENV)
    try:
        lines = (PROJECT / ".env").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        name, sign, value = line.strip().partition("=")
        if sign and not name.startswith("#"):
            env.setdefault(name.strip(), value.strip())
    return env


def claude_ready() -> bool:
    env = engine_env()
    return _yes(env.get("LLM_ENABLED")) and bool(env.get("ANTHROPIC_API_KEY", "").strip())


def auto_write() -> bool:
    return _yes(engine_env().get("DC_AUTO_APPLY"))


def _yes(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes"}


# --------------------------------------------------------------------------
# Changing a settings file. The text is edited in place, so comments survive.
# --------------------------------------------------------------------------

def save(key: str, change: Callable[[str], str], what: str) -> list[str]:
    """Returns the changed lines. Raises SaveError, and then nothing was written."""
    if JOBS.running:
        raise SaveError("the engine is running. Wait until it has finished")
    old = text_of(key)
    new = change(old)
    if new == old:
        return []
    config_writer.update(key, lambda _: new)
    lines = changes(old, new)
    fixlog.record(key, "config_edited", {"by_user": "control panel", "what": what, "lines": lines})
    return lines


def _nodes(text: str, *path: str) -> yaml.Node | None:
    node: yaml.Node | None = yaml.compose(text, Loader=yaml.SafeLoader)
    for part in path:
        node = config_writer._child(node, part) if node is not None else None
    return node


def _end(node: yaml.Node) -> int:
    """Where a value ends. A block ends with its last value, not with the
    comments and empty lines that the YAML parser counts to it."""
    if isinstance(node, yaml.ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    return _end(last[1] if isinstance(last, tuple) else last)


def _json(value: Any) -> str:
    """JSON is YAML too, and quotes everything a person can type."""
    return json.dumps(value, ensure_ascii=False)


def _put(text: str, parents: tuple[str, ...], leaf: str, value: Any) -> str:
    """Set a list or a mapping; config_writer.set_value does the single values."""
    parent = _nodes(text, *parents)
    if not isinstance(parent, yaml.MappingNode) or not parent.value:
        raise SaveError(f"there is no '{'.'.join(parents)}' in this file")
    old = config_writer._child(parent, leaf)
    if old is not None:
        return text[:old.start_mark.index] + _json(value) + text[_end(old):]
    first = parent.value[0][0].start_mark
    eol = "\r\n" if "\r\n" in text else "\n"
    gap = ", " if parent.flow_style else eol + " " * first.column
    return text[:first.index] + f"{leaf}: {_json(value)}{gap}" + text[first.index:]


def _entry(field_: dict[str, Any]) -> str:
    parts = [f"target: {_json(field_['target'])}"]
    if field_.get("source"):
        parts.append(f"source: {_json(field_['source'])}")
    if field_.get("type", "string") != "string":
        parts.append(f"type: {field_['type']}")
    if field_.get("required"):
        parts.append("required: true")
    if field_.get("synonyms"):
        parts.append(f"synonyms: {_json(list(field_['synonyms']))}")
    if field_.get("description"):
        parts.append(f"description: {_json(field_['description'])}")
    return "- { " + ", ".join(parts) + " }"


def add_field(text: str, field_: dict[str, Any]) -> str:
    fields = _nodes(text, "fields")
    if not isinstance(fields, yaml.SequenceNode) or fields.flow_style or not fields.value:
        raise SaveError("this file has no list of fields to add to")
    if not field_["target"]:
        raise SaveError("the output column needs a name")
    if not (field_.get("source") or field_.get("description")):
        raise SaveError("give the name on the website, or say what the field means so that "
                        "Claude can look for it")
    last = fields.value[-1]
    # behind a comment on the same line, if there is one
    at = text.find("\n", _end(last))
    at = len(text) if at == -1 else at - (text[at - 1:at] == "\r")
    dash = text.rfind("-", 0, last.start_mark.index)
    indent = " " * (dash - text.rfind("\n", 0, dash) - 1)
    eol = "\r\n" if "\r\n" in text else "\n"
    return text[:at] + eol + indent + _entry(field_) + text[at:]


def change_field(text: str, target: str, new: dict[str, Any]) -> str:
    """Only what differs is touched; pattern, date_formats and so on stay."""
    node = _nodes(text, "fields", target)
    if node is None:
        raise SaveError(f"there is no field '{target}' in this file")
    old = yaml.safe_load(yaml.serialize(node))
    for name, empty in (("source", ""), ("type", "string"), ("required", False),
                        ("description", "")):
        if name in new and new[name] != old.get(name, empty):
            text = config_writer.set_value(text, f"fields[{target}].{name}", new[name])
    was = old.get("synonyms") or []
    was = [was] if isinstance(was, str) else [str(s) for s in was]
    if "synonyms" in new and list(new["synonyms"]) != was:
        text = _put(text, ("fields", target), "synonyms", list(new["synonyms"]))
    if new.get("target") and new["target"] != target:
        text = config_writer.set_value(text, f"fields[{target}].target", new["target"])
        text = _rename_in_rules(text, target, new["target"])
    return text


def _rename_in_rules(text: str, old: str, new: str) -> str:
    spots = []
    key = _nodes(text, "validation", "unique_key")
    if isinstance(key, yaml.SequenceNode):
        spots += [n for n in key.value if n.value == old]
    elif isinstance(key, yaml.ScalarNode) and key.value == old:
        spots.append(key)
    ranges = _nodes(text, "validation", "numeric_ranges")
    if isinstance(ranges, yaml.MappingNode):
        spots += [k for k, _ in ranges.value if k.value == old]
    for n in sorted(spots, key=lambda n: -n.start_mark.index):
        text = text[:n.start_mark.index] + _json(new) + text[n.end_mark.index:]
    return text


def remove_field(text: str, target: str) -> str:
    node = _nodes(text, "fields", target)
    if node is None:
        raise SaveError(f"there is no field '{target}' in this file")
    start = text.rfind("\n", 0, text.rfind("-", 0, node.start_mark.index)) + 1
    end = text.find("\n", _end(node))
    return text[:start] + (text[end + 1:] if end != -1 else "")


def change_website(text: str, new: dict[str, Any]) -> str:
    """name, url, data_requirement, min_rows, enabled, params, only, same_records"""
    old = yaml.safe_load(text)
    for path, value, was in (
            ("name", new.get("name"), old.get("name")),
            ("fetch.url", new.get("url"), old["fetch"].get("url")),
            ("enabled", new.get("enabled"), old.get("enabled", True)),
            ("data_requirement", new.get("data_requirement"), old.get("data_requirement") or ""),
            ("validation.min_rows", new.get("min_rows"),
             (old.get("validation") or {}).get("min_rows", 1)),
            ("compare.same_records", new.get("same_records"),
             (old.get("compare") or {}).get("same_records", True))):
        if value is not None and value != was:
            text = config_writer.set_value(text, path, value)
    params = old["fetch"].get("params") or {}
    if (given := new.get("params")) is not None and given != {k: str(v) for k, v in params.items()}:
        # a value that was a number and was not touched stays a number
        text = _put(text, ("fetch",), "params", {
            k: params[k] if k in params and str(params[k]) == v else v for k, v in given.items()})
    if new.get("only") is not None and list(new["only"]) != list((old.get("match") or {}).get("only") or []):
        text = _put(text, ("match",), "only", list(new["only"]))
    return text


def replace_text(base: str, new: str) -> Callable[[str], str]:
    """The whole file, but not over a change somebody else made in between."""
    def change(now: str) -> str:
        if now.replace("\r\n", "\n") != base.replace("\r\n", "\n"):
            raise SaveError("the file was changed meanwhile. Load it again, then edit")
        return new.replace("\r\n", "\n").replace("\n", "\r\n" if "\r\n" in now else "\n")
    return change


# --------------------------------------------------------------------------
# Running the engine
# --------------------------------------------------------------------------

@dataclass
class Job:
    """One command of the engine, and what it printed."""
    title: str
    command: list[str]
    key: str = ""
    before: str = ""                    # the settings file when it started
    after: str = ""
    lines: list[str] = field(default_factory=list)
    code: int | None = None
    started: float = field(default_factory=time.time)
    seconds: float = 0.0
    stopped: bool = False
    process: Any = field(default=None, repr=False)

    @property
    def done(self) -> bool:
        return self.code is not None

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def said(self, name: str) -> str:
        """'outcome' -> 'published', from the line 'outcome : published'."""
        found = re.search(rf"^{name}\s*: (.*)$", self.text, re.M)
        return found[1].strip() if found else ""

    @property
    def issues(self) -> list[tuple[str, str]]:
        return re.findall(r"^  \[([A-Z_]+)\] (.*)$", self.text, re.M)

    @property
    def yaml_changes(self) -> list[str]:
        return changes(self.before, self.after)


class _Jobs:
    """One at a time: two runs would write the same files. Lives in the server, so
    a run goes on when the page is left or closed."""

    def __init__(self) -> None:
        self.last: Job | None = None
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return self.last is not None and not self.last.done

    def start(self, title: str, args: list[str], key: str = "",
              env: dict[str, str] | None = None) -> Job:
        exe = python()
        if not exe.exists():
            raise SaveError(f"the engine's Python is missing: {exe}")
        with self._lock:
            if self.running:
                raise SaveError("the engine is running already. Wait until it has finished")
            job = Job(title, args, key, before=_text(key))
            job.process = subprocess.Popen(
                [str(exe), "-m", "datacapture.cli", *args], cwd=PROJECT,
                env={**TERMINAL_ENV, "PYTHONPATH": str(PROJECT / "src"),
                     "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", **(env or {})},
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.last = job
        threading.Thread(target=self._follow, args=(job,), daemon=True).start()
        return job

    @staticmethod
    def _follow(job: Job) -> None:
        try:
            for line in job.process.stdout:
                job.lines.append(line.rstrip())
        finally:
            code = job.process.wait()
            job.after, job.seconds = _text(job.key), time.time() - job.started
            job.code = code                 # last: this is what `done` looks at

    def stop(self) -> None:
        job = self.last
        if job and not job.done:
            job.stopped = True
            # with its browser, if it opened one
            subprocess.run(["taskkill", "/PID", str(job.process.pid), "/T", "/F"],
                           capture_output=True)


JOBS = _Jobs()


def _text(key: str) -> str:
    try:
        return text_of(key) if key else ""
    except OSError:
        return ""


def run(key: str, claude: bool = True, write_yaml: bool = True, test: bool = False) -> Job:
    """`run.bat run <key>`. The switches count for this run only; .env stays as it is."""
    env = {"DC_AUTO_APPLY": "true" if write_yaml else "false"}
    if not claude:
        env["LLM_ENABLED"] = "false"
    return JOBS.start(f"run {key}", ["run", key, *(["--dry-run"] if test else [])], key, env)


def decide(key: str, approve: bool) -> Job:
    word = "approve" if approve else "reject"
    return JOBS.start(f"{word} {key}", [word, key, "--user", "control panel"], key)


def register(site: dict[str, str], columns: list[dict[str, str]], steps: list[dict[str, str]],
             check: bool, replace: bool = False) -> Job:
    """The answers go into the engine's own form, then `run.bat register <form>`."""
    key = site.get("key") or form.slug(site.get("name", ""))
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", key):
        raise SaveError("give a name, or a short name of small letters, numbers and _")
    path = form.write_template(REGISTER / f"{key}_ui.xlsx", {**site, "key": key}, columns, steps)
    args = ["register", str(path), *(["--check"] if check else []),
            *(["--replace"] if replace else [])]
    return JOBS.start(f"{'check' if check else 'register'} {key}", args, key)
