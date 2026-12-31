"""Try a YAML that is not registered yet: check it, run it, say what came out.

Saves nothing and asks nobody. The checks here are what a new YAML must pass
whoever wrote it: it keeps to the form, stays on the site, and gives data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any, Callable

import yaml

from ..agents import reader
from ..config import safety
from ..config.loader import parse_source
from ..fetchers.base import RecordingFetcher, StaleConfigError
from ..fetchers import chain
from ..fetchers.registry import available_names, get_fetcher
from ..mapping import places, semantic
from ..mapping.alike import SKIP_WORDS, numbers
from ..mapping.mapper import map_rows
from ..models import (CompareSpec, FetchSpec, FieldSpec, FieldType, FindSpec, HealSpec, MatchSpec, NavStep,
                      OutputSpec, ParseSpec, SentenceSpec, Source,
                      ValidationSpec)
from ..llm.client import REGISTER
from ..parsers import sentence_parser, table_parser
from ..parsers.base import DictRow
from ..pipeline import fetch_rows, with_page_values
from ..store.output import _cell
from ..validation.validator import is_blocking, validate
from .form import Request

ACTIONS = {"click", "select", "type", "press", "wait_for", "wait", "scroll", "hide"}
_PAGES = {"enabled", "param", "size_param", "default_size", "start", "step",
          "page_count_path", "max_pages"}
_DOWNLOAD = {"via", "via_fallback", "link_selector", "match", "pick", "base_url"}


LOWEST, HIGHEST = 60, 95        # match.confidence of a new YAML
SENTENCE_KEYS = (               # decided for every page with figures in sentences
    ("topic", "how close in meaning the text must stay, normally 40, see the remark"),
    ("words", "how many words around the figure are read for the meaning, normally 140"),
    ("turn_words", "words of this site that turn a sentence round and are not in the dictionary "
                   "yet, or {} when there are none"))


@dataclass
class Trial:
    text: str
    source: Source | None = None
    rows: list[dict[str, Any]] = field(default_factory=list)
    url: str = ""
    content: bytes = b""
    problems: list[str] = field(default_factory=list)
    remarks: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.problems

    def report(self) -> str:
        out = ["PASSED" if self.passed else "FAILED", *(f"- {p}" for p in self.problems)]
        out += [f"remark: {r}" for r in self.remarks]
        if self.rows:
            out.append(f"{len(self.rows)} row(s). First and last ones:")
            shown = self.rows if len(self.rows) <= 8 else self.rows[:6] + self.rows[-2:]
            out += [str({k: _cell(v) for k, v in r.items()}) for r in shown]
        if self.content:
            out.append("What was read is now the current page of your tools.")
        return "\n".join(out)


# --- does it keep to the rules? ---------------------------------------------------

def _known(cls: type, *more: str) -> set[str]:
    return {f.name for f in fields(cls)} | set(more)


def _strange_keys(doc: dict[str, Any]) -> list[str]:
    """The loader ignores a key it does not know. A misspelt one would then be
    silently without effect, so a new YAML may not have any."""
    out: list[str] = []

    def look(node: Any, known: set[str], where: str) -> None:
        if isinstance(node, dict):
            out.extend(f"unknown key '{where}{k}'" for k in node if str(k) not in known)
    look(doc, _known(Source) - {"data_requirement"}, "")      # registering writes that one itself
    parse = doc.get("parse") if isinstance(doc.get("parse"), dict) else {}
    look(parse.get("sentences"), _known(SentenceSpec) - {"names"}, "parse.sentences.")
    for name, known in (("parse", _known(ParseSpec) - {"columns"}), ("match", _known(MatchSpec)),
                        ("validation", _known(ValidationSpec)), ("compare", _known(CompareSpec)),
                        ("output", _known(OutputSpec)), ("heal", _known(HealSpec))):
        look(doc.get(name), known, name + ".")
    fetch = doc.get("fetch") if isinstance(doc.get("fetch"), dict) else {}
    look(fetch, _known(FetchSpec), "fetch.")
    look(fetch.get("pagination"), _PAGES, "fetch.pagination.")
    look(fetch.get("download"), _DOWNLOAD, "fetch.download.")
    for step in fetch.get("navigate") or []:
        look(step, _known(NavStep), "fetch.navigate.")
    for item in doc.get("fields") or []:
        look(item, _known(FieldSpec), "fields.")
    return out


def allowed(request: Request, url: str) -> str:
    """Why this address may not be opened, or ''. The form decides, not a page."""
    sites = {safety.site(request.url)}
    hosts = {safety.host(h if "//" in h else f"https://{h}") for h in request.listed("hosts")}
    if safety.site(url) not in sites and safety.host(url) not in hosts:
        return (f"'{safety.host(url) or url}' is not on the site of the form. If the data is "
                "really there, the user must add it under 'Other addresses'")
    if not url.startswith("https://") and not request.url.startswith("http://"):
        return "must be https"
    return ""


def objections(request: Request, source: Source, doc: dict[str, Any]) -> list[str]:
    fetch, out = source.fetch, _strange_keys(doc)
    if source.key != request.key:
        out.append(f"key must be '{request.key}'")
    if not source.enabled:
        out.append("enabled must be true")
    for address in (fetch.url, fetch.warm_up_url, str(fetch.download.get("base_url") or "")):
        if address and (why := allowed(request, address)):
            out.append(f"{address}: {why}")
    trusted = set(request.listed("hosts"))
    out += [f"heal.allowed_hosts: '{h}' is not in the form" for h in source.heal.allowed_hosts
            if h not in trusted and safety.site(h) != safety.site(request.url)]

    used = [n for n in (fetch.fetcher, *fetch.fallback, str(fetch.download.get("via") or ""),
                        *(fetch.download.get("via_fallback") or [])) if n]
    out += [f"there is no fetcher '{n}'" for n in used if n not in available_names()]
    if request.paid == "no" and "zyte" in used:
        out.append("zyte costs money and the form does not allow it")
    out += [f"unknown navigate action '{s.action}'" for s in fetch.navigate
            if s.action not in ACTIONS]
    if fetch.navigate and "selenium" not in used and "zyte" not in used:
        out.append("navigate needs fetcher: selenium")

    want = [c["target"] for c in request.columns]
    if list(source.target_columns) != want:
        out.append(f"the columns must be exactly {want}, in this order")
    for column in request.columns:
        spec = source.field_by_target(column["target"])
        if spec and spec.type != FieldType(column["type"]):
            out.append(f"'{spec.target}' must have type {column['type']}")
        if spec and spec.required != (column["required"] == "yes"):
            out.append(f"'{spec.target}': required must be "
                       f"{'true' if column['required'] == 'yes' else 'false'}")
    if source.output.format != request.format:
        out.append(f"output.format must be {request.format}")
    if request.file and Path(source.output.file).stem != Path(request.file).stem:
        out.append(f"output.file must be '{request.file}'")
    if request.min_rows and source.validation.min_rows < int(request.min_rows):
        out.append(f"validation.min_rows must be at least {request.min_rows}")
    if source.compare.same_records == (request.new_daily == "yes") or not source.compare.enabled:
        out.append("compare.same_records must be "
                   + ("false" if request.new_daily == "yes" else "true"))
    if request.listed("only") and (not source.match
                                   or list(source.match.only) != request.listed("only")):
        out.append(f"match.only must be {request.listed('only')}")
    if request.order != "auto" and source.match and source.match.only:
        want_order = request.order == "yes"
        if any(source.match.order_matters(n) != want_order for n in source.match.only):
            out.append(f"match.order must be {str(want_order).lower()}, as the form says")
    if request.count != "auto" and source.match and source.match.only:
        want_count = request.count == "yes"
        if any(source.match.count_matters(n) != want_count for n in source.match.only):
            out.append(f"match.count must be {str(want_count).lower()}, as the form says")
    if source.match:
        out += _too_loose(source)
    if source.llm_dependency != request.llm:
        out.append(f"llm_dependency must be {request.llm}, as the form says")
    for name, value in fetch.headers.items():
        if value != request.headers.get(name) and "{env:" in value:
            out.append(f"header '{name}': only the form may name a secret")

    regexes = [source.parse.row_pattern, str(fetch.download.get("match") or "")]
    regexes += [p for f in source.fields for p in (f.extract, f.page_pattern)]
    for pattern in filter(None, regexes):
        if why := safety.regex_problem(pattern):
            out.append(f"regex {pattern!r}: {why}")
    return out


# --- does it work? -----------------------------------------------------------------

def _plain(text: str) -> str:
    return re.sub(r"[\s,]+", "", text).lower()


def _examples(request: Request, rows: list[dict[str, Any]], trial: Trial) -> None:
    """The values a person saw on the site. A name must be there; a number or a
    date may have moved on since, which is for the reviewer to judge."""
    for column in request.columns:
        example, name = column["example"], column["target"]
        if not example:
            continue
        spec = trial.source.field_by_target(name)
        found = {_plain(_cell(r.get(name))) for r in rows}
        wanted = map_rows(replace(trial.source, fields=(replace(spec, source="x", synonyms=(), page_pattern="",
                                                                   extract="", value=""),)),
                          [DictRow({"x": example})]).rows[0][name]
        if _plain(_cell(wanted)) in found or _plain(example) in found:
            trial.remarks.append(f"'{name}': the example {example!r} was found")
        elif spec.type is FieldType.STRING and not re.search(r"\d", example):
            trial.problems.append(f"'{name}': the example {example!r} from the form is in no row")
        else:
            trial.remarks.append(f"'{name}': the example {example!r} is in no row; right only "
                                 "if the site has changed since the form was filled")


def _where_the_value_is(source: Source, picked: places.Picked, room: int) -> list[str]:
    """Measured, not guessed: on which side of the name ours stands, how far away."""
    spec = source.parse.sentences
    if spec is None:
        return []
    now = {row.get(source.match.name): FindSpec(row.place.side,
                                                sentence_parser.distance(row.place.words, room))
           for row in picked.rows if row.place.side}
    if all(spec.find.get(name) == found for name, found in now.items()):
        return []
    entries = ", ".join(f'"{n}": {{ occurrence: {f.occurrence}, len: {f.len} }}'
                        for n, f in now.items())
    return [f"parse.sentences must have  find: {{ {entries} }}  (measured on the page). "
            "Fewer places may count then, so match.seen can change"]


def _what_if(source: Source, picked: places.Picked, rows: list[Any]) -> str:
    """The scores a page like this would get after typical changes, so that the
    limit is chosen from numbers."""
    out = []
    for name, spot in picked.memory.items():
        order = source.match.order_matters(name)
        others = [(o, near) for o, near in places._spots(source, rows)
                  if places.normalise_key(o.name) == places.normalise_key(name)
                  and o.kind != "none" and o.position != spot.position
                  and (order or places.same_turn(spot, o))]
        around = {places.normalise_key(n) for n in spot.neighbours}
        text = " ".join([spot.sentence, *spot.neighbours]) if spot.sentence else ""

        def points(heading: str, kept: float) -> float:
            if spot.sentence:
                words = text.split()
                now = replace(spot, heading=heading, neighbours=[],
                              sentence=" ".join(words[:round(len(words) * kept)]))
                return places.score(spot, now, set(), order)
            some = set(sorted(around)[:round(len(around) * kept)])
            return places.score(spot, replace(spot, heading=heading), some, order)
        out.append(f"'{name}': a quarter of the text around it gone = "
                   f"{points(spot.heading, .75):.0f}, half gone = {points(spot.heading, .5):.0f}"
                   + (f", only the heading new = {points('', 1):.0f}" if spot.heading else "")
                   + "".join(f", the wrong place with {o.value} = "
                             f"{places.score(spot, o, near, order):.0f}"
                             for o, near in others[:4]))
    return "; ".join(out)


def _about_the_text(source: Source, picked: places.Picked, rows: list[Any]) -> list[str]:
    """What is needed to choose match.topic, match.words and match.turn_words: measured
    on this page. The words are for Claude to judge, nothing is added by itself."""
    out = []
    dictionary = numbers(source.match.turn_words)
    for name, spot in picked.memory.items():
        if not spot.sentence:
            continue
        limit = source.match.words_for(name)
        long = len(f"{spot.heading} {places._prose(spot)}".split())
        text = f"'{name}': there are {long} words around it, {min(long, limit)} are read"
        others = [o for o, _ in places._spots(source, rows) if o.sentence and o.kind != "none"
                  and o.sentence != spot.sentence][:20]
        if others and semantic.available():
            close = semantic.similarity(places.topic_text(spot, limit),
                                        [places.topic_text(o, limit) for o in others])
            text += (". Meaning of the other places with a figure, compared with ours: "
                     + ", ".join(f"{o.value} = {100 * c:.0f}" for o, c in zip(others, close)))
        out.append(text)
        own = [o for o, _ in places._spots(source, rows) if o.sentence == spot.sentence
               and o.name == spot.name and o.period]
        if not source.match.period_for(name) and len({o.period for o in own}) > 1:
            out.append(f"'{name}': the figures of this sentence have a date each: "
                       + ", ".join(f"{o.value} = {o.period}" for o in own)
                       + ". match.period can say which one is ours, see the guide")
        plain = [w for w in dict.fromkeys(places.steady(places._prose(spot)).split())
                 if w not in dictionary and w not in SKIP_WORDS][:60]
        out.append(f"'{name}': words of this text that are not in the dictionary of "
                   f"match.turn_words: {', '.join(plain)}")
    return out


def _too_loose(source: Source) -> list[str]:
    given = source.match.confidence
    return [f"match.confidence must be from {LOWEST} to {HIGHEST}, not {one}"
            for one in (given.values() if isinstance(given, dict) else [given])
            if not LOWEST <= one <= HIGHEST]


def run(request: Request, text: str,
        extract: Callable[..., Any] = fetch_rows, read: Any = reader.read) -> Trial:
    trial = Trial(text)
    try:
        source = parse_source(text, Path(f"{request.key}.yaml"))
    except (ValueError, TypeError, AttributeError, yaml.YAMLError) as exc:
        trial.problems.append(f"does not load: {exc}")
        return trial
    trial.source = source
    trial.problems += objections(request, source, yaml.safe_load(text))
    if trial.problems:
        return trial
    if re.search(r"20\d\d", source.fetch.url + str(source.fetch.params) + str(source.fetch.body)):
        trial.remarks.append("there is a year written by hand in the address, parameters or "
                             "body. Use a placeholder if it is a date that moves")

    # Another key: an earlier version of this source must not be compared with.
    draft = replace(source, key=f"{source.key}_draft")
    fetcher = RecordingFetcher(chain.build(draft) or get_fetcher(source.fetch.fetcher or None))
    try:
        raw, fetched = extract(draft, fetcher)
    except Exception as exc:                # any crash is a verdict on the YAML
        trial.problems.append(f"{type(exc).__name__}: {str(exc)[:600]}")
        seen = exc.content if isinstance(exc, StaleConfigError) else b""
        trial.content = seen or (fetcher.last.content if fetcher.last else b"")
        trial.url = fetcher.last.url if fetcher.last else source.fetch.url
        return trial
    trial.url, trial.content = fetched.url, fetched.content
    if (fetched.cost_note or "").startswith("FELL BACK"):
        trial.remarks.append(fetched.cost_note)

    if source.llm_dependency == "high":         # Claude reads, there is nothing to compare
        figures = read(source, trial.content, key=REGISTER + request.key)
        trial.problems += figures.problems
        trial.remarks += figures.notes
        picked = places.Picked(with_page_values(source, figures.rows, trial.content))
    else:
        picked = places.resolve(draft, raw)
    trial.problems += [f"{p}  (Find out which place is right and write it in match.seen, "
                       "for example \"2 of 3\")" for p in picked.unsure]
    if (source.llm_dependency == "low" and source.match and source.match.only
            and not picked.unsure):
        now = {n: f"{s.position} of {s.count}" for n, s in picked.memory.items()}
        if now != source.match.seen:
            trial.problems.append(f"match.seen must list every name of match.only: {now}")
        trial.problems += _where_the_value_is(source, picked, int(request.room))
        if source.parse.sentences:
            trial.remarks += _about_the_text(source, picked, raw)
        if scores := _what_if(source, picked, raw):
            trial.remarks.append("to choose match.confidence, the scores on this page after a "
                                 f"change: {scores}")
        # Said out loud, once, by whoever writes the YAML. Never a silent default.
        for key, meaning in (
                ("order", "true if ours always stands at that place and the name is always "
                          "there that often, false if places move or the page mentions it "
                          "freely"),
                ("confidence", f"{LOWEST} to {HIGHEST}, see the guide and the scores "
                               "in the remark"),
                *(SENTENCE_KEYS if source.parse.sentences else ())):
            said = (yaml.safe_load(text).get("match") or {}).get(key)
            each = isinstance(said, dict) and key != "turn_words"
            open_ = [n for n in picked.memory if said is None or each and n not in said]
            if open_:
                trial.problems.append(f"{open_}: decide match.{key}: {meaning}")
    if source.match and source.match.under:
        trial.problems.append("leave out match.under: it switches the count check off")
    if source.parse.shape == "table":
        trial.remarks += table_parser.read(fetched.content, source.parse).warnings
    mapping = map_rows(draft, picked.rows)
    trial.rows = mapping.rows
    for issue in validate(draft, mapping):
        blocks = is_blocking([issue]) or issue.code == "DUPLICATE_KEY"
        (trial.problems if blocks else trial.remarks).append(str(issue))
    if not trial.rows:
        trial.problems.append("no rows came out")
        offered = list(dict.fromkeys(n for r in raw[:5] for n in r.available_locators()))
        if offered:
            trial.remarks.append(f"the source offers: {offered[:60]}")
    elif mapping.unresolved:
        trial.remarks.append("the source offers: " + str(list(dict.fromkeys(
            n for r in raw[:5] for n in r.available_locators()))[:60]))
    if trial.rows:
        _examples(request, trial.rows, trial)
    return trial
