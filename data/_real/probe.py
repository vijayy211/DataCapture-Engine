from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, concurrent.futures as cf
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
U="""https://web.archive.org/cdx/search/cdx?url=tradingeconomics.com/india/interest-rate&output=json&limit=-5&filter=statuscode:200
https://archive.org/wayback/available?url=tradingeconomics.com/india/interest-rate
https://tradingeconomics.com/india/interest-rate
https://tradingeconomics.com/united-states/inflation-cpi
https://www.bankofengland.co.uk/monetary-policy/the-interest-rate-bank-rate
https://www.ecb.europa.eu/press/pr/date/2025/html/index.en.html
https://www.federalreserve.gov/newsevents/pressreleases.htm
https://www.rba.gov.au/monetary-policy/rba-board-minutes/
https://www.bankofcanada.ca/core-functions/monetary-policy/key-interest-rate/
https://www.goodreturns.in/gold-rates/
https://groww.in/p/repo-rate
https://cleartax.in/s/repo-rate
https://www.bankbazaar.com/home-loan/repo-rate.html
https://www.moneycontrol.com/
https://economictimes.indiatimes.com/topic/repo-rate
https://en.wikipedia.org/wiki/Reserve_Bank_of_India
https://www.bls.gov/news.release/cpi.nr0.htm
https://www.freddiemac.com/pmms
https://www.riksbank.se/en-gb/monetary-policy/
https://www.norges-bank.no/en/topics/Monetary-policy/Policy-rate/
https://www.snb.ch/en/the-snb/mandates-goals/monetary-policy/decisions
https://www.rbnz.govt.nz/monetary-policy/about-monetary-policy/the-official-cash-rate""".split()
def f(u):
    try:
        r=requests.get(u,headers=H,timeout=25); return r.status_code,len(r.content),r.url[:70],r.text[:120].replace("\n"," ") if "archive" in u else ""
    except Exception as e: return type(e).__name__,str(e)[:110]
with cf.ThreadPoolExecutor(8) as x:
    for u,r in zip(U,x.map(f,U)): print(u[:80],r)
