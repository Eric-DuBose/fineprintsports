---
title: "NBA in-game win probability, shot quality and expected points"
dek: "The swing chart, who moved it, and how many points each team's shots were worth."
sport: nba
version: "1.2"
updated: 2026-12-09
order: 41
---

## Summary
Our NBA recaps chart each team's win probability through the game, credit each player with the win probability his
plays added, and compare the points a team scored with the points its shots were worth (expected points). All of it
is built from ESPN's public play-by-play, including shot locations. The running score is rebuilt from the scoring
plays themselves, because the feed's own score columns are wrong on some rows; if the rebuilt final does not match the
official final, the recap is held and not posted.

## In-game win probability
We treat the rest of the game as a random walk in the score (Stern 1994). With home margin $M$, time left $t$ seconds,
$\tau = t / 2880$ the share of regulation left, possession $c \in \{+1, 0, -1\}$ (home ball, loose or dead, away ball)
the points still to come from a free-throw trip in progress $F$ (0.77 per free throw left, signed for the shooting
team) and the pregame expected margin $\mu_0$ printed in the recap header (our team rating with home court,
back-to-backs and injuries; see the ratings page):

$$
\mu = M + F + c \cdot v(t) + \mu_0\,\frac{\sigma_L}{\sigma}\,\tau, \qquad v(t) = 0.55\,\sqrt{\min(t/24,\ 1)},
$$

$$
W = \Phi\!\left(\frac{\mu}{\sigma_L\,\tau^{\gamma}}\right), \qquad \sigma_L = 16.0,\ \gamma = 0.45 .
$$

$v(t)$ is the value of having the ball: 0.55 points with a full shot clock (about half of the 1.1 points a possession
yields), less as time runs out. The pregame edge fades in proportion to time left. It is scaled by $\sigma_L / \sigma$,
with $\sigma = 11.5$ the scale used for the pregame chance, so the curve starts exactly at the pregame chance printed in
the recap header. A pure Brownian motion would have $\gamma = 0.5$; $\sigma_L$, $\gamma$ and the possession value were
chosen by minimizing log loss on every 2026-27 play. At the final horn $W$ is 1, 0, or 0.5 for a tie going to overtime.

**Calibration** (all 2026-27 plays through Dec 8; in-sample, because $\sigma_L$ and $\gamma$ were fit on these games
and the pregame margins here use full-season ratings):

| Predicted | Plays | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 22,332 | 0.028 | 0.040 |
| 20 to 30% | 12,440 | 0.250 | 0.227 |
| 40 to 50% | 15,349 | 0.450 | 0.417 |
| 50 to 60% | 15,975 | 0.550 | 0.483 |
| 70 to 80% | 14,299 | 0.751 | 0.698 |
| 90 to 100% | 31,486 | 0.973 | 0.976 |

Home teams have won 51% of games this season, fewer than the ratings' home edge expects, which is why the middle rows
run high. Out of sample, scored once per game minute with walk-forward pregame ratings, the Brier score is 0.1552 this
season and 0.1458 on the 2025-26 season; a model with only score and time scores 0.1720 and 0.1633.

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
margin minus Fine Print Margin is shot-making luck plus talent. The recap shows the Fine Print Margin from the side of the team
that led it, so the number is always positive and the name beside it is that team.

## Four Factors
Dean Oliver's four factors (effective FG%, turnover rate, offensive rebound rate, free-throw rate) are regressed on net
rating across the season's games; the fitted weights split each game's margin into the points each factor explains.
Current weights per 100 possessions per unit gap: eFG 146.5, TOV −144.3, ORB 48.9, FTR 28.3. The recap's offensive
rebound chip names the team the rebounding factor favored and the points it was worth.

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
- **1.2 (Dec 9, 2026):** the pregame margin is now the shared team rating's (with back-to-backs and injuries) and the
  scaling uses its 11.5, so the curve still starts at the recap's pregame chance. Out-of-sample Brier improved from
  0.1597 to 0.1552 this season and from 0.1476 to 0.1458 on 2025-26. Calibration table refreshed.
- **1.1 (Dec 9, 2026):** running score rebuilt from scoring plays (recaps held when it does not match the final); the
  curve now starts at the printed pregame chance; possession value corrected to 0.55 on this page (the code always used
  0.55); free-throw term added to the formula as the code has it; calibration table refreshed through Dec 8.
- **1.0 (Dec 2026):** first published version.

## References
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical Association* 89(427), 1128-1134.
- Oliver, D. (2004). *Basketball on Paper: Rules and Tools for Performance Analysis.* Potomac Books.
- Hollinger, J. (2005). *Pro Basketball Forecast.* Potomac Books. (Game Score.)
- Efron, B. and Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. *Journal of the American Statistical Association* 70(350), 311-319. (Shrinkage.)
