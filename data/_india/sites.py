"""key | page | name in the sentence | kind"""
S = [l.split("|") for l in """pb_gst|https://www.policybazaar.com/health-insurance/general-info/articles/gst-impact-on-health-insurance-premium/|GST|percent
pb_term_gst|https://www.policybazaar.com/life-insurance/term-insurance/articles/gst-on-term-insurance/|GST|percent
pb_ppf|https://www.policybazaar.com/life-insurance/investment-plans/articles/ppf-interest-rate/|PPF interest rate|percent
pb_epf|https://www.policybazaar.com/life-insurance/pension-plans/articles/epf-interest-rate/|EPF interest rate|percent
pb_fd|https://www.policybazaar.com/fd-interest-rates/|interest rate|percent
pb_nps|https://www.policybazaar.com/life-insurance/pension-plans/articles/nps-interest-rate/|NPS interest rate|percent
bb_ppf|https://www.bankbazaar.com/saving-schemes/know-about-ppf-interest-rate.html|PPF interest rate|percent
bb_epf|https://www.bankbazaar.com/saving-schemes/epf-interest-rate-trends-in-india.html|EPF interest rate|percent
bb_repo|https://www.bankbazaar.com/home-loan/repo-rate.html|repo rate|percent
bb_crr|https://www.bankbazaar.com/finance/crr-rate.html|CRR|percent
bb_ssy|https://www.bankbazaar.com/saving-schemes/sukanya-samriddhi-yojana.html|interest rate|percent
bb_gold|https://www.bankbazaar.com/gold-rate-india.html|gold rate|number
bf_repo|https://www.bajajfinserv.in/repo-rate|repo rate|percent
bf_revrepo|https://www.bajajfinserv.in/reverse-repo-rate|reverse repo rate|percent
bf_epf|https://www.bajajfinserv.in/investments/epf-interest-rate|EPF interest rate|percent
bf_ppf|https://www.bajajfinserv.in/investments/ppf-interest-rate|PPF interest rate|percent
bf_toll|https://www.bajajfinserv.in/talegaon-toll-plaza|toll|number
bf_gst|https://www.bajajfinserv.in/insurance/gst-on-health-insurance|GST|percent
ct_epf|https://cleartax.in/s/epf-interest-rate|EPF interest rate|percent
ct_ppf|https://cleartax.in/s/ppf-interest-rate|PPF interest rate|percent
ct_gst|https://cleartax.in/s/gst-on-health-insurance|GST|percent
gr_gold|https://www.goodreturns.in/gold-rates/|gold|number
gr_silver|https://www.goodreturns.in/silver-rates/|silver|number
gr_petrol|https://www.goodreturns.in/petrol-price.html|petrol|number
te_infl|https://tradingeconomics.com/india/inflation-cpi|inflation rate|percent
te_gdp|https://tradingeconomics.com/india/gdp-growth-annual|GDP|percent
te_repo|https://tradingeconomics.com/india/interest-rate|repo rate|percent
te_rupee|https://tradingeconomics.com/india/currency|USD/INR|number
te_unemp|https://tradingeconomics.com/india/unemployment-rate|unemployment rate|percent
te_fx|https://tradingeconomics.com/india/foreign-exchange-reserves|reserves|number
te_yield|https://tradingeconomics.com/india/government-bond-yield|yield|percent
te_crr|https://tradingeconomics.com/india/cash-reserve-ratio|cash reserve ratio|percent
te_sensex|https://tradingeconomics.com/india/stock-market|SENSEX|number
zurich_gst|https://www.zurichkotak.com/knowledge-center/health-insurance/what-you-need-to-know-about-gst-on-health-insurance-and-renewal|GST|percent
au_toll|https://www.autocarindia.com/car-news/fastag-annual-pass-fee-hiked-to-rs-3075-from-april-439218|FASTag Annual Pass|number
bt_toll|https://www.businesstoday.in/india/story/nhai-revises-fastag-annual-pass-charges-rs3075-fee-to-apply-from-april-1-520647-2026-03-15|Annual Pass|number
hs_toll|https://housing.com/news/mumbai-pune-expressway/|toll|number
aurum_toll|https://www.aurumproptech.in/pulse/blog/mumbai-pune-expressway-route-tolls-travel-guide-2026|toll|number
hdfc_repo|https://www.hdfcbank.com/personal/resources/learning-centre/borrow/what-is-repo-rate|repo rate|percent
hdfclife_ppf|https://www.hdfclife.com/insurance-knowledge-centre/investment-for-future-planning/ppf-interest-rate|PPF interest rate|percent
icicipru_ppf|https://www.iciciprulife.com/investments/ppf-interest-rate.html|PPF interest rate|percent
tata_repo|https://www.tatacapital.com/blog/loan-for-home/what-is-repo-rate/|repo rate|percent
upstox_ppf|https://upstox.com/news/personal-finance/latest-updates/public-provident-fund-ppf-interest-rate-october-december-2026-can-it-change-expectation-withdrawal-rules/article-201115/|PPF|percent""".splitlines()]
