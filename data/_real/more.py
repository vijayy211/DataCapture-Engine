import sys; sys.path.insert(0,"data/_real")
import re, live, pathlib, requests, concurrent.futures as cf
from datacapture.parsers import sentence_parser as sp
L="""bankofcanada|https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/|rate|percent
rba|https://www.rba.gov.au/cash-rate-target-overview.html|cash rate|percent
norgesbank|https://www.norges-bank.no/en/topics/Monetary-policy/Policy-rate/|rate|percent
snb|https://www.snb.ch/en/the-snb/mandates-goals/monetary-policy/decisions|rate|percent
riksbank|https://www.riksbank.se/en-gb/monetary-policy/|rate|percent
globalrates|https://www.global-rates.com/en/interest-rates/central-banks/central-bank-america/fed-interest-rate.aspx|rate|percent
statcan|https://www150.statcan.gc.ca/n1/en/subjects/prices_and_price_indexes/consumer_price_indexes|index|percent
mortgagenewsdaily|https://www.mortgagenewsdaily.com/mortgage-rates|rate|percent
worldgovernmentbonds|https://www.worldgovernmentbonds.com/country/india/|yield|percent
countryeconomy|https://countryeconomy.com/key-rates/india|rate|percent
statmuse|https://www.statmuse.com/money/ask/current-fed-funds-rate|rate|percent
wise|https://wise.com/gb/currency-converter/usd-to-inr-rate|USD|number
exchangeratesuk|https://www.exchangerates.org.uk/USD-INR-exchange-rate-history.html|rate|number
xe|https://www.xe.com/currencyconverter/convert/?Amount=1&From=USD&To=INR|US Dollar|number
census|https://www.census.gov/retail/sales.html|sales|percent
angelone|https://www.angelone.in/knowledge-center/personal-finance/repo-rate|repo rate|percent
policybazaar|https://www.policybazaar.com/life-insurance/investment-plans/articles/repo-rate/|repo rate|percent
businessstandard|https://www.business-standard.com/about/what-is-repo-rate|repo rate|percent
centralbankie|https://www.centralbank.ie/statistics/interest-rates-exchange-rates/ecb-interest-rates|rate|percent
goldprice|https://goldprice.org/gold-price-india.html|gold|number
bullions|https://bullions.co.in/|gold|number
focuseconomics|https://www.focus-economics.com/country-indicator/india/inflation/|inflation|percent
inflationtool|https://www.inflationtool.com/rates/india/current|inflation|percent
worlddata|https://www.worlddata.info/asia/india/inflation-rates.php|inflation|percent
slickcharts|https://www.slickcharts.com/sp500/returns|return|percent
newyorkfed|https://www.newyorkfed.org/microeconomics/sce|inflation expectations|percent
conferenceboard|https://www.conference-board.org/topics/consumer-confidence|Index|number
adp|https://adpemploymentreport.com/|employment|number
ismworld|https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/|PMI|percent
propertyreporter|https://www.halifax.co.uk/media-centre/house-price-index.html|house prices|percent
nationwide|https://www.nationwidehousepriceindex.co.uk/|house price|percent
bankofireland|https://www.cso.ie/en/statistics/prices/consumerpriceindex/|CPI|percent
statsnz|https://www.stats.govt.nz/indicators/consumers-price-index-cpi/|CPI|percent
abs|https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release|CPI|percent
mba|https://www.mba.org/news-and-research/newsroom|rate|percent
zillow|https://www.zillow.com/home-values/102001/united-states/|home value|number
redfin|https://www.redfin.com/us-housing-market|home prices|percent
tipranks|https://www.gurufocus.com/term/pe-ratio/AAPL|PE Ratio|number
fullratio|https://fullratio.com/stocks/nasdaq-aapl/pe-ratio|P/E ratio|number
marketcapof|https://www.dbs.com.sg/personal/rates-online/singapore-savings-bonds.page|rate|percent
moneysmart|https://www.moneyhelper.org.uk/en/homes/buying-a-home/how-the-bank-of-england-base-rate-affects-you|base rate|percent
mortgageaus|https://www.savings.com.au/home-loans/rba-cash-rate|cash rate|percent
tembo|https://www.which.co.uk/money/mortgages-and-property/mortgages/getting-a-mortgage/bank-of-england-base-rate-and-your-mortgage-a1pDz6Q6K6qN|base rate|percent
nerdwalletca|https://www.nesto.ca/mortgage-basics/prime-rate/|prime rate|percent
truenorth|https://www.truenorthmortgage.ca/rates/prime-rate|prime rate|percent
jpmorgan|https://www.jpmorganchase.com/legal/historical-prime-rate|prime rate|percent"""
C=[l.split("|") for l in L.splitlines()]
def g(c):
    try:
        r=requests.get(c[1],headers=live.H,timeout=20)
        if r.status_code!=200: return f"HTTP {r.status_code}",[]
        pat=sp._PATTERNS[c[3]]
        S=[s.text for s in sp.sentences(r.content) if c[2].lower() in s.text.lower() and pat.search(s.text) and len(s.text)>25]
        return "ok",S
    except Exception as e: return type(e).__name__,[]
with cf.ThreadPoolExecutor(12) as x:
    for c,(st,S) in zip(C,x.map(g,C)):
        print("##",c[0],"|",st,len(S)); [print("    ",s[:190]) for s in S[:4]]
