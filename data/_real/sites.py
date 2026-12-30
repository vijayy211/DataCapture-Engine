S="""tradingeconomics|https://tradingeconomics.com/india/interest-rate|repo rate|percent
bankofengland|https://www.bankofengland.co.uk/monetary-policy/the-interest-rate-bank-rate|Bank Rate|percent
freddiemac|https://www.freddiemac.com/pmms|30-year fixed-rate mortgage|percent
bls|https://www.bls.gov/news.release/cpi.nr0.htm|all items index|percent
bankbazaar|https://www.bankbazaar.com/home-loan/repo-rate.html|repo rate|percent
nerdwallet|https://www.nerdwallet.com/mortgages/mortgage-rates|30-year fixed-rate mortgage|percent
usinflationcalculator|https://www.usinflationcalculator.com/inflation/current-inflation-rates/|inflation rate|percent
rateinflation|https://www.rateinflation.com/inflation-rate/usa-inflation-rate/|inflation rate|percent
companiesmarketcap|https://companiesmarketcap.com/apple/marketcap/|market cap|number
bea|https://www.bea.gov/data/gdp/gross-domestic-product|gross domestic product|percent
ons|https://www.ons.gov.uk/economy/inflationandpriceindices|Consumer Prices Index|percent
bajajfinserv|https://www.bajajfinserv.in/repo-rate|repo rate|percent
stockanalysis|https://stockanalysis.com/stocks/aapl/market-cap/|market cap|number
ratehub|https://www.ratehub.ca/prime-rate|prime rate|percent
finder|https://www.finder.com.au/home-loans/rba-cash-rate|cash rate|percent
wowa|https://wowa.ca/interest-rate-forecast|policy rate|percent
nesto|https://www.nesto.ca/mortgage-basics/prime-rate/|prime rate|percent
goodreturns|https://www.goodreturns.in/gold-rates/|24 karat gold|number
worlddata|https://www.worlddata.info/asia/india/inflation-rates.php|inflation rate|percent
countryeconomy|https://countryeconomy.com/key-rates/india|annual rate|percent
census|https://www.census.gov/retail/sales.html|retail and food services sales|number
newyorkfed|https://www.newyorkfed.org/microeconomics/sce|inflation expectations|percent
conferenceboard|https://www.conference-board.org/topics/consumer-confidence|Consumer Confidence Index|number
halifax|https://www.halifax.co.uk/media-centre/house-price-index.html|house prices|percent
nationwide|https://www.nationwidehousepriceindex.co.uk/|house price growth|percent
redfin|https://www.redfin.com/us-housing-market|home prices|percent
gurufocus|https://www.gurufocus.com/term/pe-ratio/AAPL|PE Ratio|number
fullratio|https://fullratio.com/stocks/nasdaq-aapl/pe-ratio|P/E ratio|number"""
S=[l.split("|") for l in S.splitlines()]
