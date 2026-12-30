# site | url | keyword | value type
C="""tradingeconomics|https://tradingeconomics.com/india/interest-rate|repo rate|percent
bankofengland|https://www.bankofengland.co.uk/monetary-policy/the-interest-rate-bank-rate|Bank Rate|percent
bankofcanada|https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/|overnight rate|percent
rba|https://www.rba.gov.au/monetary-policy/int-rate-decisions/|cash rate target|percent
freddiemac|https://www.freddiemac.com/pmms|30-year fixed-rate mortgage|percent
bls|https://www.bls.gov/news.release/cpi.nr0.htm|all items index|percent
norgesbank|https://www.norges-bank.no/en/topics/Monetary-policy/Policy-rate/|policy rate|percent
snb|https://www.snb.ch/en/the-snb/mandates-goals/monetary-policy/decisions|SNB policy rate|percent
riksbank|https://www.riksbank.se/en-gb/monetary-policy/|policy rate|percent
goodreturns|https://www.goodreturns.in/gold-rates/|24 karat gold|number
bankbazaar|https://www.bankbazaar.com/home-loan/repo-rate.html|repo rate|percent
economictimes|https://economictimes.indiatimes.com/definition/repo-rate|repo rate|percent
wikipedia|https://en.wikipedia.org/wiki/Federal_funds_rate|federal funds rate|percent
bankrate|https://www.bankrate.com/mortgages/mortgage-rates/|30-year fixed|percent
nerdwallet|https://www.nerdwallet.com/mortgages/mortgage-rates|30-year fixed|percent
forbes|https://www.forbes.com/advisor/mortgages/mortgage-rates/|30-year fixed|percent
usinflationcalculator|https://www.usinflationcalculator.com/inflation/current-inflation-rates/|inflation rate|percent
rateinflation|https://www.rateinflation.com/inflation-rate/usa-inflation-rate/|inflation rate|percent
ycharts|https://ycharts.com/indicators/us_inflation_rate|US Inflation Rate|percent
multpl|https://www.multpl.com/s-p-500-pe-ratio|S&P 500 PE Ratio|number
companiesmarketcap|https://companiesmarketcap.com/apple/marketcap/|market cap|number
macrotrends|https://www.macrotrends.net/2015/fed-funds-rate-historical-chart|fed funds rate|percent
exchangerates|https://www.exchange-rates.org/converter/usd-inr|US dollar|number
moneysavingexpert|https://www.moneysavingexpert.com/news/2025/12/base-rate/|base rate|percent
bea|https://www.bea.gov/data/gdp/gross-domestic-product|gross domestic product|percent
ons|https://www.ons.gov.uk/economy/inflationandpriceindices|Consumer Prices Index|percent
paisabazaar|https://www.paisabazaar.com/home-loan/repo-rate/|repo rate|percent
bajajfinserv|https://www.bajajfinserv.in/repo-rate|repo rate|percent
hdfcbank|https://www.hdfcbank.com/personal/resources/learning-centre/borrow/what-is-repo-rate|repo rate|percent
coinmarketcap|https://coinmarketcap.com/currencies/bitcoin/|Bitcoin price|number
coingecko|https://www.coingecko.com/en/coins/bitcoin|price of Bitcoin|number
stockanalysis|https://stockanalysis.com/stocks/aapl/market-cap/|market cap|number
canstar|https://www.canstar.com.au/home-loans/rba-cash-rate/|cash rate|percent
ratehub|https://www.ratehub.ca/prime-rate|prime rate|percent
finder|https://www.finder.com.au/home-loans/rba-cash-rate|cash rate|percent
wowa|https://wowa.ca/interest-rate-forecast|policy rate|percent
nestegg|https://www.homeownersalliance.org.uk/how-to-guides/when-will-interest-rates-go-up/|base rate|percent
globalrates|https://www.global-rates.com/en/interest-rates/central-banks/|interest rate|percent
investopedia|https://www.investopedia.com/terms/f/federalfundsrate.asp|federal funds rate|percent
federalreserve|https://www.federalreserve.gov/monetarypolicy/openmarket.htm|federal funds rate|percent
cnbc|https://www.cnbc.com/select/fed-rate/|federal funds rate|percent
commonslibrary|https://commonslibrary.parliament.uk/research-briefings/sn02802/|inflation|percent
abs|https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release|CPI|percent
statcan|https://www.statcan.gc.ca/en/subjects-start/prices_and_price_indexes/consumer_price_indexes|Consumer Price Index|percent
eurostat|https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Inflation_in_the_euro_area|euro area annual inflation|percent
mortgagenewsdaily|https://www.mortgagenewsdaily.com/mortgage-rates|30 Yr. Fixed|percent
uswitch|https://www.uswitch.com/mortgages/base-rate/|base rate|percent
moneysupermarket|https://www.moneysupermarket.com/mortgages/base-rate/|base rate|percent
thebalance|https://www.thebalancemoney.com/current-federal-reserve-interest-rates-4770718|federal funds rate|percent
businesstoday|https://www.5paisa.com/stock-market-guide/generic/repo-rate|repo rate|percent"""
C=[l.split("|") for l in C.splitlines()]
