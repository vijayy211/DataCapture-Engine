"""The engine's result in the words of a business reader."""
from __future__ import annotations

from .engine import Report

BLOCKS = {"FIELD_MISSING", "FIELD_MISSING_REQUIRED", "ROW_COUNT_LOW", "REQUIRED_NULL",
          "NULL_RATIO_HIGH"}

# code -> (what happened, what a person should look at). First match wins.
CAUSES: list[tuple[str, str, str]] = [
    ("NOT_THE_SAME_DATA", "The data reads well, but these are other records than the ones we know.",
     "Compare the records with the last published list."),
    ("REPAIR_NEEDS_REVIEW", "There is a possible repair, but it is not certain enough to apply.",
     "Compare the options below and choose one."),
    ("TABLE_NOT_FOUND", "The table we need is not on the page. A table with the same columns stands "
     "under another heading.", "Check whether the publisher replaced the table."),
    ("MATCH_UNSURE", "The name is there, but the text around it does not read like the current "
     "figure.", "Check the page: is this figure still valid today?"),
    ("FIELD_MISSING_REQUIRED", "Columns that we must have were not found.",
     "Look at the new names on the website or in the API."),
    ("ROW_COUNT_LOW", "Far fewer records than expected.", "Check whether the website or API sends everything, or only a first page."),
    ("REQUIRED_NULL", "Mandatory values are empty or cannot be read.",
     "Ask the publisher to correct the data."),
    ("NULL_RATIO_HIGH", "Too many empty values in one column.", "Look at the website or API answer."),
]


def cause(report: Report) -> tuple[str, str]:
    """(root cause, next step) of a run that needs a person."""
    first = next((m for c, _, m in report.issues if c == "FETCH_FAILED"), "")
    if "503" in first:
        return ("The website does not answer. The address and the settings are fine.",
                "Wait and run again. Do not change the settings.")
    if "could not be reached" in first or "HTTP 429" in first or "HTTP 403" in first:
        return ("The website does not answer us at the moment, or limits our requests.",
                "Wait and run again. Do not change the settings.")
    if "404" in first:
        return ("The address no longer exists, and the site has no similar link that we may use.",
                "Find the new address, or confirm a new website by hand.")
    if "not JSON" in first:
        return ("The API sent a web page in place of data. The address and the settings are fine.",
                "Wait and run again. Do not change the settings.")
    if report.outcome == "held_for_approval":
        return ("The repair passed every test. The policy asks for a signature first.",
                "Check the change and approve it.")
    reasons = [w.get("reason", "") for r in report.repairs
               for w in (r.get("evidence") or {}).values()]
    doubt = next((r for r in reasons if "both fit" in r), "")
    lost = sum(c.startswith("FIELD_MISSING") for c, _, _ in report.issues)
    if lost >= 5 or any("has the columns of this source" in m for _, _, m in report.issues):
        return ("Too few of our columns were found, so nothing on the page is surely our table.",
                "Look at the new column names, then test the prepared option.")
    if doubt:
        return f"{doubt}. The engine does not choose between them.", (
            "Compare the options below and choose one.")
    for code, what, todo in CAUSES:
        if code in report.codes:
            return what, todo
    return "The result did not pass the checks.", "Look at the messages of the engine."


def headline(report: Report) -> tuple[str, str]:
    """(tone, sentence) for the result banner."""
    n = len(report.rows)
    if report.outcome == "published":
        if report.repairs:
            return "good", f"Repaired and published: {n} record{'s' * (n != 1)}, no person needed"
        return "good", f"Published: {n} record{'s' * (n != 1)}, no repair needed"
    if report.outcome == "held_for_approval":
        return "warn", f"Published: {n} record{'s' * (n != 1)}. The new setting waits for a signature"
    if report.outcome == "held_for_ops":
        return "bad", "Held back: nothing was published, a person decides"
    return "bad", "No usable data today: nothing was published, nothing was changed"


def confidence(report: Report) -> float | None:
    """How sure the assistant was of the repair it proposed."""
    values = [v for r in report.repairs for v in (r.get("confidence") or {}).values()]
    return min(values) if values else None


def checks(report: Report) -> list[tuple[str, str, str]]:
    """(check, state, detail), state is ok | warn | bad | skip."""
    codes, by = report.codes, {c: m for c, _, m in report.issues}
    loaded = "FETCH_FAILED" not in codes
    if not loaded:
        why = cause(report)[0]
        return [("Website or API answers", "bad", why)] + [
            (name, "skip", "Not reached") for name in
            ("All mandatory columns found", "Values filled and readable",
             "Number of records", "Same data as last time")]
    columns = codes & {"FIELD_MISSING", "FIELD_MISSING_REQUIRED", "TABLE_NOT_FOUND"}
    empty = codes & {"REQUIRED_NULL", "NULL_RATIO_HIGH"}
    other = codes & {"NOT_THE_SAME_DATA", "MATCH_UNSURE", "REPAIR_NEEDS_REVIEW"}
    skip = bool(columns)
    return [
        ("Website or API answers", "ok", "Opened and read"),
        ("All mandatory columns found", "bad" if columns else "ok",
         cause(report)[0] if columns else "Every column has its place"),
        ("Values filled and readable", "skip" if skip else "bad" if empty else "ok",
         "Not reached" if skip else by[next(iter(empty))] if empty else "No gaps"),
        ("Number of records", "skip" if skip else "bad" if "ROW_COUNT_LOW" in codes else "ok",
         "Not reached" if skip else f"{len(report.rows)} record{'s' * (len(report.rows) != 1)}"),
        ("Same data as last time", "skip" if skip else "bad" if other else "ok",
         "Not reached" if skip else cause(report)[0] if other else "The records are the known ones"),
    ]
