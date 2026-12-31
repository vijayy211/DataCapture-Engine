"""Domain model.

One `Source` = one config file = one external feed. Everything the engine does
is driven by these objects; no feed-specific code exists anywhere else.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SourceKind(str, Enum):
    """How the payload is shaped once fetched. Drives parser selection."""
    JSON_API = "json_api"
    HTML = "html"
    EXCEL = "excel"
    DELIMITED = "delimited"
    TEXT = "text"


class FieldType(str, Enum):
    STRING = "string"
    DECIMAL = "decimal"
    INTEGER = "integer"
    DATE = "date"


@dataclass(frozen=True)
class FieldSpec:
    """One column of our fixed output, and how to find it in the source.

    `source` is the primary locator (JSON key, CSS selector, Excel header).
    `synonyms` are alternative locators tried by the auto re-map step when the
    primary one disappears -- this is what absorbs a field rename without code.
    `pattern` is a last-resort regex matched against candidate header names.
    """
    target: str
    source: str
    type: FieldType = FieldType.STRING
    required: bool = False
    synonyms: tuple[str, ...] = ()
    pattern: str = ""
    date_formats: tuple[str, ...] = ()
    # Per-column null tolerance. Some columns are legitimately sparse (an
    # optional ISIN, a sectoral index with no P/E) while their neighbours must
    # be near-complete. One ratio for the whole source cannot express that:
    # set it loose enough for the sparse column and it stops guarding the rest.
    max_null_ratio: float | None = None
    # What the column MEANS, in plain words. Read only by the LLM healer; with
    # a description, `source` may be left out and is discovered on first run.
    description: str = ""
    # What the site writes for "no value", beyond "-", "NA" and the like: ["0"].
    null_values: tuple[str, ...] = ()
    # Regex, group 1 is the value: takes "Direct" out of "Fund A - Direct Plan".
    extract: str = ""
    # A value that is not in the row: parsers/page_values.py.
    page_pattern: str = ""
    value: str = ""

    def locators(self) -> tuple[str, ...]:
        """Primary first, then declared alternatives."""
        return (self.source, *self.synonyms)


@dataclass(frozen=True)
class NavStep:
    """One interaction performed in a real browser BEFORE the page is read.

    This is the part a plain fetch cannot do: camsonline.com builds its
    NAV/IDCW table only after an AMC is picked and a tab is clicked. The
    existing C# drives that with 132 FindElement calls and absolute XPaths 15
    levels deep through an Angular app -- the most brittle thing in the
    estate. Here navigation and extraction are deliberately separated:

      navigate -> selectors, because clicking NEEDS an element
      parse    -> text + regex, because reading does NOT

    So a redesign that moves the table breaks nothing; only a change to the
    CONTROLS costs an edit, and there are a handful of those rather than one
    per field.
    """
    action: str                 # click | select | type | wait_for | wait | scroll
    selector: str = ""
    selector_type: str = "css"  # css | xpath
    value: str = ""
    timeout: float = 15.0
    optional: bool = False      # a step that may legitimately not be there


@dataclass(frozen=True)
class FetchSpec:
    url: str
    method: str = "GET"
    params: dict[str, Any] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    body: Any = None            # POST: dates such as {mm_yyyy} work in here too
    body_format: str = "json"   # json | form
    warm_up_url: str = ""
    render: bool = False
    geo: str = ""
    timeout: int = 60
    retries: int = 3
    pagination: dict[str, Any] = field(default_factory=dict)
    # Archive feeds publish with a lag: asking for "today" before the market
    # has closed returns an empty body with HTTP 200, which looks exactly like
    # a broken config. Shift the reference date back, and fetch a short
    # catch-up window so a missed run repairs itself.
    date_offset_days: int = 0
    window_days: int = 0
    # Which fetcher this source NEEDS. Blank means the process default.
    # Declaring it per source is what keeps the bill proportional: a feed that
    # works over plain HTTPS should never spend a credit, and a blocked one
    # should not need a human to remember a flag.
    fetcher: str = ""
    navigate: tuple[NavStep, ...] = ()
    visible_browser: bool = False
    download: dict = field(default_factory=dict)
    fallback: tuple = ()
    fallback_min_bytes: int = 0   # selenium: show the window (CAMS needs this)


@dataclass(frozen=True)
class FindSpec:
    """Where the value of one name stands. Settled when the YAML is built."""
    occurrence: str             # after | before the name
    len: int                    # at most so many words between name and value


@dataclass(frozen=True)
class SentenceSpec:
    """shape: single -- also look for the names of match.only in running text, and
    how far from the name its value may stand. See parsers/sentence_parser.py."""
    type: str | dict[str, str] = "percent"  # percent | number | ratio | date, or per name
    find: dict[str, FindSpec] = field(default_factory=dict)
    # A name without an entry in `find`, so while a YAML is being built:
    after: int = 100                        # characters behind the name
    before: int = 40                        # ...and in front of it, tried second
    others: tuple[str, ...] = ()            # names that are NOT ours: the search ends there
    names: dict[str, str] = field(default_factory=dict)     # as written -> ours; by the loader
    mentions: bool = False      # also report names without a value; by the loader

    def kind_of(self, name: str) -> str:
        return self.type if isinstance(self.type, str) else self.type[name]


@dataclass(frozen=True)
class ParseSpec:
    """Where the repeating records live inside the payload."""
    root: str = ""
    entries: bool = False      # json: {"USD": 92.8, ...} -> rows with key and value
    row_selector: str = ""
    sheet: str | int = 0
    header_row: int = 0
    skip_rows: int = 0
    delimiter: str = ","
    encoding: str = "utf-8"
    row_pattern: str = ""      # text sources: regex with named groups
    to_markdown: bool = True   # flatten HTML table rows before matching
    row_container: str = ""    # text sources: repeating element when not a <table>
    base_url: str = ""         # resolve relative hrefs against this
    # Text sources, decided once when the YAML is written (docs/ARCHITECTURE.md, 4):
    #   table   columns under a header   -> parsers/table_parser.py
    #   single  figures found by NAME, in a row or in a sentence
    #                                    -> row_pattern + match:, sentence_parser.py
    shape: str = ""
    heading: str = ""          # table: words of the heading above the right one
    columns: tuple[FieldSpec, ...] = ()     # table: the fields; set by the loader
    sentences: SentenceSpec | None = None   # single: also read running text


@dataclass(frozen=True)
class ValidationSpec:
    min_rows: int = 1
    max_rows: int = 0
    unique_key: tuple[str, ...] = ()
    max_null_ratio: float = 0.20
    numeric_ranges: dict[str, tuple[float, float]] = field(default_factory=dict)


@dataclass(frozen=True)
class HealSpec:
    """What the LLM healer may do to THIS source's YAML."""
    enabled: bool = True
    # Hosts a healed URL may point at, beyond those the config already uses.
    # The page content is untrusted, so it must not choose where we fetch from.
    allowed_hosts: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchSpec:
    """Text sources: how to tell rows apart when a name is on the page twice.
    `name` and `value` are named groups of row_pattern. See mapping/places.py."""
    name: str
    value: str
    under: dict[str, str] = field(default_factory=dict)      # name -> its heading
    aliases: dict[str, str] = field(default_factory=dict)    # new name -> our name
    # Only these names, everything else on the page is ignored. Empty: all.
    only: tuple[str, ...] = ()
    # name -> "2 of 3": found 3 times, ours is the 2nd. Written at registration
    # and by the engine; a name that is not listed is expected as last time.
    seen: dict[str, str] = field(default_factory=dict)
    # Must ours still be the 2nd of 3? True when the page has a fixed layout. False
    # when places move about: then only the surroundings say which one is ours.
    # One answer for all names, or one per name. Decided when the YAML is written.
    order: bool | dict[str, bool] = True
    # Must the name still be there as often as before? Follows `order`: "the 2nd"
    # means nothing when there are more or fewer places than before. May be written
    # down too, but then it has to say the same.
    count: bool | dict[str, bool] | None = None
    # How much a place must read like last time, 0 to 100, to be taken without
    # Claude. Depends on how much the page is rewritten, so each YAML has its own.
    confidence: int | dict[str, int] = 80
    # What is counted. value: only places that give a figure. keyword: every place
    # where the name stands, 'the repo rate is important' too.
    count_by: str = "value"
    # Running text only. How close in meaning the text must be, 0 to 100, and how many
    # words around the figure the meaning model reads. Per page, or one per name.
    topic: int | dict[str, int] = 40
    words: int | dict[str, int] = 140
    # Words of this site for the dictionary of mapping/alike.py: "was": [stood] is one more
    # word for `was`; a name that is not there starts a meaning of its own.
    turn_words: dict[str, tuple[str, ...]] = field(default_factory=dict)

    # Several figures with a date each, '6.27% in November, 6.09% in October': which one is
    # ours. name -> latest | oldest | next | a period such as 'FY 2025-26'; '' = every
    # name. Empty: switched off. See parsers/periods.py.
    period: dict[str, str] = field(default_factory=dict)

    def period_for(self, name: str) -> str:
        return self.period.get(name, self.period.get("", ""))

    def order_matters(self, name: str) -> bool:
        return self.order if isinstance(self.order, bool) else self.order.get(name, True)

    def count_matters(self, name: str) -> bool:
        return self.order_matters(name)

    def confidence_for(self, name: str) -> int:
        return self._for("confidence", name)

    def topic_for(self, name: str) -> int:
        return self._for("topic", name)

    def words_for(self, name: str) -> int:
        return self._for("words", name)

    def _for(self, key: str, name: str) -> int:
        given = getattr(self, key)
        return given if isinstance(given, int) else given.get(name, getattr(MatchSpec, key))

    @property
    def names(self) -> dict[str, str]:
        """Every wording to look for -> our name. Only with `only`."""
        return {**{n: n for n in self.only},
                **{new: ours for new, ours in self.aliases.items() if ours in self.only}}


