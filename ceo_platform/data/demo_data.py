"""Made-up websites and APIs. No real company, scheme or figure is in here.

The fund house "Sahyadri" and the "National Rates Bulletin" do not exist; their
addresses end in .example, which no real website can use.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from typing import Any

AMC = "https://www.sahyadrimf.example"
RATES = "https://www.ratesbulletin.example"

# --- values -------------------------------------------------------------------

NAV_HEADER = ["Scheme Code", "Scheme Name", "NAV Date", "NAV Value", "AUM (Rs. Cr)"]
NAV_ROWS: list[list[Any]] = [
    ["SHY001", "Sahyadri Large Cap Fund", "24-Dec-2026", 88.4127, 4210.55],
    ["SHY002", "Sahyadri Flexi Cap Fund", "24-Dec-2026", 142.0931, 6875.10],
    ["SHY003", "Sahyadri Mid Cap Fund", "24-Dec-2026", 67.5518, 2940.32],
    ["SHY004", "Sahyadri Small Cap Fund", "24-Dec-2026", 54.2206, 1822.74],
    ["SHY005", "Sahyadri ELSS Tax Saver Fund", "24-Dec-2026", 101.8842, 3120.08],
    ["SHY006", "Sahyadri Balanced Advantage Fund", "24-Dec-2026", 36.7710, 2455.91],
    ["SHY007", "Sahyadri Corporate Bond Fund", "24-Dec-2026", 28.1144, 5320.67],
    ["SHY008", "Sahyadri Gilt Fund", "24-Dec-2026", 71.3398, 915.20],
    ["SHY009", "Sahyadri Liquid Fund", "24-Dec-2026", 2841.6075, 11240.36],
    ["SHY010", "Sahyadri Overnight Fund", "24-Dec-2026", 1318.4420, 3388.14],
    ["SHY011", "Sahyadri Nifty 50 Index Fund", "24-Dec-2026", 24.9036, 1604.49],
    ["SHY012", "Sahyadri Gold ETF Fund of Fund", "24-Dec-2026", 31.0752, 742.83],
]
# the same data as an API names it
NAV_KEYS = ["schemeCode", "schemeName", "navDate", "navValue", "aumCr"]
PORTFOLIO_KEYS = ["isin", "instrument", "quantity", "marketValue", "navPercent"]
PORTFOLIO_HEADER = ["ISIN", "Name of the Instrument", "Quantity",
                    "Market Value (Rs. Lakhs)", "% to Net Assets"]
EQUITY: list[list[Any]] = [
    ["INE900A01011", "Aravali Bank Ltd", 1250000, 21450.25, 8.42],
    ["INE900A01029", "Konkan Software Ltd", 640000, 18220.80, 7.15],
    ["INE900A01037", "Nilgiri Consumer Ltd", 310000, 14980.40, 5.88],
    ["INE900A01045", "Satpura Power Ltd", 2100000, 12744.10, 5.00],
    ["INE900A01052", "Deccan Motors Ltd", 118000, 11890.66, 4.67],
    ["INE900A01060", "Malabar Pharma Ltd", 455000, 10425.95, 4.09],
    ["INE900A01078", "Vindhya Cement Ltd", 92000, 9310.12, 3.65],
    ["INE900A01086", "Coromandel Telecom Ltd", 870000, 8644.70, 3.39],
]
DEBT: list[list[Any]] = [
    ["IN0900260011", "7.10% Government Stock 2034", 5000000, 51220.00, 22.10],
    ["IN0900260029", "6.92% Government Stock 2039", 3500000, 35105.50, 15.15],
    ["INE901B07015", "Aravali Bank Ltd 7.85% NCD", 250, 25210.75, 10.88],
    ["INE901B07023", "Satpura Power Ltd 7.60% NCD", 200, 20080.40, 8.66],
    ["INE901B14011", "Konkan Finance Ltd CP", 400, 19640.20, 8.47],
    ["INE901B16016", "Nilgiri Bank CD", 300, 14722.35, 6.35],
]

INDEX_ROWS: list[list[Any]] = [
    ["Bulletin 50 Index", "24-Dec-2026", 18422.35],
    ["Bulletin Midcap Index", "24-Dec-2026", 9310.80],
    ["Bulletin Bank Index", "24-Dec-2026", 31204.15],
    ["Bulletin Bond Index", "24-Dec-2026", 4120.62],
    ["Bulletin Energy Index", "24-Dec-2026", 12890.47],
    ["Bulletin Pharma Index", "24-Dec-2026", 15377.90],
]


# --- pages and API answers ----------------------------------------------------

def api(keys: list[str], rows: list[list[Any]], root: str = "data", **more: Any) -> bytes:
    """A JSON answer. `root` is the dotted place of the records, `more` stands beside it."""
    body: Any = [dict(zip(keys, row)) for row in rows]
    for part in reversed(root.split(".")):
        body = {part: body}
    return json.dumps({"status": "ok", **more, **body}, indent=2).encode()


def html_table(header: list[str], rows: list[list[Any]]) -> str:
    def line(cells: list[Any], tag: str) -> str:
        return "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"
    return ("<table>" + line(header, "th") + "".join(line(r, "td") for r in rows)
            + "</table>")


STYLE = """<style>
body{font:14px/1.5 'Segoe UI',Arial,sans-serif;margin:0;color:#24323f;background:#fff}
header{background:#35506b;color:#fff;padding:10px 18px;font-weight:600}
nav{background:#eef2f5;padding:7px 18px}nav a{margin-right:16px;color:#35506b}
main{padding:12px 18px}h2{font-size:17px;margin:14px 0 6px}table{border-collapse:collapse;width:100%}
th,td{border:1px solid #d5dde4;padding:5px 8px;text-align:left;font-size:13px}th{background:#f3f6f8}
.box{background:#fff6dd;border:1px solid #ecd9a0;padding:8px 12px;margin:10px 0}
.btn,.card a{display:inline-block;background:#1f7a6d;color:#fff;padding:6px 12px;border-radius:4px;text-decoration:none}
</style>"""


def page(title: str, body: str, site: str = "Sahyadri Mutual Fund (made up)") -> bytes:
    return (f"<!doctype html><html><head><title>{title}</title>{STYLE}</head><body>"
            f"<header>{site}</header><nav><a href='/'>Home</a>"
            f"<a href='/disclosures'>Disclosures</a><a href='/contact'>Contact</a></nav>"
            f"<main>{body}</main></body></html>").encode()


# --- settings files -----------------------------------------------------------

PORTFOLIO_URL = f"{AMC}/monthly-portfolio-equity"
PORTFOLIO_YAML = f"""key: portfolio
name: "Sahyadri MF - monthly equity portfolio (web page)"
kind: text
fetch:
  url: "{PORTFOLIO_URL}"
  warm_up_url: "{AMC}/disclosures"
parse:
  shape: table
  heading: "Monthly portfolio"
fields:
  - {{ target: "ISIN", source: "ISIN", required: true }}
  - {{ target: "Instrument", source: "Name of the Instrument", required: true }}
  - {{ target: "Quantity", source: "Quantity", type: decimal }}
  - {{ target: "Market_Value", source: "Market Value (Rs. Lakhs)", type: decimal, required: true }}
  - {{ target: "Weight", source: "% to Net Assets", type: decimal, required: true }}
validation:
  min_rows: 5
  unique_key: ["ISIN"]
"""

PORTFOLIO_API_URL = f"{AMC}/api/v1/portfolio/equity"
PORTFOLIO_API_YAML = f"""key: portfolio_api
name: "Sahyadri MF - monthly equity portfolio (API)"
kind: json_api
fetch:
  url: "{PORTFOLIO_API_URL}"
  warm_up_url: "{AMC}/portfolio-viewer"
parse:
  root: "data"
fields:
  - {{ target: "ISIN", source: "isin", required: true }}
  - {{ target: "Instrument", source: "instrument", required: true }}
  - {{ target: "Quantity", source: "quantity", type: decimal }}
  - {{ target: "Market_Value", source: "marketValue", type: decimal, required: true }}
  - {{ target: "Weight", source: "navPercent", type: decimal, required: true }}
validation:
  min_rows: 5
  unique_key: ["ISIN"]
"""

NAV_FIELDS = """fields:
  - { target: "Scheme_Code", source: "Scheme Code", required: true, synonyms: ["AMFI Code"] }
  - { target: "Scheme_Name", source: "Scheme Name", required: true, synonyms: ["Fund Name"] }
  - { target: "NAV_Date", source: "NAV Date", type: date, required: true }
  - { target: "NAV", source: "NAV Value", type: decimal, required: true, synonyms: ["Net Asset Value"] }
  - { target: "AUM_Cr", source: "AUM (Rs. Cr)", type: decimal }
"""
NAV_RULES = """validation:
  min_rows: 10
  unique_key: ["Scheme_Code"]
  max_null_ratio: 0.20
  numeric_ranges:
    "NAV": [1, 10000]
"""


NAV_PAGE_URL = f"{AMC}/nav"
NAV_PAGE_YAML = f"""key: nav_page
name: "Sahyadri MF - daily NAV (web page)"
kind: text
fetch:
  url: "{NAV_PAGE_URL}"
parse:
  shape: table
  heading: "Daily NAV"
{NAV_FIELDS}{NAV_RULES}"""

NAV_API_URL = f"{AMC}/api/v1/daily-nav"
NAV_API_YAML = f"""key: nav_api
name: "Sahyadri MF - daily NAV (API)"
kind: json_api
fetch:
  url: "{NAV_API_URL}"
  pagination:
    enabled: false
    param: "page"
    size_param: ""
    page_count_path: "meta.pages"
parse:
  root: "data"
fields:
  - {{ target: "Scheme_Code", source: "schemeCode", required: true, synonyms: ["amfiCode"] }}
  - {{ target: "Scheme_Name", source: "schemeName", required: true, synonyms: ["fundName"] }}
  - {{ target: "NAV_Date", source: "navDate", type: date, required: true }}
  - {{ target: "NAV", source: "navValue", type: decimal, required: true, synonyms: ["netAssetValue"] }}
  - {{ target: "AUM_Cr", source: "aumCr", type: decimal }}
{NAV_RULES}"""

RATE_YAML = f"""key: policy_rates
name: "National Rates Bulletin - policy rates"
kind: text
fetch:
  url: "{RATES}/"
parse:
  shape: single
  sentences:
    type: percent
    find:
      "Policy Repo Rate": {{ occurrence: after, len: 20 }}
match:
  name: label
  value: value
  only: ["Policy Repo Rate"]
  order: false
  confidence: 80
  count_by: value
fields:
  - {{ target: "Rate_Name", source: "label", required: true }}
  - {{ target: "Rate_Text", source: "value", required: true }}
  - {{ target: "Rate_Value", source: "value", type: decimal, required: true }}
validation:
  min_rows: 1
  unique_key: ["Rate_Name"]
"""


# --- the rates bulletin ---------------------------------------------------------

def rates_page(rate: str = "6.00%", extra_top: str = "", ours: str = "",
               extra_end: str = "") -> bytes:
    """`ours` replaces the official paragraph; the extras stand around it."""
    ours = ours or (
        "<h2>Monetary Policy Decision</h2><p>The committee met in Mumbai this week. The "
        f"policy repo rate is <b>{rate}</b> for all scheduled banks with immediate effect. "
        "All members voted for this decision.</p>")
    return page("Bulletin", f"{extra_top}{ours}{extra_end}"
                "<h2>Market notes</h2><p>Bond trading was calm and volumes were normal.</p>",
                "National Rates Bulletin (made up)")


FORECAST = ("<h2>Analyst Forecast</h2><p>Several research houses published new estimates. They "
            "see a policy repo rate of <b>6.75%</b> by the end of next year. Opinions differ "
            "widely.</p>")
ARCHIVE = ("<h2>From Our Archive</h2><p>Readers asked about older decisions. Two years ago the "
           "policy repo rate was <b>6.50%</b> and growth was strong.</p>")
OLD_ONLY = ("<h2>Monetary Policy Decision</h2><p>The committee met in Mumbai this week. The "
            "policy repo rate was <b>6.50%</b> for all scheduled banks last year. "
            "All members voted for this decision.</p>")


# --- the simulated month on the operations page -----------------------------------

def simulated_month(sources: int = 40, days: int = 30) -> list[dict[str, Any]]:
    """Daily outcomes of an imaginary estate. Fixed seed: the same every time."""
    rng = random.Random(2026)
    out = []
    first = date(2026, 12, 28) - timedelta(days=days - 1)
    for n in range(days):
        day = first + timedelta(days=n)
        broken = min(rng.choice([0, 1, 1, 2, 2, 3, 4]) + (4 if day.day == 10 else 0), sources)
        recovered = sum(rng.random() < 0.6 for _ in range(broken))
        out.append({"day": day, "Published": sources - broken, "Recovered": recovered,
                    "Held for a person": broken - recovered,
                    "alerts": rng.randint(0, 3)})
    return out
