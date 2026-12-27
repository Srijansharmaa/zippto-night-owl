# Business question audit

All 12 executed SQL results were compared against an independent raw CSV reconstruction using Python standard-library CSV parsing, datetime conversion, Decimal arithmetic, and the original cost sheets. All comparisons passed; no previous numerical answers changed.

SQL was actually executed using SQLite in the test environment (DuckDB not installed). The queries use mutually supported SQL constructs. The notebook uses DuckDB when available and SQLite as a fallback. Run the notebook with DuckDB locally to verify that engine too.

| Question | Verified answer | Audit |
|---|---|---|
| Q1 — Delivered orders after cleaning (all 16 weeks) | 316,981 | PASS |
| Q2 — Net GMV by city since launch, ranked | Bengaluru: ₹32,123,771.74; Mumbai: ₹29,164,027.49; Gurugram: ₹17,017,372.66; Hyderabad: ₹16,815,852.52 | PASS |
| Q3 — Share of orders placed at night since launch | 29,343 / 173,726 = 16.8904% | PASS |
| Q4 — Average order value (gross GMV), night vs day | Night: ₹475.08; Day: ₹575.30 | PASS |
| Q5 — On-time delivery percentage, night vs day | Night: 80.3122%; Day: 66.5840% | PASS |
| Q6 — Contribution margin per order, night vs day including all fixed store-night costs | Night: −₹21.52; Day: ₹97.17 | PASS |
| Q7 — City with the most negative night CM per order | Hyderabad: −₹52.14 per order (5,061 night orders) | PASS |
| Q8 — Night repeat rate | 7,687 / 8,968 = 85.7159% | PASS |
| Q9 — Refunded GMV as a percentage of gross GMV, night vs day | Night: 2.7188% (₹378,998.28 / ₹13,940,154.26); Day: 1.8104% (₹1,503,782.75 / ₹83,063,651.18) | PASS |
| Q10 — Duplicate order rows removed | 3,702 | PASS |
| Q11 — Raw rows stamped in UTC | 102,224 | PASS |
| Q12 — Night orders per assigned user and treatment lift | Free delivery: 15,754 / 21,098 = 0.746706; Control: 13,589 / 20,902 = 0.650129; relative lift: 14.8550% | PASS |

## Critical checks
- Q1/Q10/Q11: raw transaction IDs checked for normalized equality; all 3,702 excess rows removed and UTC counted before cleaning.
- Q2/Q9: all refund transactions attributed to original purchase. Refund rate is refunded value divided by gross GMV.
- Q3/Q4/Q5: post-launch filter uses IST purchase time; night interval [00:00,04:00).
- Q6/Q7: full fixed cost of 896 store-nights (₹2,060,800); no zero-order store-nights in this data, but zero-order nights are included through the calendar. Official revenue: 22% of gross GMV less discount plus fee; refund-adjusted CM is sensitivity only.
- Q8: denominator is 8,968 customers with a night purchase, not the complete population.
- Q12: denominator is every assigned customer, including zero-order users; relative lift uses unrounded rates. This is not yet a significance test.

## Reproduce
Place raw dataset in data/raw and run the following from the project root:
```
python tests/verify_business_answers.py
```

The organisers' hidden answer key was not available. This audit establishes internal agreement with provided raw data and definitions, not guaranteed grading.