@dataclass(frozen=True)
class CompareSpec:
    """Is today's data the same KIND of data as last time? See
    validation/continuity.py."""
    enabled: bool = True
    # False for a list whose entries are new every day (notices, circulars).
    same_records: bool = True


@dataclass(frozen=True)
class OutputSpec:
    """The file a run publishes, in data/output/."""
    format: str = "csv"         # csv | xlsx | json
    file: str = ""              # name without folder; blank = <key>.<format>


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    kind: SourceKind
    fetch: FetchSpec
    parse: ParseSpec
    fields: tuple[FieldSpec, ...]
    validation: ValidationSpec = field(default_factory=ValidationSpec)
    enabled: bool = True
    owner: str = ""
    notes: str = ""
    heal: HealSpec = field(default_factory=HealSpec)
    match: MatchSpec | None = None
    compare: CompareSpec = field(default_factory=CompareSpec)
    output: OutputSpec = field(default_factory=OutputSpec)
    # Single figures only. low: the rules read the page, Claude helps when they fail.
    # high: Claude reads the text around each name on every run (agents/reader.py).
    llm_dependency: str = "low"
    # What the user asked for in the form, in their own words. Only shown to Claude
    # when it is asked something; no rule of the engine reads it.
    data_requirement: str = ""

    @property
    def asked_for(self) -> str:
        """For a prompt. Empty when the YAML does not say it: the prompt is then as
        if this did not exist."""
        return ("what the user asked for when this source was set up, in their own "
                f"words:\n<request>\n{self.data_requirement}\n</request>\n"
                "It says which item is meant and what is not. If the data you would "
                "choose does not fit it, that is a reason for a low confidence.\n\n"
                if self.data_requirement else "")

    @property
    def target_columns(self) -> tuple[str, ...]:
        return tuple(f.target for f in self.fields)

    def field_by_target(self, target: str) -> FieldSpec | None:
        return next((f for f in self.fields if f.target == target), None)


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------

