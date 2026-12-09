# Pythagorean expected wins and the Fine Print Rating

Model 12 in the registry. Code: `nba/model.py` (`pythag_pct`, `fpr`, `project_wins`, `home_win_prob`, `add_model_fields`).
Review: December 9, 2026. Review scripts: `nba/review/model_check.py`, `nba/review/ratings_compare.py`,
`nba/review/season_sim_check.py`.

## Summary
`nba/model.py` turns a team's points scored and allowed into expected wins (xW), the gap between real and expected wins
(±xW), a shrunk scoring margin (the Fine Print Rating, FPR), a projected final record and a fallback pregame win chance.
The Pythagorean exponent of 14 fits ten seasons of NBA team records as well as the best exponent we found (13.8), and
first-half ±xW has almost no relation to second-half ±xW (correlation 0.09 over 240 team halves), which is what the
standings note assumes. The shrink constant K = 12 is the best of the values we tried for predicting a team's future
margin. The fallback win chance is weaker than a plain Pythagorean comparison this season (Brier 0.2233 against 0.2216)
and should stay a fallback. The wins-per-point constant (0.033) is about 15% too high; it only affects the retired PROJ
formula.

## What it feeds
- Standings graphic: nothing printed directly since PROJ moved to the season simulation; `add_model_fields` still
  computes `xw`, `luck`, `fpr` and `proj` for every team.
- Tonight card: the "Fine print: X is 15-9, but its margin says 13-11" note (`nba/tonight.py` `luck_note`, shown when
  |±xW| is at least 2.5).
- Tonight card fallback: `home_win_prob` is used only if the shared ratings fail (`nba/tonight.py` `win_probs`, which is
  no longer called; see errors).
- `nba/season_sim.py` uses `fpr` and `true_pct` as the "old" baseline in its validation.

## Data
Points per game and points allowed per game from the morning standings file (`nba/data/standings_<date>.csv`, ESPN).
For validation: team game logs for 2016-17 to 2025-26 without 2019-20 and 2020-21 (240 team-seasons) from the
sportsdataverse-data GitHub releases (ESPN box scores), and this season's 342 finals.

## The model
For a team with $W$ wins in $GP$ games, points per game $PF$ and allowed $PA$:

$$\mathrm{xW} = GP \cdot \frac{PF^{k}}{PF^{k} + PA^{k}}, \qquad k = 14, \qquad \pm\mathrm{xW} = W - \mathrm{xW}.$$

The Fine Print Rating shrinks the average margin $\Delta = PF - PA$ toward zero as if the team had also played $K$
games of average basketball:

$$\mathrm{FPR} = \Delta \cdot \frac{GP}{GP + K}, \qquad K = 12.$$

The old projection gives each remaining game a fixed win chance:

$$\widehat W_{82} = W + (82 - GP)\cdot \mathrm{clip}(0.5 + 0.033\,\mathrm{FPR},\ 0.05,\ 0.95),$$

and the fallback pregame chance is $\Pr(\text{home}) = \Phi\big((\mathrm{FPR}_h - \mathrm{FPR}_a + 2.5)/12.5\big)$.

### Why these choices
The Pythagorean form comes from Bill James's run formula for baseball; for basketball Daryl Morey found an exponent
near 13.9, reported in Dean Oliver's *Basketball on Paper* (2004). John Hollinger later used 16.5. A high exponent fits
basketball because each game has many possessions, so a small per-game margin translates into a large win rate.
The FPR is a simple form of shrinkage toward the league mean, the idea behind Efron and Morris (1975): an early-season
margin over a few games is mostly noise, and adding $K$ average games is equivalent to a normal prior whose weight is
$K$ games. A fixed per-game win chance for the projection ignores schedule and home court; it is kept only as a baseline.

## Assumptions
Margins are a sufficient summary of team strength for these purposes; schedule strength and home/away split are ignored;
a team's strength is constant over the season; the standings file's rounded points per game (one decimal) are exact
enough (the rounding moves xW by at most about 0.04 wins over 24 games).

## Validation
All numbers from `model_check.py` unless marked.

Pythagorean exponent, season totals, 240 team-seasons:

