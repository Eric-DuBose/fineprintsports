# Live win probability (v0 reviewed; v1 and v2 shipped 2026-12-09)

Model 3 in the registry. Code: `nhl/game/gamedata.py` (`fit_wp`, `wp_home`, `wp_at`, `WPModel`, `logit_pre`), with the
pregame chance from `nhl/game/pregame.py` (model 2). Review: December 9, 2026.

## Summary
The "How it swung" panel on every recap gives the home team's chance of winning after each goal and each big penalty.
Since v2 (2026-12-09) it starts at the pregame win chance (model 2, computed from games before the recapped one) and
moves with the goal difference, the time left in regulation, the skater advantage and pulled goalies, with a fixed rule
for overtime. The pregame chance counts fully at puck drop and fades to about 0.4 of its log-odds by the final horn.

Tested leave-one-season-out on 412,998 game states from 2021-22 to date, v2 lowers log loss from 0.4937 (v1, the model
it replaces) to 0.4824, a paired difference of -0.0113 (95% interval -0.0143 to -0.0080, bootstrap over games), and it
is better in all six held-out seasons. It stays calibrated (slope 1.007). The gain is largest early in games (first
period 0.6462 to 0.6258) and smallest in the last five minutes (0.2092 to 0.2082), where the score dominates.

History: the review found v0 equal to a score-and-time baseline and its skater term overstated late power plays. v1
(December 9) separated pulled goalies from power plays. v2 adds the pregame prior.

## Late one-goal leads, v2.1 (December 30, 2026)
v2 ran high on one-goal leads late: 97.2% with a minute left, against 93.8% that held (1,526 games). v2.1 adds
$s \cdot \max(0, 1 - t/300)$, where $s$ is +1 or -1 for a one-goal home or away lead (0 otherwise) and $t$ is the
seconds left. It reads 95.2% there, which is still a little high. It applies to games from `gamedata.LATE_FROM` on, so
finished games keep their numbers. Test: `nhl/review/late_lead_check.py`; figures in docs/models/CHANGELOG.md.

## Puck-drop number on the recap (December 2026)
For games from the date in `nhl/game/card_prior.py` on, the recap starts from the win chance the Tonight card posted
(pregame model 2, version 3.1) in place of `pregame.py`. The weights above are unchanged and still fit on version 2
chances. With no card number it falls back to version 2. Check: `nhl/review/recap_prior_review.py`.

## What it feeds
The recap's swing chart (its "Puck drop" row is the pregame chance) and its per-goal numbers, the "big moments" list
(penalties that move the chance by 4 points or more, at most three), the losing team's peak win chance in the automatic
copy ("peaked at 93% with 2:47 left"), and `win_chance_after_each_goal_home_pct` and `pregame_win_chance_pct` in the
facts file the copy writer reads. Since v2 the loser's peak is taken from the first goal on: before it the chart only
carries the pregame chance, and a favorite that lost would otherwise "peak" at puck drop. With no goals there is no
peak line.

## Data
Every play-by-play event with a situation code, 2021-22 to 2026-27 (through December 8, 2026). Each event is labeled
with whether the home team won the game, shootouts included. v2 also needs each game's pregame chance: in training,
`pregame.walk_forward` gives every game one from a model refit every 16 games on earlier games; games without one (the
first weeks of 2021-22, the first season in the data) are left out of the fit.

## The model
With $D$ the home goal difference, $r \in [0,1]$ the fraction of regulation left, $k$ the home skaters minus away
skaters from the situation code, and $u = \sqrt{r + 0.01}$:

$$\operatorname{logit} W = \beta_0 + \beta_1 \frac{D}{u} + \beta_2 \frac{0.1\,k}{u} + \beta_3 D + \beta_4 r .$$

The $D/u$ term follows from treating the rest of the game as a random walk in the score (Stern 1994): the spread of
goals still to come grows like the square root of the time left, so a lead is worth more as the clock runs down. The
skater term is scaled the same way. $\beta_0$ carries home ice. The fit is maximum likelihood with a weak ridge
penalty ($C = 10$) over every event of regulation, one row per event. Fitted on all seasons:
$\beta_1 = 0.589$, $\beta_2 = 0.683$, $\beta_3 = 0.074$, $\beta_4 = 0.083$, $\beta_0 = 0.079$.

