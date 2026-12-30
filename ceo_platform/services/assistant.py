"""The offline stand-in for the AI agents.

In production the engine asks Claude. A demo must run without a key, without
internet and give the same answer twice, so here fixed rules answer the same
questions in the same format. The engine does not know the difference: it tests
every answer and applies the same 95% limit.

What this file is NOT: a measure of how good Claude is. It knows a small list of
finance words and nothing else.
"""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from lxml import html as LH

from datacapture.agents.reviewer import Verdict
from datacapture.models import FieldSpec
from datacapture.parsers.base import normalise_key
from datacapture.repair import pick_row
from datacapture.repair.slm_repair import SlmRepairer, _offered

SURE, UNSURE = 0.97, 0.60
CLEAR_LEAD = 0.15           # how far the best must be ahead of the second

# meaning -> wordings seen on Indian fund and market pages
MEANINGS = {
    "nav": ("net asset value", "nav", "nav value", "price per unit", "unit price",
            "nav per unit", "value per unit"),
    "scheme": ("scheme name", "fund name", "name of the scheme", "name of scheme",
               "scheme", "fund", "scheme title"),
    "date": ("nav date", "date", "as on", "as on date", "valuation date", "as of date"),
    "code": ("scheme code", "amfi code", "code", "scheme id"),
    "isin": ("isin", "isin code", "isin number"),
    "aum": ("aum", "assets under management", "net assets", "aum rs cr", "average aum",
            "net assets rs cr", "aum crore"),
    "ter": ("ter", "expense ratio", "total expense ratio", "ber", "base expense ratio"),
    "issuer": ("name of the instrument", "instrument", "security name", "issuer",
               "name of instrument", "company name", "security"),
    "quantity": ("quantity", "qty", "number of units", "units held"),
    "value": ("market value", "market value rs lakhs", "value rs lakhs", "fair value",
              "market fair value"),
    "weight": ("to net assets", "weight", "weightage", "percent to nav", "to nav",
               "percentage to net assets", "percent net assets"),
    "index": ("index name", "index", "benchmark", "benchmark name"),
    "close": ("closing value", "close", "closing index value", "index value"),
}
NOISE = {"rs", "inr", "in", "the", "of", "per", "cr", "crore", "crores", "lakhs", "lakh", "a"}
NOT_CURRENT = {"forecast", "indicative", "projected", "projection", "expected", "expects",
               "archive", "previous", "earlier", "history", "last", "was", "year", "estimate",
               "looking", "back", "analysts", "may", "could", "sample", "illustration"}


