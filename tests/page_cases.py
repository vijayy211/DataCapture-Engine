"""The difficult page and its changed versions, with what a person reads off them.

Used by test_page_shapes.py. The page itself is samples/complex_page.html.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo_site import PAGE, PROSE, swap  # noqa: E402

MAIN = PAGE.split("<!--MAIN-->")[1].split("<!--/MAIN-->")[0]

# What a person reads off the page: code -> NAV, regular, direct.
SCHEMES = {"A101": ("1234.5678", "1.85", "0.92"), "A102": ("88.4100", "1.95", "0.88"),
           "A103": ("45.1000", "2.05", "None"), "B201": ("310.7700", "1.70", "0.65"),
           "B202": ("None", "1.72", "0.70"), "B301": ("2901.0050", "0.25", "0.10"),
           "G401": ("61.3300", "0.98", "0.45"), "G402": ("27.9100", "0.80", "0.30")}
RATES = {"Policy Repo Rate": "6.00%", "Standing Deposit Facility Rate": "5.75%",
         "Bank Rate": "6.25%", "Fixed Reverse Repo Rate": "3.35%",
         "91 day T-bills": "5.42%", "INR / 1 USD": "92.83", "Base Rate": "8.40% - 10.00%"}
SPOKEN = {"Policy Rate": "6.00%", "Bank Rate": "6.25%", "Cash Reserve Ratio": "3.00%"}

OLDER = MAIN.replace("24-Dec-2026", "23-Dec-2026").replace("88.4100", "87.0000")
FORECAST = ('<h3>Highlights</h3><table><tr><th>Policy Repo Rate</th><td>: 20%</td></tr>'
            '<tr><th>Growth</th><td>: 7%</td></tr></table>')
ALL_NEW = swap(("AMC</th>", "Fund House</th>"), ("Scheme Name</th>", "Name of the Fund</th>"),
               ("Scheme Code</th>", "Identifier</th>"), ("NAV (Rs.)", "Price per Unit"),
               ("Expense Ratio (%)", "Annual Cost (%)"), ("NAV Date", "As On"))

CASES = [       # name, yaml, page after the change
    ("table-1 difficult page, nothing changed", "sample_table", PAGE),
    ("table-2 second table, same columns, other heading", "sample_table",
     swap(("<!--PREVIOUS-->", f"<h2>Previous Day</h2>{OLDER}"))),
    ("table-3 column renamed to a listed synonym", "sample_table",
     swap(("NAV (Rs.)", "Net Asset Value"))),
    ("table-4 column renamed to an unknown name", "sample_table",
     swap(("NAV (Rs.)", "Price per Unit"))),
    ("table-5 every column renamed", "sample_table", ALL_NEW),
    ("table-6 heading above the table renamed", "sample_table",
     swap(("Daily NAV and Expense Ratio", "Scheme Prices Today"))),
    ("table-7 table removed from the page", "sample_table", swap((MAIN, "<p>Coming soon</p>"))),
    ("table-8 same columns, but it is a forecast now", "sample_table",
     swap(("Daily NAV and Expense Ratio", "Daily NAV Forecast for Next Year"),
          ("88.4100", "120.0000"), ("310.7700", "402.0000"))),
    ("table-9 heading only worded differently", "sample_table",
     swap(("Daily NAV and Expense Ratio", "Daily NAV of all our mutual fund schemes"))),
    ("single-1 nothing changed", "sample_single", PAGE),
    ("single-2 same name twice, 20% in Highlights", "sample_single",
     swap(("<!--HIGHLIGHTS-->", FORECAST))),
    ("single-3 a name changed", "sample_single",
     swap(("<th>Policy Repo Rate", "<th>RBI Repo Rate (Policy)"))),
    ("text-1 figures inside sentences, nothing changed", "sample_sentence", PROSE),
    ("text-2 one more sentence: 'policy rate of 20% next year'", "sample_sentence",
     swap(("<!--EXTRA-->", "<p>Some analysts expect a policy rate of 20% next year.</p>"),
          page=PROSE)),
    ("text-3 the name changed: 'rate of the Bank' for 'bank rate'", "sample_sentence",
     swap(("The bank rate is", "The rate of the Bank (Section 49) is"),
          page=PROSE)),
]


def wrong(key: str, rows: list[dict]) -> list[str]:
    if key == "sample_table":
        got = {r["Code"]: tuple(str(r[c]) for c in ("NAV", "TER_Regular", "TER_Direct"))
               for r in rows}
        want = SCHEMES
    else:
        got = {r["Rate_Name"]: r["Rate_Text"] for r in rows}
        want = SPOKEN if key == "sample_sentence" else RATES
    return [f"{k}: page says {want.get(k)}, engine says {got.get(k)}"
            for k in {**want, **got} if want.get(k) != got.get(k)
            and not (key == "sample_single" and k == "Growth")]