@dataclass
class FetchResult:
    source_key: str
    url: str
    status_code: int
    content: bytes
    fetcher: str
    elapsed_s: float
    from_cache: bool = False
    cost_note: str = ""
    fetched_at: str = field(default_factory=utc_now)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class Outcome(str, Enum):
    PUBLISHED = "published"
    HELD_FOR_APPROVAL = "held_for_approval"
    HELD_FOR_OPS = "held_for_ops"
    FETCH_FAILED = "fetch_failed"


@dataclass
class Issue:
    code: str
    message: str
    field: str = ""

    def __str__(self) -> str:
        return f"[{self.code}] {self.field + ': ' if self.field else ''}{self.message}"


@dataclass
class RunResult:
    source_key: str
    outcome: Outcome
    rows: list[dict[str, Any]] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    repairs: list[dict[str, Any]] = field(default_factory=list)
    repaired_by: str = ""
    output_path: str = ""
    capture_path: str = ""
    started_at: str = field(default_factory=utc_now)
    finished_at: str = ""
    fetch: FetchResult | None = None
    notes: list[str] = field(default_factory=list)      # decided, no alert needed
    memory: dict[str, Any] = field(default_factory=dict)    # places, saved on publish
    seen: dict[str, str] = field(default_factory=dict)      # match.seen, the same
    snapshot: Any = None                                    # the page, the same

    @property
    def published(self) -> bool:
        return self.outcome is Outcome.PUBLISHED
