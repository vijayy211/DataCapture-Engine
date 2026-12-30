"""How close in MEANING are two names? A small model on this machine: no API,
no cost, nothing leaves the computer. A page has a few hundred names, so they
are compared in memory; a vector database would have nothing to do.

It only SUGGESTS candidates for a renamed row. It cannot choose: to a model
like this 'Repo Rate' and 'Reverse Repo Rate' are nearly the same thing.

Optional. Install with `run.bat install-semantic`. Without it names are
compared by their letters, and everything else works the same.
"""
from __future__ import annotations

from difflib import SequenceMatcher
from functools import lru_cache
from typing import Any

from .. import settings


@lru_cache(maxsize=1)
def _model() -> Any:
    by_hand = settings.MODEL_DIR / settings.semantic_model().split("/")[-1]
    if not settings.semantic_enabled() or not any(settings.MODEL_DIR.glob("*/*")):
        return None
    # Local only: a run must never stop to download a model.
    where = ({"specific_model_path": str(by_hand)} if (by_hand / "model.onnx").exists()
             else {"cache_dir": str(settings.MODEL_DIR), "local_files_only": True})
    try:
        from fastembed import TextEmbedding
        return TextEmbedding(settings.semantic_model(), **where)
    except Exception:
        return None


def available() -> bool:
    return _model() is not None


def by_letters(name: str, others: list[str]) -> list[float]:
    return [SequenceMatcher(None, name.lower(), o.lower()).ratio() for o in others]


def closest(name: str, others: list[str]) -> list[float]:
    """For suggesting renames: letters or meaning, whichever is higher. The model
    does not know finance names, so it may add a suggestion but never remove one."""
    return [max(pair) for pair in zip(by_letters(name, others), similarity(name, others))]


def similarity(name: str, others: list[str]) -> list[float]:
    """0..1 for each of `others`."""
    model = _model()
    if model is None:
        return by_letters(name, others)
    first, *rest = list(model.embed([name, *others]))
    size = float((first @ first) ** 0.5)
    return [float(first @ v) / (size * float((v @ v) ** 0.5)) for v in rest]