In v0 the skater edge was clipped to $[-1, 1]$ in production. Once regulation ends:

$$W = \begin{cases} 1 \text{ or } 0 & \text{if a team leads (the game is over)}\\ \operatorname{clip}\big(\pi_{OT} + 0.12\,\operatorname{sign}(k),\ 0.05,\ 0.95\big) & \text{if tied}\end{cases}$$

with $\pi_{OT}$ the share of games reaching overtime that the home team won (0.528 on all seasons).

**v1 (shipped December 9, 2026).** $k$ becomes the effective skater edge, $k^* = (h_s - \mathbf{1}\{\text{home goalie
pulled}\}) - (a_s - \mathbf{1}\{\text{away goalie pulled}\})$, clipped to $[-2, 2]$, so a 6-on-5 with an empty net is
even strength. Three terms are added: $\beta_5 k^*$ and one indicator for each pulled goalie, $\beta_6 E_H + \beta_7 E_A$.
Fitted on all seasons: $\beta_1 = 0.586$, $\beta_2 = 0.139$, $\beta_3 = 0.078$, $\beta_4 = 0.080$, $\beta_5 = 0.056$,
$\beta_6 = 0.324$, $\beta_7 = -0.386$. The recap fits it without the game being recapped, and the overtime rule uses
the sign of $k^*$. This is v1_eff below.

**v2 (shipped 2026-12-09).** With $p_0$ the pregame home win chance (model 2, from games before this one, clipped to
$[0.01, 0.99]$) and $\ell = \operatorname{logit} p_0$:

$$
\operatorname{logit} W = \ell\, r + \gamma_1 \frac{D}{u} + \gamma_2 \frac{0.1\,k^*}{u} + \gamma_3 D + \gamma_4 (1 - r)
+ \gamma_5 k^* + \gamma_6 E_H + \gamma_7 E_A + \gamma_8\, \ell\,(1 - r).
$$

There is no intercept, and every term but the first is 0 at puck drop (level score, even strength, both goalies in,
$r = 1$), so $W = p_0$ exactly when the game starts. The weight on the pregame log-odds moves in a straight line from 1
at puck drop to $\gamma_8$ at the final horn; $\gamma_4$ is home ice beyond what the pregame chance already holds. The
term $\ell\,r$ is a fixed offset, so `gamedata.WPModel` fits $\gamma$ by L-BFGS on the summed log loss plus
$\lVert\gamma\rVert^2/20$, the same light ridge penalty as scikit-learn's $C = 10$ in v1. Fitted on all seasons
(validation data: out-of-sample xG behind the pregame chances):
$\gamma_1 = 0.598$, $\gamma_2 = 0.662$, $\gamma_3 = 0.037$, $\gamma_4 = 0.040$, $\gamma_5 = -0.034$, $\gamma_6 = 0.280$,
$\gamma_7 = -0.359$, $\gamma_8 = 0.425$. The overtime rule is unchanged.

The review's form (v2_free below) had a free intercept and free weights on $\ell$ and $\ell\,r$. Pinning the start
costs nothing measurable (paired difference -0.0000, interval -0.0001 to +0.0001) and makes the chart's first row equal
the pregame chance printed anywhere else on the recap.

## Assumptions
- In v0 and v1, goals arrive at a rate that does not depend on who is playing (no team strength). v2 carries team
  strength only through the pregame chance; nothing in the game itself (shots, xG) updates it.
- The pregame chance's weight falls in a straight line with time left.
- The skater edge means the same thing whether it comes from a penalty or a pulled goalie. It does not (below).
- A power play has the same value however much of it is left.

## Validation

### Acceptance test for v2 (2026-12-09)
`python nhl/review/upgrade_review.py` (output `/tmp/nhl-review/upgrade.md`). Leave one season out, one state per game
per minute (the last event in each minute), regulation only. The pregame chance is model 2 v2.0 run walk-forward on
out-of-sample xG. v2 is scored through the production functions (`gamedata.fit_wp`, `gamedata.wp_home`); v1 is the
model merged on December 9, refit on the same folds. States of games without a pregame chance (the first weeks of
2021-22) are left out for every model, which is why the state count is below the review's 422,590.

