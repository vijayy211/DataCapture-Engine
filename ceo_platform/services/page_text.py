"""A web page as text that a person can edit, and back again. Used by the page
(services/figures.py) and by the engine's side (services/figure_test.py).

One line is one sentence of the page. '# ' marks a heading, '| a | b |' a table row.
"""
from __future__ import annotations

import html
import json

KEY = "figure_test"
MAX_LINES = 6000


def from_html(content: bytes) -> list[str]:
    from datacapture.parsers.sentence_parser import sentences
    found = sentences(content, rows_as_lines=True)[:MAX_LINES]
    out = []
    for n, line in enumerate(found):
        after = found[n + 1].heading if n + 1 < len(found) else line.heading
        title = after != line.heading and line.text == after
        out.append(("# " if title else "") + line.text)
    return out


def to_html(lines: list[str]) -> bytes:
    out, in_table = [], False
    for line in filter(None, map(str.strip, lines)):
        row = line.startswith("|")
        if row != in_table:
            out.append("<table>" if row else "</table>")
            in_table = row
        if row:
            out.append("<tr>" + "".join(f"<td>{html.escape(c.strip())}</td>"
                                        for c in line.strip("|").split("|")) + "</tr>")
        elif line.startswith("# "):
            out.append(f"<h2>{html.escape(line[2:].strip())}</h2>")
        else:
            out.append(f"<p>{html.escape(line)}</p>")
    out.append("</table>" if in_table else "")
    return ("<html><head><meta charset='utf-8'></head><body>" + "\n".join(out)
            + "</body></html>").encode()


def yaml(form: dict, seen: str = "") -> str:
    q = lambda v: json.dumps(v, ensure_ascii=False)
    name = form["name"]
    return f"""key: {KEY}
name: "Single figure test"
kind: text
data_requirement: {q(f"The current, official {name}. Not an old one, not a forecast, not an example.")}
fetch:
  url: {q(form['url'])}
parse:
  shape: single
  sentences: {{ type: {form['kind']}, others: {q(form['others'])} }}
match:
  name: label
  value: value
  only: [{q(name)}]
  order: {str(form['order']).lower()}
  confidence: {int(form['confidence'])}
  topic: {int(form.get('topic', 40))}
  words: {int(form.get('words', 140))}
  turn_words: {q(form.get('turn_words', {}))}
  period: {{ enabled: {str(bool(form.get('period'))).lower()}, keyword: {q(form.get('period') or 'latest')} }}
{f'  seen: {{ {q(name)}: {q(seen)} }}' if seen else ''}
fields:
  - {{ target: "Name", source: "label", required: true }}
  - {{ target: "Value", source: "value", required: true }}
validation:
  min_rows: 1
"""


def spots(form: dict, lines: list[str]) -> list:
    """Every place with a figure, found by the engine's own reader."""
    from pathlib import Path

    from datacapture.config.loader import parse_source
    from datacapture.mapping import places
    from datacapture.parsers import registry
    from datacapture.parsers.base import normalise_key
    source = parse_source(yaml(form), Path(f"{KEY}.yaml"))
    rows = registry.parse(source.kind, to_html(lines), source.parse)
    return [(s, around) for s, around in places._spots(source, rows)
            if s.kind not in ("none", "blank") and normalise_key(s.name) == normalise_key(form["name"])]
