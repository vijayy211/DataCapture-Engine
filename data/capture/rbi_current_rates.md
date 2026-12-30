# rbi_current_rates — what was captured

- **Source:** RBI - Current rates (policy, exchange, lending)
- **URL:** https://www.rbi.org.in/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 29

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Policy Repo Rate | 6.00% |
| Standing Deposit Facility Rate | 5.75% |
| Marginal Standing Facility Rate | 6.25% |
| Bank Rate | 6.25% |
| Fixed Reverse Repo Rate | 3.35% |
| CRR | 3.00% |
| SLR | 18.00% |
| INR / 1 USD | 92.8311 |
| INR / 1 GBP | 118.5506 |
| INR / 1 EUR | 99.2074 |

## The page, flattened to text (328 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
>> | Policy Repo Rate | : 6.00% |
      -> {'label': 'Policy Repo Rate', 'value': '6.00%'}
>> | Standing Deposit Facility Rate | : 5.75% |
      -> {'label': 'Standing Deposit Facility Rate', 'value': '5.75%'}
>> | Marginal Standing Facility Rate | : 6.25% |
      -> {'label': 'Marginal Standing Facility Rate', 'value': '6.25%'}
>> | Bank Rate | : 6.25% |
      -> {'label': 'Bank Rate', 'value': '6.25%'}
>> | Fixed Reverse Repo Rate | : 3.35% |
      -> {'label': 'Fixed Reverse Repo Rate', 'value': '3.35%'}
>> | CRR | : 3.00% |
      -> {'label': 'CRR', 'value': '3.00%'}
>> | SLR | : 18.00% |
      -> {'label': 'SLR', 'value': '18.00%'}
>> | INR / 1 USD | : 92.8311 |
      -> {'label': 'INR / 1 USD', 'value': '92.8311'}
>> | INR / 1 GBP | : 118.5506 |
      -> {'label': 'INR / 1 GBP', 'value': '118.5506'}
>> | INR / 1 EUR | : 99.2074 |
      -> {'label': 'INR / 1 EUR', 'value': '99.2074'}
>> | INR / 100 JPY | : 57.3500 |
      -> {'label': 'INR / 100 JPY', 'value': '57.3500'}
>> | INR / 1 AED | : 25.2746 |
      -> {'label': 'INR / 1 AED', 'value': '25.2746'}
>> | INR / 10000 IDR | : 50.3524 |
      -> {'label': 'INR / 10000 IDR', 'value': '50.3524'}
>> | INR / 1 RUB* | : 1.1307 |
      -> {'label': 'INR / 1 RUB*', 'value': '1.1307'}
>> | Base Rate | : 8.40% - 10.20% |
      -> {'label': 'Base Rate', 'value': '8.40% - 10.20%'}
>> | MCLR (Overnight) | : 7.95% - 8.20% |
      -> {'label': 'MCLR (Overnight)', 'value': '7.95% - 8.20%'}
>> | Savings Deposit Rate | : 2.50% |
      -> {'label': 'Savings Deposit Rate', 'value': '2.50%'}
>> | Term Deposit Rate > 1 Year | : 6.00% - 7.15% |
      -> {'label': 'Term Deposit Rate > 1 Year', 'value': '6.00% - 7.15%'}
>> | Call Rates | : 4.80% - 6.30% * |
      -> {'label': 'Call Rates', 'value': '4.80% - 6.30% *'}
>> | 6.20% GS 2029 | : 6.8404% # |
      -> {'label': '6.20% GS 2029', 'value': '6.8404% #'}
>> | 6.53% GS 2031 | : 7.1257% # |
      -> {'label': '6.53% GS 2031', 'value': '7.1257% #'}
>> | 6.94% GS 2036 | : 7.2472% # |
      -> {'label': '6.94% GS 2036', 'value': '7.2472% #'}
>> | 7.06% GS 2041 | : 7.4032% # |
      -> {'label': '7.06% GS 2041', 'value': '7.4032% #'}
>> | 7.63% GS 2056 | : 7.7813% # |
      -> {'label': '7.63% GS 2056', 'value': '7.7813% #'}
>> | 91 day T-bills | : 6.1077%* |
      -> {'label': '91 day T-bills', 'value': '6.1077%*'}
>> | 182 day T-bills | : -%* |
      -> {'label': '182 day T-bills', 'value': '-%*'}
>> | 364 day T-bills | : -%* |
      -> {'label': '364 day T-bills', 'value': '-%*'}
>> | S&P BSE Sensex | : 82965.33 * |
      -> {'label': 'S&P BSE Sensex', 'value': '82965.33 *'}
