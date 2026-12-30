# cams_idcw — what was captured

- **Source:** CAMS - IDCW history (Selenium navigates, regex extracts)
- **URL:** https://www.camsonline.com/Investors/Transactions/Other-services/NAV&IDCW
- **Kind:** text   **Fetcher:** selenium
- **Rows extracted:** 6

- **row_pattern:** `^\|\s*(?P<idcw_date>\d{1,2}-[A-Za-z]{3}-\d{4})\s*\|\s*(?P<retail>[\d.,()]+)\s*\|\s*(?P<corporate>[\d.,()]+)\s*\|\s*$`

## First rows, as extracted

| idcw_date | retail | corporate |
| --- | --- | --- |
| 23-Apr-2026 | 8.64 | 8.64 |
| 16-Feb-2018 | 4 | 4 |
| 17-Feb-2017 | 4 | 4 |
| 18-Mar-2016 | 2.15 | 2.15 |
| 27-Jan-2014 | 2 | 2 |
| 22-Feb-2013 | 3 | 3 |

## The page, flattened to text (200 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
   | SCHEME CODE / NAME : PEDPZ / Tata Large Cap Fund Direct Plan - IDCW Payout |
   | NAV DATE : 24-Dec-2026 | NAV : 129.9886 | CHANGE : (1.089) |
   | NAV DATE | NAV | CHANGE | PREVIOUS DAY'S NAV |
   | 24-Dec-2026 | 129.9886 | (1.089) | 131.0776 |
   | 23-Dec-2026 | 131.0776 | 0.426 | 130.6516 |
   | 22-Dec-2026 | 130.6516 | (0.8659) | 131.5175 |
   | 21-Dec-2026 | 131.5175 | (0.9995) | 132.517 |
   | 18-Dec-2026 | 132.517 | 0.4574 | 132.0596 |
   | 17-Dec-2026 | 132.0596 | (0.128) | 132.1876 |
   | 16-Dec-2026 | 132.1876 | (0.7952) | 132.9828 |
   | 15-Dec-2026 | 132.9828 | (0.2444) | 133.2272 |
   | 14-Dec-2026 | 133.2272 | 0.2633 | 132.9639 |
   | 11-Dec-2026 | 132.9639 | 1.0973 | 131.8666 |
   | 10-Dec-2026 | 131.8666 | (1.018) | 132.8846 |
   | 09-Dec-2026 | 132.8846 | 0.0733 | 132.8113 |
   | 08-Dec-2026 | 132.8113 | (0.0959) | 132.9072 |
   | 07-Dec-2026 | 132.9072 | 0.714 | 132.1932 |
   | 04-Dec-2026 | 132.1932 | 0.2206 | 131.9726 |
   | 03-Dec-2026 | 131.9726 | 0.2118 | 131.7608 |
   | 02-Dec-2026 | 131.7608 | (0.8535) | 132.6143 |
   | 01-Dec-2026 | 132.6143 | (1.1256) | 133.7399 |
   | 30-Nov-2026 | 133.7399 | 2.8329 | 130.907 |
   | 27-Nov-2026 | 130.907 | (1.1927) | 132.0997 |
   | 26-Nov-2026 | 132.0997 | 0.244 | 131.8557 |
   | 25-Nov-2026 | 131.8557 | 1.5334 | 130.3223 |
   | 23-Nov-2026 | 130.3223 | (2.0481) | 132.3704 |
   | 20-Nov-2026 | 132.3704 | 1.4584 | 130.912 |
   | 19-Nov-2026 | 130.912 | 1.2164 | 129.6956 |
   | 18-Nov-2026 | 129.6956 | (0.8086) | 130.5042 |
   | 17-Nov-2026 | 130.5042 | 0.637 | 129.8672 |
   | 16-Nov-2026 | 129.8672 | 0.458 | 129.4092 |
   | 13-Nov-2026 | 129.4092 | (0.5318) | 129.941 |
   | 12-Nov-2026 | 129.941 | 0.4435 | 129.4975 |
   | 11-Nov-2026 | 129.4975 | 1.266 | 128.2315 |
   | 09-Nov-2026 | 128.2315 | 0.2311 | 128.0004 |
   | 06-Nov-2026 | 128.0004 | 1.7191 | 126.2813 |
   | 05-Nov-2026 | 126.2813 | 2.9734 | 123.3079 |
   | 04-Nov-2026 | 123.3079 | 0.9589 | 122.349 |
   | 03-Nov-2026 | 122.349 | 1.5938 | 120.7552 |
   | 02-Nov-2026 | 120.7552 | 1.5805 | 119.1747 |
   | 30-Oct-2026 | 119.1747 | 0.1936 | 118.9811 |
   | 29-Oct-2026 | 118.9811 | 1.3545 | 117.6266 |
   | 28-Oct-2026 | 117.6266 | (0.4168) | 118.0434 |
   | 27-Oct-2026 | 118.0434 | 0.4836 | 117.5598 |
   | 26-Oct-2026 | 117.5598 | 1.3172 | 116.2426 |
   | 23-Oct-2026 | 116.2426 | (0.8711) | 117.1137 |
   | 22-Oct-2026 | 117.1137 | (0.5323) | 117.646 |
   | 21-Oct-2026 | 117.646 | (0.8705) | 118.5165 |
   | 19-Oct-2026 | 118.5165 | (1.512) | 120.0285 |
   | 16-Oct-2026 | 120.0285 | 0.9169 | 119.1116 |
   | 15-Oct-2026 | 119.1116 | 1.4748 | 117.6368 |
   | 14-Oct-2026 | 117.6368 | (0.0988) | 117.7356 |
   | 13-Oct-2026 | 117.7356 | 1.4127 | 116.3229 |
   | 12-Oct-2026 | 116.3229 | (0.361) | 116.6839 |
   | 09-Oct-2026 | 116.6839 | 1.0406 | 115.6433 |
   | 08-Oct-2026 | 115.6433 | (2.3074) | 117.9507 |
   | 07-Oct-2026 | 117.9507 | (0.7639) | 118.7146 |
   | 06-Oct-2026 | 118.7146 | 1.3684 | 117.3462 |
   | 05-Oct-2026 | 117.3462 | 0.5574 | 116.7888 |
   | 01-Oct-2026 | 116.7888 | (0.786) | 117.5748 |
   | 30-Sep-2026 | 117.5748 | (0.0623) | 117.6371 |
   | 29-Sep-2026 | 117.6371 | (0.2827) | 117.9198 |
   | 28-Sep-2026 | 117.9198 | (1.9384) | 119.8582 |
   | 25-Sep-2026 | 119.8582 | 0.3173 | 119.5409 |
   | IDCW DATE | IDCW PER UNIT(RETAIL) | IDCW PER UNIT(CORPORATE) |
