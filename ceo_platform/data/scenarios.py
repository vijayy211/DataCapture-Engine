"""Every demo as data: the website before, the website after, and what a person may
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
    what the publisher does instead, such as sending a corrected file."""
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


def _portfolio(moved: dict[str, bytes | int], links: str) -> Site:
    return Site({d.PORTFOLIO_URL: 404, **moved,
                 f"{d.AMC}/": d.page("Home", "<h2>Welcome</h2>"),
                 f"{d.AMC}/disclosures": d.page("Disclosures", links)})


_equity = d.xlsx(d.PORTFOLIO_HEADER, d.EQUITY, sheet="Portfolio")
_debt = d.xlsx(d.PORTFOLIO_HEADER, d.DEBT, sheet="Portfolio")
_portfolio_before = Site({
    d.PORTFOLIO_URL: _equity,
    f"{d.AMC}/disclosures": d.page("Disclosures", "<h2>Statutory disclosures</h2><p>"
                                   "<a href='/downloads/monthly-portfolio-equity.xlsx'>"
                                   "Monthly portfolio - equity</a></p>")})
_NEW = f"{d.AMC}/investor-corner/2026/monthly-portfolio-equity-schemes.xlsx"
_ONE = f"{d.AMC}/library/portfolio-monthly-part-1.xlsx"
_TWO = f"{d.AMC}/library/portfolio-monthly-part-2.xlsx"
_ELSEWHERE = "https://files.cloud-share.example/monthly-portfolio-equity.xlsx"
_PORTFOLIO_COLUMNS = ("ISIN", "Instrument", "Market_Value", "Weight")

URL = (
    Scenario(
        "url_moved", "URL Auto-Fix", "The file moved to a new folder",
        "The fund house reorganised its website. The monthly portfolio file has a new "
        "address, and the old one answers 'page not found'.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        _portfolio({_NEW: _equity, f"{d.AMC}/investor-corner/2026/annual-report.xlsx": _debt},
                   "<h2>Investor corner</h2><p><a href='/investor-corner/2026/monthly-"
                   "portfolio-equity-schemes.xlsx'>Monthly portfolio - equity schemes</a></p><p>"
                   "<a href='/investor-corner/2026/annual-report.xlsx'>Annual report tables"
                   "</a></p>"),
        "auto", columns=_PORTFOLIO_COLUMNS),
    Scenario(
        "url_two", "URL Auto-Fix", "Two new files, both possible",
        "The old file is gone. The site now offers 'part 1' and 'part 2', with the same "
        "columns. One holds equity, the other debt.",
        "portfolio", d.PORTFOLIO_YAML, _portfolio_before,
        _portfolio({_ONE: _debt, _TWO: _equity},
                   "<h2>Library</h2><p><a href='/library/portfolio-monthly-part-1.xlsx'>"
                   "Monthly portfolio part 1</a></p><p><a href='/library/portfolio-monthly-"
                   "part-2.xlsx'>Monthly portfolio part 2</a></p>"),
        "person", (
            Option("Use part 2", "It holds the equity instruments we know.",
                   {"fetch.url": _TWO}),
            Option("Use part 1 (the wrong one)", "Try it: the engine checks a person too.",
                   {"fetch.url": _ONE})),
        _PORTFOLIO_COLUMNS),
    Scenario(
        "url_foreign", "URL Auto-Fix", "The new link leads to another website",
        "The page now links to a file-sharing site that we have never used for this source.",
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

_nav_before = Site({d.NAV_URL: d.xlsx(d.NAV_HEADER, d.NAV_ROWS)})
_NAV_COLUMNS = ("Scheme_Code", "Scheme_Name", "NAV_Date", "NAV", "AUM_Cr")


def nav_site(header: list[str], rows: list[list[Any]] | None = None) -> Site:
    return Site({d.NAV_URL: d.xlsx(header, rows if rows is not None else d.NAV_ROWS)})


HEADER = (
    Scenario(
        "header_known", "Header Auto-Fix", "Three columns renamed",
        "Scheme Name, NAV Date and NAV Value are now called Fund Name, Date and "
        "Net Asset Value.",
        "nav", d.nav_yaml(), _nav_before,
        nav_site(["Scheme Code", "Fund Name", "Date", "Net Asset Value", "AUM (Rs. Cr)"]),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "header_new", "Header Auto-Fix", "Wording never seen before",
        "NAV Value became 'Price per Unit' and AUM became 'Net Assets (Rs. Cr)'. Nobody "
        "prepared the settings for these words.",
        "nav", d.nav_yaml(), _nav_before,
        nav_site(["Scheme Code", "Scheme Name", "NAV Date", "Price per Unit",
                  "Net Assets (Rs. Cr)"]),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "header_two", "Header Auto-Fix", "One column became two",
        "NAV Value was split into 'NAV Regular Plan' and 'NAV Direct Plan'. Both are NAVs, "
        "only one is ours.",
        "nav", d.nav_yaml(), _nav_before,
        nav_site(["Scheme Code", "Scheme Name", "NAV Date", "NAV Regular Plan",
                  "NAV Direct Plan", "AUM (Rs. Cr)"],
                 [[*r[:4], round(r[3] * 1.061, 4), r[4]] for r in d.NAV_ROWS]),
        "person", (
            Option("Use NAV Regular Plan", "The values follow on from yesterday's.",
                   {"fields[NAV].source": "NAV Regular Plan"}),
            Option("Use NAV Direct Plan", "A valid column, but another plan. Look at the difference before you approve.",
                   {"fields[NAV].source": "NAV Direct Plan"})),
        _NAV_COLUMNS),
)


def _nav_page(heading: str, header: list[str], rows: list[list[Any]], top: str = "",
              wrap: tuple[str, str] = ("", "")) -> Site:
    return Site({d.NAV_PAGE_URL: d.page("NAV", f"{top}<h2>{heading}</h2>{wrap[0]}"
                                        f"{d.html_table(header, rows)}{wrap[1]}")})


_page_before = _nav_page("Daily NAV of all schemes", d.NAV_HEADER, d.NAV_ROWS)
_FILE = d.xlsx(d.NAV_HEADER, d.NAV_ROWS)


def _files(body: str, address: str) -> Site:
    return Site({f"{d.AMC}/disclosures": d.page("Disclosures", body), address: _FILE})


_files_before = _files(
    "<h2>Monthly AAUM</h2><div class='downloads'><a href='/files/AAUM_Nov_2026.xlsx'>"
    "AAUM November 2026</a></div>", f"{d.AMC}/files/AAUM_Nov_2026.xlsx")

STRUCTURE = (
    Scenario(
        "page_moved", "Change Detection", "Table moved, columns in another order",
        "A redesign: a banner on top, the table lower on the page in a new frame, columns "
        "in another order, one column added.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        _nav_page("Daily NAV of all schemes",
                  ["NAV Date", "Scheme Name", "Scheme Code", "AUM (Rs. Cr)", "Riskometer",
                   "NAV Value"],
                  [[r[2], r[1], r[0], r[4], "Very High", r[3]] for r in d.NAV_ROWS],
                  "<div class='box'>New: invest through our mobile app</div>",
                  ("<section><div><div>", "</div></div></section>")),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "link_moved", "Change Detection", "Download button moved and file renamed",
        "The download link left its old box, became a green button in a new section, and the "
        "file has a new naming pattern.",
        "aaum", d.DOWNLOAD_YAML, _files_before,
        _files("<h2>Reports and factsheets</h2><p><a href='/files/annual-report.pdf'>Annual "
               "report</a></p><section id='library' class='card'><a class='btn' "
               "href='/library/2026/sahyadri-aaum-november.xlsx'>Download AAUM file</a>"
               "</section>", f"{d.AMC}/library/2026/sahyadri-aaum-november.xlsx"),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "lookalike", "Change Detection", "Same table, but it is a forecast",
        "The page looks normal and has the same columns. But this table is now an "
        "indicative forecast. A simple program sees no error at all.",
        "nav_page", d.NAV_PAGE_YAML, _page_before,
        _nav_page("Indicative NAV forecast for next year", d.NAV_HEADER,
                  [[*r[:3], round(r[3] * 1.12, 4), r[4]] for r in d.NAV_ROWS]),
        "stop", (
            Option("Publisher restored the NAV table, run again",
                   "The right table is back on the page.", site=_page_before),),
        _NAV_COLUMNS),
)

