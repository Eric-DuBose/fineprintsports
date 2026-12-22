# NFL recap models: validation

Written by `python nfl/validate.py`. Model numbers are out of sample: each season is scored by a model fit without it.

## FP-WP, house win probability

| Season tested | Trained on | Snaps | House Brier | nflverse Brier | House AUC | Worst calibration gap | Gate |
|---|---|---|---|---|---|---|---|
| 2025 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024] | 43,514 | 0.1597 | 0.1581 | 0.849 | 0.055 | pass |
| 2026 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025] | 30,005 | 0.1579 | 0.1552 | 0.851 | 0.056 | pass |
| 2026 to date, saved model (222 games) | 2016-2025 | 34,653 | 0.1622 | 0.1587 | 0.844 | 0.070 | pass |

Kickoff expected points (state before every kickoff): 1.117.

## Deserve to win, play replay

| Season tested | Games | Spread of real games vs. replays (1.00 is right) | Winner under 50% | Brier | Gate |
|---|---|---|---|---|---|
| 2019 | 266 | 0.89 | 10% | 0.100 | pass |
| 2020 | 268 | 0.91 | 8% | 0.099 | pass |
| 2021 | 284 | 0.94 | 10% | 0.095 | pass |
| 2022 | 282 | 1.00 | 8% | 0.107 | pass |
| 2023 | 285 | 0.88 | 9% | 0.104 | pass |
| 2024 | 285 | 0.89 | 9% | 0.105 | pass |
| 2025 | 284 | 0.88 | 14% | 0.114 | pass |
| 2026 | 222 | 0.90 | 8% | 0.098 | pass |

Predicting the rest of a team's season (error in points a game): deserved margin 6.57, actual margin 6.58. pass.

## Result

**PASS**