| Exponent | RMSE of xW against real wins |
|---|---|
| 13.8 (best on these data) | 2.96 |
| 14 (house) | 2.97 |
| 16.5 (Hollinger) | 3.54 |

Does ±xW persist? Over 240 team-seasons split at the midpoint, first-half ±xW and second-half ±xW correlate at 0.09.
First-half Pythagorean win percentage predicts second-half win percentage better than first-half win percentage does
(RMSE 0.1178 against 0.1221). This supports the standings note: a record well above the margin tends not to last.

Shrink constant $K$: RMSE of the predicted rest-of-season margin per game from the first $n$ games ($n$ = 5, 10, 15, 20,
30 or 41), all team-seasons:

| K | 0 | 4 | 8 | 12 | 16 | 20 | 30 |
|---|---|---|---|---|---|---|---|
| RMSE (points) | 4.75 | 4.04 | 3.902 | 3.901 | 3.946 | 4.004 | 4.153 |

Wins per point of margin: a regression of win percentage on margin per game over the same team-seasons gives a slope of
0.0284 (intercept 0.500). The code uses 0.033.

Projection (old PROJ formula) against the season simulation, four held-out seasons (2022-23 to 2025-26), cuts at day 21,
42, 70 and 100, 480 team-cuts (`season_sim_check.py`): mean absolute error in rest-of-season wins 5.01 for the old
formula and 5.12 for the simulation as shipped. This season's three November cuts (`season_sim.py --validate`): 1.37
for the old formula, 1.34 for the simulation.

Fallback pregame chance, walk-forward on this season from October 27, 290 games (`ratings_compare.py`):

| Method | Brier | Log loss | Picks right | Margin RMSE |
|---|---|---|---|---|
| FPR fallback (model.py) | 0.2233 | 0.6379 | 63.8% | 14.27 |
| Pythagorean log5 with home edge | 0.2216 | 0.6383 | 66.9% | |
| Better record log5 with home edge | 0.2282 | 0.6611 | 63.4% | |
| Home team at the league rate | 0.2511 | 0.6953 | 48.6% | 15.21 |
| Coin flip | 0.2500 | 0.6931 | | |
| Ridge rating, recap version before Dec 9 (model 13) | 0.2203 | 0.6315 | 64.8% | 14.20 |
| Shared rating since Dec 9 (model 13 version 2.0) | 0.2190 | 0.6289 | 63.8% | 14.04 |

From November 10 (188 games) the fallback's Brier is 0.2277 against 0.2276 for Pythagorean log5. Its best-fitting sd
is 13.5 (it uses 12.5).

## Sanity checks
On the Dec 8 standings, league wins total 342 and league xW totals 343.0; the largest |±xW| is 4.81; four teams trip the
2.5-win note. `true_pct` is clipped to 0.05 to 0.95, so the projection cannot exceed 82 wins.

## Errors found in this review
- `nba/model.py:21` `WINS_PER_POINT = 0.033` against a measured 0.0284. Cosmetic: only the retired PROJ formula and the
  simulation's "old" baseline use it. Open.
- `nba/tonight.py:30-53`: the fallback is reached only through `win_probs`, which nothing calls and which hides failures
  behind `except Exception`. Cosmetic. Open.

## Limitations
xW ignores schedule strength and home/away balance, which matter early in the season. ±xW measures close-game results
and blowouts together, so a team that wins close games and loses blowouts looks "lucky" whatever the cause. The
fallback chance treats home court as a fixed 2.5 points; this season's fitted home edge is about 1.1 points.

## Improvements tested and proposed
- Exponent 13.8 instead of 14: 0.01 wins of RMSE. Not worth a change.
- `WINS_PER_POINT` 0.0284: proposed if the old formula is kept as a baseline.
- Retire the fallback in favor of the shared rating (model 13 paper), and delete `win_probs`.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/ratings_compare.py
python nba/review/model_check.py
python nba/review/season_sim_check.py
```
Results land in `/tmp/nba-review/model_check.json`, `ratings_compare.json` and `season_sim_check.json`.

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): fallback comparison table adds the shared rating that replaced the recap and card ratings; this
  model is unchanged.