>> | Nifty 50 | : 25526.00 * |
      -> {'label': 'Nifty 50', 'value': '25526.00 *'}
   भारतीय रिज़र्व बैंक की आधिकारिक वेबसाइट में आपका स्वागत है Welcome to official website of Reserve Bank of India वेबसाइट देखने के लिए अपनी पसंदीदा भाषा का चयन करें Select your Preferred Language to Access the Website मेरा चयनित विकल्प याद रखें / Remember my choice हिंदी English X
   भारतीय रिज़र्व बैंक की आधिकारिक वेबसाइट में आपका स्वागत है
   Welcome to official website of Reserve Bank of India
   मेरा चयनित विकल्प याद रखें / Remember my choice
   हिंदी English
   Skip to main content | Not Pressed Change Language हिंदी
   Skip to main content |
   Not Pressed Change Language हिंदी
   Not Pressed
   Change Language हिंदी
   Search the Website Search
   Home About Us ▼ About Us Organisation & Functions ▶ Organisation Structure Departments Offices Training Establishment ▶ College of Agricultural Banking Reserve Bank Staff College College of Supervisors RBI's Functions and Working Governors Deputy Governors Executive Directors Media Kit Communication Policy of RBI Sources of Information ▶ Annual Publications Half-yearly Publications Quarterly Publications Monthly Publications Weekly Publications Occasional Publications SDDS NSDP Data Releases Publications available on Subscription General Information RBI History Museum ▶ The RBI Museum RBI Monetary Museum Notifications ▼ Notifications Master Directions Master Circulars Amendment Directions Draft Notifications/Guidelines ▶ Draft Notifications/Guidelines Draft Directions (RE-wise) Index To RBI Circulars Standalone Circulars Circulars Withdrawn Press Releases Speeches & Media Interactions ▼ Speeches Media Interactions Memorial Lectures Podcasts Publications ▼ Biennial Annual Half-Yearly Quarterly Bi-monthly Monthly Weekly Occasional Reports Working Papers Legal Framework ▼ Act Rules Regulations Schemes Research ▼ External Research Schemes RBI Occasional Papers Working Papers RBI Bulletin History DRG Studies KLEMS State Statistics and Finances Statistics ▼ Data Releases Database on Indian Economy Public Debt Statistics Regulatory Reporting ▼ List of Returns Data Definition Validation rules/ Taxonomy List of RBI Reporting Portals FAQs of RBI Reporting Portals
   Home
   About Us ▼ About Us Organisation & Functions ▶ Organisation Structure Departments Offices Training Establishment ▶ College of Agricultural Banking Reserve Bank Staff College College of Supervisors RBI's Functions and Working Governors Deputy Governors Executive Directors Media Kit Communication Policy of RBI Sources of Information ▶ Annual Publications Half-yearly Publications Quarterly Publications Monthly Publications Weekly Publications Occasional Publications SDDS NSDP Data Releases Publications available on Subscription General Information RBI History Museum ▶ The RBI Museum RBI Monetary Museum
   About Us
   Organisation & Functions ▶ Organisation Structure Departments Offices Training Establishment ▶ College of Agricultural Banking Reserve Bank Staff College College of Supervisors RBI's Functions and Working Governors Deputy Governors Executive Directors
   Organisation Structure
   Departments
   Offices
   Training Establishment ▶ College of Agricultural Banking Reserve Bank Staff College College of Supervisors
   College of Agricultural Banking
   Reserve Bank Staff College
   College of Supervisors
   RBI's Functions and Working
   Governors
   Deputy Governors
   Executive Directors
   Media Kit
   Communication Policy of RBI
   Sources of Information ▶ Annual Publications Half-yearly Publications Quarterly Publications Monthly Publications Weekly Publications Occasional Publications SDDS NSDP Data Releases Publications available on Subscription General Information
   Annual Publications
   Half-yearly Publications
   Quarterly Publications
   Monthly Publications
   Weekly Publications
   Occasional Publications
   SDDS
   NSDP
   Data Releases
   Publications available on Subscription
   General Information
   RBI History
   Museum ▶ The RBI Museum RBI Monetary Museum
   The RBI Museum
   RBI Monetary Museum
   Notifications ▼ Notifications Master Directions Master Circulars Amendment Directions Draft Notifications/Guidelines ▶ Draft Notifications/Guidelines Draft Directions (RE-wise) Index To RBI Circulars Standalone Circulars Circulars Withdrawn
   Notifications
   Master Directions
   Master Circulars
   Amendment Directions
   Draft Notifications/Guidelines ▶ Draft Notifications/Guidelines Draft Directions (RE-wise)
   Draft Notifications/Guidelines
   Draft Directions (RE-wise)
   Index To RBI Circulars
   Standalone Circulars
   Circulars Withdrawn
   Press Releases
   Speeches & Media Interactions ▼ Speeches Media Interactions Memorial Lectures Podcasts
   Speeches
   Media Interactions
   Memorial Lectures
   Podcasts
   Publications ▼ Biennial Annual Half-Yearly Quarterly Bi-monthly Monthly Weekly Occasional Reports Working Papers
   Biennial
   Annual
   Half-Yearly
   Quarterly
   Bi-monthly
   Monthly
   Weekly
   Occasional
   Reports
   Working Papers
   Legal Framework ▼ Act Rules Regulations Schemes
   Act
   Rules
   Regulations
   Schemes
   Research ▼ External Research Schemes RBI Occasional Papers Working Papers RBI Bulletin History DRG Studies KLEMS State Statistics and Finances
   External Research Schemes
   RBI Occasional Papers
   RBI Bulletin
   History
   DRG Studies
   KLEMS
   State Statistics and Finances
   Statistics ▼ Data Releases Database on Indian Economy Public Debt Statistics
   Database on Indian Economy
   Public Debt Statistics
   Regulatory Reporting ▼ List of Returns Data Definition Validation rules/ Taxonomy List of RBI Reporting Portals FAQs of RBI Reporting Portals
   List of Returns
   Data Definition
   Validation rules/ Taxonomy
   List of RBI Reporting Portals
   FAQs of RBI Reporting Portals
   ► ⏸ Home-Reserve Bank of India PREAMBLE “to regulate the issue of Bank notes and keeping of reserves with a view to securing monetary stability in India and generally to operate the currency and credit system of the country to its advantage; to have a modern monetary policy framework to meet the challenge of an increasingly complex economy, to maintain price stability while keeping in mind the objective of growth.”
   ► ⏸
   Home-Reserve Bank of India PREAMBLE “to regulate the issue of Bank notes and keeping of reserves with a view to securing monetary stability in India and generally to operate the currency and credit system of the country to its advantage; to have a modern monetary policy framework to meet the challenge of an increasingly complex economy, to maintain price stability while keeping in mind the objective of growth.”
   Home-Reserve Bank of India
   PREAMBLE
   “to regulate the issue of Bank notes and keeping of reserves with a view to securing monetary stability in India and generally to operate the currency and credit system of the country to its advantage; to have a modern monetary policy framework to meet the challenge of an increasingly complex economy, to maintain price stability while keeping in mind the objective of growth.”
   1. Current Rates Policy Rates Reserve Ratios Exchange Rates (As at 1.00pm of December 24, 2026) *(As at 3.00pm of December 24, 2026) (Source : FBIL) Archives Lending / Deposit Rates Market Trends Money Market * as on December 23, 2026 Government Securities Market * cut-off at the last auction # as on December 23, 2026 Capital Market * as on December 23, 2026 2.Connect 2 Regulate Connect 2 Regulate 3. RBI Regulated Entities RBI Regulated Entities What's New SectionsUpdated Today Citizen's Corner ReKYC RBI Bulletin – December 2026Reserve Bank of India (Payment Systems – Miscellaneous) Directions, 2026Reserve Bank of India (Digital Payments – Customer Protection) Directions, 2026Reserve Bank of India (Payment Systems – Operational Governance) Directions, 2026RBI Issues Amendment Directions harmonising and consolidating Control Functions34th Meeting of the FSDC Sub-CommitteeRBI issues Reserve Bank of India (Secondary Market Transactions in Government Securities) Directions, 2026171st Special SLBC Meeting for the State of RajasthanMinutes of the Monetary Policy Committee Meeting, December 2 to 4, 2026626th Meeting of Central Board of the Reserve Bank of IndiaGovernor’s Interaction with MSMEs and BanksRBI Issues Amendment Directions on ‘Branch Authorisation’RBI issues Draft Amendment Directions on ‘Internal Grievance Redress Mechanism’Final Directions on Concentration Norms of RCBsDevelopments in India’s Balance of Payments for the Month of October 2026Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of Shareholding or Control) Amendment Directions, 2026”Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026Second Meeting of Payments Regulatory BoardReport of the Expert Committee on Quantum Secure and Adaptive Financial Ecosystem (Q-SAFE) on Quantum TechnologyRBI issues Draft Amendment Directions for ‘Disclosure of Interest Rates on Loans by Regulated Entities’RBI invites public comments on the draft Framework for Issuance of Bonds by banksReserve Bank of India (Non-resident Investment in Debt Instruments) Directions, 2026Penal Interest on shortfall in CRR and SLR requirements - Change in Bank RateStanding Liquidity Facility for Primary DealersStatement on Developmental and Regulatory Policies December 4, 2026Governor’s Statement, December 4, 2026Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026Master Direction - Risk Management and Inter-Bank DealingsRisk Management and Inter-Bank Dealings - Foreign Exchange Risk Reserve (FERR) – AmendmentRBI issues ‘Guidance on Regulatory Principles for Model Risk Management, 2026’RBI issues Reserve Bank of India (Universal Banks – Licensing) Amendment Guidelines, 2026 on Voluntary transition of Small Finance Banks to Universal BanksTransparency in Cross-border and FX Transactions: Disclosure by ADsRBI invites public comments on the Draft “Reserve Bank of India (Treatment of Wilful Defaulters and Large Defaulters) Directions, 2026”RBI invites public comments on the draft Amendment Directions for review of deposit acceptance norms for NBFCs and HFCsRBI releases Annual Report of Ombudsman Scheme, 2025-26India’s Debt Markets: Shaping the Next Chapter - Address by Shri Rohit Jain, Deputy Governor, Reserve Bank of India, at the FIMMDA Connect Event in Mumbai on December 1, 2026Recruitment related AnnouncementsViewMore what’s new items RBI Kehta Hai Indian Currency Citizen's Charter Complaints RBI Regulated Entities Opportunities @RBI Bank Holidays Right to Information Act Banking Glossary Contact Us DLA’s deployed by Regulated Entities Your Money, Your Right Unclaimed Assets - Booklet Functionwise Sites Monetary Policy Overview Monetary Policy Statements Notifications Press Release Speeches Banker to Governments and Banks Overview Notifications Press Release Speeches FAQs Glossary Currency Management Overview Notifications Press Release Speeches Currency Data FAQs Right to Information Act- Disclosure log Indian Currency MANI-Mobile Aided Note Identifier All You Wanted To Know About SBNs Mint Street Memos History/Records Consumer Education and Protection Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Customer For Common Person Debt Management Overview Notifications Forms Press Release Speeches FAQs Public Debt Statistics Enforcement Overview Notifications Press Release External Investments and Operations Overview Press Release Statistics Financial Inclusion and Development Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Watch History/Records Financial Stability Analysis Overview Press Release Speeches Reports FinTech Overview Notifications Press Release Speeches FAQs Publications / Forms Publications Forms RBI Initiatives Regulatory Sandbox Inter- operable Regulatory Sandbox Reserve Bank Innovation Hub HaRBInger 2021 HaRBInger 2023 HaRBInger 2024 HaRBInger 2025 G20 TechSprint 2023 Foreign Exchange Management Overview Rules Regulations Master Directions Circulars Forms Press Release Speeches FAQs Right to Information Act- Disclosure log FEMA History/Records International Relations Overview Press Release Speeches Reports and Publications Payment and Settlement Systems Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Banks/FIs Payments Data History/Records Regulation Master Directions Standalone Circulars Master Circulars Draft Directions (RE Wise) Amendment Directions Circulars Withdrawn Commercial Banking Overview Sustainable Finance Forms Press Release Right to Information Act- Disclosure log For Bankers History/Records Co-operative Banking Overview Forms Press Release Right to Information Act- Disclosure log History/Records Non-Banking Overview Forms Press Release Right to Information Act- Disclosure log NBFCs History/Records DEA Fund List Of Documents List Of Entities Handbook on Regulations at a Glance Framework for Formulation of Regulations Supervision Master Directions Circulars Withdrawn Research Overview Notifications Forms Press Release Working Papers Speeches FAQs Research Portal
   1. Current Rates Policy Rates Reserve Ratios Exchange Rates (As at 1.00pm of December 24, 2026) *(As at 3.00pm of December 24, 2026) (Source : FBIL) Archives Lending / Deposit Rates Market Trends Money Market * as on December 23, 2026 Government Securities Market * cut-off at the last auction # as on December 23, 2026 Capital Market * as on December 23, 2026 2.Connect 2 Regulate Connect 2 Regulate 3. RBI Regulated Entities RBI Regulated Entities
   1. Current Rates
   Policy Rates Reserve Ratios Exchange Rates (As at 1.00pm of December 24, 2026) *(As at 3.00pm of December 24, 2026) (Source : FBIL) Archives Lending / Deposit Rates Market Trends Money Market * as on December 23, 2026 Government Securities Market * cut-off at the last auction # as on December 23, 2026 Capital Market * as on December 23, 2026
   Policy Rates
   Reserve Ratios
   Exchange Rates
   (As at 1.00pm of December 24, 2026) *(As at 3.00pm of December 24, 2026) (Source : FBIL) Archives
   (As at 1.00pm of December 24, 2026)
   *(As at 3.00pm of December 24, 2026)
   (Source : FBIL)
   Archives
   Lending / Deposit Rates
   Market Trends
   Money Market * as on December 23, 2026 Government Securities Market * cut-off at the last auction # as on December 23, 2026 Capital Market * as on December 23, 2026
   Money Market
   * as on December 23, 2026
   Government Securities Market
   * cut-off at the last auction # as on December 23, 2026
   * cut-off at the last auction
   # as on December 23, 2026
   Capital Market
   2.Connect 2 Regulate
   Connect 2 Regulate
   3. RBI Regulated Entities
   RBI Regulated Entities
   What's New SectionsUpdated Today Citizen's Corner ReKYC RBI Bulletin – December 2026Reserve Bank of India (Payment Systems – Miscellaneous) Directions, 2026Reserve Bank of India (Digital Payments – Customer Protection) Directions, 2026Reserve Bank of India (Payment Systems – Operational Governance) Directions, 2026RBI Issues Amendment Directions harmonising and consolidating Control Functions34th Meeting of the FSDC Sub-CommitteeRBI issues Reserve Bank of India (Secondary Market Transactions in Government Securities) Directions, 2026171st Special SLBC Meeting for the State of RajasthanMinutes of the Monetary Policy Committee Meeting, December 2 to 4, 2026626th Meeting of Central Board of the Reserve Bank of IndiaGovernor’s Interaction with MSMEs and BanksRBI Issues Amendment Directions on ‘Branch Authorisation’RBI issues Draft Amendment Directions on ‘Internal Grievance Redress Mechanism’Final Directions on Concentration Norms of RCBsDevelopments in India’s Balance of Payments for the Month of October 2026Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of Shareholding or Control) Amendment Directions, 2026”Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026Second Meeting of Payments Regulatory BoardReport of the Expert Committee on Quantum Secure and Adaptive Financial Ecosystem (Q-SAFE) on Quantum TechnologyRBI issues Draft Amendment Directions for ‘Disclosure of Interest Rates on Loans by Regulated Entities’RBI invites public comments on the draft Framework for Issuance of Bonds by banksReserve Bank of India (Non-resident Investment in Debt Instruments) Directions, 2026Penal Interest on shortfall in CRR and SLR requirements - Change in Bank RateStanding Liquidity Facility for Primary DealersStatement on Developmental and Regulatory Policies December 4, 2026Governor’s Statement, December 4, 2026Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026Master Direction - Risk Management and Inter-Bank DealingsRisk Management and Inter-Bank Dealings - Foreign Exchange Risk Reserve (FERR) – AmendmentRBI issues ‘Guidance on Regulatory Principles for Model Risk Management, 2026’RBI issues Reserve Bank of India (Universal Banks – Licensing) Amendment Guidelines, 2026 on Voluntary transition of Small Finance Banks to Universal BanksTransparency in Cross-border and FX Transactions: Disclosure by ADsRBI invites public comments on the Draft “Reserve Bank of India (Treatment of Wilful Defaulters and Large Defaulters) Directions, 2026”RBI invites public comments on the draft Amendment Directions for review of deposit acceptance norms for NBFCs and HFCsRBI releases Annual Report of Ombudsman Scheme, 2025-26India’s Debt Markets: Shaping the Next Chapter - Address by Shri Rohit Jain, Deputy Governor, Reserve Bank of India, at the FIMMDA Connect Event in Mumbai on December 1, 2026Recruitment related AnnouncementsViewMore what’s new items RBI Kehta Hai Indian Currency Citizen's Charter Complaints RBI Regulated Entities Opportunities @RBI Bank Holidays Right to Information Act Banking Glossary Contact Us DLA’s deployed by Regulated Entities Your Money, Your Right Unclaimed Assets - Booklet
   What's New
   SectionsUpdated Today
   Citizen's Corner
   ReKYC
   RBI Bulletin – December 2026Reserve Bank of India (Payment Systems – Miscellaneous) Directions, 2026Reserve Bank of India (Digital Payments – Customer Protection) Directions, 2026Reserve Bank of India (Payment Systems – Operational Governance) Directions, 2026RBI Issues Amendment Directions harmonising and consolidating Control Functions34th Meeting of the FSDC Sub-CommitteeRBI issues Reserve Bank of India (Secondary Market Transactions in Government Securities) Directions, 2026171st Special SLBC Meeting for the State of RajasthanMinutes of the Monetary Policy Committee Meeting, December 2 to 4, 2026626th Meeting of Central Board of the Reserve Bank of IndiaGovernor’s Interaction with MSMEs and BanksRBI Issues Amendment Directions on ‘Branch Authorisation’RBI issues Draft Amendment Directions on ‘Internal Grievance Redress Mechanism’Final Directions on Concentration Norms of RCBsDevelopments in India’s Balance of Payments for the Month of October 2026Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of Shareholding or Control) Amendment Directions, 2026”Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026Second Meeting of Payments Regulatory BoardReport of the Expert Committee on Quantum Secure and Adaptive Financial Ecosystem (Q-SAFE) on Quantum TechnologyRBI issues Draft Amendment Directions for ‘Disclosure of Interest Rates on Loans by Regulated Entities’RBI invites public comments on the draft Framework for Issuance of Bonds by banksReserve Bank of India (Non-resident Investment in Debt Instruments) Directions, 2026Penal Interest on shortfall in CRR and SLR requirements - Change in Bank RateStanding Liquidity Facility for Primary DealersStatement on Developmental and Regulatory Policies December 4, 2026Governor’s Statement, December 4, 2026Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026Master Direction - Risk Management and Inter-Bank DealingsRisk Management and Inter-Bank Dealings - Foreign Exchange Risk Reserve (FERR) – AmendmentRBI issues ‘Guidance on Regulatory Principles for Model Risk Management, 2026’RBI issues Reserve Bank of India (Universal Banks – Licensing) Amendment Guidelines, 2026 on Voluntary transition of Small Finance Banks to Universal BanksTransparency in Cross-border and FX Transactions: Disclosure by ADsRBI invites public comments on the Draft “Reserve Bank of India (Treatment of Wilful Defaulters and Large Defaulters) Directions, 2026”RBI invites public comments on the draft Amendment Directions for review of deposit acceptance norms for NBFCs and HFCsRBI releases Annual Report of Ombudsman Scheme, 2025-26India’s Debt Markets: Shaping the Next Chapter - Address by Shri Rohit Jain, Deputy Governor, Reserve Bank of India, at the FIMMDA Connect Event in Mumbai on December 1, 2026Recruitment related AnnouncementsViewMore what’s new items RBI Kehta Hai Indian Currency Citizen's Charter Complaints RBI Regulated Entities Opportunities @RBI Bank Holidays Right to Information Act Banking Glossary Contact Us DLA’s deployed by Regulated Entities Your Money, Your Right Unclaimed Assets - Booklet
   RBI Bulletin – December 2026Reserve Bank of India (Payment Systems – Miscellaneous) Directions, 2026Reserve Bank of India (Digital Payments – Customer Protection) Directions, 2026Reserve Bank of India (Payment Systems – Operational Governance) Directions, 2026RBI Issues Amendment Directions harmonising and consolidating Control Functions34th Meeting of the FSDC Sub-CommitteeRBI issues Reserve Bank of India (Secondary Market Transactions in Government Securities) Directions, 2026171st Special SLBC Meeting for the State of RajasthanMinutes of the Monetary Policy Committee Meeting, December 2 to 4, 2026626th Meeting of Central Board of the Reserve Bank of IndiaGovernor’s Interaction with MSMEs and BanksRBI Issues Amendment Directions on ‘Branch Authorisation’RBI issues Draft Amendment Directions on ‘Internal Grievance Redress Mechanism’Final Directions on Concentration Norms of RCBsDevelopments in India’s Balance of Payments for the Month of October 2026Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of Shareholding or Control) Amendment Directions, 2026”Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026Second Meeting of Payments Regulatory BoardReport of the Expert Committee on Quantum Secure and Adaptive Financial Ecosystem (Q-SAFE) on Quantum TechnologyRBI issues Draft Amendment Directions for ‘Disclosure of Interest Rates on Loans by Regulated Entities’RBI invites public comments on the draft Framework for Issuance of Bonds by banksReserve Bank of India (Non-resident Investment in Debt Instruments) Directions, 2026Penal Interest on shortfall in CRR and SLR requirements - Change in Bank RateStanding Liquidity Facility for Primary DealersStatement on Developmental and Regulatory Policies December 4, 2026Governor’s Statement, December 4, 2026Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026Master Direction - Risk Management and Inter-Bank DealingsRisk Management and Inter-Bank Dealings - Foreign Exchange Risk Reserve (FERR) – AmendmentRBI issues ‘Guidance on Regulatory Principles for Model Risk Management, 2026’RBI issues Reserve Bank of India (Universal Banks – Licensing) Amendment Guidelines, 2026 on Voluntary transition of Small Finance Banks to Universal BanksTransparency in Cross-border and FX Transactions: Disclosure by ADsRBI invites public comments on the Draft “Reserve Bank of India (Treatment of Wilful Defaulters and Large Defaulters) Directions, 2026”RBI invites public comments on the draft Amendment Directions for review of deposit acceptance norms for NBFCs and HFCsRBI releases Annual Report of Ombudsman Scheme, 2025-26India’s Debt Markets: Shaping the Next Chapter - Address by Shri Rohit Jain, Deputy Governor, Reserve Bank of India, at the FIMMDA Connect Event in Mumbai on December 1, 2026Recruitment related AnnouncementsViewMore what’s new items
   RBI Bulletin – December 2026
   Reserve Bank of India (Payment Systems – Miscellaneous) Directions, 2026
   Reserve Bank of India (Digital Payments – Customer Protection) Directions, 2026
   Reserve Bank of India (Payment Systems – Operational Governance) Directions, 2026
   RBI Issues Amendment Directions harmonising and consolidating Control Functions
   34th Meeting of the FSDC Sub-Committee
   RBI issues Reserve Bank of India (Secondary Market Transactions in Government Securities) Directions, 2026
   171st Special SLBC Meeting for the State of Rajasthan
   Minutes of the Monetary Policy Committee Meeting, December 2 to 4, 2026
   626th Meeting of Central Board of the Reserve Bank of India
   Governor’s Interaction with MSMEs and Banks
   RBI Issues Amendment Directions on ‘Branch Authorisation’
   RBI issues Draft Amendment Directions on ‘Internal Grievance Redress Mechanism’
   Final Directions on Concentration Norms of RCBs
   Developments in India’s Balance of Payments for the Month of October 2026
   Reserve Bank invites public comments on the draft “Reserve Bank of India (Non-Banking Financial Companies – Acquisition of Shareholding or Control) Amendment Directions, 2026”
   Guidance on Responsible Adoption of Artificial Intelligence (RAAI Guidance) in the Financial Sector, 2026
   Second Meeting of Payments Regulatory Board
   Report of the Expert Committee on Quantum Secure and Adaptive Financial Ecosystem (Q-SAFE) on Quantum Technology
   RBI issues Draft Amendment Directions for ‘Disclosure of Interest Rates on Loans by Regulated Entities’
   RBI invites public comments on the draft Framework for Issuance of Bonds by banks
   Reserve Bank of India (Non-resident Investment in Debt Instruments) Directions, 2026
   Penal Interest on shortfall in CRR and SLR requirements - Change in Bank Rate
   Standing Liquidity Facility for Primary Dealers
   Statement on Developmental and Regulatory Policies December 4, 2026
   Governor’s Statement, December 4, 2026
   Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026
   Master Direction - Risk Management and Inter-Bank Dealings
   Risk Management and Inter-Bank Dealings - Foreign Exchange Risk Reserve (FERR) – Amendment
   RBI issues ‘Guidance on Regulatory Principles for Model Risk Management, 2026’
   RBI issues Reserve Bank of India (Universal Banks – Licensing) Amendment Guidelines, 2026 on Voluntary transition of Small Finance Banks to Universal Banks
   Transparency in Cross-border and FX Transactions: Disclosure by ADs
   RBI invites public comments on the Draft “Reserve Bank of India (Treatment of Wilful Defaulters and Large Defaulters) Directions, 2026”
   RBI invites public comments on the draft Amendment Directions for review of deposit acceptance norms for NBFCs and HFCs
   RBI releases Annual Report of Ombudsman Scheme, 2025-26
   India’s Debt Markets: Shaping the Next Chapter - Address by Shri Rohit Jain, Deputy Governor, Reserve Bank of India, at the FIMMDA Connect Event in Mumbai on December 1, 2026
   Recruitment related Announcements
   ViewMore what’s new items
   RBI Kehta Hai Indian Currency Citizen's Charter Complaints RBI Regulated Entities Opportunities @RBI Bank Holidays Right to Information Act Banking Glossary Contact Us DLA’s deployed by Regulated Entities
   RBI Kehta Hai
   Indian Currency
   Citizen's Charter
   Complaints
   Opportunities @RBI
   Bank Holidays
   Right to Information Act
   Banking Glossary
   Contact Us
   DLA’s deployed by Regulated Entities
   Your Money, Your Right Unclaimed Assets - Booklet
   Your Money, Your Right
   Unclaimed Assets - Booklet
   Functionwise Sites Monetary Policy Overview Monetary Policy Statements Notifications Press Release Speeches Banker to Governments and Banks Overview Notifications Press Release Speeches FAQs Glossary Currency Management Overview Notifications Press Release Speeches Currency Data FAQs Right to Information Act- Disclosure log Indian Currency MANI-Mobile Aided Note Identifier All You Wanted To Know About SBNs Mint Street Memos History/Records Consumer Education and Protection Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Customer For Common Person Debt Management Overview Notifications Forms Press Release Speeches FAQs Public Debt Statistics Enforcement Overview Notifications Press Release External Investments and Operations Overview Press Release Statistics Financial Inclusion and Development Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Watch History/Records Financial Stability Analysis Overview Press Release Speeches Reports FinTech Overview Notifications Press Release Speeches FAQs Publications / Forms Publications Forms RBI Initiatives Regulatory Sandbox Inter- operable Regulatory Sandbox Reserve Bank Innovation Hub HaRBInger 2021 HaRBInger 2023 HaRBInger 2024 HaRBInger 2025 G20 TechSprint 2023 Foreign Exchange Management Overview Rules Regulations Master Directions Circulars Forms Press Release Speeches FAQs Right to Information Act- Disclosure log FEMA History/Records International Relations Overview Press Release Speeches Reports and Publications Payment and Settlement Systems Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Banks/FIs Payments Data History/Records Regulation Master Directions Standalone Circulars Master Circulars Draft Directions (RE Wise) Amendment Directions Circulars Withdrawn Commercial Banking Overview Sustainable Finance Forms Press Release Right to Information Act- Disclosure log For Bankers History/Records Co-operative Banking Overview Forms Press Release Right to Information Act- Disclosure log History/Records Non-Banking Overview Forms Press Release Right to Information Act- Disclosure log NBFCs History/Records DEA Fund List Of Documents List Of Entities Handbook on Regulations at a Glance Framework for Formulation of Regulations Supervision Master Directions Circulars Withdrawn Research Overview Notifications Forms Press Release Working Papers Speeches FAQs Research Portal
   Functionwise Sites
   Monetary Policy Overview Monetary Policy Statements Notifications Press Release Speeches Banker to Governments and Banks Overview Notifications Press Release Speeches FAQs Glossary Currency Management Overview Notifications Press Release Speeches Currency Data FAQs Right to Information Act- Disclosure log Indian Currency MANI-Mobile Aided Note Identifier All You Wanted To Know About SBNs Mint Street Memos History/Records Consumer Education and Protection Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Customer For Common Person Debt Management Overview Notifications Forms Press Release Speeches FAQs Public Debt Statistics Enforcement Overview Notifications Press Release External Investments and Operations Overview Press Release Statistics Financial Inclusion and Development Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Watch History/Records Financial Stability Analysis Overview Press Release Speeches Reports FinTech Overview Notifications Press Release Speeches FAQs Publications / Forms Publications Forms RBI Initiatives Regulatory Sandbox Inter- operable Regulatory Sandbox Reserve Bank Innovation Hub HaRBInger 2021 HaRBInger 2023 HaRBInger 2024 HaRBInger 2025 G20 TechSprint 2023 Foreign Exchange Management Overview Rules Regulations Master Directions Circulars Forms Press Release Speeches FAQs Right to Information Act- Disclosure log FEMA History/Records International Relations Overview Press Release Speeches Reports and Publications Payment and Settlement Systems Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Banks/FIs Payments Data History/Records Regulation Master Directions Standalone Circulars Master Circulars Draft Directions (RE Wise) Amendment Directions Circulars Withdrawn Commercial Banking Overview Sustainable Finance Forms Press Release Right to Information Act- Disclosure log For Bankers History/Records Co-operative Banking Overview Forms Press Release Right to Information Act- Disclosure log History/Records Non-Banking Overview Forms Press Release Right to Information Act- Disclosure log NBFCs History/Records DEA Fund List Of Documents List Of Entities Handbook on Regulations at a Glance Framework for Formulation of Regulations Supervision Master Directions Circulars Withdrawn Research Overview Notifications Forms Press Release Working Papers Speeches FAQs Research Portal
   Monetary Policy
   Overview Monetary Policy Statements Notifications Press Release Speeches
   Overview
   Monetary Policy Statements
   Press Release
   Banker to Governments and Banks
   Overview Notifications Press Release Speeches FAQs Glossary
   FAQs
   Glossary
   Currency Management
   Overview Notifications Press Release Speeches Currency Data FAQs Right to Information Act- Disclosure log Indian Currency MANI-Mobile Aided Note Identifier All You Wanted To Know About SBNs Mint Street Memos History/Records
   Currency Data
   Right to Information Act- Disclosure log
   MANI-Mobile Aided Note Identifier
   All You Wanted To Know About SBNs
   Mint Street Memos
   History/Records
   Consumer Education and Protection
   Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Customer For Common Person
   Information Useful to Customer
   For Common Person
   Debt Management
   Overview Notifications Forms Press Release Speeches FAQs Public Debt Statistics
   Forms
   Enforcement
   Overview Notifications Press Release
   External Investments and Operations
   Overview Press Release Statistics
   Statistics
   Financial Inclusion and Development
   Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log
   Financial Markets
   Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Financial Markets Watch History/Records
   Financial Markets Watch
   Financial Stability Analysis
   Overview Press Release Speeches Reports
   FinTech
   Overview Notifications Press Release Speeches FAQs Publications / Forms Publications Forms RBI Initiatives Regulatory Sandbox Inter- operable Regulatory Sandbox Reserve Bank Innovation Hub HaRBInger 2021 HaRBInger 2023 HaRBInger 2024 HaRBInger 2025 G20 TechSprint 2023
   Publications / Forms Publications Forms
   Publications
   RBI Initiatives Regulatory Sandbox Inter- operable Regulatory Sandbox Reserve Bank Innovation Hub HaRBInger 2021 HaRBInger 2023 HaRBInger 2024 HaRBInger 2025 G20 TechSprint 2023
   Regulatory Sandbox
   Inter- operable Regulatory Sandbox
   Reserve Bank Innovation Hub
   HaRBInger 2021
   HaRBInger 2023
   HaRBInger 2024
   HaRBInger 2025
   G20 TechSprint 2023
   Foreign Exchange Management
   Overview Rules Regulations Master Directions Circulars Forms Press Release Speeches FAQs Right to Information Act- Disclosure log FEMA History/Records
   Circulars
   FEMA
   International Relations
   Overview Press Release Speeches Reports and Publications
   Reports and Publications
   Payment and Settlement Systems
   Overview Notifications Press Release Speeches FAQs Right to Information Act- Disclosure log Information Useful to Banks/FIs Payments Data History/Records
   Information Useful to Banks/FIs
   Payments Data
   Regulation
   Master Directions Standalone Circulars Master Circulars Draft Directions (RE Wise) Amendment Directions Circulars Withdrawn Commercial Banking Overview Sustainable Finance Forms Press Release Right to Information Act- Disclosure log For Bankers History/Records Co-operative Banking Overview Forms Press Release Right to Information Act- Disclosure log History/Records Non-Banking Overview Forms Press Release Right to Information Act- Disclosure log NBFCs History/Records DEA Fund List Of Documents List Of Entities Handbook on Regulations at a Glance Framework for Formulation of Regulations
   Draft Directions (RE Wise)
   Commercial Banking Overview Sustainable Finance Forms Press Release Right to Information Act- Disclosure log For Bankers History/Records
   Sustainable Finance
   For Bankers
   Co-operative Banking Overview Forms Press Release Right to Information Act- Disclosure log History/Records
   Non-Banking Overview Forms Press Release Right to Information Act- Disclosure log NBFCs History/Records
   NBFCs
   DEA Fund List Of Documents List Of Entities
   List Of Documents
   List Of Entities
   Handbook on Regulations at a Glance
   Framework for Formulation of Regulations
   Supervision
   Master Directions Circulars Withdrawn
   Research
   Overview Notifications Forms Press Release Working Papers Speeches FAQs Research Portal
   Research Portal
   Back to previous page
   More Links : Bank Holidays Banking Glossary Citizen's Charter Complaints Contact Us COVID-19 Measures E-LMS Events FAQs Financial Education Forms IFSC/MICR Codes Important Websites Opportunities@RBI RBI Clarifications RBI Kehta Hai RBI’s Vision and Values (652 KB) Right to Information Act Tenders Follow RBI RSS Twitter YouTube Instagram Facebook LinkedIn © Reserve Bank of India. All Rights Reserved. Sitemap | Disclaimer and Website Policies Website owned and managed by Reserve Bank of India. Contact us on helpdoc[at]rbi[dot]org[dot]in Website last updated date: Dec 26, 2026 Web Information Manager Accessibility Statement (133 KB) |Screen Reader and Accessibility Help Supports: Google Chrome 147+ | Firefox 150+ | Microsoft Edge Version 147+ | Safari 17+
   More Links : Bank Holidays Banking Glossary Citizen's Charter Complaints Contact Us COVID-19 Measures E-LMS Events FAQs Financial Education Forms IFSC/MICR Codes Important Websites Opportunities@RBI RBI Clarifications RBI Kehta Hai RBI’s Vision and Values (652 KB) Right to Information Act Tenders Follow RBI RSS Twitter YouTube Instagram Facebook LinkedIn
   More Links : Bank Holidays Banking Glossary Citizen's Charter Complaints Contact Us COVID-19 Measures E-LMS Events FAQs Financial Education Forms IFSC/MICR Codes Important Websites Opportunities@RBI RBI Clarifications RBI Kehta Hai RBI’s Vision and Values (652 KB) Right to Information Act Tenders
   More Links :
   COVID-19 Measures
   E-LMS
   Events
   Financial Education
   IFSC/MICR Codes
   Important Websites
   Opportunities@RBI
   RBI Clarifications
   RBI’s Vision and Values (652 KB)
   Tenders
   Follow RBI RSS Twitter YouTube Instagram Facebook LinkedIn
   Follow RBI
   RSS
   Twitter
   YouTube
   Instagram
   Facebook
   LinkedIn
   © Reserve Bank of India. All Rights Reserved. Sitemap | Disclaimer and Website Policies Website owned and managed by Reserve Bank of India. Contact us on helpdoc[at]rbi[dot]org[dot]in Website last updated date: Dec 26, 2026 Web Information Manager Accessibility Statement (133 KB) |Screen Reader and Accessibility Help Supports: Google Chrome 147+ | Firefox 150+ | Microsoft Edge Version 147+ | Safari 17+
   © Reserve Bank of India. All Rights Reserved.
   Sitemap | Disclaimer and Website Policies
   Website owned and managed by Reserve Bank of India. Contact us on helpdoc[at]rbi[dot]org[dot]in
   Website last updated date: Dec 26, 2026
   Web Information Manager
   Accessibility Statement (133 KB) |Screen Reader and Accessibility Help
   Supports: Google Chrome 147+ | Firefox 150+ | Microsoft Edge Version 147+ | Safari 17+
```

**29 of 328 lines matched.**