def _words(text: str) -> set[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return {w for w in normalise_key(text).split() if w not in NOISE}


def _alike(a: str, b: str) -> float:
    one, two = _words(a), _words(b)
    return len(one & two) / len(one | two) if one and two else 0.0


def meaning_of(*names: str) -> str:
    """Which known meaning do these names have? '' when none."""
    best = max(((_alike(n, w), m) for m, known in MEANINGS.items() for w in known
                for n in names if n), default=(0.0, ""))
    return best[1] if best[0] >= 0.5 else ""


def closeness(spec: FieldSpec, header: str) -> float:
    """0..1: could this header be our column?"""
    ours = [spec.target.replace("_", " "), spec.source, *spec.synonyms]
    direct = max(_alike(header, name) for name in ours)
    meaning = meaning_of(*ours)
    known = max((_alike(header, w) for w in MEANINGS.get(meaning, ())), default=0.0)
    return max(direct, known)


def rank(spec: FieldSpec, headers: list[str]) -> list[tuple[float, str]]:
    return sorted(((round(closeness(spec, h), 2), h) for h in headers),
                  key=lambda pair: -pair[0])


class Assistant:
    """Answers `ask_json`, like llm.client.ClaudeClient."""
    model = "offline stand-in"

    def __init__(self) -> None:
        self.asked: list[str] = []

    # -- a broken settings file ----------------------------------------------
    def ask_json(self, source_key: str, system: str, prompt: str,
                 schema: dict[str, Any]) -> dict[str, Any]:
        self.asked.append("Find the change that makes the settings work again")
        failed = prompt.partition("Earlier proposals that did NOT work")[2]
        problem = prompt.partition("What went wrong:")[2].partition("<evidence>")[0]
        evidence = prompt.partition("<evidence>")[2].partition("</evidence>")[0]
        if "NOT_THE_SAME_DATA" in problem:
            return _nothing("The settings still work. The page shows other data, and no table "
                            "with the data we had was found.")
        old = _setting(prompt, "url")
        if "link_selector" in prompt.partition("</config>")[0]:
            return self._link(prompt, evidence, failed)
        if "HTTP 404" in problem:
            return self._address(old, evidence, failed)
        if evidence.lstrip().startswith("Workbook"):
            return self._workbook(prompt, evidence)
        return _nothing("No change of the settings would solve this.")

    def _address(self, old: str, evidence: str, failed: str) -> dict[str, Any]:
        found = [c for c in ranked_links(old, evidence) if c["url"] not in failed]
        if not found or found[0]["likeness"] < 0.4:
            return _nothing("The address is gone and no page of this site links to a "
                            "similar file.")
        best = found[0]
        lead = best["likeness"] - (found[1]["likeness"] if len(found) > 1 else 0.0)
        sure = lead >= CLEAR_LEAD
        why = (f"the site links to it as '{best['text']}'" if sure else
               f"'{best['text']}' and '{found[1]['text']}' both fit")
        return _edit("fetch.url", best["url"], SURE if sure else UNSURE, why)

    def _link(self, prompt: str, evidence: str, failed: str) -> dict[str, Any]:
        """The file link moved to another part of the page: describe where it is now."""
        markup = evidence.partition("HTML, scripts and styling removed:")[2].strip()
        if not markup:
            return _nothing("The page has no content to look at.")
        want = re.compile(_setting(prompt, "match") or r"\.xlsx?$", re.I)
        links = [a for a in LH.fromstring(markup).cssselect("a[href]")
                 if want.search(a.get("href"))]
        if not links:
            return _nothing("The page no longer links to a file of this type.")
        parent = next((p for p in links[0].iterancestors() if p.get("id") or p.get("class")),
                      None)
        place = ("" if parent is None else f"#{parent.get('id')} " if parent.get("id")
                 else f"{parent.tag}.{parent.get('class').split()[0]} ")
        own = f".{links[0].get('class').split()[0]}" if links[0].get("class") else ""
        text = " ".join(links[0].text_content().split())
        return _edit("fetch.download.link_selector", f"{place}a{own}", SURE,
                     f"the file link now stands there, with the text '{text}'")

    def _workbook(self, prompt: str, evidence: str) -> dict[str, Any]:
        """Is the header further down, or are the columns called otherwise?"""
        rows = [json.loads(r) for r in re.findall(r"^row \d+: (\[.*\])$", evidence, re.M)]
        names = re.findall(r'source: "([^"]+)"', prompt.partition("</config>")[0])
        specs = [FieldSpec(target=n, source=n) for n in names]
        targets = re.findall(r'target: "([^"]+)"', prompt.partition("</config>")[0])

        def fits(row: list[Any]) -> int:
            heads = [str(c) for c in row if c not in (None, "")]
            return sum(any(closeness(s, h) >= 0.99 for h in heads) for s in specs)
        best = max(range(len(rows)), key=lambda i: fits(rows[i]), default=0)
        if rows and best and fits(rows[best]) >= max(2, len(specs) // 2):
            return _edit("parse.header_row", str(best), SURE,
                         f"the column names now stand in row {best + 1}; the rows above "
                         "are a title")
        edits = []
        heads = [str(c) for c in (rows[0] if rows else []) if c]
        used = {h for h in heads if any(normalise_key(h) == normalise_key(n) for n in names)}
        for target, spec in zip(targets, specs):
            if any(normalise_key(spec.source) == normalise_key(h) for h in heads):
                continue
            answer = choose(FieldSpec(target=target, source=spec.source),
                            [h for h in heads if h not in used])
            if answer:
                used.add(answer[0])
                edits.append({"path": f"fields[{target}].source", "value": answer[0],
                              "confidence": answer[1], "reason": answer[2]})
        return ({"diagnosis": "Columns were renamed", "edits": edits} if edits
                else _nothing("None of the column names looks like ours."))

    # -- which of several places is ours -------------------------------------
    def pick(self, source: Any, doubts: list[Any]) -> list[Any]:
        self.asked.append("Which of these places holds our figure?")
        answers = []
        for number, doubt in enumerate(doubts, 1):
            current = [i for i, o in enumerate(doubt.options, 1) if not _dated(o)]
            if len(current) == 1:
                option = doubt.options[current[0] - 1]
                answers.append({"question": number, "option": current[0],
                                "value": option.value, "confidence": SURE,
                                "reason": f"the only current figure, under '{option.heading}'"})
            else:
                answers.append({"question": number, "option": 1,
                                "value": doubt.options[0].value, "confidence": UNSURE,
                                "reason": ("no place reads like the current official figure"
                                           if not current else "several places could be ours")})
        reply = {"answers": answers}
        return pick_row.ask(source, doubts, _Fixed(reply))

    # -- is this still our data ----------------------------------------------
    def judge(self, source: Any, content: bytes, rows: list[dict], last: Any, now: Any,
              doubts: list[str]) -> Verdict:
        self.asked.append("The result looks different. Is it still the same data?")
        found = sorted(NOT_CURRENT & _words(now.heading or ""))
        if found:
            return Verdict(False, f"the heading '{now.heading}' says this is not the "
                                  "current official data")
        if any("known" in d and "values" in d for d in doubts):
            return Verdict(False, "the records are not the ones we know, so this is "
                                  "another list")
        return Verdict(True, "the same records, only worded in another way")


class ColumnMatcher(SlmRepairer):
    """The engine's column matcher, asking the stand-in in place of Claude. All its
    checks stay: the column must exist, be free, and hold values of the right type."""

    def __init__(self, helper: Assistant) -> None:
        super().__init__(client=helper)

    def _ask_model(self, ctx: Any) -> list[dict[str, Any]]:
        self._client.asked.append("Which column is this now?")
        healthy = {loc for t, loc in ctx.mapping.resolved.items() if t not in ctx.broken_targets}
        free = [h for h in _offered(ctx) if h not in healthy]
        out = []
        for target in ctx.broken_targets:
            answer = choose(ctx.source.field_by_target(target), free)
            if answer:
                out.append({"column": target, "locator": answer[0],
                            "confidence": answer[1], "reason": answer[2]})
        return out


class _Fixed:
    def __init__(self, reply: dict[str, Any]) -> None:
        self.reply = reply

    def ask_json(self, *_: Any) -> dict[str, Any]:
        return self.reply


def choose(spec: FieldSpec, headers: list[str]) -> tuple[str, float, str] | None:
    """(header, how sure, why), or None when nothing fits."""
    ranked = rank(spec, headers)
    if not ranked or ranked[0][0] < 0.3:
        return None
    (best, header), second = ranked[0], ranked[1] if len(ranked) > 1 else (0.0, "")
    if second[0] >= 0.3 and best - second[0] < CLEAR_LEAD:
        return header, UNSURE, f"'{header}' and '{second[1]}' both fit"
    if best < 0.5:
        return header, UNSURE, f"'{header}' is only partly alike"
    return header, SURE, f"'{header}' means the same"


def ranked_links(old: str, evidence: str) -> list[dict[str, Any]]:
    """Files the site links to, the most similar to the old address first."""
    was = _words(re.sub(r"[-_/.%]+", " ", urlparse(old).path)) - {"download", "downloads"}
    out: dict[str, dict[str, Any]] = {}
    for url, text in re.findall(r"^(https?://\S+)  <- (.*)$", evidence, re.M):
        if not re.search(r"\.(xlsx?|csv)$", url, re.I) or url == old or url in out:
            continue
        now = _words(re.sub(r"[-_/.%]+", " ", urlparse(url).path) + " " + text)
        shared = len(was & now) / len(was) if was else 0.0
        extra = len(now - was) / len(now) if now else 0.0
        out[url] = {"url": url, "text": text, "likeness": round(shared * (1 - extra / 4), 2)}
    return sorted(out.values(), key=lambda c: -c["likeness"])


def _dated(option: Any) -> bool:
    return bool(NOT_CURRENT & _words(f"{option.heading} {option.sentence}"))


def _setting(prompt: str, name: str) -> str:
    found = re.search(rf"^\s*{name}:\s*[\"']?([^\"'\n#]+)", prompt, re.M)
    return found.group(1).strip().replace("\\\\", "\\") if found else ""


def _edit(path: str, value: str, confidence: float, reason: str) -> dict[str, Any]:
    return {"diagnosis": reason[:1].upper() + reason[1:],
            "edits": [{"path": path, "value": value, "confidence": confidence,
                       "reason": reason}]}


def _nothing(why: str) -> dict[str, Any]:
    return {"diagnosis": why, "edits": []}
