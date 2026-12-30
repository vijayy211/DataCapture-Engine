"""Parser selection, keyed by the source's declared kind."""
from __future__ import annotations

from ..models import ParseSpec, SourceKind
from . import (delimited_parser, excel_parser, html_parser, json_parser,
               text_parser)
from .base import RawRow

_PARSERS = {
    SourceKind.JSON_API: json_parser.parse,
    SourceKind.HTML: html_parser.parse,
    SourceKind.EXCEL: excel_parser.parse,
    SourceKind.DELIMITED: delimited_parser.parse,
    SourceKind.TEXT: text_parser.parse,
}


def parse(kind: SourceKind, content: bytes, spec: ParseSpec) -> list[RawRow]:
    try:
        parser = _PARSERS[kind]
    except KeyError:
        raise ValueError(f"no parser registered for kind '{kind}'")
    return parser(content, spec)