| Season | States | v1 | v2 | Home rate |
|---|---|---|---|---|
| 2021-22 | 69,041 | 0.4880 | 0.4738 | 0.6909 |
| 2022-23 | 78,574 | 0.4950 | 0.4823 | 0.6925 |
| 2023-24 | 78,577 | 0.4864 | 0.4738 | 0.6898 |
| 2024-25 | 78,638 | 0.4930 | 0.4845 | 0.6875 |
| 2025-26 | 78,582 | 0.5038 | 0.4966 | 0.6927 |
| 2026-27 | 29,586 | 0.4981 | 0.4829 | 0.6931 |
| All | 412,998 | 0.4937 | 0.4824 | 0.6908 |

Log loss shown; Brier pooled: v1 0.1681, v2 0.1632, home rate 0.2489.

Paired differences in log loss per state, 95% intervals from 2,000 bootstrap resamples of games (the states of one game
move together, so games are resampled whole):

| Comparison | Difference | 95% interval | Seasons better |
|---|---|---|---|
| v2 vs v1 | -0.0113 | -0.0143 to -0.0080 | 6 of 6 |
| v2_free (review form, free intercept) vs v1 | -0.0112 | -0.0143 to -0.0083 | 6 of 6 |
| v2 vs v2_free | -0.0000 | -0.0001 to +0.0001 | 3 of 6 |

By stage of the game:

| Stage | States | v1 | v2 |
|---|---|---|---|
| First period | 135,853 | 0.6462 | 0.6258 |
| Second period | 135,846 | 0.5214 | 0.5111 |
| Third period | 141,299 | 0.3205 | 0.3171 |
| Last 5 minutes | 40,366 | 0.2092 | 0.2082 |

Calibration of v2, all folds pooled (slope 1.007; v1 1.012):

| Predicted home win | States | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 42,248 | 0.033 | 0.027 |
| 10 to 20% | 26,360 | 0.151 | 0.156 |
| 20 to 30% | 30,441 | 0.251 | 0.267 |
| 30 to 40% | 32,636 | 0.350 | 0.345 |
| 40 to 50% | 46,439 | 0.455 | 0.461 |
| 50 to 60% | 62,069 | 0.548 | 0.539 |
| 60 to 70% | 42,337 | 0.647 | 0.652 |
| 70 to 80% | 37,825 | 0.751 | 0.754 |
| 80 to 90% | 34,371 | 0.850 | 0.848 |
| 90 to 100% | 58,272 | 0.967 | 0.968 |

v1 put 137,121 states (a third) in the 50 to 60% bin because every tied state started near 53%; v2 spreads them by
matchup and stays calibrated in every bin.

A note on leakage: a training game's pregame chance comes from a model fit on games before it, which for a held-out
season can include that season's games when the training game comes later. That touches only the coefficient on the
pregame log-odds, never a held-out game's own inputs, and is far too small to matter.

The production check (`python nhl/game/validate.py`, `nhl/game/VALIDATION.md`, rerun 2026-12-09) runs the shipped
code end to end, pregame chances included, on its own out-of-sample xG. It agrees with the acceptance test to within
0.0005 per season:

| Season | States | Log loss | Brier | Calibration slope |
|---|---|---|---|---|
| 2021-22 | 69,041 | 0.4737 | 0.1598 | 1.07 |
| 2022-23 | 78,574 | 0.4825 | 0.1630 | 0.96 |
| 2023-24 | 78,577 | 0.4735 | 0.1600 | 1.03 |
| 2024-25 | 78,638 | 0.4847 | 0.1643 | 1.00 |
| 2025-26 | 78,582 | 0.4971 | 0.1691 | 1.01 |
| 2026-27 | 29,586 | 0.4829 | 0.1623 | 0.95 |
| All (state-weighted) | 412,998 | 0.4825 | 0.1633 | |

