"""The run, exactly as the approved design specifies.

    fetch -> extract with saved config (no model)
          -> validate
             pass -> same kind of data as last publish?   (continuity.py)
                     yes -> publish
                     no  -> the reviewer agent decides; not ours -> Step 2b
             fail -> Step 1  auto re-map (synonyms + regex)
                     pass -> publish + queue the config change for approval
                     fail -> Step 2  LLM picks the locator (off without a key)
                     fail -> Step 2b LLM edits the YAML, tested live
                     fail -> Step 3  hold the data, alert Ops

A fetch or parse failure that a config change could fix goes straight to 2b.

Every path reaches validation before anything is published, and every repair is
written to the fix log.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from . import settings
from .agents import reader, reviewer
from .alerting.notifier import ConsoleNotifier, Notifier
from .fetchers.base import (FetchError, Fetcher, RecordingFetcher,
                            StaleConfigError, http_error)
from .fetchers import chain
from .fetchers.registry import get_fetcher
from .mapping import places
from .mapping.mapper import MappingResult, map_rows
from .models import (FetchResult, Issue, Outcome, RunResult, Source, utc_now)
from .parsers import page_values, table_parser
from .parsers import registry as parsers
from .parsers.base import RawRow
from .parsers.table_parser import TableError
from .repair import baseline, config_heal, pick_row
from .repair.base import RepairContext, RepairProposal
from .repair.chain import run_chain
from .store import (capture, change_guard, config_writer, fixlog, last_good, output,
                    snapshot)
from .templating import (reference_date, render, render_deep, render_params,
                         with_secrets)
from .validation import continuity
from .validation.validator import is_blocking, validate


def _write_seen(source: Source, result: RunResult, issues: list[Issue]) -> None:
    """Which of the places was ours, into match.seen. data/memory has it too, so
    a config that may not be written costs nothing but this line in the alert."""
    if not result.seen:
        return

    def change(text: str) -> str:
        for name, place in result.seen.items():
            text = config_writer.with_match_entry(text, "seen", name, place)
        return text
    try:
        if not settings.auto_apply():
            raise config_writer.ConfigWriteError("DC_AUTO_APPLY is off")
        config_writer.update(source.key, change)
    except config_writer.ConfigWriteError as exc:
        issues.append(Issue("MATCH_CHANGED", f"put in the YAML, match.seen: {result.seen} "
                                             f"(not written: {exc})"))


def _dig(payload: Any, path: str) -> Any:
    for part in path.split("."):
        if not isinstance(payload, dict) or part not in payload:
            return None
        payload = payload[part]
    return payload


def with_page_values(source: Source, rows: list[RawRow], content: bytes) -> list[RawRow]:
    when = reference_date(source.fetch.date_offset_days)
    return page_values.add(source, rows, content,
                           lambda text: render(text, when, source.fetch.window_days))


def _parse(source: Source, content: bytes) -> list[RawRow]:
    if source.llm_dependency == "high":         # agents/reader.py reads the page
        return []
    return with_page_values(source, parsers.parse(source.kind, content, source.parse), content)


def fetch_rows(source: Source, fetcher: Fetcher) -> tuple[list[RawRow], FetchResult]:
    """Fetch one page, or walk every page when pagination is configured."""
    page_cfg = source.fetch.pagination or {}
    when = reference_date(source.fetch.date_offset_days)
    window = source.fetch.window_days
    params = render_params(source.fetch.params, when, window)
    url = render(source.fetch.url, when, window)
    body = render_deep(source.fetch.body, when, window)
    source = replace(source, fetch=replace(
        source.fetch, body=body, headers=with_secrets(source.fetch.headers)))

    if not page_cfg.get("enabled"):
        result = fetcher.fetch(source, url, params)
        if not result.ok:
            raise http_error(f"{source.key}: HTTP {result.status_code} from "
                             f"{result.url}", result.status_code, result.content)
        return _parse(source, result.content), result

    page_param = page_cfg.get("param", "page")
    size_param = page_cfg.get("size_param", "pageSize")
    size = int(page_cfg.get("default_size", 100))
    max_pages = int(page_cfg.get("max_pages", 200))
    count_path = page_cfg.get("page_count_path", "meta.pageCount")

    rows: list[RawRow] = []
    first: FetchResult | None = None
    total_pages = None
    page = int(page_cfg.get("start", 1))
    step = int(page_cfg.get("step", 1))         # 100 for an API that counts records
    previous = b""

    for _ in range(max_pages):
        where = {page_param: page, **({size_param: size} if size_param else {})}
        if isinstance(body, dict) and page_param in body:       # a POST that pages itself
            source = replace(source, fetch=replace(source.fetch, body={**body, **where}))
        else:
            params.update(where)
        result = fetcher.fetch(source, url, params)
        if not result.ok:
            raise http_error(f"{source.key}: HTTP {result.status_code} on page {page}",
                             result.status_code, result.content)
        first = first or result
        if result.content == previous:          # it ignores the page number
            break
        previous = result.content

        page_rows = _parse(source, result.content)
        rows.extend(page_rows)

        if total_pages is None and count_path:
            import json
            try:
                payload = json.loads(result.content.decode("utf-8", "replace"))
                found = _dig(payload, count_path)
                total_pages = int(found) if found is not None else None
            except Exception:
                total_pages = None
        if total_pages is not None and page >= total_pages:
            break
        if not page_rows:
            break
        page += step

    assert first is not None
    return rows, first


def run_source(source: Source,
               fetcher: Fetcher | None = None,
               notifier: Notifier | None = None,
               repairers: list[Any] | None = None,
               publish_repaired: bool = True,
               write_output: bool = True,
               healer: config_heal.ConfigHealer | None = None,
               ask: Any = None, judge: Any = reviewer.same_data,
               read: Any = reader.read) -> RunResult:
    """Run one source end to end, and count it when the run changed the YAML."""
    notifier = notifier or ConsoleNotifier()
    before = _yaml_of(source)
    result = _run(source, fetcher, notifier, repairers, publish_repaired, write_output,
                  healer, ask, judge, read)
    if before and _yaml_of(source) != before:
        alert = change_guard.note_change(source.key, result.repaired_by or "row picker")
        if alert:
            result.issues.append(alert)
            notifier.notify(replace(result, issues=[alert]))
    return result


def _yaml_of(source: Source) -> bytes:
    try:
        return config_writer.config_path(source.key).read_bytes()
    except (config_writer.ConfigWriteError, OSError):
        return b""


def _run(source: Source, fetcher: Fetcher | None, notifier: Notifier,
         repairers: list[Any] | None, publish_repaired: bool, write_output: bool,
         healer: config_heal.ConfigHealer | None, ask: Any, judge: Any,
         read: Any) -> RunResult:
    """The run itself.

    `publish_repaired` follows the approved design: an auto re-map that passes
    validation publishes, and the CONFIG CHANGE waits for Ops sign-off. Set it
    False to hold repaired data as well, at the cost of a slower feed.
    `ask` picks between rows with one name, `judge` says whether changed data is
    still ours, `read` reads figures for llm_dependency: high; tests put their own
    in place of Claude.
    """
    settings.ensure_dirs()
    # An explicit fetcher (CLI --fetcher, or a test) always wins; otherwise the
    # source says what it needs, and only then the process default.
    # An explicit fetcher still wins. Otherwise a source that declares a
    # fallback gets the chain; everything else gets its single fetcher.
    fetcher = (fetcher or chain.build(source)
               or get_fetcher(source.fetch.fetcher or None))
    fetcher = RecordingFetcher(fetcher)
    healer = healer or config_heal.ConfigHealer()
    result = RunResult(source_key=source.key, outcome=Outcome.FETCH_FAILED)

    settle = dict(result=result, notifier=notifier,
                  publish_repaired=publish_repaired, write_output=write_output,
                  ask=ask)

    def heal(issues: list[Issue], content: bytes, address_dead: bool = False
             ) -> tuple[config_heal.Healed | None, str]:
        """Step 2b. The candidate is run through this same fetcher."""
        if source.llm_dependency == "high":     # its YAML is never changed
            return None, ""
        if not (healer.enabled and source.heal.enabled):
            return None, ""
        return healer.heal(source, issues, content,
                           lambda candidate: fetch_rows(candidate, fetcher),
                           address_dead=address_dead)

    # ---- fetch ----------------------------------------------------------
    try:
        rows, fetched = fetch_rows(source, fetcher)
    except (FetchError, ValueError) as exc:
        no_table = isinstance(exc, TableError)      # the page came, the table did not
        broken = [Issue("TABLE_NOT_FOUND" if no_table else "FETCH_FAILED", str(exc))]
        if no_table and fetcher.last:
            result.outcome = Outcome.HELD_FOR_OPS
            _report_fetch(source, fetcher.last, [], result)
        # The site says "not here", or the address is not the one that worked.
        edited = last_good.address_edited(source)
        if config_heal.can_help(exc) or edited:
            stale = isinstance(exc, StaleConfigError)
            content = (exc.content if stale
                       else fetcher.last.content if fetcher.last else b"")
            healed, note = heal(broken, content, address_dead=stale or edited)
            if healed:
                return _settle_healed(healed, broken, **settle)
            if note:
                broken.append(Issue("HEAL_FAILED", note))
        result.issues += broken
        result.finished_at = utc_now()
        if no_table:
            fixlog.record(source.key, "held_for_ops",
                          {"issues": [str(i) for i in result.issues]})
        notifier.notify(result)
        return result

    # ---- llm_dependency: high -- Claude reads, no rule compares ------------
    if source.llm_dependency == "high":
        figures = read(source, fetched.content)
        fetch_issues = _report_fetch(source, fetched, figures.rows, result)
        result.notes += figures.notes
        mapping = map_rows(source, with_page_values(source, figures.rows, fetched.content))
        issues = [Issue("MATCH_UNSURE", p) for p in figures.problems] + fetch_issues
        if not figures.problems:
            issues += validate(source, mapping)
        settled = _hold if figures.problems or is_blocking(issues) else _publish
        return settled(source, mapping, issues, result, notifier, write_output)

    fetch_issues = _report_fetch(source, fetched, rows, result)

    # ---- the same name in several places: which row is ours? -------------
    picked = _pick(source, rows, ask or pick_row.asker(fetched.content), result,
                   write_output)
    rows, fetch_issues = picked.rows, fetch_issues + _warnings(picked)
    if picked.unsure:
        issues = fetch_issues + [Issue("MATCH_UNSURE", reason) for reason in picked.unsure]
        # A name nobody can choose a row for, because it is not there: the YAML
        # needs its new name, or the page is another one now.
        if len(picked.missing) == len(picked.unsure):
            healed, note = heal(issues, fetched.content)
            if healed:
                return _settle_healed(healed, issues, **settle)
            if note:
                issues.append(Issue("HEAL_FAILED", note))
        return _hold(source, map_rows(source, rows), issues, result, notifier, write_output)

    # ---- extract with the saved config, then validate --------------------
    mapping = map_rows(source, rows)
    issues = validate(source, mapping) + fetch_issues

    if not is_blocking(issues):
        # ---- well-formed, but is it still OUR data? -----------------------
        checked = continuity.check(source, fetched.content, rows, mapping)
        result.snapshot = checked.now
        issues += [Issue("PAGE_CHANGED", text) for text in checked.remarks]
        if not checked.doubts:
            return _publish(source, mapping, issues, result, notifier, write_output)
        found = "; ".join(checked.doubts)
        verdict = judge(source, fetched.content, mapping.rows, checked.last, checked.now,
                        checked.doubts)
        fixlog.record(source.key, "data_reviewed", {
            "doubts": checked.doubts, "same": verdict.right, "reason": verdict.reason})
        if verdict.right:
            issues.append(Issue("PAGE_CHANGED", f"{found}. Still our data. {verdict.reason}"))
            return _publish(source, mapping, issues, result, notifier, write_output)
        issues.append(Issue("NOT_THE_SAME_DATA", f"{found}. {verdict.reason}"))
        healed, note = heal(issues, fetched.content) if verdict.asked else (None, "")
        if healed:
            return _settle_healed(healed, issues, strict=True, **settle)
        if note:
            issues.append(Issue("HEAL_FAILED", note))
        return _hold(source, mapping, issues, result, notifier, write_output)

    # ---- Step 1 / Step 2: repair ----------------------------------------
    ctx = RepairContext(source=source, rows=rows, mapping=mapping, issues=issues)
    # A navigate step that matches nothing does NOT error: Zyte returns HTTP
    # 200 with the page as it was, and `actionResults` can come back null, so
    # there is no signal at all. Measured on camsonline.com -- a click on an
    # AMC that is not in the list looked exactly like a successful run. Say so
    # plainly, or the next person debugs the regex for an hour.
    if source.fetch.navigate and not rows:
        issues.append(Issue(
            "NAVIGATION_PRODUCED_NOTHING",
            f"{len(source.fetch.navigate)} navigate step(s) ran and the page "
            "parsed to 0 rows. A step that matches nothing fails SILENTLY, so "
            "suspect the navigation before the row_pattern."))

    proposal = run_chain(ctx, repairers)

    if proposal and proposal.locators:
        if source.parse.shape == "table":
            # Read before this column was known, so its values had no say in
            # what is a number and where the table ends. Read it again.
            now = _with_locators(source, proposal.locators)
            rows = (fetch_rows(now, fetcher)[0] if source.fetch.pagination.get("enabled")
                    else _parse(now, fetched.content))
            fetch_issues = _report_fetch(now, fetched, rows, result)
        repaired = map_rows(source, rows, overrides=proposal.locators)
        repaired_issues = validate(source, repaired)
        if not is_blocking(repaired_issues):
            _check_repair(source, fetched.content, rows, repaired, proposal, result)
            return _settle(source, repaired, repaired_issues + fetch_issues,
                           proposal, issues, **settle)

    # ---- Step 2b: the columns were not the problem, or not all of it ------
    healed, note = heal(issues, fetched.content)
    if healed:
        return _settle_healed(healed, issues, **settle)

    # ---- Step 3: hold and alert -----------------------------------------
    if proposal:
        result.repairs = [proposal.as_dict()]
        issues.append(Issue(
            "REPAIR_FAILED",
            f"'{proposal.by}' could not place: {proposal.unrepaired or 'n/a'}"
            + (f" ({proposal.notes})" if proposal.model else "")))
    if note:
        issues.append(Issue("HEAL_FAILED", note))
    return _hold(source, mapping, issues, result, notifier, write_output)


def _check_repair(source: Source, content: bytes, rows: list[RawRow],
                  mapping: MappingResult, proposal: RepairProposal, result: RunResult,
                  strict: bool = False) -> None:
    """A repair explains why names changed, so only the kind of value can speak
    against it. `strict`: the data itself was in doubt, so everything can."""
    if source.parse.shape == "table":
        source = _with_locators(source, mapping.resolved)
    checked = continuity.check(source, content, rows, mapping)
    result.snapshot = checked.now
    doubts = checked.doubts if strict else checked.kind_doubts
    if doubts and not proposal.needs_review:
        proposal.needs_review = "; ".join(doubts)


def _with_locators(source: Source, locators: dict[str, str]) -> Source:
    fields = tuple(replace(f, source=locators[f.target], synonyms=(f.source, *f.synonyms))
                   if f.target in locators else f for f in source.fields)
    columns = tuple(f for f in fields if not page_values.outside_row(f))
    return replace(source, fields=fields, parse=replace(source.parse, columns=columns))


def _pick(source: Source, rows: list[RawRow], ask: Any, result: RunResult,
          write_output: bool) -> places.Picked:
    """Rows with every repeated name settled, or `unsure` saying why not."""
    picked = places.resolve(source, rows, ask)
    result.notes, result.memory = result.notes + picked.notes, picked.memory
    result.seen = picked.seen
    if picked.notes:
        fixlog.record(source.key, "match_by_score", {"notes": picked.notes})
    if picked.aliases and not picked.unsure and write_output:
        def change(text: str) -> str:
            for new, ours in picked.aliases.items():
                text = config_writer.with_alias(text, new, ours)
            return text
        try:
            if not settings.auto_apply():
                raise config_writer.ConfigWriteError("DC_AUTO_APPLY is off")
            config_writer.update(source.key, change)
        except config_writer.ConfigWriteError as exc:
            picked.unsure.append(f"renamed on the site: {picked.aliases}, but the YAML "
                                 f"was not changed: {exc}. Add it to match.aliases")
    return picked


def _warnings(picked: places.Picked) -> list[Issue]:
    return [Issue("MATCH_CHANGED", text) for text in picked.warnings]


def _report_fetch(source: Source, fetched: FetchResult, rows: list[RawRow],
                  result: RunResult) -> list[Issue]:
    """Write what the page became and what came out of it, before any mapping
    or repair touches the rows. This is a diagnostic, never a gate."""
    result.fetch = fetched
    result.notes, issues = [], []
    if source.parse.shape == "table" and rows:
        table = table_parser.read(fetched.content, source.parse)
        result.notes.append(table.note)
        issues += [Issue("TABLE_CHECK", text) for text in table.warnings]
    captured = capture.write(source, fetched.content, rows, fetched.url)
    if captured:
        result.capture_path = str(captured)
    else:
        # Silence here was the bug: the report simply did not appear and the
        # run looked perfectly healthy, so you cannot tell "not written" from
        # "written somewhere I am not looking".
        issues.append(Issue(
            "CAPTURE_NOT_WRITTEN",
            f"could not write the capture report for {source.key} "
            f"(is {capture.CAPTURE_DIR} writable, or the file open elsewhere?)"))
    # A fallback that nobody notices is how a site quietly starts blocking you
    # and how a free feed quietly starts costing money. Make it an issue.
    if (fetched.cost_note or "").startswith("FELL BACK"):
        issues.append(Issue("FETCHER_FELL_BACK", fetched.cost_note))
    return issues


def _settle_healed(healed: config_heal.Healed, before: list[Issue],
                   strict: bool = False, **settle: Any) -> RunResult:
    result = settle["result"]
    fetch_issues = _report_fetch(healed.source, healed.fetched, healed.rows, result)
    mapping, issues = healed.mapping, healed.issues
    if healed.source.match:
        # A rename cannot be written here, the healed YAML is not on disk yet.
        picked = places.resolve(healed.source, healed.rows, settle["ask"]
                                or pick_row.asker(healed.fetched.content))
        result.notes, result.memory, result.seen = picked.notes, picked.memory, picked.seen
        mapping = map_rows(healed.source, picked.rows)
        issues = validate(healed.source, mapping) + _warnings(picked)
        open_points = picked.unsure + [str(i) for i in issues if is_blocking([i])]
        if picked.aliases:
            open_points.append(f"names also changed: {picked.aliases}")
        if open_points:
            healed.proposal.needs_review = "; ".join(open_points)
    _check_repair(healed.source, healed.fetched.content, healed.rows, mapping,
                  healed.proposal, result, strict)
    return _settle(healed.source, mapping, issues + fetch_issues, healed.proposal,
                   before, **settle)


def _settle(source: Source, mapping: MappingResult, issues: list[Issue],
            proposal: RepairProposal, before: list[Issue], *, result: RunResult,
            notifier: Notifier, publish_repaired: bool,
            write_output: bool, ask: Any = None) -> RunResult:
    """A repair passed validation. Decide what happens to the YAML and the data.

    Auto-apply closes the loop with no human in it. It is reached only AFTER
    the proposal survived every guard in the repairer. Confidence is one gate;
    for a model's proposal, agreement with the last published data is another.
    """
    changes = proposal.locators or proposal.edits
    if proposal.model and not proposal.needs_review:
        touched = proposal.locators or source.target_columns
        proposal.needs_review = baseline.doubt(source, mapping.rows, touched)

    weakest = min(proposal.confidence.values(), default=0.0)
    if proposal.model and not proposal.needs_review:
        needed = settings.llm_pick_min_confidence()
        if weakest < needed:
            proposal.needs_review = (f"Claude is {weakest:.0%} sure, {needed:.0%} is "
                                     "needed to publish")

    result.repairs = [proposal.as_dict()]
    result.repaired_by = proposal.by
    floor = settings.auto_apply_min_confidence()
    applied_to: str | None = None
    if (settings.auto_apply() and write_output and weakest >= floor
            and not proposal.needs_review):
        try:
            config_writer.update(source.key, change_for(proposal.as_dict()))
            applied_to = str(config_writer.config_path(source.key))
        except config_writer.ConfigWriteError as exc:
            # Never fail a good run over a failed edit: the data is
            # sound and the proposal is logged either way.
            issues.append(Issue(
                "CONFIG_WRITE_FAILED",
                f"repair verified but the YAML could not be updated: {exc}"))

    fixlog.record(source.key, "repair_applied", {
        "proposal": proposal.as_dict(),
        "issues_before": [str(i) for i in before],
        "status": "auto_applied" if applied_to else "awaiting_ops_approval",
        "confidence_floor": floor,
        "weakest_confidence": weakest,
        "written_to": applied_to,
    })

    if proposal.needs_review:
        issues.append(Issue(
            "REPAIR_NEEDS_REVIEW",
            f"repair by '{proposal.by}' passed validation but was not trusted: "
            f"{proposal.needs_review}. Proposed: {changes}"))
        return _hold(source, mapping, issues, result, notifier, write_output)
    if not publish_repaired:
        return _hold(source, mapping, issues, result, notifier, write_output)

    out = _publish(source, mapping, issues, result, notifier, write_output)
    if applied_to:
        out.issues.append(Issue(
            "CONFIG_AUTO_UPDATED",
            f"repair by '{proposal.by}' verified at {weakest:.0%} and "
            f"written to the config automatically: {changes}"))
    else:
        if out.outcome is Outcome.PUBLISHED:
            out.outcome = Outcome.HELD_FOR_APPROVAL
        out.issues.append(Issue(
            "CONFIG_CHANGE_PENDING",
            f"data published using a repair by '{proposal.by}'. The "
            f"config change awaits Ops approval: {changes}. Confidence "
            f"{weakest:.0%}, auto-apply needs {floor:.0%} "
            f"(auto-apply is {'on' if settings.auto_apply() else 'off'})"))
    notifier.notify(out)
    return out


def change_for(proposal: dict[str, Any]) -> Any:
    """A logged proposal -> the text edit that carries it out. Shared by
    auto-apply and `approve`, so both write exactly the same thing."""
    def change(text: str) -> str:
        text = config_writer.with_locators(text, proposal.get("locators") or {})
        return config_writer.with_edits(text, proposal.get("edits") or {})
    return change


def _hold(source: Source, mapping: MappingResult, issues: list[Issue],
          result: RunResult, notifier: Notifier, write_output: bool) -> RunResult:
    result.outcome = Outcome.HELD_FOR_OPS
    result.issues = issues
    if write_output and mapping.rows:
        result.output_path = str(output.write_quarantine(
            source, mapping.rows, reason="; ".join(str(i) for i in issues)))
    result.rows = mapping.rows
    result.finished_at = utc_now()
    fixlog.record(source.key, "held_for_ops",
                  {"issues": [str(i) for i in result.issues]})
    notifier.notify(result)
    return result


def _publish(source: Source, mapping: MappingResult, issues: list[Issue],
             result: RunResult, notifier: Notifier, write_output: bool) -> RunResult:
    result.outcome = Outcome.PUBLISHED
    result.rows = mapping.rows
    result.issues = issues
    if write_output:
        try:
            result.output_path = str(output.write(source, mapping.rows))
        except OSError as exc:
            # A CSV open in Excel is locked on Windows. Letting that
            # escape killed the whole batch: one locked file and the
            # sources after it never ran at all.
            # "published" with no file written is a lie in the summary, so
            # the outcome has to move too.
            result.outcome = Outcome.HELD_FOR_OPS
            issues.append(Issue(
                'OUTPUT_NOT_WRITTEN',
                f'{len(mapping.rows)} row(s) extracted but the file could not be '
                f'written: {exc}. Usually the file is open in Excel.'))
            result.issues = issues
        else:
            last_good.record(source)
            if result.memory:
                places.save(source.key, result.memory)
            if result.snapshot:
                snapshot.save(source.key, result.snapshot)
            _write_seen(source, result, issues)
    result.finished_at = utc_now()
    if issues:        # non-blocking warnings still deserve an alert
        notifier.notify(result)
    return result
