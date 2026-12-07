---
title: "NBA in-game win probability, shot quality and expected points"
dek: "The swing chart, who moved it, and how many points each team's shots were worth."
sport: nba
version: "1.0"
updated: 2026-12-07
order: 41
---

## Summary
Our NBA recaps chart each team's win probability through the game, credit each player with the win probability his
plays added, and compare the points a team scored with the points its shots were worth (expected points). All of it
is built from ESPN's public play-by-play, including shot locations.

## In-game win probability
We treat the rest of the game as a random walk in the score (Stern 1994). With home margin $M$, time left $t$ seconds,
$\tau = t / 2880$ the share of regulation left, possession $c \in \{+1, 0, -1\}$ (home ball, loose or dead, away ball)
and the pregame expected margin $\mu_0$ from our ratings:

$$
\mu = M + c \cdot v(t) + \mu_0\,\tau, \qquad v(t) = 1.1\,\sqrt{\min(t/24,\ 1)},
$$

$$
W = \Phi\!\left(\frac{\mu}{\sigma_L\,\tau^{\gamma}}\right), \qquad \sigma_L = 16.0,\ \gamma = 0.45 .
$$

$v(t)$ is the value of having the ball: about 1.1 points with a full shot clock, less as time runs out. The pregame
edge fades in proportion to time left. A pure Brownian motion would have $\gamma = 0.5$; $\sigma_L$ and $\gamma$ were
chosen by minimizing log loss on every 2026-27 play. At the final horn $W$ is 1, 0, or 0.5 for a tie going to overtime.

**Calibration** (all 2026-27 plays through Dec 6; in-sample because $\sigma_L$ and $\gamma$ were fit on these games):

| Predicted | Plays | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 21,494 | 0.028 | 0.042 |
| 20 to 30% | 12,909 | 0.251 | 0.266 |
| 40 to 50% | 16,629 | 0.451 | 0.413 |
| 50 to 60% | 17,382 | 0.550 | 0.516 |
| 70 to 80% | 14,025 | 0.749 | 0.738 |
| 90 to 100% | 28,575 | 0.974 | 0.979 |

## Win probability added
$\mathrm{WPA}_k = W_k - W_{k-1}$ for play $k$, signed for the acting player's team and credited to the player who made
the play (shooter, rebounder, player committing the turnover). Plays at the same clock time, such as a miss and its
rebound, are netted into one moment for the swing chart.

## Shot quality (house xFG)
Every field-goal try is placed in a distance band $b$ (0-3, 4-9, 10-15 feet, 16 feet to the arc, corner three, above
the break three, deep three, heave) and a shot family $f$ (dunk, tip, layup, hook, jumper and others). The expected
make rate is the cell's season rate shrunk toward its band:

$$
\mathrm{xFG}_{b,f} = \frac{m_{b,f} + k\,\bar p_b}{n_{b,f} + k}, \qquad k = 40,
$$

with $m$ makes, $n$ attempts and $\bar p_b$ the band's league rate.

## Expected points
A team's expected points add its shots' value and its free throws at each shooter's season rate:

$$
\mathrm{xPts} = \sum_{\text{shots}} \mathrm{xFG}_i \cdot v_i \;+\; \sum_{\text{shooters}} \mathrm{FTA}_j\,\widetilde{\mathrm{FT\%}}_j,
\qquad
\widetilde{\mathrm{FT\%}}_j = \frac{\mathrm{FTM}_j + 20\,\overline{\mathrm{FT\%}}}{\mathrm{FTA}_j + 20},
$$

where $v_i \in \{2, 3\}$. The *Fine Print Margin* is the expected margin, $\mathrm{xPts}_H - \mathrm{xPts}_A$. Actual
margin minus Fine Print Margin is shot-making luck plus talent.

## Four Factors
Dean Oliver's four factors (effective FG%, turnover rate, offensive rebound rate, free-throw rate) are regressed on net
rating across the season's games; the fitted weights split each game's margin into the points each factor explains.
Current weights per 100 possessions per unit gap: eFG 146.5, TOV −144.0, ORB 48.8, FTR 27.9.

## Game Score
John Hollinger's single-game rating:

$$
\mathrm{GmSc} = \mathrm{PTS} + 0.4\,\mathrm{FGM} - 0.7\,\mathrm{FGA} - 0.4\,(\mathrm{FTA} - \mathrm{FTM}) + 0.7\,\mathrm{ORB} + 0.3\,\mathrm{DRB} + \mathrm{STL} + 0.7\,\mathrm{AST} + 0.7\,\mathrm{BLK} - 0.4\,\mathrm{PF} - \mathrm{TOV}.
$$

## Limitations
- Possession is inferred from the event log and can be wrong for a moment around jump balls and technical fouls.
- The win probability ignores fouls to give, timeouts and bonus situations, so it is least reliable in the last minute.
- xFG knows distance and shot type but not the defender or whether it was catch-and-shoot.

## Reproduce
`nba/models.py` (`ingame`, `player_wpa`, `xfg_table`, `expected_points`, `ff_weights`, `game_score`; run the file for
the validation printout).

## Changelog
- **1.0 (Dec 2026):** first published version.

## References
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical Association* 89(427), 1128-1134.
- Oliver, D. (2004). *Basketball on Paper: Rules and Tools for Performance Analysis.* Potomac Books.
- Hollinger, J. (2005). *Pro Basketball Forecast.* Potomac Books. (Game Score.)
- Efron, B. and Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. *Journal of the American Statistical Association* 70(350), 311-319. (Shrinkage.)
