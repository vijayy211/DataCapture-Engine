"""Rules every machine-written config value must pass, whoever proposed it.

Used by the healer (small edits) and by registration (a whole new YAML). The
page a model reads is untrusted, so these are checked in code: no page can talk
the engine into fetching from elsewhere or into a regex that hangs.
"""
from __future__ import annotations

import re
import subprocess
import sys
from urllib.parse import urlparse

REGEX_TRIAL_SECONDS = 10
_NESTED_REPEAT = re.compile(r"\([^()]*[*+][^()]*\)[*+{]")
_TWO_PART_ENDINGS = {"co", "com", "gov", "org", "net", "ac", "nic", "res", "edu"}


def host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def site(url_or_host: str) -> str:
    """'api.amfiindia.com' -> 'amfiindia.com', 'www.rbi.org.in' -> 'rbi.org.in'."""
    name = host(url_or_host) if "//" in url_or_host else url_or_host.lower()
    parts = name.split(".")
    if name.replace(".", "").isdigit():
        return name                             # an IP address has no parent
    keep = 3 if len(parts) > 2 and parts[-2] in _TWO_PART_ENDINGS else 2
    return ".".join(parts[-keep:])


def regex_problem(pattern: str, text: str = "") -> str:
    """Why this regex is refused, or ''. `text` is what it would run on."""
    try:
        re.compile(pattern)
    except re.error as exc:
        return f"not a valid regex: {exc}"
    if _NESTED_REPEAT.search(pattern):
        return "nested repetition can hang on a long line"
    if text and _hangs(pattern, text):
        return f"ran for over {REGEX_TRIAL_SECONDS}s on this page"
    return ""


def _hangs(pattern: str, text: str) -> bool:
    """Tried in a child process, because a runaway regex cannot be interrupted
    in this one and would take every source after it down too."""
    code = ("import re,sys\np=re.compile(sys.argv[1],re.I)\n"
            "for l in sys.stdin.buffer.read().decode('utf-8').splitlines(): p.search(l.strip())")
    try:
        subprocess.run([sys.executable, "-I", "-c", code, pattern],
                       input=text.encode("utf-8"), capture_output=True,
                       timeout=REGEX_TRIAL_SECONDS)
        return False
    except subprocess.TimeoutExpired:
        return True
