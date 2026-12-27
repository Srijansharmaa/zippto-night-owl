AI Judgment

AI was used to speed up code development, statistical analysis, dashboard creation and report drafting.

Error identified and corrected

During data cleaning, the initial city standardisation missed trailing whitespace, leaving 20,665 city labels unmapped. Inspection of the raw values revealed the issue, which was corrected using .str.strip(). The standardised city names were then validated against the store dataset.

Validation

The cleaning results were reconciled with the original CSV files, and all 12 business answers were independently cross-checked. Dashboard metrics were validated against the cleaned data.

For the experiment, randomisation balance, confidence intervals and weekly treatment effects were examined before drawing conclusions. The demand forecast was evaluated using chronological backtesting.
