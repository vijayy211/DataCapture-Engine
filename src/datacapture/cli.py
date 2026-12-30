"""Command line. One entry point for scheduled runs and for Ops."""
from __future__ import annotations

import argparse
import json
import sys

from . import settings
from .config.loader import ConfigError, load_all
from .fetchers.registry import available_names, get_fetcher
from .models import Outcome
from .pipeline import change_for, run_source
from .repair.base import RepairContext
from .repair.slm_repair import build_prompt
from .store import change_guard, config_writer, fixlog
from .tlsprobe import TlsStatus, host_of, probe

BAR = "=" * 72


def _sources():
    try:
        return load_all()
    except ConfigError as exc:
        print(f"CONFIG ERROR  {exc}")
        raise SystemExit(2)


def cmd_list(args) -> int:
    sources = _sources()
    if not sources:
        print(f"No source configs in {settings.SOURCE_DIR}")
        return 1
    print(f"{'KEY':<24} {'KIND':<11} {'ON':<4} NAME")
    for key, source in sources.items():
        print(f"{key:<24} {source.kind.value:<11} "
              f"{'yes' if source.enabled else 'no':<4} {source.name}")
    print(f"\n{len(sources)} source(s) in {settings.SOURCE_DIR}")
    return 0


def cmd_check(args) -> int:
    """Load every config and report problems -- run this in CI."""
    try:
        sources = load_all()
    except ConfigError as exc:
        print(f"[fail] {exc}")
        return 1
    for key, source in sources.items():
        required = [f.target for f in source.fields if f.required]
        print(f"[ok]   {key:<24} {len(source.fields)} field(s), "
              f"{len(required)} required, kind={source.kind.value}")
    print(f"\n{len(sources)} config(s) loaded cleanly.")
    return 0


def cmd_doctor(args) -> int:
    import os
    settings.load_env()
    settings.bootstrap_tls()
    print(BAR); print("ENVIRONMENT"); print(BAR)
    print(f"[ok]   python          {sys.version.split()[0]}")
    print(f"[ok]   configs         {settings.SOURCE_DIR}")
    for name in available_names():
        usable, reason = get_fetcher(name).available()
        print(f"[{'ok' if usable else 'warn'}]   fetcher {name:<8} {reason}")
    if settings.llm_enabled():
        print(f"[ok]   LLM healing     {settings.llm_model()}, YAML auto-write "
              f"{'ON' if settings.auto_apply() else 'off (needs approve)'}")
    else:
        print("[warn]   LLM healing     off -- needs LLM_ENABLED=true and "
              "ANTHROPIC_API_KEY in .env")
    from .mapping import semantic
    print("[ok]   semantic search " + (
        settings.semantic_model() if semantic.available()
        else "not installed, optional -- run.bat install-semantic"))
    bundle = os.environ.get("REQUESTS_CA_BUNDLE", "")
    print(f"[{'ok' if bundle else 'warn'}]   CA bundle       "
          f"{bundle or 'not set -- corporate TLS may fail'}")
    try:
        sources = load_all()
        print(f"[ok]   sources         {len(sources)} loaded")
    except ConfigError as exc:
        print(f"[fail] sources         {exc}")
        return 1

    if args.no_network:
        return 0

    print(f"\n{BAR}\nTLS PER HOST\n{BAR}")
    bundle = os.environ.get("REQUESTS_CA_BUNDLE") or None
    seen, failed = set(), False
    for source in sources.values():
        if not source.enabled:
            continue
        host = host_of(source.fetch.url)
        if not host or host in seen:
            continue
        seen.add(host)
        status, note = probe(source.fetch.url, bundle)
        tag = {TlsStatus.OK: "ok", TlsStatus.UNTRUSTED_UPSTREAM: "FAIL",
               TlsStatus.UNKNOWN_ROOT: "warn"}.get(status, "warn")
        failed = failed or status != TlsStatus.OK
        print(f"[{tag}]   {host:<26} {note}")
    if failed:
        print("\nA host above is not verifying. Read the note: rebuilding the "
              "bundle and calling the network team are different fixes, and "
              "disabling verification is never one.")
    return 0


