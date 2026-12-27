# AI judgment

AI helped draft the exploration and cleaning code, timezone parsing, joins, complete store-night calendar, SQL, confidence intervals, dashboard and initial report.

## A mistake and the correction

The initial city normalisation omitted whitespace stripping. It left 20,665 raw city labels unmapped. Inspecting the values with `repr` exposed the trailing spaces; applying `.str.strip()` fixed the issue. All canonical cities were then checked against the store dimension. The lesson is to check actual raw values and join coverage, not assume a case-insensitive alias map is enough.

A later dashboard test also revealed a rounding problem: the actual experiment lift is 14.8549978%, so rounding the unrounded number to two decimal places gives 14.85%, not 14.86%. The displayed figure was changed to 14.855% for consistent three-decimal presentation.

## Verification

The original cleaning pipeline was independently audited against the source CSVs. The shorter notebooks were rerun and their four processed Parquet tables and audit counts compared with the audited version; all matched. An independent raw-CSV/Decimal reconstruction reproduced the twelve business answers, and dashboard metric tests reconcile filtered segment aggregates to the order fact and store-night calendar.

For the experiment, the analysis uses all assigned customers, verifies fee compliance and randomisation balance, reports confidence intervals and compares adjustment and unadjusted estimates. The launch itself was not randomised; observed repeat and cohort comparisons do not prove habit formation. The forecast uses chronological backtests, not a random split.

The participant should inspect and rerun the cells, check the cost-sheet formula and raw transaction examples, and understand the caveats before the walkthrough. AI assistance was substantial; it should not be represented as unaided work.
