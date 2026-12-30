"""Demos on real public websites.

A real website does not change at the moment we present. So OUR side is made wrong:
an outdated address or field name is put into the settings of this demo. Everything
after that is live: the website answers 'not found', and the engine finds the right
address or name on the website itself.
"""
from __future__ import annotations

from data.scenarios import Scenario
from services.live import LiveSite

WEB = LiveSite()

SBI_URL = "https://sbi.bank.in/web/interest-rates/deposit-rates/retail-domestic-term-deposits"
SBI_OLD = "https://sbi.bank.in/web/interest-rates/retail-domestic-term-deposits"
SBI_YAML = f"""key: live_sbi
name: "SBI - interest rates on retail term deposits (web page)"
kind: text
fetch:
  url: "{SBI_URL}"
  timeout: 30
  retries: 2
parse:
  shape: table
  heading: "Interest Rates on Retail Domestic Term Deposits"
fields:
  - {{ target: "Tenor", source: "Tenors", required: true }}
  - {{ target: "Public_Rate", source: "Public", type: decimal, required: true }}
  - {{ target: "Senior_Citizen_Rate", source: "Senior Citizen", required: true }}
validation:
  min_rows: 5
  unique_key: ["Tenor"]
"""

AMFI_URL = "https://www.amfiindia.com/api/populate-te-rdata-revised"
AMFI_OLD = "https://www.amfiindia.com/api/populate-te-rdata"
AMFI_YAML = f"""key: live_amfi
name: "AMFI - expense ratio (TER) of Axis Mutual Fund (API)"
kind: json_api
fetch:
  url: "{AMFI_URL}"
  warm_up_url: "https://www.amfiindia.com/ter-of-mf-schemes"
  params:
    MF_ID: "53"
    Month: "{{mm_yyyy}}"
    strCat: "-1"
    strType: "-1"
    page: "1"
    pageSize: "100"
  date_offset_days: -4
  timeout: 40
  retries: 2
parse:
  root: "data"
fields:
  - {{ target: "Scheme_Code", source: "NSDLSchemeCode", required: true }}
  - {{ target: "Scheme_Name", source: "Scheme_Name", required: true }}
  - {{ target: "TER_Date", source: "TER_Date", type: date, required: true }}
  - {{ target: "Regular_BER", source: "R_BER", type: decimal, required: true }}
  - {{ target: "Regular_TER", source: "R_TER", type: decimal, required: true }}
  - {{ target: "Direct_BER", source: "D_BER", type: decimal, required: true }}
  - {{ target: "Direct_TER", source: "D_TER", type: decimal, required: true }}
validation:
  min_rows: 5
  unique_key: ["Scheme_Code", "TER_Date"]
"""
_AMFI_COLUMNS = ("Scheme_Code", "Scheme_Name", "TER_Date", "Regular_BER", "Regular_TER",
                 "Direct_TER")

LIVE_URL = (
    Scenario(
        "live_sbi", "URL Auto-Fix", "SBI: outdated page address",
        "Real website sbi.bank.in. We put an outdated address into our settings. SBI answers "
        "'not found', and the engine must find the right page on SBI's website.",
        "live_sbi", SBI_YAML, WEB, WEB, "auto",
        columns=("Tenor", "Public_Rate", "Senior_Citizen_Rate"),
        yaml_after=SBI_YAML.replace(SBI_URL, SBI_OLD)),
    Scenario(
        "live_amfi", "URL Auto-Fix", "AMFI: outdated API address",
        "Real website amfiindia.com. We put an outdated API address into our settings. AMFI "
        "answers 'not found', and the engine must find the API that AMFI's own page uses.",
        "live_amfi", AMFI_YAML, WEB, WEB, "auto", columns=_AMFI_COLUMNS,
        yaml_after=AMFI_YAML.replace(AMFI_URL, AMFI_OLD)),
)
LIVE_HEADER = (
    Scenario(
        "live_field", "Header Auto-Fix", "AMFI: outdated field name",
        "Real API of amfiindia.com. We put an older field name, R_BaseTER, into our settings. The "
        "API has no such field any more, and the engine must find its name of today.",
        "live_amfi", AMFI_YAML, WEB, WEB, "auto", columns=_AMFI_COLUMNS,
        yaml_after=AMFI_YAML.replace('source: "R_BER"', 'source: "R_BaseTER"')),
)
LIVE = {s.key: s for s in (*LIVE_URL, *LIVE_HEADER)}