### Review of v0 (December 9)
Leave one season out: each season is scored by a model fit on the other five, at one state per game per minute (the
last event in each minute), so long and busy games do not dominate (`python nhl/review/wp_review.py`, output
`/tmp/nhl-review/wp.md`). Models on the same states: v0 as shipped (calling `fit_wp` and `wp_home`); a score-and-time
baseline (the $D/u$, $D$ and $r$ terms only); v1_eff (skater edge that does not count a pulled goalie's extra
attacker, plus one indicator per pulled goalie); v1_prior (v1_eff plus the walk-forward pregame probability from the
pregame review, entered as its log-odds and log-odds times $r$ so it fades during the game); v1_ppleft (plus time left
in the current manpower state); the home rate of the training seasons; a coin flip.

| Season | States | v0 | Score and time | v1_prior | Home rate | Coin |
|---|---|---|---|---|---|---|
| 2021-22 | 78,633 | 0.4873 | 0.4873 | 0.4764 | 0.6904 | 0.6931 |
| 2022-23 | 78,574 | 0.4951 | 0.4951 | 0.4823 | 0.6925 | 0.6931 |
| 2023-24 | 78,577 | 0.4864 | 0.4865 | 0.4736 | 0.6898 | 0.6931 |
| 2024-25 | 78,638 | 0.4929 | 0.4930 | 0.4835 | 0.6875 | 0.6931 |
| 2025-26 | 78,582 | 0.5038 | 0.5039 | 0.4980 | 0.6927 | 0.6931 |
| 2026-27 | 29,586 | 0.4981 | 0.4982 | 0.4843 | 0.6931 | 0.6931 |
| All | 422,590 | 0.4934 | 0.4935 | 0.4829 | 0.6908 | 0.6931 |

Log loss shown; Brier scores pooled: v0 0.1680, score and time 0.1680, v1_prior 0.1634, home rate 0.2488, coin
0.2500. v1_eff matches v0 to four decimals (0.4934) and v1_ppleft is within 0.0001 of v1_prior (0.4828). The pooled rows are
state-weighted means of the season rows.

Before v2, the shipped v1 (`python nhl/game/validate.py`, rerun on December 9) reproduced v1_eff season by
season: 0.4873, 0.4950, 0.4864, 0.4929, 0.5038 and 0.4981, calibration slopes 0.95 to 1.07.

Calibration of v0, all folds pooled (calibration slope 1.013, intercept $-0.005$):

| Predicted home win | States | Mean predicted | Home won |
|---|---|---|---|
| 0 to 10% | 41,503 | 0.033 | 0.028 |
| 10 to 20% | 25,319 | 0.152 | 0.156 |
| 20 to 30% | 22,856 | 0.252 | 0.258 |
| 30 to 40% | 43,112 | 0.343 | 0.348 |
| 40 to 50% | 2,251 | 0.482 | 0.502 |
| 50 to 60% | 138,754 | 0.533 | 0.528 |
| 60 to 70% | 6,833 | 0.693 | 0.698 |
| 70 to 80% | 53,828 | 0.733 | 0.731 |
| 80 to 90% | 31,468 | 0.854 | 0.861 |
| 90 to 100% | 56,666 | 0.968 | 0.969 |

The bins are lumpy because v0 has no team strength: every tied state sits between 52% and 54%. With the pregame prior
the states spread across every bin and stay calibrated (slope 1.010).

Subsets, all folds:

| Subset | States | v0 log loss | v1_prior log loss | v0 slope | v1_prior slope |
|---|---|---|---|---|---|
| Last 5 minutes of regulation | 41,325 | 0.2095 | 0.2087 | 0.96 | 0.96 |
| Home on a power play | 36,410 | 0.4985 | 0.4873 | 1.02 | 1.02 |
| A goalie pulled | 9,358 | 0.1064 | 0.1071 | 0.97 | 0.97 |
| First period | 138,768 | 0.6456 | 0.6264 | 0.96 | 0.97 |

## Sanity checks
v2, fit on all seasons (the acceptance-test data), home win chance:

| Pregame home chance | Minute 0, tied | Minute 20, tied | Minute 40, tied | Minute 55, tied | Minute 30, home +1 | Minute 55, home +1 | Minute 58, tied, home power play |
|---|---|---|---|---|---|---|---|
| 35% | 0.350 | 0.381 | 0.412 | 0.436 | 0.612 | 0.851 | 0.512 |
| 50% | 0.500 | 0.503 | 0.507 | 0.509 | 0.710 | 0.884 | 0.580 |
| 65% | 0.650 | 0.626 | 0.601 | 0.582 | 0.792 | 0.911 | 0.645 |

