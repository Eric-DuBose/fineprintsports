---
title: "NHL win probability"
dek: "Each team's chance to win before puck drop and at any moment after, from team strength, the score, the clock and who is on the ice."
sport: nhl
version: "2.0"
updated: 2026-12-09
order: 11
---

## Summary
This page covers two linked models. The pregame win chance on our tonight card comes from each team's share of 5-on-5 expected
goals this season, leaning on last season's share while the season is young. The win-probability line on our recaps
("How it swung") starts at that pregame chance and then moves with the goal differential, the time left in
regulation and the skater advantage, with a pulled goalie kept apart from a power play. Both are tested only on games
they never saw: the pregame model game by game in schedule order, the live model one season at a time. Game states we call
70% end in a home win about 70% of the time.

## Pregame win chance
For each team, $X^F$ and $X^A$ are its 5-on-5 expected goals for and against this season before tonight, and $s_{-1}$
its 5-on-5 xG share last season. Its rating is

$$
R = \frac{X^F + 20\,\mu}{X^F + X^A + 20}, \qquad \mu = 0.5 + 0.5\,(s_{-1} - 0.5).
$$

Last season's share, pulled halfway back to even, counts like 20 expected goals of play (about five games): it is the
whole rating on opening night and a fifth of it after 20 games. The home team's chance is

$$
p_0 = \frac{1}{1 + e^{-(\beta_0 + \beta_1 (R_h - R_a))}},
$$

fit on every earlier game in our data (2021-22 on) in which both teams had played at least three games. $\beta_0$
carries home ice. On December 8 data: 6,731 games, $\beta_1 = 9.12$, $\beta_0 = 0.153$ (53.8% for the home team when the
ratings are equal).

Tested in schedule order, each game predicted by a model fit only on earlier games, 2021-22 to December 8:

| Model | Games | Log loss | Picks the winner |
|---|---|---|---|
| Coin flip | 5,615 | 0.693 | |
| Home team | 5,615 | 0.691 | 53.3% |
| Points % gap | 5,615 | 0.673 | 58.3% |
| Previous version (season share and last 10, this season only) | 5,615 | 0.668 | 59.0% |
| This model | 5,615 | 0.665 | 59.3% |

The paired gain over the previous version is 0.0038 (95% interval 0.0012 to 0.0063). In the first weeks of a season,
where the previous version had few games to learn from, the gain is 0.028 (0.005 to 0.052). Adding points percentage
helped after mid-November but hurt before it, so it is not in the model.

For games from December 26, 2026 on, the recap starts from the win chance the Tonight card posted, so the two match. If
the card has no number for a game, and for games before that date, the recap computes the chance above from earlier
games only.

### On the tonight card: goalies, injuries and lineups
Since December 11 the tonight card adds four inputs to the rating above: the starting goalie's goals saved above
expected, special teams, back-to-backs, and the lineup. The lineup input sums each expected skater's offense per game
(his own expected goals plus half his assists) and compares it with the team's usual lineup over its last 10 games, so
a missing star lowers his team's chance. A one-SD lineup gap is worth about 2 points on an even game; Connor McDavid
missing a game is worth about 6 points.

Before a game is played, the expected lineup is the team's last lineup. The starting goalie is the one ESPN lists as the
probable starter. If none is listed, we name no goalie and use the average rating of the goalies who started the team's
earlier games this season, weighted by starts.

From January 1, 2027, a skater who played in the last game and is now listed out or suspended on ESPN's injury report, or
is no longer on the NHL roster, is taken out of that lineup, and the team's most used available spare fills in. In tests on past games this did not make the
number more accurate. We do it so a player already ruled out is not counted as playing. A player listed day-to-day still
counts, and one coming back counts as out until he plays a game. The playoff odds do not count missing players yet.

Skater defense is not measured: our data has no record of who was on the ice for each shot.

## Notation
| Symbol | Meaning |
|---|---|
| $D$ | Home goals minus away goals |
| $r \in [0,1]$ | Fraction of regulation left: seconds remaining / 3,600 |
| $k$ | Home skaters minus away skaters, not counting a pulled goalie's extra attacker (e.g. +1 on a home power play, 0 at 6 on 5 with an empty net), between -2 and +2 |
| $E_H, E_A$ | 1 if the home (away) goalie is pulled |
| $W$ | Home win probability |
| $p_0$, $\ell$ | Pregame home win chance (above) and its log-odds, $\ell = \ln\frac{p_0}{1 - p_0}$ |
| $\pi_{OT}$ | Share of games reaching overtime that the home team won |

## Live model
In regulation,

$$
\operatorname{logit} W = \ell\,r + \gamma_1 \frac{D}{\sqrt{r + 0.01}} + \gamma_2 \frac{0.1\,k}{\sqrt{r + 0.01}} + \gamma_3 D + \gamma_4 (1 - r) + \gamma_5 k + \gamma_6 E_H + \gamma_7 E_A + \gamma_8\,\ell\,(1 - r) .
$$

At puck drop ($r = 1$, level score, even strength) every term but the first is zero, so $W = p_0$: the chart starts at
the pregame chance. The pregame log-odds then count with a weight that falls in a straight line from 1 to $\gamma_8$
(about 0.4) at the final horn.
The $D/\sqrt{r}$ term comes from treating the remaining score difference as a random walk: the spread of goals still
to come grows with the square root of time left, so a one-goal lead is worth more as the clock runs down (Stern 1994).
The skater term is scaled the same way: a power play matters more late. A team that pulls its goalie gets its own
term instead of being treated as if it had a power play. $\gamma_4$ is home ice beyond what $p_0$ already holds.
The 0.01 keeps the terms finite at the horn.

