"""Write an approved change back into a source's YAML.

Used two ways: by `run.bat approve`, and -- when auto-apply is switched on --
by the pipeline itself, closing the loop with no human in it.

The edit is done as TARGETED TEXT SURGERY, not parse-and-dump. Round-tripping
these files through a YAML library would silently delete every comment, and the
comments are where the hard-won knowledge lives ("the label must CONTAIN a
letter, not start with one -- that silently lost 8 of 29 rows"). Losing those
to an automated edit would cost more than the automation saves.

Three invariants, all deliberate:
  * the OLD locator is kept as a synonym, so a publisher who reverts is
    absorbed without a second repair cycle;
  * every write is appended to the fix log, so an auto-applied change is as
    auditable as a human-approved one;
  * `update` lets nothing reach the disk until the loader has accepted it, and
    keeps the version it replaces in data/config_history/ -- the undo.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import yaml

from .. import settings
from ..config.loader import load_source, parse_source
from ..models import Source


class ConfigWriteError(RuntimeError):
    pass


def config_path(source_key: str, config_dir: Path | None = None) -> Path:
    path = (config_dir or settings.SOURCE_DIR) / f"{source_key}.yaml"
    if not path.exists():
        raise ConfigWriteError(f"no config file at {path}")
    return path


def read_text(path: Path) -> str:
    """Exact text, line endings included, so an edit touches only its value."""
    return path.read_bytes().decode("utf-8")


# --------------------------------------------------------------------------
# Locators: `source:` of a field
# --------------------------------------------------------------------------

def _entry_span(text: str, target: str) -> tuple[int, int]:
    """Character span of the field entry whose target is `target`."""
    match = re.search(rf'target:\s*["\']?{re.escape(target)}["\']?\s*[,}}\n]', text)
    if match is None:
        raise ConfigWriteError(f"no field with target '{target}' in this config")
    start = text.rfind("\n  - ", 0, match.start())
    if start == -1:
        raise ConfigWriteError(f"could not find the start of the '{target}' entry")
    nxt = text.find("\n  - ", match.end())
    end = nxt if nxt != -1 else len(text)
    return start, end


def with_locators(text: str, locators: dict[str, str]) -> str:
    """Point each named target at its new locator, keeping the old as a synonym."""
    for target, new_locator in locators.items():
        start, end = _entry_span(text, target)
        entry = text[start:end]

        found = re.search(r'source:\s*["\']([^"\']*)["\']', entry)
        if found is None:
            if re.search(r"\bsource:", entry):
                raise ConfigWriteError(f"'{target}' has no quoted source: to replace")
            # A described column that never named its source: nothing to keep.
            text = set_value(text, f"fields[{target}].source", new_locator)
            continue
        old = found.group(1)
        if old == new_locator:
            continue
        entry = entry[:found.start(1)] + new_locator + entry[found.end(1):]

        # Keep the old name reachable: publishers revert.
        syn = re.search(r'synonyms:\s*\[([^\]]*)\]', entry)
        if syn is None:
            entry = re.sub(r'(source:\s*["\'][^"\']*["\'])',
                           rf'\1, synonyms: ["{old}"]', entry, count=1)
        elif old not in syn.group(1):
            existing = syn.group(1).strip()
            merged = f'"{old}"' + (f", {existing}" if existing else "")
            entry = entry[:syn.start(1)] + merged + entry[syn.end(1):]

        text = text[:start] + entry + text[end:]
    return text


def apply_locators(source_key: str, locators: dict[str, str],
                   config_dir: Path | None = None) -> Path:
    path = config_path(source_key, config_dir)
    path.write_bytes(with_locators(read_text(path), locators).encode("utf-8"))
    return path


# --------------------------------------------------------------------------
# Any scalar, by path: parse.root, fetch.navigate[3].selector, ...
# --------------------------------------------------------------------------

def split_path(path: str) -> list[Any]:
    """'fields[Fund Name].source' -> ['fields', 'Fund Name', 'source'].
    A params key may itself contain dots, so it is never split."""
    match = re.fullmatch(r"fields\[(.+)\]\.(\w+)", path)
    if match:
        return ["fields", match.group(1), match.group(2)]
    match = re.fullmatch(r"fetch\.navigate\[(\d+)\]\.(\w+)", path)
    if match:
        return ["fetch", "navigate", int(match.group(1)), match.group(2)]
    match = re.fullmatch(r"match\.aliases\[(.+)\]", path)
    if match:
        return ["match", "aliases", match.group(1)]
    match = re.fullmatch(r"parse\.sentences\.find\[(.+)\]\.(\w+)", path)
    if match:
        return ["parse", "sentences", "find", match.group(1), match.group(2)]
    if path.startswith("fetch.params."):
        return ["fetch", "params", path[len("fetch.params."):]]
    return path.split(".")


def _child(node: yaml.Node, part: Any) -> yaml.Node | None:
    if isinstance(node, yaml.MappingNode):
        return next((v for k, v in node.value if k.value == str(part)), None)
    if isinstance(node, yaml.SequenceNode):
        if isinstance(part, int):
            return node.value[part] if part < len(node.value) else None
        for item in node.value:                      # fields[...] go by target
            target = _child(item, "target")
            if target is not None and target.value == part:
                return item
    return None


def _quote(value: Any) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return str(value)
    if "\\" in value and value.isprintable():
        return "'" + value.replace("'", "''") + "'"     # a regex stays readable
    return json.dumps(value, ensure_ascii=False)


def set_value(text: str, path: str, value: Any) -> str:
    """Replace one scalar, or add the key when its block lacks it. The YAML
    parser only LOCATES the value; the edit is on the text, so every comment
    and every other byte survives."""
    eol = "\r\n" if "\r\n" in text else "\n"
    node = yaml.compose(text, Loader=yaml.SafeLoader)
    *parents, leaf = split_path(path)
    for part in parents:
        found = _child(node, part)
        if found is None:
            if len(parents) == 1:                        # e.g. no parse: at all
                return (text.rstrip() + f"{eol}{eol}{part}:{eol}"
                        f"  {leaf}: {_quote(value)}{eol}")
            raise ConfigWriteError(f"'{path}': there is no '{part}' in this config")
        node = found

    old = _child(node, leaf)
    if old is not None:
        if not isinstance(old, yaml.ScalarNode) or old.style in ("|", ">"):
            raise ConfigWriteError(f"'{path}' is not a single-line value")
        return text[:old.start_mark.index] + _quote(value) + text[old.end_mark.index:]

    if not isinstance(node, yaml.MappingNode) or not node.value:
        raise ConfigWriteError(f"'{path}': nowhere to add '{leaf}'")
    first = node.value[0][0].start_mark
    gap = ", " if node.flow_style else eol + " " * first.column
    return text[:first.index] + f"{leaf}: {_quote(value)}{gap}" + text[first.index:]


def with_edits(text: str, edits: dict[str, Any]) -> str:
    for path, value in edits.items():
        parts = split_path(path)
        if parts[0] == "fields" and parts[-1] == "source":
            text = with_locators(text, {parts[1]: value})
        elif parts[:2] == ["match", "aliases"]:
            text = with_alias(text, parts[2], value)
        else:
            text = set_value(text, path, value)
    return text


def with_alias(text: str, new_name: str, our_name: str) -> str:
    """Record in match.aliases that the site now calls `our_name` `new_name`."""
    return with_match_entry(text, "aliases", new_name, our_name)


def with_match_entry(text: str, block: str, name: str, value: str) -> str:
    """Set `name: value` in match.aliases or match.seen."""
    eol = "\r\n" if "\r\n" in text else "\n"
    entry = (f"{json.dumps(name, ensure_ascii=False)}: "
             f"{json.dumps(value, ensure_ascii=False)}")
    match = _child(yaml.compose(text, Loader=yaml.SafeLoader), "match")
    if not isinstance(match, yaml.MappingNode) or not match.value:
        raise ConfigWriteError("there is no match: block in this config")
    old = _child(match, block)
    if old is None:
        first = match.value[0][0].start_mark
        gap = ", " if match.flow_style else eol + " " * first.column
        return text[:first.index] + f"{block}: {{ {entry} }}{gap}" + text[first.index:]
    if not isinstance(old, yaml.MappingNode):
        raise ConfigWriteError(f"match.{block} is not a mapping")
    there = _child(old, name)
    if isinstance(there, yaml.ScalarNode):
        return (text[:there.start_mark.index] + json.dumps(value, ensure_ascii=False)
                + text[there.end_mark.index:])
    if old.flow_style:
        at = old.start_mark.index + 1
        return (text[:at] + f" {entry}" + (", " if old.value else " ")
                + text[at:].lstrip(" "))
    first = old.value[0][0].start_mark
    return text[:first.index] + entry + eol + " " * first.column + text[first.index:]


def update(source_key: str, change: Callable[[str], str],
           config_dir: Path | None = None) -> Source:
    """Change a config on disk and return it RELOADED.

    Loader first, then backup, then an atomic swap: a scheduled run reading the
    file at the same moment sees the old config or the new one, never half."""
    path = config_path(source_key, config_dir)
    old = read_text(path)
    try:
        new = change(old)
        parse_source(new, path)
    except (ValueError, yaml.YAMLError) as exc:          # ConfigError included
        raise ConfigWriteError(f"the edited config does not load: {exc}") from exc

    try:
        settings.CONFIG_HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        (settings.CONFIG_HISTORY_DIR / f"{source_key}__{stamp}.yaml").write_bytes(
            old.encode("utf-8"))
        temp = path.with_suffix(".yaml.tmp")
        temp.write_bytes(new.encode("utf-8"))
        os.replace(temp, path)
    except OSError as exc:
        raise ConfigWriteError(f"could not write {path}: {exc}") from exc
    return load_source(path)
