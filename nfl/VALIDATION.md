# NFL recap models: validation

Written by `python nfl/validate.py`. Model numbers are out of sample: each season is scored by a model fit without it.

## FP-WP, house win probability

| Season tested | Trained on | Snaps | House Brier | nflverse Brier | House AUC | Worst calibration gap | Gate |
|---|---|---|---|---|---|---|---|
| 2025 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024] | 43,514 | 0.1595 | 0.1581 | 0.849 | 0.053 | pass |
| 2026 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025] | 36,537 | 0.1591 | 0.1563 | 0.849 | 0.065 | pass |
| 2026 to date, saved model (234 games) | 2016-2025 | 36,537 | 0.1591 | 0.1563 | 0.849 | 0.065 | pass |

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

## Season QC sweep

2026 season, 236 games: **235 pass, 1 held** (99.6%; gate 98%). A held game is never posted.

| Game | Why it was held |
|---|---|
| 2026_12_CHI_DET | Caleb Williams: house EPA +11.3 vs. nflverse +4.8 on the same plays (passer) |

Passing games with a warning (review, not a hold): 8.

## Result

**PASS**