def cmd_run(args) -> int:
    settings.load_env(); settings.bootstrap_tls()
    sources = _sources()
    keys = [args.source] if args.source else list(sources)
    fetcher = get_fetcher(args.fetcher) if args.fetcher else None

    exit_code = 0
    for key in keys:
        source = sources.get(key)
        if source is None:
            print(f"unknown source '{key}'. Known: {', '.join(sources)}")
            return 2
        if not source.enabled:
            print(f"-- {key}: disabled, skipped. To use it again set enabled: true in "
                  f"configs/sources/{key}.yaml")
            continue

        print(f"\n{BAR}\n{source.name}  [{key}]\n{BAR}")
        result = run_source(source, fetcher=fetcher,
                            publish_repaired=not args.hold_repaired,
                            write_output=not args.dry_run)
        print(f"outcome : {result.outcome.value}")
        print(f"rows    : {len(result.rows)}")
        if result.fetch:
            print(f"fetch   : {result.fetch.fetcher} "
                  f"HTTP {result.fetch.status_code} in {result.fetch.elapsed_s}s")
        if result.repaired_by:
            repair = result.repairs[0]
            print(f"repaired: by {result.repaired_by} -> "
                  f"{repair['locators'] or repair['edits']}")
        for note in result.notes:
            print(f"check   : {note}")
        if result.output_path:
            print(f"output  : {result.output_path}")
        if result.capture_path:
            # Say where the page text went. Without this line the report
            # exists but nobody knows it does.
            print(f"capture : {result.capture_path}")
        for issue in result.issues:
            print(f"  {issue}")
        if result.outcome in (Outcome.FETCH_FAILED, Outcome.HELD_FOR_OPS):
            exit_code = 1
    return exit_code


def cmd_approvals(args) -> int:
    pending = fixlog.pending_approvals()
    if not pending:
        print("No config changes awaiting approval.")
        return 0
    for entry in pending:
        print(f"\n{BAR}\n{entry['source']}   proposed {entry['at']}\n{BAR}")
        proposal = entry["proposal"]
        print(f"by        : {proposal['by']}")
        if proposal.get("needs_review"):
            print(f"NOT TRUSTED: {proposal['needs_review']}")
        for path, value in (proposal.get("edits") or {}).items():
            ev = proposal.get("evidence", {}).get(path, {})
            print(f"  {path}\n      was {ev.get('was')!r}\n      now {value!r}\n"
                  f"      {ev.get('reason', '')}")
        for target, locator in proposal["locators"].items():
            ev = proposal.get("evidence", {}).get(target, {})
            print(f"  {target:<34} -> {locator}")
            print(f"  {'':<34}    {ev.get('reason', '')} "
                  f"(coverage {ev.get('coverage', '?')}) sample={ev.get('sample')}")
        print(f"\n  approve:  run.bat approve {entry['source']}")
    return 0


def _decide(args, event: str) -> int:
    pending = {e["source"]: e for e in fixlog.pending_approvals()}
    entry = pending.get(args.source)
    if entry is None:
        print(f"Nothing pending for '{args.source}'.")
        return 1
    proposal = entry["proposal"]
    if event == "repair_approved":
        # Write first, log second: an approval that failed to land must stay
        # pending, not disappear from the list.
        try:
            config_writer.update(args.source, change_for(proposal))
        except config_writer.ConfigWriteError as exc:
            print(f"NOT applied, still pending: {exc}")
            return 1
        if alert := change_guard.note_change(args.source, "approved repair"):
            print(alert)
    fixlog.record(args.source, event, {"proposal": proposal, "by_user": args.user})
    if event == "repair_approved":
        print(f"Approved and written to configs/sources/{args.source}.yaml "
              f"(previous version in {settings.CONFIG_HISTORY_DIR}):")
        print(json.dumps(proposal["locators"] or proposal.get("edits"), indent=2))
    else:
        print("Rejected and logged. The config is unchanged.")
    return 0


def cmd_approve(args) -> int:
    return _decide(args, "repair_approved")


def cmd_reject(args) -> int:
    return _decide(args, "repair_rejected")


