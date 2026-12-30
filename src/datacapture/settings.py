"""Process-wide settings. Read from the environment, never from a config file,
so secrets stay out of version control."""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "configs"
SOURCE_DIR = CONFIG_DIR / "sources"
SYNONYM_DIR = CONFIG_DIR / "synonyms"
DATA_DIR = ROOT / "data"
OUTPUT_DIR = DATA_DIR / "output"
RAW_DIR = DATA_DIR / "raw"
QUARANTINE_DIR = DATA_DIR / "quarantine"
CONFIG_HISTORY_DIR = DATA_DIR / "config_history"
LAST_GOOD_DIR = DATA_DIR / "last_good"
MEMORY_DIR = DATA_DIR / "memory"
MODEL_DIR = ROOT / "models"
REGISTER_DIR = ROOT / "register"
DRAFT_DIR = DATA_DIR / "drafts"
FIXLOG_PATH = DATA_DIR / "fix_log.jsonl"
LOG_DIR = ROOT / "logs"

ZYTE_ENDPOINT = "https://api.zyte.com/v1/extract"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")


def load_env(path: Path | None = None) -> None:
    """Minimal .env reader -- avoids a dependency for four variables."""
    env_file = path or (ROOT / ".env")
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def bootstrap_tls() -> None:
    """Corporate TLS interception (Zscaler) -- Python ignores the Windows store.

    If a bundle is configured or shipped alongside the project, point every
    TLS-using library at it.
    """
    bundle = os.environ.get("REQUESTS_CA_BUNDLE") or ""
    if not bundle:
        local = ROOT / "corp-ca-bundle.pem"
        bundle = str(local) if local.exists() else ""
    if bundle and Path(bundle).exists():
        for var in ("REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "CURL_CA_BUNDLE"):
            os.environ.setdefault(var, bundle)


def zyte_api_key() -> str:
    return os.environ.get("ZYTE_API_KEY", "").strip()


def default_fetcher() -> str:
    return os.environ.get("FETCHER", "direct").strip().lower()


# --- LLM healing. Everything about the model lives in .env, nothing in code. ---

def _number(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def llm_api_key() -> str:
    return os.environ.get("ANTHROPIC_API_KEY", "").strip()


def llm_enabled() -> bool:
    """On only when switched on AND a key exists, so a half-filled .env leaves
    the engine exactly as it was: deterministic repair, then hold."""
    wanted = os.environ.get("LLM_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    return wanted and bool(llm_api_key())


def llm_model() -> str:
    return os.environ.get("LLM_MODEL", "").strip() or "claude-opus-5-6"


def llm_effort() -> str:
    return os.environ.get("LLM_EFFORT", "").strip().lower() or "medium"


def llm_refusal_fallback() -> bool:
    """Let the API retry a declined request on another model. Set
    LLM_REFUSAL_FALLBACK=off for a model that does not support it (Haiku)."""
    return os.environ.get("LLM_REFUSAL_FALLBACK", "").strip().lower() not in {"off", "false", "0", "no"}


def llm_max_tokens() -> int:
    return int(_number("LLM_MAX_TOKENS", 16000))


def llm_timeout() -> float:
    return _number("LLM_TIMEOUT", 180)


def llm_max_attempts() -> int:
    return max(1, int(_number("LLM_MAX_ATTEMPTS", 2)))


def llm_max_calls_per_day() -> int:
    """Per source. A feed that stays broken must not buy a call on every run."""
    return int(_number("LLM_MAX_CALLS_PER_DAY", 6))


def llm_max_evidence_chars() -> int:
    return int(_number("LLM_MAX_EVIDENCE_CHARS", 60000))


def llm_pick_min_confidence() -> float:
    """How sure Claude must be about DATA: which row is ours, is this still the
    same table, is this what the form asked for. Below it the data is held."""
    return _number("LLM_PICK_MIN_CONFIDENCE", 0.95)


def llm_agent_max_steps() -> int:
    """Tool calls one agent may make before it has to answer."""
    return max(1, int(_number("LLM_AGENT_MAX_STEPS", 12)))


def max_yaml_changes() -> int:
    """Changes the engine may make to one YAML in 30 days. One more, and the source is
    switched off. 0 = no limit. See store/change_guard.py."""
    return int(_number("MAX_YAML_CHANGES", 10))


def register_max_steps() -> int:
    return max(1, int(_number("REGISTER_MAX_STEPS", 40)))


def register_max_calls_per_day() -> int:
    return int(_number("REGISTER_MAX_CALLS_PER_DAY", 12))


@contextmanager
def without_llm() -> Iterator[None]:
    """Everything inside runs as if there were no key."""
    before = os.environ.get("LLM_ENABLED")
    os.environ["LLM_ENABLED"] = "false"
    try:
        yield
    finally:
        if before is None:
            os.environ.pop("LLM_ENABLED")
        else:
            os.environ["LLM_ENABLED"] = before


def semantic_enabled() -> bool:
    return os.environ.get("SEMANTIC_SEARCH", "").strip().lower() not in {"off", "false", "0", "no"}


def semantic_model() -> str:
    return (os.environ.get("SEMANTIC_MODEL", "").strip()
            or "sentence-transformers/all-MiniLM-L6-v2")


def ensure_dirs() -> None:
    for d in (OUTPUT_DIR, RAW_DIR, QUARANTINE_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)


def auto_apply() -> bool:
    """Apply a verified repair to the YAML with no human in the loop.

    OFF by default, and that default is a judgement, not an oversight. Every
    guard that makes auto-apply survivable lives in the repairer: a proposal is
    tested against every row, a tie between candidates is refused outright, and
    a locator already serving another field is never taken. Auto-apply removes
    the LAST check, so turn it on per source once you trust that source's
    history in data/fix_log.jsonl -- not across the board on day one.
    """
    return os.environ.get("DC_AUTO_APPLY", "").strip().lower() in {"1", "true", "yes"}


def auto_apply_min_confidence() -> float:
    try:
        return float(os.environ.get("DC_AUTO_APPLY_MIN_CONFIDENCE", "0.95"))
    except ValueError:
        return 0.95
