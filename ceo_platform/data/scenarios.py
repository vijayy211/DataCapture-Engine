"""Every demo as data: the website or API before, the same after, and what a person may
decide when the engine stops. The pages in views/ only draw this.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from data import demo_data as d
from services.engine import Site


@dataclass(frozen=True)
class Option:
    """One thing a person can decide. `edits` go into the settings file; `site` is
    what the publisher does instead, such as putting the right table back."""
    label: str
    note: str
    edits: dict[str, Any] = field(default_factory=dict)
    site: Site | None = None


@dataclass(frozen=True)
class Scenario:
    key: str
    use_case: str
    title: str
    change: str                 # what happens on the website, one sentence
    source: str                 # key of the settings file
    yaml: str
    before: Site
    after: Site
    ends: str                   # auto | person | stop: what this scenario shows
    options: tuple[Option, ...] = ()
    columns: tuple[str, ...] = ()       # shown in the result
    yaml_after: str = ""                # live demos: our settings, made outdated

    @property
    def live(self) -> bool:
        return bool(self.yaml_after)


_PORTFOLIO_COLUMNS = ("ISIN", "Instrument", "Market_Value", "Weight")
_NAV_COLUMNS = ("Scheme_Code", "Scheme_Name", "NAV_Date", "NAV", "AUM_Cr")


# --- the address changed --------------------------------------------------------

def _holdings(heading: str, rows: list[list[Any]]) -> bytes:
    return d.page("Portfolio", f"<h2>{heading}</h2>{d.html_table(d.PORTFOLIO_HEADER, rows)}")


def _portfolio(moved: dict[str, bytes | int], links: str) -> Site:
    return Site({d.PORTFOLIO_URL: 404, **moved,
                 f"{d.AMC}/": d.page("Home", "<h2>Welcome</h2>"),
                 f"{d.AMC}/disclosures": d.page("Disclosures", links)})


_equity = _holdings("Monthly portfolio - equity", d.EQUITY)
_portfolio_before = Site({
    d.PORTFOLIO_URL: _equity,
    f"{d.AMC}/disclosures": d.page("Disclosures", "<h2>Statutory disclosures</h2><p>"
                                   "<a href='/monthly-portfolio-equity'>Monthly portfolio - "
                                   "equity</a></p>")})
_NEW = f"{d.AMC}/investor-corner/2026/monthly-portfolio-equity-schemes"
_ONE = f"{d.AMC}/library/portfolio-monthly-part-1"
_TWO = f"{d.AMC}/library/portfolio-monthly-part-2"
_ELSEWHERE = "https://pages.cloud-share.example/monthly-portfolio-equity"

_VIEWER = f"{d.AMC}/portfolio-viewer"
_API_NEW = f"{d.AMC}/api/v2/holdings/equity-portfolio"


def _viewer(path: str) -> bytes:
    """The page that people use. Its script calls the API."""
    return d.page("Portfolio viewer", "<h2>Portfolio viewer</h2><p>Choose a scheme to see its "
                  "holdings.</p><p class='box'>This page loads its figures from the API of the "
                  f"website.</p><script>const api = '{path}';</script>")


_portfolio_api = d.api(d.PORTFOLIO_KEYS, d.EQUITY)

URL = (
    Scenario(
        "url_moved", "URL Auto-Fix", "The page moved to a new address",
        "The fund house reorganised its website. The monthly portfolio page has a new "
        "address, and the old one answers 'page not found'.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        _portfolio({_NEW: _equity,
                    f"{d.AMC}/investor-corner/2026/debt-portfolio":
                        _holdings("Monthly portfolio - debt", d.DEBT)},
                   "<h2>Investor corner</h2><p><a href='/investor-corner/2026/monthly-"
                   "portfolio-equity-schemes'>Monthly portfolio - equity schemes</a></p><p>"
                   "<a href='/investor-corner/2026/debt-portfolio'>Debt portfolio</a></p>"),
        "auto", columns=_PORTFOLIO_COLUMNS),
    Scenario(
        "url_api", "URL Auto-Fix", "The API has a new version and address",
        "The website now uses version 2 of its API, under another address. The old address "
        "answers 'not found'. No page links to an API, only a script on the page calls it.",
        "portfolio_api", d.PORTFOLIO_API_YAML,
        Site({d.PORTFOLIO_API_URL: _portfolio_api, _VIEWER: _viewer("/api/v1/portfolio/equity")}),
        Site({d.PORTFOLIO_API_URL: 404, _API_NEW: _portfolio_api,
              _VIEWER: _viewer("/api/v2/holdings/equity-portfolio")}),
        "auto", columns=_PORTFOLIO_COLUMNS),
    Scenario(
        "url_two", "URL Auto-Fix", "Two new pages, both possible",
        "The old page is gone. The site now offers 'part 1' and 'part 2', with the same "
        "columns. One holds equity, the other debt.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        _portfolio({_ONE: _holdings("Monthly portfolio", d.DEBT),
                    _TWO: _holdings("Monthly portfolio", d.EQUITY)},
                   "<h2>Library</h2><p><a href='/library/portfolio-monthly-part-1'>"
                   "Monthly portfolio part 1</a></p><p><a href='/library/portfolio-monthly-"
                   "part-2'>Monthly portfolio part 2</a></p>"),
        "person", (
            Option("Use part 2", "It holds the equity instruments we know.",
                   {"fetch.url": _TWO}),
            Option("Use part 1 (the wrong one)", "Try it: the engine checks a person too.",
                   {"fetch.url": _ONE})),
        _PORTFOLIO_COLUMNS),
    Scenario(
        "url_foreign", "URL Auto-Fix", "The new link leads to another website",
        "The page now links to another website that we have never used for this source.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        _portfolio({_ELSEWHERE: _equity},
                   f"<h2>Disclosures</h2><p><a href='{_ELSEWHERE}'>Monthly portfolio - equity"
                   "</a></p>"),
        "stop", (
            Option("Trust this website for this source",
                   "Adds the address by hand. Only a person can do this.",
                   {"fetch.url": _ELSEWHERE}),),
        _PORTFOLIO_COLUMNS),
    Scenario(
        "url_down", "URL Auto-Fix", "The website is down",
        "The address is right, but the server does not answer today.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        Site({d.PORTFOLIO_URL: 503}),
        "stop", (
            Option("Website is back, run again", "Nothing was changed, so nothing must be undone.",
                   site=_portfolio_before),),
        _PORTFOLIO_COLUMNS),
)


# --- the names of the columns changed ---------------------------------------------

def nav_site(header: list[str], rows: list[list[Any]] | None = None,
             heading: str = "Daily NAV of all schemes", top: str = "",
             wrap: tuple[str, str] = ("", "")) -> Site:
    """The NAV web page."""
    table = d.html_table(header, d.NAV_ROWS if rows is None else rows)
    return Site({d.NAV_PAGE_URL: d.page("NAV", f"{top}<h2>{heading}</h2>{wrap[0]}{table}{wrap[1]}")})


def nav_api(keys: list[str], rows: list[list[Any]] | None = None, **more: Any) -> Site:
    """The NAV API."""
    return Site({d.NAV_API_URL: d.api(keys, d.NAV_ROWS if rows is None else rows, **more)})


_page_before = nav_site(d.NAV_HEADER)
_api_before = nav_api(d.NAV_KEYS)

HEADER = (
    Scenario(
        "header_known", "Header Auto-Fix", "Web page: three columns renamed",
        "Scheme Name, NAV Date and NAV Value are now called Fund Name, Date and "
        "Net Asset Value.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        nav_site(["Scheme Code", "Fund Name", "Date", "Net Asset Value", "AUM (Rs. Cr)"]),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "header_api", "Header Auto-Fix", "API: fields with new wording",
        "In the API, navValue became 'pricePerUnit' and aumCr became 'netAssetsCr'. Nobody "
        "prepared the settings for these words.",
        "nav_api", d.NAV_API_YAML, _api_before,
        nav_api(["schemeCode", "schemeName", "navDate", "pricePerUnit", "netAssetsCr"]),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "header_two", "Header Auto-Fix", "One column became two",
        "NAV Value was split into 'NAV Regular Plan' and 'NAV Direct Plan'. Both are NAVs, "
        "only one is ours.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        nav_site(["Scheme Code", "Scheme Name", "NAV Date", "NAV Regular Plan",
                  "NAV Direct Plan", "AUM (Rs. Cr)"],
                 [[*r[:4], round(r[3] * 1.061, 4), r[4]] for r in d.NAV_ROWS]),
        "person", (
            Option("Use NAV Regular Plan", "The values follow on from yesterday's.",
                   {"fields[NAV].source": "NAV Regular Plan"}),
            Option("Use NAV Direct Plan", "A valid column, but another plan. Look at the "
                   "difference before you approve.",
                   {"fields[NAV].source": "NAV Direct Plan"})),
        _NAV_COLUMNS),
)


# --- the page was redesigned --------------------------------------------------------

STRUCTURE = (
    Scenario(
        "page_moved", "Website Change", "Table moved, columns in another order",
        "A redesign: a banner on top, the table lower on the page in a new frame, columns "
        "in another order, one column added.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        nav_site(["NAV Date", "Scheme Name", "Scheme Code", "AUM (Rs. Cr)", "Riskometer",
                  "NAV Value"],
                 [[r[2], r[1], r[0], r[4], "Very High", r[3]] for r in d.NAV_ROWS],
                 top="<div class='box'>New: invest through our mobile app</div>",
                 wrap=("<section><div><div>", "</div></div></section>")),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "heading_new", "Website Change", "The table has a new heading",
        "The engine knows the table by its heading 'Daily NAV'. After the redesign it is "
        "called 'Net Asset Values of our schemes'.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        nav_site(d.NAV_HEADER, heading="Net Asset Values of our schemes"),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "lookalike", "Website Change", "Same table, but it is a forecast",
        "The page looks normal and has the same columns. But this table is now an "
        "indicative forecast. A simple program sees no error at all.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        nav_site(d.NAV_HEADER, [[*r[:3], round(r[3] * 1.12, 4), r[4]] for r in d.NAV_ROWS],
                 "Indicative NAV forecast for next year"),
        "stop", (
            Option("Publisher restored the NAV table, run again",
                   "The right table is back on the page.", site=_page_before),),
        _NAV_COLUMNS),
)


# --- the answer of the API changed ----------------------------------------------------

def _paged(size: int = 4) -> Site:
    """Twelve records in pages of four; without a page number comes the first."""
    pages = [d.NAV_ROWS[i:i + size] for i in range(0, len(d.NAV_ROWS), size)]
    answers = [d.api(d.NAV_KEYS, rows, meta={"page": n, "pages": len(pages)})
               for n, rows in enumerate(pages, 1)]
    return Site({d.NAV_API_URL: answers[0],
                 **{f"{d.NAV_API_URL}?page={n}": a for n, a in enumerate(answers, 1)}})


API = (
    Scenario(
        "api_nested", "API Change", "The records moved deeper into the answer",
        "The list of schemes stood under 'data'. It now stands under 'result', then "
        "'schemes'. The address and the field names are the same.",
        "nav_api", d.NAV_API_YAML, _api_before, nav_api(d.NAV_KEYS, root="result.schemes"),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "api_format", "API Change", "Numbers and dates written in another way",
        "Numbers now come as text with commas, and the date is written 2026-12-24. The "
        "values are the same.",
        "nav_api", d.NAV_API_YAML, _api_before,
        nav_api(d.NAV_KEYS, [[r[0], r[1], "2026-12-24", f"{r[3]:,.4f}", f"{r[4]:,.2f}"]
                             for r in d.NAV_ROWS]),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "api_pages", "API Change", "Only the first page of records arrives",
        "The API now sends its records in pages of four. The answer is valid, but 8 of 12 "
        "schemes are missing.",
        "nav_api", d.NAV_API_YAML, _api_before, _paged(),
        "person", (Option("Read all pages", "Switches on page by page reading for this source.",
                          {"fetch.pagination.enabled": True}),),
        _NAV_COLUMNS),
    Scenario(
        "api_web", "API Change", "A maintenance page in place of data",
        "The API reports success, but sends a web page that says 'under maintenance'.",
        "nav_api", d.NAV_API_YAML, _api_before,
        Site({d.NAV_API_URL: d.page("Maintenance", "<h2>Under maintenance</h2><p>Our data "
                                    "service will be back soon.</p>")}),
        "stop", (Option("The API is back, run again",
                        "Nothing was changed, so nothing must be undone.", site=_api_before),),
        _NAV_COLUMNS),
)

_rates_before = Site({f"{d.RATES}/": d.rates_page("6.00%")})
_RATE_COLUMNS = ("Rate_Name", "Rate_Text")

FIGURE = (
    Scenario(
        "rate_crowd", "Right Figure Check", "The same name three times on the page",
        "The rate was cut to 5.75%. Above it the page now also prints a forecast (6.75%), "
        "and below it an old figure (6.50%).",
        "policy_rates", d.RATE_YAML, _rates_before,
        Site({f"{d.RATES}/": d.rates_page("5.75%", d.FORECAST, extra_end=d.ARCHIVE)}),
        "auto", columns=_RATE_COLUMNS),
    Scenario(
        "rate_old", "Right Figure Check", "Only an old figure is left",
        "Nearly the same sentence, but 'is' became 'was' and 'last year' was added. The "
        "current rate is not on the page.",
        "policy_rates", d.RATE_YAML, _rates_before,
        Site({f"{d.RATES}/": d.rates_page(ours=d.OLD_ONLY)}),
        "stop", (Option("The official statement is back, run again",
                        "The page shows the current rate again.",
                        site=Site({f"{d.RATES}/": d.rates_page("5.75%")})),),
        _RATE_COLUMNS),
)

ALL = {s.key: s for s in (*URL, *HEADER, *STRUCTURE, *API, *FIGURE)}