- The chance at puck drop equals the pregame chance for 49 values from 2% to 98% (to machine precision).
- It rises with the lead at every minute 0 to 59 and every lead -4 to +3, for three pregame chances, and it rises with
  the pregame chance at every minute and lead -3 to +3.
- In a tied game the chance drifts from the pregame number toward about 52% for the home team as time runs out, which
  is what a fading prior should do.
- Power plays late in tied games are worth more in v2 than in v1. Gain from a home power play in a tied game, both
  goalies in, pregame 50%: v2 +0.9, +1.5, +3.1, +4.5, +7.0 and +11.1 points at minutes 5, 30, 50, 55, 58 and 59.5,
  against v1's +1.7, +1.9, +2.2, +2.5, +3.1 and +3.9. The fitted terms moved ($\gamma_2 = 0.662$ on the scaled edge
  against v1's 0.139; $\gamma_5 = -0.034$ against 0.056) once team strength was in the model. The data side with v2.
  Tied regulation states with both goalies in, one per game-minute, all seasons (fit on all seasons, so in sample):

| Minutes | Edge | Game-minutes | Home won | v1 mean | v2 mean |
|---|---|---|---|---|---|
| 50 to 55 | home power play | 507 | 0.570 | 0.546 | 0.561 |
| 50 to 55 | even | 6,049 | 0.524 | 0.523 | 0.528 |
| 50 to 55 | away power play | 432 | 0.500 | 0.499 | 0.490 |
| 55 to 58 | home power play | 216 | 0.583 | 0.549 | 0.585 |
| 55 to 58 | even | 3,727 | 0.531 | 0.521 | 0.525 |
| 55 to 58 | away power play | 228 | 0.408 | 0.494 | 0.460 |
| 58 to 60 | home power play | 142 | 0.606 | 0.558 | 0.633 |
| 58 to 60 | even | 2,672 | 0.539 | 0.520 | 0.525 |
| 58 to 60 | away power play | 101 | 0.307 | 0.484 | 0.422 |

  The samples are small and game-minutes within a game are correlated, but in every late bucket v1's power-play
  effect is too small and v2's is closer. The December 9 review compared models with the average over minutes 50 to 59
  (about 4 points) and judged v0's +8.1 at minute 58 too large; split by minute, the last two minutes show an effect
  that size. So v2 will flag more late penalties as big moments (4 points or more) than v1 did, and that is what the
  data support.

Values from v0 fit on all seasons:

| Minute | Home lead | Skater edge | Home win |
|---|---|---|---|
| 0 | 0 | 0 | 0.540 |
| 30 | +1 | 0 | 0.735 |
| 50 | +1 | 0 | 0.827 |
| 55 | +1 | 0 | 0.890 |
| 59 | +1 | 0 | 0.977 |
| 59.9 | +1 | 0 | 0.996 |
| 40 | +2 | 0 | 0.906 |
| 40 | -2 | 0 | 0.114 |
| 59 | -1 | +1 | 0.040 |

The chance rises with the lead at every minute from 0 to 59 and every lead from -4 to +3. The home and away chances
add to 1 by construction (the chart plots $W$ and $1 - W$).

The skater term, though, behaves oddly late in tied games. The gain from a home power play, in win-chance points:

| Minute | v0 | v1_eff (pulled goalies separated) |
|---|---|---|
| 5 | +1.8 | +1.7 |
| 30 | +2.4 | +1.9 |
| 50 | +4.0 | +2.2 |
| 55 | +5.5 | +2.5 |
| 58 | +8.1 | +3.1 |
| 59.5 | +12.2 | +3.9 |

In the data, home teams in tied games between minutes 50 and 59 won 57.1% of game-minutes on a power play (868),
52.9% at even strength (12,439) and 45.2% shorthanded (775), a gap of about 4 points either way, averaged over those
minutes. That sits between the two models, closer to v1_eff, but the game-minutes are correlated within games, so the
data cannot settle the minute-by-minute shape.

