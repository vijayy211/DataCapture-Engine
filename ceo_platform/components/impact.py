"""Problem and value, the same block on every demo page."""
from . import ui


def problem(what: str, how: str) -> None:
    ui.cards([("The problem", what), ("What the engine does", how)], 2)


def value(good: str, limit: str) -> None:
    ui.section("Business impact")
    ui.cards([("What it is worth", good), ("When it cannot solve it", limit)], 2)
