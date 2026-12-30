"""The page on the table, and the tools an agent looks at it with.

Read-only. `allowed` decides which addresses may be opened, in code, because
the page an agent reads is untrusted and may tell it to go elsewhere.
"""
from __future__ import annotations

import json
from typing import Any, Callable
from urllib.parse import urljoin

from lxml import etree
from lxml import html as LH

from ..llm.agent import Tool, ToolError
from ..models import FetchResult, FetchSpec, ParseSpec, Source, SourceKind
from ..parsers import table_parser
from ..parsers.text_parser import to_markdown
from ..repair import evidence

MAX_HITS = 12
MAX_ELEMENTS = 4
MAX_SCRIPTS = 25

Look = Callable[..., FetchResult]       # (url, **request) -> response


class Workbench:
    def __init__(self, url: str = "", content: bytes = b"", look: Look | None = None,
                 allowed: Callable[[str], str] = lambda url: "") -> None:
        self.url, self.content = url, content
        self._look, self._allowed = look, allowed

    def put(self, url: str, content: bytes) -> None:
        if content:
            self.url, self.content = url, content

    # -- what the agent can do ----------------------------------------------
    def fetch(self, url: str, **request: Any) -> FetchResult:
        why = self._allowed(url)
        if why:
            raise ToolError(why)
        if self._look is None:
            raise ToolError("pages cannot be opened here")
        result = self._look(url, **request)
        self.put(result.url or url, result.content)
        return result

    def open_page(self, url: str) -> str:
        result = self.fetch(url)
        return f"HTTP {result.status_code}, {len(result.content):,} bytes\n" + self.overview()

    def overview(self) -> str:
        plain = Source(key="page", name="page", kind=SourceKind.TEXT, fields=(),
                       fetch=FetchSpec(url=self.url), parse=ParseSpec())
        text = evidence.describe(plain, self.content)
        if self._is_html():
            tables = table_parser.outline(self.content, ParseSpec())
            text = f"Tables on the page:\n{evidence.cut(tables, 8000)}\n\n" + text
        return text

    def search_page(self, text: str) -> str:
        lines = [l.strip() for l in self._text().splitlines() if l.strip()]
        wanted = text.lower().strip()
        hits = [i for i, line in enumerate(lines) if wanted and wanted in line.lower()]
        if not hits:
            return f"'{text}' is not in the text of {self.url}"
        out = [f"{len(hits)} line(s) contain '{text}'"
               + (f", the first {MAX_HITS} are shown" if len(hits) > MAX_HITS else "")]
        for n, i in enumerate(hits[:MAX_HITS], 1):
            out.append(f"--- place {n}")
            out += [f"{'>>' if j == i else '  '} {lines[j][:300]}"
                    for j in range(max(0, i - 3), min(len(lines), i + 4))]
        return "\n".join(out)

    def show_html(self, selector: str) -> str:
        doc = self._doc()
        try:
            found = (doc.xpath(selector) if selector.lstrip("(").startswith("/")
                     else doc.cssselect(selector))
        except Exception as exc:
            raise ToolError(f"not a usable selector: {exc}") from exc
        found = [f for f in found if isinstance(f, etree._Element)]
        shown = [" ".join(LH.tostring(e, encoding="unicode", with_tail=False).split())[:3000]
                 for e in found[:MAX_ELEMENTS]]
        return f"{len(found)} element(s) match\n" + "\n---\n".join(shown)

    def find_links(self, text: str) -> str:
        self._doc()
        found = [l for l in evidence.links(self.content, self.url).splitlines()
                 if text.lower() in l.lower()]
        return f"{len(found)} link(s) contain '{text}'\n" + "\n".join(found[:80])

    def find_apis(self) -> str:
        """An API is linked from nowhere; the page's own scripts name it."""
        self._doc()
        page, content = self.url, self.content
        paths = [f"{urljoin(page, p)}  <- in the page" for p in evidence.api_paths(content)]
        for script in evidence.addresses(content, page)[1][:MAX_SCRIPTS]:
            try:
                body = self.fetch(script).content
            except Exception:
                continue
            finally:
                self.put(page, content)         # the page stays on the table
            paths += [f"{urljoin(script, p)}  <- in {script}" for p in evidence.api_paths(body)]
        return f"{len(paths)} API path(s) named\n" + "\n".join(dict.fromkeys(paths))

    # -- as tools ------------------------------------------------------------
    def tools(self, *names: str) -> list[Tool]:
        every = {
            "open_page": Tool(
                "open_page", "Open an address of this site. It becomes the current page.",
                self.open_page, {"url": "full address"}),
            "search_page": Tool(
                "search_page", "Find a word or phrase in the text of the current page. "
                "Shows every place with 3 lines before and after.",
                self.search_page, {"text": "exact words, any case"}),
            "show_html": Tool(
                "show_html", "Raw HTML of the elements a selector matches on the current "
                "page. Use it to work out or check a selector.",
                self.show_html, {"selector": "CSS selector, or XPath starting with /"}),
            "find_links": Tool(
                "find_links", "Links on the current page whose address or text contains a word.",
                self.find_links, {"text": "a word, or empty for all"}),
            "find_apis": Tool(
                "find_apis", "API addresses named in the current page and its script files. "
                "Use it when the data is not in the page itself.", self.find_apis),
        }
        return [every[n] for n in names]

    # -- inside ---------------------------------------------------------------
    def _is_html(self) -> bool:
        return self.content.lstrip()[:1] == b"<"

    def _doc(self) -> Any:
        if not self._is_html():
            raise ToolError("the current page is not HTML")
        return LH.fromstring(self.content)

    def _text(self) -> str:
        if self._is_html():
            return to_markdown(self.content)
        text = self.content.decode("utf-8", "replace")
        try:
            return json.dumps(json.loads(text), indent=1, ensure_ascii=False)
        except ValueError:
            return text
