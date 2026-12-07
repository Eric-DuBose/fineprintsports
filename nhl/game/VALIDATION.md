# NHL game models: validation

All numbers are out of sample: each season is scored by models fit without it.

## Live win probability v0

| Season tested | Game states | Log loss | Brier | Calibration slope | Baseline log loss (home rate only) |
|---|---|---|---|---|---|
| 2021-22 | 78,633 | 0.4873 | 0.1656 | 1.07 | 0.6904 |
| 2022-23 | 78,574 | 0.4951 | 0.1687 | 1.01 | 0.6925 |
| 2023-24 | 78,577 | 0.4864 | 0.1655 | 1.01 | 0.6898 |
| 2024-25 | 78,638 | 0.4929 | 0.1680 | 1.00 | 0.6875 |
| 2025-26 | 78,582 | 0.5038 | 0.1720 | 1.00 | 0.6927 |
| 2026-27 | 28,748 | 0.5002 | 0.1695 | 0.94 | 0.6933 |

Calibration, all seasons pooled:

| Predicted | States | Mean predicted | Home won |
|---|---|---|---|
| (0.0, 0.1] | 41,384 | 0.033 | 0.028 |
| (0.1, 0.2] | 25,275 | 0.152 | 0.155 |
| (0.2, 0.3] | 22,924 | 0.252 | 0.258 |
| (0.3, 0.4] | 42,946 | 0.343 | 0.348 |
| (0.4, 0.5] | 2,370 | 0.482 | 0.502 |
| (0.5, 0.6] | 138,365 | 0.533 | 0.528 |
| (0.6, 0.7] | 6,980 | 0.693 | 0.697 |
| (0.7, 0.8] | 53,593 | 0.733 | 0.731 |
| (0.8, 0.9] | 31,480 | 0.854 | 0.861 |
| (0.9, 1.0] | 56,435 | 0.967 | 0.969 |

## Deserve to win (2026-27 games to date, 481 games)

Home deserve-to-win vs actual home win: AUC 0.699, Brier 0.2205 (coin flip 0.2500, home-rate-only 0.2497). Overtime home win rate used for replayed ties: 0.524.

| Deserve-to-win (home) | Games | Mean | Home won |
|---|---|---|---|
| (0.0, 0.2] | 23 | 0.154 | 0.043 |
| (0.2, 0.35] | 55 | 0.277 | 0.418 |
| (0.35, 0.5] | 111 | 0.428 | 0.369 |
| (0.5, 0.65] | 146 | 0.567 | 0.514 |
| (0.65, 0.8] | 98 | 0.721 | 0.714 |
| (0.8, 1.0] | 48 | 0.852 | 0.812 |

The side under 50% won 36% of games.

## Faceoff value (2026-27 to date)

Net xG for the team that won the draw, in the 20 seconds after it (or until the next draw), by zone from the winner's view. The value of a win is the swing: what a team nets when it wins a draw at that dot minus what it nets when it loses one there.

| Zone (winner's view) | Draws | xG for | xG against | Winner's net | Swing per win | Wins per goal |
|---|---|---|---|---|---|---|
| Offensive | 9,501 | 0.0307 | 0.0070 | +0.0237 | 0.0179 | 56 |
| Neutral | 8,591 | 0.0397 | 0.0373 | +0.0024 | 0.0048 | 209 |
| Defensive | 9,370 | 0.0077 | 0.0135 | -0.0058 | 0.0179 | 56 |
| All draws | 27,462 | | | | 0.0138 | 73 |
