# Live win probability (v0 reviewed; v1 shipped December 9, 2026)

Model 3 in the registry. Code: `nhl/game/gamedata.py` (`fit_wp`, `wp_home`, `wp_at`). Review: December 9, 2026.

## Summary
The "How it swung" panel on every recap gives the home team's chance of winning after each goal and each big penalty.
It is a logistic regression on the goal difference, the time left in regulation and the skater advantage, with a
fixed rule for overtime. Tested leave-one-season-out on 422,590 game states from 2021-22 to date, it is well
calibrated (calibration slope 1.01) and far better than the home-team rate (log loss 0.4934 against 0.6908). It is no
better than the same model without the skater term (0.4935), and that term, trained on states that mix power plays
with pulled goalies, makes a late power play in a tied game look about twice as valuable as a model that separates the
two. Adding a pregame strength prior lowers log loss to 0.4829, the largest gain we found. Since December 9 the recap
runs v1, which separates pulled goalies from power plays (same accuracy, smaller late power-play swings); the prior
waits for Eric's decision.

## What it feeds
The recap's swing chart and its per-goal numbers, the "big moments" list (penalties that move the chance by 4 points
or more, at most three), the losing team's peak win chance in the automatic copy ("peaked at 93% with 2:47 left"), and
`win_chance_after_each_goal_home_pct` in the facts file the copy writer reads.

## Data
Every play-by-play event with a situation code, 2021-22 to 2026-27 (through December 8, 2026). Each event is labeled
with whether the home team won the game, shootouts included.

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

## Assumptions
- Goals arrive at a rate that does not depend on who is playing (no team strength).
- The skater edge means the same thing whether it comes from a penalty or a pulled goalie. It does not (below).
- A power play has the same value however much of it is left.

## Validation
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

The shipped v1 (`python nhl/game/validate.py`, `nhl/game/VALIDATION.md`, rerun December 9) reproduces v1_eff season by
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
- No team strength: every game starts at 54% for the home team, whatever the matchup (fixed by the prior, below).
- No shot pressure: a team outshooting the other 15 to 3 gets no credit until it scores.
- The overtime rule is fixed, not fit, and the 0.12 is a working value.
- One row per event in the fit weights busy stretches more; the validation scores one state per minute to avoid that.

## Improvements (tested, ranked by gain per hour)
1. Pregame strength prior (held for Eric): add the pregame model's log-odds and its product with time left. Log loss 0.4934 to 0.4829
   (-0.0105, about 2%), Brier 0.1680 to 0.1634; the first period improves most (0.6456 to 0.6264). Needs the
   calibrated pregame model first; about two hours with tests.
2. Separate pulled goalies from power plays (v1_eff). No change in log loss, but the late power-play swings drop to
   what the data supports. Done December 9.
3. Time left in the power play: no measurable gain (0.4829 to 0.4828). Not worth adding.
4. Fit the overtime power-play effect from overtime states instead of fixing it at 0.12. Small, about 30 minutes.

## How to reproduce
```
python nhl/review/pregame_review.py   # builds the pregame prior cache used by v1_prior
python nhl/review/wp_review.py        # about an hour single-threaded on a busy machine; writes /tmp/nhl-review/wp.md
```

## Version history
- 0.1 (Dec 7, 2026): first version.
- Review (December 9, 2026): leave-one-season-out validation with baselines, skater-term finding, prior tested.
- 1.0 (2026-12-09): v1 shipped (effective skater edge, pulled-goalie terms, edge clipped to plus or minus 2, fit without
  the recapped game); dead code removed.

## References
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
- Cox, D. R. (1958). Two further applications of a model for binary regression. *Biometrika* 45(3/4), 562-565.
- Stern, H. (1994). A Brownian motion model for the progress of sports scores. *Journal of the American Statistical
  Association* 89(427), 1128-1134.
- Data: NHL play-by-play, api-web.nhle.com.