Overtime rule against overtime states (half-minute states in tied overtime): home power play 0.628 observed vs 0.648 by
the rule (596 states), even 0.518 vs 0.528 (6,972), away power play 0.440 vs 0.408 (450). The 0.12 power-play
adjustment is a little large for the away side, within the noise for the home side.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| The skater edge in training is raw skaters, so a trailing team's pulled goalie (6 on 5) is fitted as if it were a power play. The term adds nothing to accuracy overall and, through its $1/\sqrt{r}$ scaling, makes a late power play in a tied game worth about twice what a model that separates the two finds. Late tied-game penalties therefore clear the 4-point "big moment" bar more easily than the data supports. | `gamedata.py:52-56`, `:30-32` | could publish wrong (overstated swings) | fixed Dec 9 (v1, above). Refit on all seasons, the gain from a home power play in a tied game at minute 58 is +3.1 points (was +8.1), matching v1_eff; log loss unchanged |
| The model is fit on every event in the data, including the game being recapped (its own result is in the labels). One game in about 7,000, so the effect is negligible, but it is not out of sample. | `gamedata.py:90` | cosmetic | fixed Dec 9: fit without the recapped game |
| Dead code: `_states` is never called and `ot` in `fit_wp` is unused. | `gamedata.py:18-27`, `:59` | cosmetic | fixed Dec 9: removed |

## Limitations
- Team strength enters only before the game. A team that dominates play but has not scored gets no credit until it
  scores (no shot pressure term).
- The pregame chance comes from a model with its own limits (model 2). The live model is fit on version 2 chances, which
  leave out goaltending and special teams. The number the recap starts from has counted both since December 26, 2026,
  when the Tonight card has one.
- The overtime rule is fixed, not fit, and the 0.12 is a working value.
- One row per event in the fit weights busy stretches more; the validation scores one state per minute to avoid that.

## Improvements (tested, ranked by gain per hour)
1. Pregame strength prior: log loss 0.4937 to 0.4824 (-0.0113, interval -0.0143 to -0.0080), better in all six
   held-out seasons. Done 2026-12-09 (v2), with the start pinned to the pregame chance.
2. Separate pulled goalies from power plays (v1_eff). No change in log loss, but the late power-play swings drop to
   what the data supports. Done December 9.
3. Time left in the power play: no measurable gain (0.4829 to 0.4828). Not worth adding.
4. Fit the overtime power-play effect from overtime states instead of fixing it at 0.12. Small, about 30 minutes.

## How to reproduce
```
python nhl/review/upgrade_review.py  # v2 acceptance test against v1; about 4 minutes; writes /tmp/nhl-review/upgrade.md
python nhl/game/validate.py          # production v2, leave one season out; writes nhl/game/VALIDATION.md
python nhl/review/pregame_review.py   # review of v0: builds the pregame prior cache used by v1_prior
python nhl/review/wp_review.py        # review of v0 (kept as fit_v0 / wp_v0 in the script); about an hour
```

## Version history
- 0.1 (Dec 7, 2026): first version.
- Review (December 9, 2026): leave-one-season-out validation with baselines, skater-term finding, prior tested.
- 1.0 (2026-12-09): v1 shipped (effective skater edge, pulled-goalie terms, edge clipped to plus or minus 2, fit without
  the recapped game); dead code removed.
- 2.0 (2026-12-09): pregame prior (model 2 v2.0, from games before the recapped one) entered as a fading offset, start
  pinned to the pregame chance, fit by `gamedata.WPModel`; games without a pregame chance left out of training; the
  recap's loser peak counted from the first goal on; `pregame_win_chance_pct` added to the facts file. Eric approved
  shipping on December 9 on the condition that it beat v1 on held-out seasons.
- 2.1 (2026-12-30): late one-goal-lead term, for games from December 30 on. Eric approved December 29.

## References
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
- Cox, D. R. (1958). Two further applications of a model for binary regression. *Biometrika* 45(3/4), 562-565.
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical
  Association* 89(427), 1128-1134.
- Data: NHL play-by-play, api-web.nhle.com.