>> | 23-Apr-2026 | 8.64 | 8.64 |
      -> {'idcw_date': '23-Apr-2026', 'retail': '8.64', 'corporate': '8.64'}
>> | 16-Feb-2018 | 4 | 4 |
      -> {'idcw_date': '16-Feb-2018', 'retail': '4', 'corporate': '4'}
>> | 17-Feb-2017 | 4 | 4 |
      -> {'idcw_date': '17-Feb-2017', 'retail': '4', 'corporate': '4'}
>> | 18-Mar-2016 | 2.15 | 2.15 |
      -> {'idcw_date': '18-Mar-2016', 'retail': '2.15', 'corporate': '2.15'}
>> | 27-Jan-2014 | 2 | 2 |
      -> {'idcw_date': '27-Jan-2014', 'retail': '2', 'corporate': '2'}
>> | 22-Feb-2013 | 3 | 3 |
      -> {'idcw_date': '22-Feb-2013', 'retail': '3', 'corporate': '3'}
   MF Investors | SIF INVESTORS | Distributors / Ria | Businesses Home|About CAMS |Shareholder Relations|Careers|Contact usTransactionsTransactionsStatementsService RequestsSupportOther Services Transact Online KYC Paper-based Financial Transaction Requests Demat Account Holders Other Servicesarrow_backBackTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTata Mutual Fund Change Scheme NameDetailsReturnsLoads /FeesIDCWQuick LinksmyCAMSGoCorpdigiNFOCAS - CAMS+KFintechPortfolio Valuation StatementServices for MF InvestorsmyCAMS GoCorpeKYCCAMSPay eMandateCAS - CAMS + KFintechCapital Gain / LossDigital Bank Mandate ChangeNAV & IDCWTransmission HelpdeskInvestor TouchpointsFAQServices for Distributorsedge360eKYCDistributor Mailback ServicesService RequestsAMFI ServicesDistributor HelpdeskServices for BusinessesMutual FundsAlternatives ServicesPaymentsKYC-KRA ServicesAccount AggregatorDigital TransformationAI-driven Analytics & SolutionsLoan Against Mutual FundsReconciliationsInsurance Repository & ServicesCentral Recordkeeping Agency (NPS) Innovation SandboxWorking HoursMon - Fri: 9AM - 6PMSat: 9AM - 1PM(Closed on 2nd, 4th & 5th Sat. & all other non-business days)SupportCAMS LocationsContact UsAccessibilityKnowledge BaseInsightsInvestor Education VideosInside CAMSConnect with UsAbout CAMSOverviewAwardsEvent VideosShareholder RelationsCAMS in NewsCareersBusiness Enquiry@2026,Computer Age Management Services LimitedSitemapDisclaimer & Terms of UseData Access & Data Protection PolicyPrivacy PolicyCookie Policy
   MF Investors | SIF INVESTORS | Distributors / Ria | Businesses Home|About CAMS |Shareholder Relations|Careers|Contact us
   MF Investors | SIF INVESTORS | Distributors / Ria | Businesses
   MF Investors |
   SIF INVESTORS |
   Distributors / Ria |
   Businesses
   Home|About CAMS |Shareholder Relations|Careers|Contact us
   Home|
   About CAMS |
   Shareholder Relations|
   Careers|
   Contact us
   TransactionsTransactionsStatementsService RequestsSupportOther Services Transact Online KYC Paper-based Financial Transaction Requests Demat Account Holders Other Services
   TransactionsTransactionsStatementsService RequestsSupport
   Transactions
   Statements
   Service Requests
   Support
   Other Services Transact Online KYC Paper-based Financial Transaction Requests Demat Account Holders Other Services
   Other Services
   Transact Online KYC Paper-based Financial Transaction Requests Demat Account Holders Other Services
   Transact Online
   KYC
   Paper-based Financial Transaction Requests
   Demat Account Holders
   arrow_backBackTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTata Mutual Fund Change Scheme NameDetailsReturnsLoads /FeesIDCWQuick LinksmyCAMSGoCorpdigiNFOCAS - CAMS+KFintechPortfolio Valuation Statement
   arrow_backBackTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTata Mutual Fund Change Scheme NameDetailsReturnsLoads /FeesIDCW
   arrow_backBackTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated InvestorsTransaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated Investors
   arrow_backBack
   Transaction Status Enquiry
   NAV & IDCW
   NAV Subscription Service
   SMSBack SERVICE
   GSTIN
   SOP for Handling Incapacitated Investors
   Transaction Status EnquiryNAV & IDCWNAV Subscription ServiceSMSBack SERVICEGSTINSOP for Handling Incapacitated Investors
   Tata Mutual Fund Change Scheme NameDetailsReturnsLoads /FeesIDCW
   Tata Mutual Fund Change Scheme Name
   Tata Mutual Fund
   Change Scheme Name
   DetailsReturnsLoads /FeesIDCW
   Details
   Returns
   Loads /Fees
   IDCW
   Quick LinksmyCAMSGoCorpdigiNFOCAS - CAMS+KFintechPortfolio Valuation Statement
   Quick Links
   myCAMS
   GoCorp
   digiNFO
   CAS - CAMS+KFintech
   Portfolio Valuation Statement
   Services for MF InvestorsmyCAMS GoCorpeKYCCAMSPay eMandateCAS - CAMS + KFintechCapital Gain / LossDigital Bank Mandate ChangeNAV & IDCWTransmission HelpdeskInvestor TouchpointsFAQServices for Distributorsedge360eKYCDistributor Mailback ServicesService RequestsAMFI ServicesDistributor HelpdeskServices for BusinessesMutual FundsAlternatives ServicesPaymentsKYC-KRA ServicesAccount AggregatorDigital TransformationAI-driven Analytics & SolutionsLoan Against Mutual FundsReconciliationsInsurance Repository & ServicesCentral Recordkeeping Agency (NPS) Innovation SandboxWorking HoursMon - Fri: 9AM - 6PMSat: 9AM - 1PM(Closed on 2nd, 4th & 5th Sat. & all other non-business days)SupportCAMS LocationsContact UsAccessibilityKnowledge BaseInsightsInvestor Education VideosInside CAMSConnect with UsAbout CAMSOverviewAwardsEvent VideosShareholder RelationsCAMS in NewsCareersBusiness Enquiry
   Services for MF InvestorsmyCAMS GoCorpeKYCCAMSPay eMandateCAS - CAMS + KFintechCapital Gain / LossDigital Bank Mandate ChangeNAV & IDCWTransmission HelpdeskInvestor TouchpointsFAQ
   Services for MF Investors
   eKYC
   CAMSPay eMandate
   CAS - CAMS + KFintech
   Capital Gain / Loss
   Digital Bank Mandate Change
   Transmission Helpdesk
   Investor Touchpoints
   FAQ
   Services for Distributorsedge360eKYCDistributor Mailback ServicesService RequestsAMFI ServicesDistributor Helpdesk
   Services for Distributors
   edge360
   Distributor Mailback Services
   AMFI Services
   Distributor Helpdesk
   Services for BusinessesMutual FundsAlternatives ServicesPaymentsKYC-KRA ServicesAccount AggregatorDigital TransformationAI-driven Analytics & SolutionsLoan Against Mutual FundsReconciliationsInsurance Repository & ServicesCentral Recordkeeping Agency (NPS) Innovation Sandbox
   Services for Businesses
   Mutual Funds
   Alternatives Services
   Payments
   KYC-KRA Services
   Account Aggregator
   Digital Transformation
   AI-driven Analytics & Solutions
   Loan Against Mutual Funds
   Reconciliations
   Insurance Repository & Services
   Central Recordkeeping Agency (NPS)
   Innovation Sandbox
   Working HoursMon - Fri: 9AM - 6PMSat: 9AM - 1PM(Closed on 2nd, 4th & 5th Sat. & all other non-business days)SupportCAMS LocationsContact UsAccessibility
   Working Hours
   Mon - Fri: 9AM - 6PMSat: 9AM - 1PM(Closed on 2nd, 4th & 5th Sat. & all other non-business days)
   Mon - Fri: 9AM - 6PM
   Sat: 9AM - 1PM
   (Closed on 2nd, 4th & 5th Sat. & all other non-business days)
   CAMS Locations
   Contact Us
   Accessibility
   Knowledge BaseInsightsInvestor Education VideosInside CAMSConnect with Us
   Knowledge Base
   Insights
   Investor Education Videos
   Inside CAMS
   Connect with Us
   About CAMSOverviewAwardsEvent VideosShareholder RelationsCAMS in NewsCareersBusiness Enquiry
   About CAMS
   Overview
   Awards
   Event Videos
   Shareholder Relations
   CAMS in News
   Careers
   Business Enquiry
   @2026,Computer Age Management Services LimitedSitemapDisclaimer & Terms of UseData Access & Data Protection PolicyPrivacy PolicyCookie Policy
   @2026,Computer Age Management Services Limited
   SitemapDisclaimer & Terms of UseData Access & Data Protection PolicyPrivacy PolicyCookie Policy
   Sitemap
   Disclaimer & Terms of Use
   Data Access & Data Protection Policy
   Privacy Policy
   Cookie Policy
   Loading complete
   Hi! I am CAMS. Your Virtual Assistant
   close
   We use cookiesWe use cookies and similar technologies to provide essential platform functionality, improve your experience, and understand how our website is used. You can choose which cookies you allow. Please read the Cookie Policy, Terms and Conditions & Data Access and Data Protection Policy carefully before using this Site.Accept allEssential onlyManage preferencesPowered by
   We use cookiesWe use cookies and similar technologies to provide essential platform functionality, improve your experience, and understand how our website is used. You can choose which cookies you allow. Please read the Cookie Policy, Terms and Conditions & Data Access and Data Protection Policy carefully before using this Site.Accept allEssential onlyManage preferences
   We use cookiesWe use cookies and similar technologies to provide essential platform functionality, improve your experience, and understand how our website is used. You can choose which cookies you allow. Please read the Cookie Policy, Terms and Conditions & Data Access and Data Protection Policy carefully before using this Site.
   We use cookies
   We use cookies and similar technologies to provide essential platform functionality, improve your experience, and understand how our website is used. You can choose which cookies you allow. Please read the Cookie Policy, Terms and Conditions & Data Access and Data Protection Policy carefully before using this Site.
   Accept allEssential onlyManage preferences
   Accept allEssential only
   Manage preferences
   Powered by
   🍪×
```

**6 of 200 lines matched.**
