"""Parsing produces rows that all look the same to the rest of the engine.

A JSON object, a spreadsheet row and an HTML table row have nothing in common
physically, but the engine only ever needs two things from each:

    get(locator)            -> the value at this locator, or None
    available_locators()    -> what locators this row actually offers

That second method is what makes automatic re-mapping possible without any
source-specific code: when a locator stops resolving, the repairer asks the row
what it *does* have and matches against the field's synonyms and pattern.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


class ParseError(ValueError):
    pass


@runtime_checkable
class RawRow(Protocol):
    def get(self, locator: str) -> Any | None: ...
    def available_locators(self) -> list[str]: ...


def normalise_key(text: str) -> str:
    """Header names drift in case, spacing and punctuation far more often than
    in substance. Comparing on this form absorbs that noise."""
    cleaned = []
    for char in str(text).strip().lower():
        cleaned.append(char if char.isalnum() else " ")
    return " ".join("".join(cleaned).split())


@dataclass(frozen=True)
class Place:
    """Where on a page a row stood: the heading above it, and which table."""
    heading: str = ""
    table: int = 0
    header: bool = False        # nothing but <th>: column names, not a figure
    title: str = ""             # table: the title row above it, inside the table
    order: int = 0              # how far down the page
    sentence: str = ""          # figure in running text: the sentence it is in,
    around: tuple[str, ...] = ()    # up to 2 sentences before and 2 after,
    before: int = 0             # so many of `around` stand before it,
    loose: bool = False         # and whether the value may belong to something else
    side: str = ""              # after | before: where the value stands to the name,
    words: int = 0              # with so many words between
    lead: str = ""              # the word before the value: 'to' in 'from 6% to 5%',
    leads: tuple[str, ...] = ()     # and before the other figures of the sentence
    period: str = ""            # the date of the value, see periods.py


class DictRow:
    """Backs JSON objects, spreadsheet rows and delimited rows."""

    def __init__(self, data: dict[str, Any], place: Place = Place()) -> None:
        self._data = data
        self.place = place
        self._index = {normalise_key(k): k for k in data}

    def get(self, locator: str) -> Any | None:
        if locator in self._data:
            return self._data[locator]
        real = self._index.get(normalise_key(locator))
        if real is None and "." in locator:         # price.close in nested JSON
            return self._inside(locator)
        return self._data.get(real) if real is not None else None

    def _inside(self, path: str) -> Any | None:
        value: Any = self._data
        for part in path.split("."):
            if isinstance(value, list) and part.isdigit() and int(part) < len(value):
                value = value[int(part)]
            elif isinstance(value, dict):
                value = value.get(part)
            else:
                return None
        return value

    def with_value(self, name: str, value: Any) -> "DictRow":
        return DictRow({**self._data, name: value}, self.place)

    def available_locators(self) -> list[str]:
        return list(self._data.keys())

    def as_dict(self) -> dict[str, Any]:
        return dict(self._data)

    def __repr__(self) -> str:
        return f"DictRow({list(self._data)[:4]}...)"
