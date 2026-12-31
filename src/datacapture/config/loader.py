"""YAML source config -> `Source` objects.

Every rejection here is deliberate. A config that loads but is subtly wrong
produces a feed that fails silently at 06:00; a config that refuses to load
fails loudly at review time, which is when a human is watching.
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from .. import settings
from ..mapping.alike import wrong_words
from ..models import (CompareSpec, FetchSpec, FieldSpec, FieldType, FindSpec, HealSpec, MatchSpec,
                      NavStep, OutputSpec, ParseSpec, SentenceSpec, Source, SourceKind,
                      ValidationSpec)
from ..parsers import periods
from ..parsers.page_values import outside_row
from ..parsers.sentence_parser import KINDS, MAX_LEN


SHAPES = ("table", "single")
OUTPUT_FORMATS = ("csv", "xlsx", "json")
COUNT_BY = ("value", "keyword")
LLM_DEPENDENCY = ("low", "high")
BODY_FORMATS = ("json", "form")
_SEEN = re.compile(r"([1-9]\d*) of ([1-9]\d*)")
# shape: single -- exactly two cells, and a name with at least one letter in it.
SINGLE_ROW = r"^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$"


class ConfigError(ValueError):
    """Raised with the file name and the offending key."""


def _require(data: dict, key: str, where: str) -> Any:
    if key not in data or data[key] in (None, ""):
        raise ConfigError(f"{where}: missing required key '{key}'")
    return data[key]


def _as_tuple(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    return tuple(str(v) for v in value)


def _field(raw: dict, where: str, index: int) -> FieldSpec:
    at = f"{where}: fields[{index}]"
    if not isinstance(raw, dict):
        raise ConfigError(f"{at}: expected a mapping, got {type(raw).__name__}")
    target = _require(raw, "target", at)
    description = str(raw.get("description") or "")
    # A described column may omit `source`: its own name is tried first and the
    # healer looks for the real one. Without a description it is still an error.
    page_pattern, constant = str(raw.get("page_pattern") or ""), str(raw.get("value") or "")
    if page_pattern or constant:
        if raw.get("source") or (page_pattern and constant):
            raise ConfigError(f"{at}: use one of source, page_pattern and value")
        source = f"@{target}"           # not a name the site could use
    else:
        source = (raw.get("source") or target) if description else _require(raw, "source", at)
    for key in ("page_pattern", "extract"):
        try:
            if raw.get(key) and not re.compile(str(raw[key])).groups:
                raise ConfigError(f"{at}: {key} needs a (group) around the value")
        except re.error as exc:
            raise ConfigError(f"{at}: {key} is not a valid regex: {exc}") from exc
    raw_type = str(raw.get("type", "string")).lower()
    try:
        ftype = FieldType(raw_type)
    except ValueError:
        allowed = ", ".join(t.value for t in FieldType)
        raise ConfigError(f"{at}: type '{raw_type}' is not one of: {allowed}")
    return FieldSpec(
        target=str(target),
        source=str(source),
        type=ftype,
        required=bool(raw.get("required", False)),
        synonyms=_as_tuple(raw.get("synonyms")),
        pattern=str(raw.get("pattern", "")),
        date_formats=_as_tuple(raw.get("date_formats")),
        max_null_ratio=_null_ratio(raw.get("max_null_ratio"), at),
        description=description,
        null_values=_as_tuple(raw.get("null_values")),
        extract=str(raw.get("extract") or ""),
        page_pattern=page_pattern,
        value=constant,
    )


def _null_ratio(value: Any, where: str) -> float | None:
    if value is None:
        return None
    ratio = float(value)
    if not 0.0 <= ratio <= 1.0:
        raise ConfigError(f"{where}: max_null_ratio must be between 0 and 1")
    return ratio


def _validation(raw: dict, where: str) -> ValidationSpec:
    ranges: dict[str, tuple[float, float]] = {}
    for name, bounds in (raw.get("numeric_ranges") or {}).items():
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ConfigError(f"{where}: numeric_ranges['{name}'] must be [min, max]")
        ranges[str(name)] = (float(bounds[0]), float(bounds[1]))
    ratio = float(raw.get("max_null_ratio", 0.20))
    if not 0.0 <= ratio <= 1.0:
        raise ConfigError(f"{where}: max_null_ratio must be between 0 and 1")
    return ValidationSpec(
        min_rows=int(raw.get("min_rows", 1)),
        max_rows=int(raw.get("max_rows", 0)),
        unique_key=_as_tuple(raw.get("unique_key")),
        max_null_ratio=ratio,
        numeric_ranges=ranges,
    )


def _match(raw: Any, kind: SourceKind, parse: ParseSpec,
           where: str) -> MatchSpec | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: 'match' must be a mapping")
    if kind != SourceKind.TEXT:
        raise ConfigError(f"{where}: 'match' is only for kind 'text'")
    name, value = (str(_require(raw, k, f"{where}: match")) for k in ("name", "value"))
    try:
        groups = re.compile(parse.row_pattern).groupindex
    except re.error as exc:
        raise ConfigError(f"{where}: parse.row_pattern is not a valid regex: {exc}") from exc
    for group in (name, value):
        if group not in groups:
            raise ConfigError(f"{where}: match uses '{group}', which is not a named "
                              "group of parse.row_pattern")
    maps = {}
    for key in ("under", "aliases", "seen"):
        entry = raw.get(key) or {}
        if not isinstance(entry, dict):
            raise ConfigError(f"{where}: match.{key} must be a mapping")
        maps[key] = {str(k): str(v) for k, v in entry.items()}
    for name_, text in maps["seen"].items():
        found = _SEEN.fullmatch(text)
        if not found or int(found[1]) > int(found[2]):
            raise ConfigError(f"{where}: match.seen['{name_}'] must look like '2 of 3', "
                              f"not '{text}'")
    count_by = str(raw.get("count_by") or "value").lower()
    if count_by not in COUNT_BY:
        raise ConfigError(f"{where}: match.count_by '{count_by}' is not one of: "
                          + ", ".join(COUNT_BY))
    spec = MatchSpec(name=name, value=value, only=_as_tuple(raw.get("only")),
                     order=_decision(raw, "order", where),
                     count=_decision(raw, "count", where) if "count" in raw else None,
                     count_by=count_by, turn_words=_turn_words(raw, where),
                     period=_period(raw, where),
                     **{k: _percent(raw, k, *between, where) for k, between in _LIMITS.items()},
                     **maps)
    if wrong := wrong_words(spec.turn_words, [*spec.only, *spec.aliases]):
        raise ConfigError(f"{where}: match.turn_words: {'; '.join(wrong)}")
    if spec.count is not None:
        given = [d for d in (spec.order, spec.count) if isinstance(d, dict)]
        for one in {*spec.only, *(n for d in given for n in d)} or {""}:
            said = spec.count if isinstance(spec.count, bool) else spec.count.get(one, True)
            if said != spec.order_matters(one):
                raise ConfigError(
                    f"{where}: match.count must be the same as match.order"
                    + (f" for '{one}'" if one else "") + ". With order: true the count must "
                    "stay the same, with order: false it does not matter. Leave count out")
    return spec


def _period(raw: dict, where: str) -> dict[str, str]:
    """{ enabled: true, keyword: latest }, or that for each name. Only what is enabled."""
    given = raw.get("period") or {}
    each = given if isinstance(given, dict) else {"": given}
    if {"enabled", "keyword"} & set(each):
        each = {"": each}
    out = {}
    for name, one in each.items():
        if (not isinstance(one, dict) or not set(one) <= {"enabled", "keyword"}
                or not isinstance(one.get("enabled"), bool)):
            raise ConfigError(f"{where}: match.period must look like "
                              "{ enabled: true, keyword: latest }, or that for each name")
        keyword = str(one.get("keyword") or "latest").strip()
        keyword = keyword.lower() if keyword.lower() in periods.KEYWORDS else keyword
        if keyword not in periods.KEYWORDS and periods.parse(keyword) is None:
            raise ConfigError(f"{where}: match.period.keyword must be {', '.join(periods.KEYWORDS)} "
                              f"or a period with its year, 'November 2026', not '{keyword}'")
        out[str(name)] = keyword if one["enabled"] else ""
    return out


# Above 180 words the meaning model would drop the end of the text.
_LIMITS = {"confidence": (50, 100), "topic": (30, 90), "words": (20, 180)}


def _turn_words(raw: dict, where: str) -> dict[str, tuple[str, ...]]:
    given = raw.get("turn_words") or {}
    if not isinstance(given, dict) or not all(isinstance(v, list) for v in given.values()):
        raise ConfigError(f"{where}: match.turn_words must look like "
                          '{ "was": ["stood", "hovered"] }')
    return {str(k): tuple(str(w) for w in v) for k, v in given.items()}


def _percent(raw: dict, key: str, low: int, high: int, where: str) -> int | dict[str, int]:
    """A whole number between the two, or one per name."""
    given = raw.get(key, getattr(MatchSpec, key))
    for one in given.values() if isinstance(given, dict) else [given]:
        if isinstance(one, bool) or not isinstance(one, int) or not low <= one <= high:
            raise ConfigError(f"{where}: match.{key} must be a whole number from {low} to "
                              f"{high}, or that for each name, not '{one}'")
    return {str(k): v for k, v in given.items()} if isinstance(given, dict) else given


def _decision(raw: dict, key: str, where: str) -> bool | dict[str, bool]:
    """true, false, or one of them per name."""
    answer = raw.get(key, True)
    for one in answer.values() if isinstance(answer, dict) else [answer]:
        if not isinstance(one, bool):
            raise ConfigError(f"{where}: match.{key} must be true or false, or that for "
                              f"each name, not '{one}'")
    return {str(k): v for k, v in answer.items()} if isinstance(answer, dict) else answer


def _block(data: dict, key: str, where: str) -> dict:
    raw = data.get(key) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: '{key}' must be a mapping")
    return raw


def _output(raw: dict, where: str) -> OutputSpec:
    fmt = str(raw.get("format") or "csv").lower()
    if fmt not in OUTPUT_FORMATS:
        raise ConfigError(f"{where}: output.format '{fmt}' is not one of: "
                          + ", ".join(OUTPUT_FORMATS))
    file = str(raw.get("file") or "")
    if file:
        if not re.fullmatch(r"[\w][\w .()-]*", file):
            raise ConfigError(f"{where}: output.file '{file}' must be a plain file "
                              "name, without a folder")
        if not file.lower().endswith(f".{fmt}"):
            file += f".{fmt}"
    return OutputSpec(format=fmt, file=file)


def _sentences(raw: Any, where: str) -> SentenceSpec | None:
    if raw is None or raw is False:
        return None
    raw = {} if raw is True else raw
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: parse.sentences must be a mapping")
    kinds = raw.get("type", "percent")
    kinds = ({str(k): str(v).lower() for k, v in kinds.items()} if isinstance(kinds, dict)
             else str(kinds).lower())
    for kind in kinds.values() if isinstance(kinds, dict) else [kinds]:
        if kind not in KINDS:
            raise ConfigError(f"{where}: parse.sentences.type '{kind}' is not one of: "
                              + ", ".join(KINDS))
    spec = SentenceSpec(type=kinds, find=_find(raw.get("find"), where), after=int(raw.get("after", SentenceSpec.after)),
                        before=int(raw.get("before", SentenceSpec.before)),
                        others=_as_tuple(raw.get("others")))
    if not (0 < spec.after <= 300 and 0 <= spec.before <= 300):
        raise ConfigError(f"{where}: parse.sentences.after and .before are characters, "
                          "at most 300")
    return spec


def _find(raw: Any, where: str) -> dict[str, FindSpec]:
    if raw is not None and not isinstance(raw, dict):
        raise ConfigError(f"{where}: parse.sentences.find must be a mapping, name by name")
    out = {}
    for name, entry in (raw or {}).items():
        if (not isinstance(entry, dict) or set(entry) != {"occurrence", "len"}
                or entry["occurrence"] not in ("after", "before")
                or not isinstance(entry["len"], int) or not 0 < entry["len"] <= MAX_LEN):
            raise ConfigError(f"{where}: parse.sentences.find['{name}'] must be like "
                              "{ occurrence: after, len: 20 }: after or before the name, and "
                              f"at most {MAX_LEN} words")
        out[str(name)] = FindSpec(entry["occurrence"], entry["len"])
    return out


def _with_names(source: Source, where: str) -> Source:
    """Running text has no rows to list, so the YAML must say what to look for."""
    match, spec = source.match, source.parse.sentences
    if not match.only:
        raise ConfigError(f"{where}: parse.sentences needs match.only, the names to look for")
    if (match.name, match.value) != ("label", "value"):
        raise ConfigError(f"{where}: with parse.sentences, match must use the groups "
                          "label and value")
    if isinstance(spec.type, dict) and (gone := set(match.only) - set(spec.type)):
        raise ConfigError(f"{where}: parse.sentences.type has no entry for {sorted(gone)}")
    if odd := set(spec.find) - set(match.only):
        raise ConfigError(f"{where}: parse.sentences.find names {sorted(odd)}, which "
                          "match.only does not have")
    return replace(source, parse=replace(source.parse, sentences=replace(
        spec, names=match.names, mentions=match.count_by == "keyword")))


def _shape(source: Source, where: str) -> Source:
    """What each shape needs, and what would contradict it."""
    parse = source.parse
    if parse.shape and parse.shape not in SHAPES:
        raise ConfigError(f"{where}: parse.shape '{parse.shape}' is not one of: "
                          + ", ".join(SHAPES))
    if parse.heading and parse.shape != "table":
        raise ConfigError(f"{where}: parse.heading is only for parse.shape 'table'")
    if parse.sentences and parse.shape != "single":
        raise ConfigError(f"{where}: parse.sentences is only for parse.shape 'single'")
    if source.llm_dependency not in LLM_DEPENDENCY:
        raise ConfigError(f"{where}: llm_dependency '{source.llm_dependency}' is not one of: "
                          + ", ".join(LLM_DEPENDENCY))
    if source.llm_dependency == "high" and (parse.shape != "single" or not source.match
                                            or not source.match.only):
        raise ConfigError(f"{where}: llm_dependency high is only for parse.shape 'single' "
                          "with match.only, the names to read")
    if not parse.shape:
        return source
    if source.kind != SourceKind.TEXT:
        raise ConfigError(f"{where}: parse.shape is only for kind 'text'")
    if parse.shape == "single":
        if source.match is None:
            raise ConfigError(f"{where}: shape 'single' needs a match: block")
        return _with_names(source, where) if parse.sentences else source
    if parse.row_pattern or source.match:
        raise ConfigError(f"{where}: shape 'table' finds rows by their header; "
                          "remove parse.row_pattern and match")
    columns = tuple(f for f in source.fields if not outside_row(f))
    if not columns:
        raise ConfigError(f"{where}: shape 'table' needs at least one column of the table")
    return replace(source, parse=replace(parse, columns=columns))


def load_source(path: Path) -> Source:
    return parse_source(path.read_text(encoding="utf-8"), path)


def parse_source(text: str, path: Path) -> Source:
    """Text -> Source. Separate from reading the file so a healed config faces
    every check in here BEFORE it is allowed to replace the one on disk."""
    where = path.name
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{where}: invalid YAML -- {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: top level must be a mapping")

    raw_kind = str(_require(data, "kind", where)).lower()
    try:
        kind = SourceKind(raw_kind)
    except ValueError:
        allowed = ", ".join(k.value for k in SourceKind)
        raise ConfigError(f"{where}: kind '{raw_kind}' is not one of: {allowed}")

    fetch_raw = _require(data, "fetch", where)
    fetch = FetchSpec(
        url=str(_require(fetch_raw, "url", f"{where}: fetch")),
        method=str(fetch_raw.get("method", "GET")).upper(),
        params=dict(fetch_raw.get("params") or {}),
        headers=dict(fetch_raw.get("headers") or {}),
        body=fetch_raw.get("body"),
        body_format=str(fetch_raw.get("body_format") or "json").lower(),
        warm_up_url=str(fetch_raw.get("warm_up_url", "")),
        render=bool(fetch_raw.get("render", False)),
        geo=str(fetch_raw.get("geo", "")),
        timeout=int(fetch_raw.get("timeout", 60)),
        retries=int(fetch_raw.get("retries", 3)),
        pagination=dict(fetch_raw.get("pagination") or {}),
        date_offset_days=int(fetch_raw.get("date_offset_days", 0)),
        window_days=int(fetch_raw.get("window_days", 0)),
        fetcher=str(fetch_raw.get("fetcher", "")).lower(),
        visible_browser=bool(fetch_raw.get("visible_browser", False)),
        download=dict(fetch_raw.get("download") or {}),
        fallback=tuple(str(f).lower() for f in (fetch_raw.get("fallback") or [])),
        fallback_min_bytes=int(fetch_raw.get("fallback_min_bytes", 0)),
        navigate=tuple(
            NavStep(action=str(_require(step, "action", f"{where}: navigate")),
                    selector=str(step.get("selector", "")),
                    selector_type=str(step.get("selector_type", "css")).lower(),
                    value=str(step.get("value", "")),
                    timeout=float(step.get("timeout", 15.0)),
                    optional=bool(step.get("optional", False)))
            for step in (fetch_raw.get("navigate") or [])),
    )

    parse_raw = data.get("parse") or {}
    parse = ParseSpec(
        root=str(parse_raw.get("root", "")),
        entries=bool(parse_raw.get("entries", False)),
        row_selector=str(parse_raw.get("row_selector", "")),
        sheet=parse_raw.get("sheet", 0),
        header_row=int(parse_raw.get("header_row", 0)),
        skip_rows=int(parse_raw.get("skip_rows", 0)),
        delimiter=str(parse_raw.get("delimiter", ",")),
        encoding=str(parse_raw.get("encoding", "utf-8")),
        row_pattern=str(parse_raw.get("row_pattern")
                        or (SINGLE_ROW if parse_raw.get("shape") == "single" else "")),
        shape=str(parse_raw.get("shape", "")).lower(),
        heading=str(parse_raw.get("heading", "")),
        to_markdown=bool(parse_raw.get("to_markdown", True)),
        row_container=str(parse_raw.get("row_container", "")),
        base_url=str(parse_raw.get("base_url", "")),
        sentences=_sentences(parse_raw.get("sentences"), where),
    )

    raw_fields = _require(data, "fields", where)
    if not isinstance(raw_fields, list) or not raw_fields:
        raise ConfigError(f"{where}: 'fields' must be a non-empty list")
    fields = tuple(_field(f, where, i) for i, f in enumerate(raw_fields))

    targets = [f.target for f in fields]
    duplicates = {t for t in targets if targets.count(t) > 1}
    if duplicates:
        raise ConfigError(f"{where}: duplicate target columns: {sorted(duplicates)}")

    validation = _validation(data.get("validation") or {}, where)
    unknown = set(validation.unique_key) - set(targets)
    if unknown:
        raise ConfigError(f"{where}: unique_key names unknown columns: {sorted(unknown)}")
    unknown = set(validation.numeric_ranges) - set(targets)
    if unknown:
        raise ConfigError(f"{where}: numeric_ranges names unknown columns: {sorted(unknown)}")

    if kind == SourceKind.HTML and not parse.row_selector:
        raise ConfigError(f"{where}: kind 'html' requires parse.row_selector")

    heal_raw = _block(data, "heal", where)
    compare_raw = _block(data, "compare", where)
    if fetch.body_format not in BODY_FORMATS:
        raise ConfigError(f"{where}: fetch.body_format '{fetch.body_format}' is not "
                          "one of: " + ", ".join(BODY_FORMATS))

    return _shape(Source(
        key=str(data.get("key") or path.stem),
        name=str(data.get("name") or path.stem),
        kind=kind,
        fetch=fetch,
        parse=parse,
        fields=fields,
        validation=validation,
        enabled=bool(data.get("enabled", True)),
        owner=str(data.get("owner", "")),
        notes=str(data.get("notes", "")),
        heal=HealSpec(enabled=bool(heal_raw.get("enabled", True)),
                      allowed_hosts=_as_tuple(heal_raw.get("allowed_hosts"))),
        match=_match(data.get("match"), kind, parse, where),
        compare=CompareSpec(enabled=bool(compare_raw.get("enabled", True)),
                            same_records=bool(compare_raw.get("same_records", True))),
        output=_output(_block(data, "output", where), where),
        llm_dependency=str(data.get("llm_dependency") or "low").lower(),
        data_requirement=str(data.get("data_requirement") or "").strip(),
    ), where)


def load_all(directory: Path | None = None) -> dict[str, Source]:
    directory = directory or settings.SOURCE_DIR
    sources: dict[str, Source] = {}
    files: dict[str, str] = {}
    for path in sorted(directory.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        source = load_source(path)
        if source.key in sources:
            raise ConfigError(f"duplicate source key '{source.key}' in {path.name}")
        sources[source.key] = source
        file = (source.output.file or f"{source.key}.{source.output.format}").lower()
        if file in files:
            raise ConfigError(f"'{source.key}' and '{files[file]}' both write {file}")
        files[file] = source.key
    return sources