At the end of regulation with the game tied, and in overtime,

$$
W = \operatorname{clip}\big(\pi_{OT} + 0.12\,\operatorname{sign}(k),\ 0.05,\ 0.95\big),
$$

where $\pi_{OT}$ is recomputed from all games each time a recap is built (0.528 on Dec 8 data) and 0.12 is a working value for a 3-on-3 power play. Once a team leads after
regulation the game is over: $W$ is 1 or 0.

## Estimation
Every play-by-play event in regulation is one row, labeled with whether the home team won the game (including in a
shootout). Each game's $p_0$ comes from the pregame model fit only on games before it. The $\gamma$ are fit by maximum
likelihood with a weak $\ell_2$ penalty ($\lVert\gamma\rVert^2/20$, the same as scikit-learn's $C = 10$), with
$\ell\,r$ as a fixed offset. The game being recapped is left out of the fit, and so are the first weeks of 2021-22,
which have no pregame chance.

## Validation
Each season is scored by a model fit on the other five. To keep busy stretches from dominating, we score one state per
game per minute.

| Season tested | States | Log loss | Brier | Calibration slope | Log loss, home rate only | Log loss, previous version |
|---|---|---|---|---|---|---|
| 2021-22 | 69,041 | 0.474 | 0.160 | 1.07 | 0.691 | 0.488 |
| 2022-23 | 78,574 | 0.483 | 0.163 | 0.96 | 0.693 | 0.495 |
| 2023-24 | 78,577 | 0.474 | 0.160 | 1.03 | 0.690 | 0.486 |
| 2024-25 | 78,638 | 0.485 | 0.164 | 1.00 | 0.688 | 0.493 |
| 2025-26 | 78,582 | 0.497 | 0.169 | 1.01 | 0.693 | 0.504 |
| 2026-27 (to Dec 8) | 29,586 | 0.483 | 0.162 | 0.95 | 0.693 | 0.498 |

The previous version had no pregame chance. Adding it lowers log loss by 0.0113 per state (95% interval 0.0080 to
0.0143, resampling whole games), in every season, most in the first period (0.646 to 0.626).

The calibration slope is the coefficient from regressing the result on $\operatorname{logit} W$. A slope of 1 means
the model's confidence is right. Below 1 means it is too confident; above 1, too timid.

| Predicted home win | States | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 42,199 | 0.033 | 0.027 |
| 10 to 20% | 26,399 | 0.151 | 0.157 |
| 20 to 30% | 30,358 | 0.251 | 0.266 |
| 30 to 40% | 32,755 | 0.350 | 0.347 |
| 40 to 50% | 46,440 | 0.456 | 0.462 |
| 50 to 60% | 62,127 | 0.548 | 0.538 |
| 60 to 70% | 42,141 | 0.647 | 0.652 |
| 70 to 80% | 37,928 | 0.750 | 0.753 |
| 80 to 90% | 34,383 | 0.850 | 0.848 |
| 90 to 100% | 58,268 | 0.967 | 0.968 |

## How we use it
- **The tonight card** prints $p_0$ as the modeled winner's chance; Game of the Night uses it for closeness.
- **The swing chart** starts at $p_0$ ("Puck drop") and plots $W$ after each goal and each penalty.
- **Big moments**: a penalty is shown when the power play it creates moves $W$ by at least 4 points. At most three are shown.
- **The lead-in callout** ("93% with 2:47 left") is the losing side's peak $W$ from the first goal on.

## Limitations
- **Team strength enters only before the game.** The live model does not know a team is outshooting the other 15-3;
  it moves only on goals, the clock, manpower and pulled goalies.
- **The 5-on-5 rating sees only shot quality.** The Tonight card adds goalies, special teams, back-to-backs and the
  lineup. Finishing is only partly covered, and a roster rebuilt over the summer looks like last season's team for a few
  weeks.
- **Penalty time remaining** is not modeled; a power play is a power play whether 10 seconds or 2 minutes remain.
- **Overtime** uses a fixed rate, not a model.

## Reproduce
`nhl/game/pregame.py` (`features`, `fit_features`, `walk_forward`, `chance_before`), `nhl/game/gamedata.py`
(`fit_wp`, `wp_home`), `nhl/game/validate.py` (writes `VALIDATION.md`), `nhl/review/upgrade_review.py` (the comparison
with the previous versions).

## Changelog
- **2.0 (Dec 9, 2026):** the pregame chance now shrinks this season's 5-on-5 xG share toward last season's and learns
  from every earlier season; the recap's win-probability line starts at that chance and lets it fade over the game.
  Late power plays in tied games now move the chance more (about 7 points at minute 58, up from 3), which matches what
  happened in past games split by minute.
- **1.0 (Dec 9, 2026):** a pulled goalie's extra attacker no longer counts as a power play; each pulled goalie has its
  own term. Accuracy is unchanged, and a late power play in a tied game now moves the chance by about 3 points instead
  of about 8. (Version 2.0, with team strength in the model, revised this to about 7.) The recapped game is left out of
  the fit.
- **0.1 (Dec 7, 2026):** first version.

## References
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical Association* 89(427), 1128-1134.
- Pettigrew, S. (2015). Assessing the offensive productivity of NHL players using in-game win probabilities. MIT Sloan Sports Analytics Conference.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
- Data: NHL play-by-play, api-web.nhle.com.