def cmd_register(args) -> int:
    """A filled Excel form -> a new source, without a line of code."""
    from pathlib import Path

    from .registration import form
    template = settings.REGISTER_DIR / "TEMPLATE.xlsx"
    if args.template:
        print(f"empty form: {form.write_template(template)}")
        return 0
    if not args.form:
        print(f"1. Copy {template} and fill the copy.\n"
              "2. run.bat register <your file>.xlsx --check    checks the form, free\n"
              "3. run.bat register <your file>.xlsx            builds, tests and registers it")
        return 2
    path = next((p for p in (Path(args.form), settings.REGISTER_DIR / args.form)
                 if p.is_file()), None)
    if path is None:
        print(f"no file {args.form}, also not in {settings.REGISTER_DIR}")
        return 2
    try:
        request = form.read(path)
    except form.FormError as exc:
        print(f"The form is not ready:\n" + "\n".join(f"  - {l}" for l in str(exc).splitlines()))
        return 2
    print(f"{BAR}\nREGISTER {request.key}\n{BAR}\n{request.as_text()}\n")
    if args.check:
        print(f"The form is complete. Now: run.bat register {path.name}")
        return 0

    from .registration.registrar import register
    settings.load_env(); settings.bootstrap_tls()
    report = register(request, replace=args.replace, say=lambda text: print(text, flush=True))
    print(BAR)
    for note in report.notes:
        print(f"note    : {note}")
    if not report.ok:
        print(f"NOT REGISTERED. {report.message}")
        if report.yaml_path:
            print(f"draft   : {report.yaml_path}")
        return 1
    print(f"REGISTERED {request.key}. {report.message}\n"
          f"yaml    : {report.yaml_path}\n"
          f"output  : {report.output_path}  ({report.rows} rows)\n\n"
          "From now on, " + ("Claude reads it on every run" if request.llm == "high"
                             else "without Claude") + f":\n\n  .\\run.bat run {request.key}\n")
    return 0


def cmd_prompt(args) -> int:
    """Show the brief the LLM would get for a source that is currently broken."""
    settings.load_env(); settings.bootstrap_tls()
    source = _sources().get(args.source)
    if source is None:
        print(f"unknown source '{args.source}'")
        return 2
    from .mapping.mapper import map_rows
    from .pipeline import fetch_rows
    from .validation.validator import validate
    rows, _ = fetch_rows(source, get_fetcher(args.fetcher) if args.fetcher else get_fetcher())
    mapping = map_rows(source, rows)
    ctx = RepairContext(source, rows, mapping, validate(source, mapping))
    if not ctx.broken_targets:
        print("Nothing is broken -- no SLM call would be made.")
        return 0
    print(build_prompt(ctx))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="datacapture",
                                     description="Config-driven web data capture.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list configured sources").set_defaults(func=cmd_list)
    sub.add_parser("check", help="load and validate every config").set_defaults(func=cmd_check)
    p = sub.add_parser("doctor", help="environment self-check")
    p.add_argument("--no-network", action="store_true",
                   help="skip the per-host TLS probe")
    p.set_defaults(func=cmd_doctor)
    sub.add_parser("approvals", help="config changes awaiting sign-off").set_defaults(func=cmd_approvals)

    p = sub.add_parser("run", help="run one source, or all of them")
    p.add_argument("source", nargs="?")
    p.add_argument("--fetcher", choices=available_names())
    p.add_argument("--dry-run", action="store_true", help="do not write output")
    p.add_argument("--hold-repaired", action="store_true",
                   help="do not publish auto-repaired data until approved")
    p.set_defaults(func=cmd_run)

    for name, fn in (("approve", cmd_approve), ("reject", cmd_reject)):
        p = sub.add_parser(name, help=f"{name} a pending config change")
        p.add_argument("source")
        p.add_argument("--user", default="ops")
        p.set_defaults(func=fn)

    p = sub.add_parser("register", help="add a website from a filled Excel form")
    p.add_argument("form", nargs="?", help="the filled form; looked for in register/ too")
    p.add_argument("--check", action="store_true", help="only check the form, no Claude")
    p.add_argument("--replace", action="store_true", help="build an existing source again")
    p.add_argument("--template", action="store_true", help="write the empty form again")
    p.set_defaults(func=cmd_register)

    p = sub.add_parser("prompt", help="show the SLM brief for a broken source")
    p.add_argument("source")
    p.add_argument("--fetcher", choices=available_names())
    p.set_defaults(func=cmd_prompt)

    # A website's own characters must not crash a Windows console.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