_CSV_URL = f"{d.AMC}/downloads/daily-nav.csv"
_table = f"<html><body>{d.html_table(d.NAV_HEADER, d.NAV_ROWS)}</body></html>".encode()
_PDF = b"%PDF-1.7\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF"

FORMAT = (
    Scenario(
        "fmt_title", "File Format Adaptation", "Title rows added above the header",
        "Three lines of title now stand above the column names, and the worksheet was "
        "renamed.",
        "nav", d.nav_yaml(), _nav_before,
        Site({d.NAV_URL: d.xlsx(d.NAV_HEADER, d.NAV_ROWS,
                                ["Sahyadri Mutual Fund", "Daily Net Asset Value statement",
                                 "Generated on 24 December 2026"], "NAV_Dec26")}),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "fmt_xls", "File Format Adaptation", "Old Excel (XLS) to new Excel (XLSX)",
        "The publisher moved from the old Excel format to the new one. The address stays.",
        "nav", d.nav_yaml(), Site({d.NAV_URL: d.xls(d.NAV_HEADER, d.NAV_ROWS)}),
        _nav_before, "auto", columns=_NAV_COLUMNS),
    Scenario(
        "fmt_html", "File Format Adaptation", "An 'Excel' file that is really a web page",
        "The file still carries an Excel name, but inside is an HTML table. This is common "
        "on Indian market websites.",
        "nav", d.nav_yaml(), _nav_before, Site({d.NAV_URL: _table}),
        "auto", columns=_NAV_COLUMNS),
    Scenario(
        "fmt_csv", "File Format Adaptation", "CSV became Excel",
        "The publisher replaced the CSV file with an Excel workbook at the same address.",
        "nav", d.nav_yaml("delimited", _CSV_URL),
        Site({_CSV_URL: d.csv(d.NAV_HEADER, d.NAV_ROWS)}),
        Site({_CSV_URL: d.xlsx(d.NAV_HEADER, d.NAV_ROWS)}),
        "person", (Option("Switch the settings to Excel",
                          "The new settings were tested on this file.", {"kind": "excel"}),),
        _NAV_COLUMNS),
    Scenario(
        "fmt_pdf", "File Format Adaptation", "Excel became PDF",
        "The file is now a PDF document. The engine does not read PDF today.",
        "nav", d.nav_yaml(), _nav_before, Site({d.NAV_URL: _PDF}),
        "stop", (Option("Publisher sent an Excel file, run again",
                        "PDF reading is on the roadmap, not built.", site=_nav_before),),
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

ALL = {s.key: s for s in (*URL, *HEADER, *STRUCTURE, *FORMAT, *FIGURE)}
