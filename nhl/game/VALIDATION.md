# NHL game models: validation

All numbers are out of sample: each season is scored by models fit without it.

## Live win probability v2

Skater edge counts a pulled goalie's extra attacker as even strength; each pulled goalie has its own term. The pregame chance (pregame.py, walk-forward, from games before each one) sets the chance at puck drop and fades as the game goes on. Games scored: those with a pregame chance (6,895 of 7,055; the first weeks of 2021-22 have too few earlier games).

| Season tested | Game states | Log loss | Brier | Calibration slope | Baseline log loss (home rate only) |
|---|---|---|---|---|---|
| 2021-22 | 69,041 | 0.4737 | 0.1598 | 1.07 | 0.6909 |
| 2022-23 | 78,574 | 0.4825 | 0.1630 | 0.96 | 0.6925 |
| 2023-24 | 78,577 | 0.4735 | 0.1600 | 1.03 | 0.6898 |
| 2024-25 | 78,638 | 0.4847 | 0.1643 | 1.00 | 0.6875 |
| 2025-26 | 78,582 | 0.4971 | 0.1691 | 1.01 | 0.6927 |
| 2026-27 | 29,586 | 0.4829 | 0.1623 | 0.95 | 0.6931 |

Calibration, all seasons pooled:

| Predicted | States | Mean predicted | Home won |
|---|---|---|---|
| (0.0, 0.1] | 42,199 | 0.033 | 0.027 |
| (0.1, 0.2] | 26,399 | 0.151 | 0.157 |
| (0.2, 0.3] | 30,358 | 0.251 | 0.266 |
| (0.3, 0.4] | 32,755 | 0.350 | 0.347 |
| (0.4, 0.5] | 46,440 | 0.456 | 0.462 |
| (0.5, 0.6] | 62,127 | 0.548 | 0.538 |
| (0.6, 0.7] | 42,141 | 0.647 | 0.652 |
| (0.7, 0.8] | 37,928 | 0.750 | 0.753 |
| (0.8, 0.9] | 34,383 | 0.850 | 0.848 |
| (0.9, 1.0] | 58,268 | 0.967 | 0.968 |

## Deserve to win

Each game's unblocked shots (empty net excluded) replayed at average goaltending, worked out exactly. The test that fits this measure is whether the replay's spread matches what happens, and whether a team's average over half its games says more about its other half than its results do. Picking the actual winner is not the goal: a team can deserve to win and lose.

### Replay calibration

Actual goal difference (empty net excluded) minus the replay's expected difference, over the replay's standard deviation. If the replay spread is right this has SD 1.00 and about 80% of games fall inside the replay's central 80%.

| Season tested | Games | SD of standardized goal difference | Inside central 80% (normal approximation) |
|---|---|---|---|
| 2024-25 | 1312 | 1.040 | 77.1% |
| 2025-26 | 1312 | 0.990 | 80.8% |
| 2026-27 | 495 | 0.941 | 80.8% |
| All | 3119 | 1.004 | 79.3% |

### Split half (2024-25, 2025-26, 64 team-seasons)

Correlation with points % in a team's other games (odd-numbered games predicting even-numbered ones):

| Predictor (odd games) | r with points % (even games) |
|---|---|
| Average Deserve to Win | 0.579 |
| xG share (empty net excluded) | 0.587 |
| Points % | 0.432 |

For reference only, 2026-27 (495 games): the side under 50% won 37% of games; Brier against the winner 0.2217 (coin flip 0.2500). Overtime home win rate used for replayed ties: 0.524 (the recap recomputes it from all games each run).

## Faceoff value (2026-27 to date)

Net xG for the team that won the draw, in the 20 seconds after it (or until the next draw), by zone from the winner's view. Shots logged in the same second as the draw are left out (they are the shot that caused the stoppage). The value of a win is the swing: what a team nets when it wins a draw at that dot minus what it nets when it loses one there.

| Zone (winner's view) | Draws | xG for | xG against | Winner's net | Swing per win | Wins per goal |
|---|---|---|---|---|---|---|
| Offensive | 9,773 | 0.0305 | 0.0070 | +0.0236 | 0.0180 | 56 |
| Neutral | 8,847 | 0.0097 | 0.0053 | +0.0043 | 0.0087 | 115 |
| Defensive | 9,682 | 0.0076 | 0.0131 | -0.0056 | 0.0180 | 56 |
| All draws | 28,302 | | | | 0.0151 | 66 |
