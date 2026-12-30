T={
"tradingeconomics":r"key repo rate|benchmark (interest|repo) rate|repo rate",
"bankofengland":r"^Current Bank Rate",
"freddiemac":r"^The 30-year fixed-rate mortgage averaged",
"bls":r"all items index (rose|increased|decreased|fell).*12 months|last 12 months, the all items index",
"bankbazaar":r"current repo rate",
"nerdwallet":r"average interest rate on a 30-year fixed-rate mortgage",
"usinflationcalculator":r"inflation rate (in the United States )?(was|is).*12 months|annual inflation rate of",
"rateinflation":r"year over year is",
"companiesmarketcap":r"has a market cap of",
"bea":r"gross domestic product.*annual rate of",
"ons":r"^The Consumer Prices Index \(CPI\) (rose|fell|was)",
"bajajfinserv":r"current repo rate (in India )?(is|stands)",
"stockanalysis":r"has a market cap or net worth of",
"ratehub":r"prime rate as of today|prime rate in Canada today",
"finder":r"^The official cash rate is",
"wowa":r"policy rate (sits|stands|remains|is) at|policy rate sits",
"nesto":r"^The prime rate in Canada today",
"goodreturns":r"gold price in India",
"worlddata":r"year-over-year inflation rate",
"countryeconomy":r"annual rate of",
"census":r"advance estimates of U\.S\. retail",
"newyorkfed":r"^Median inflation expectations",
"conferenceboard":r"^The Conference Board Consumer Confidence Index",
"halifax":r"^House prices in",
"nationwide":r"annual house price growth",
"redfin":r"^In .*U\.S\. home prices were",
"gurufocus":r"PE Ratio for today is",
"fullratio":r"P/E ratio for today is"}
import re
def nth(k,rows,i):
    """which of the values in that one sentence is the current one"""
    r=rows[i]; same=[x for x in rows if x.place.sentence==r.place.sentence and x.place.order==r.place.order]
    t=r.place.sentence; v=r.get("value")
    if k=="conferenceboard": return bool(re.search(r"\bto "+re.escape(v),t)) 
    if k=="gurufocus" and "without" in t: return False
    if k=="goodreturns": return bool(re.search(re.escape(v)+r" per gram for 24",t))
    return same[0] is r
