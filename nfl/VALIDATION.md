# NFL recap models: validation

Written by `python nfl/validate.py`. Model numbers are out of sample: each season is scored by a model fit without it.

## FP-WP, house win probability

| Season tested | Trained on | Snaps | House Brier | nflverse Brier | House AUC | Worst calibration gap | Gate |
|---|---|---|---|---|---|---|---|
| 2025 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024] | 43,514 | 0.1598 | 0.1581 | 0.849 | 0.059 | pass |
| 2026 | [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025] | 30,005 | 0.1579 | 0.1552 | 0.851 | 0.058 | pass |
| 2026 to date, saved model (192 games) | 2016-2025 | 30,005 | 0.1579 | 0.1552 | 0.851 | 0.058 | pass |

Kickoff expected points (state before every kickoff): 1.117.

## Deserve to win, possession replay

| Season tested | Games | AUC | Brier | Favored team lost | Gate |
|---|---|---|---|---|---|
| 2025 | 284 | 0.869 | 0.149 | 23% | pass |
| 2026 | 192 | 0.898 | 0.126 | 16% | pass |

## Season QC sweep

2026 season, 192 decided games: **190 pass, 2 held** (99.0%; gate 98%). A held game is never posted.

| Game | Why it was held |
|---|---|
| 2026_09_LA_WAS | Jayden Daniels: house EPA -11.6 vs. nflverse -5.5 on the same plays (passer) |
| 2026_12_CHI_DET | Caleb Williams: house EPA +12.3 vs. nflverse +4.8 on the same plays (passer) |

Passing games with a warning (review, not a hold): 9.

## Result

**PASS**

