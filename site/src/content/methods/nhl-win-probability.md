---
title: "NHL live win probability"
dek: "Each team's chance to win at any moment, from the score, the clock and who is on the ice."
sport: nhl
version: "1.0"
updated: 2026-12-09
order: 11
---

## Summary
The win-probability line on our recaps ("How it swung") gives the home team's chance of winning after every goal and
every big moment. It is a logistic regression on three facts: the goal differential, the time left in regulation, and
the skater advantage, with a pulled goalie kept apart from a power play. It is deliberately simple. Fit on five seasons and tested on the sixth, it is well calibrated in
every season: game states we call 70% end in a home win about 70% of the time.

## Notation
| Symbol | Meaning |
|---|---|
| $D$ | Home goals minus away goals |
| $r \in [0,1]$ | Fraction of regulation left: seconds remaining / 3,600 |
| $k$ | Home skaters minus away skaters, not counting a pulled goalie's extra attacker (e.g. +1 on a home power play, 0 at 6 on 5 with an empty net), between -2 and +2 |
| $E_H, E_A$ | 1 if the home (away) goalie is pulled |
| $W$ | Home win probability |
| $\pi_{OT}$ | Share of games reaching overtime that the home team won |

## Model
In regulation,

$$
\operatorname{logit} W = \beta_0 + \beta_1 \frac{D}{\sqrt{r + 0.01}} + \beta_2 \frac{0.1\,k}{\sqrt{r + 0.01}} + \beta_3 D + \beta_4 r + \beta_5 k + \beta_6 E_H + \beta_7 E_A .
$$

The $D/\sqrt{r}$ term comes from treating the remaining score difference as a random walk: the spread of goals still
to come grows with the square root of time left, so a one-goal lead is worth more as the clock runs down (Stern 1994).
The skater term is scaled the same way: a power play matters more late. A team that pulls its goalie gets its own
term instead of being treated as if it had a power play. $\beta_0$ carries home-ice advantage.
The 0.01 keeps the terms finite at the horn.

At the end of regulation with the game tied, and in overtime,

$$
W = \operatorname{clip}\big(\pi_{OT} + 0.12\,\operatorname{sign}(k),\ 0.05,\ 0.95\big),
$$

where $\pi_{OT}$ is recomputed from all games each time a recap is built (0.528 on Dec 8 data) and 0.12 is a working value for a 3-on-3 power play. Once a team leads after
regulation the game is over: $W$ is 1 or 0.

## Estimation
Every play-by-play event in regulation is one row, labeled with whether the home team won the game (including in a
shootout). Coefficients are fit by maximum likelihood with a weak $\ell_2$ penalty ($C = 10$). The game being
recapped is left out of the fit.

## Validation
Each season is scored by a model fit on the other five. To keep busy stretches from dominating, we score one state per
game per minute.

| Season tested | States | Log loss | Brier | Calibration slope | Log loss, home rate only |
|---|---|---|---|---|---|
| 2021-22 | 78,633 | 0.487 | 0.166 | 1.07 | 0.690 |
| 2022-23 | 78,574 | 0.495 | 0.169 | 1.01 | 0.693 |
| 2023-24 | 78,577 | 0.486 | 0.166 | 1.01 | 0.690 |
| 2024-25 | 78,638 | 0.493 | 0.168 | 1.00 | 0.688 |
| 2025-26 | 78,582 | 0.504 | 0.172 | 1.00 | 0.693 |
| 2026-27 (to Dec 8) | 29,586 | 0.498 | 0.169 | 0.95 | 0.693 |

The calibration slope is the coefficient from regressing the result on $\operatorname{logit} W$. A slope of 1 means
the model's confidence is right. Below 1 means it is too confident; above 1, too timid.

| Predicted home win | States | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 41,446 | 0.033 | 0.027 |
| 10 to 20% | 25,361 | 0.152 | 0.156 |
| 20 to 30% | 22,879 | 0.252 | 0.258 |
| 30 to 40% | 43,015 | 0.343 | 0.348 |
| 50 to 60% | 140,220 | 0.533 | 0.528 |
| 70 to 80% | 54,183 | 0.733 | 0.731 |
| 80 to 90% | 31,542 | 0.855 | 0.862 |
| 90 to 100% | 56,571 | 0.967 | 0.970 |

(Bins with few states are omitted here and listed in `VALIDATION.md`.)

## How we use it
- **The swing chart** plots $W$ after each goal and each penalty.
- **Big moments**: a penalty is shown when the power play it creates moves $W$ by at least 4 points. At most three are shown.
- **The lead-in callout** ("93% with 2:47 left") is the losing side's peak $W$.

## Limitations
- **No team strength.** Every game starts near 54% for the home team, whatever the matchup. A pregame prior from team
  ratings is the next addition.
- **No shot pressure.** The model does not know a team is outshooting the other 15-3; it moves only on goals, the
  clock, manpower and pulled goalies.
- **Penalty time remaining** is not modeled; a power play is a power play whether 10 seconds or 2 minutes remain.
- **Overtime** uses a fixed rate, not a model.

## Reproduce
`nhl/game/gamedata.py` (`fit_wp`, `wp_home`), `nhl/game/validate.py` (writes `VALIDATION.md`).

## Changelog
- **1.0 (Dec 9, 2026):** a pulled goalie's extra attacker no longer counts as a power play; each pulled goalie has its
  own term. Accuracy is unchanged, and a late power play in a tied game now moves the chance by about 3 points instead
  of about 8, which is what the data shows. The recapped game is left out of the fit.
- **0.1 (Dec 7, 2026):** first version.

## References
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical Association* 89(427), 1128-1134.
- Pettigrew, S. (2015). Assessing the offensive productivity of NHL players using in-game win probabilities. MIT Sloan Sports Analytics Conference.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
- Data: NHL play-by-play, api-web.nhle.com.
