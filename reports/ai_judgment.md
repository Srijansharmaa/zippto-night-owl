# AI Judgment

AI assisted with drafting the cleaning and exploration notebooks, SQL queries, experiment calculations, dashboard code and report.

## Error identified and corrected

The initial city standardisation missed trailing whitespace, leaving 20,665 raw city labels unmapped. Inspecting the raw values revealed the issue, which was corrected using `.str.strip()`. The standardised cities were then validated against the store dataset.

## Validation

The cleaning results were reconciled with the original CSVs, and a separate raw-data reconstruction reproduced all 12 SQL answers. Dashboard metric tests compared filtered results with the cleaned order data and full store-night cost calendar.

For the experiment, randomisation balance, fee compliance, confidence intervals and weekly treatment effects were examined. Adjusted estimates were compared with the unadjusted results. The launch itself was not randomised, so repeat ordering alone does not establish habit formation. The demand forecast was evaluated using chronological backtesting.
