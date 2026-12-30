# demo_site1 — what was captured

- **Source:** City Bank rate sheet
- **URL:** http://127.0.0.1:59164/
- **Kind:** text   **Fetcher:** default
- **Rows extracted:** 6

- **row_pattern:** `^\|\s*(?P<label>[^|]*[A-Za-z][^|]*?)\s*\|\s*:?\s*(?P<value>[^|]*?)\s*\|$`

## First rows, as extracted

| label | value |
| --- | --- |
| Repo Rate | 6.00% |
| Bank Rate | 6.25% |
| Cash Reserve Ratio | 3.00% |
| Statutory Liquidity Ratio | 18.00% |
| Repo Rate | 6.50% |
| Repo Rate | 1.00% |

## Sentences with one of the names

`>>` gave a value. The others hold the name, but no value close to it.

```
>> The repo rate for December 2026 is 6.00% with immediate effect.
      -> Repo Rate = 6.00%
>> After the review 6.25% is the bank rate.
      -> Bank Rate = 6.25%
   Cash Reserve Ratio
>> One year ago the repo rate was 6.50%.
      -> Repo Rate = 6.50%
   Growth was 7.20% at that time.
>> In Japan the repo rate is 1.00%.
      -> Repo Rate = 1.00%
   The repo rate is important for every home loan.
```

## The page, flattened to text (14 non-blank lines)

`>>` is a line the row_pattern matched; the fields taken from it
follow. Everything else was read and deliberately skipped.

```
>> | Cash Reserve Ratio | 3.00% |
      -> {'label': 'Cash Reserve Ratio', 'value': '3.00%'}
>> | Statutory Liquidity Ratio | 18.00% |
      -> {'label': 'Statutory Liquidity Ratio', 'value': '18.00%'}
   City Bank - Rate Sheet
   Current Policy Rates
   The Committee met on 24 December 2026. The repo rate for December 2026 is 6.00% with immediate effect. All members voted for this decision.
   Bank Lending
   After the review 6.25% is the bank rate. It applies to all banks.
   Reserve Ratios
   Looking Back
   One year ago the repo rate was 6.50%. Growth was 7.20% at that time.
   Other Countries
   In Japan the repo rate is 1.00%. It was raised last month.
   Did You Know
   The repo rate is important for every home loan.
```

**6 of 14 lines matched.**
