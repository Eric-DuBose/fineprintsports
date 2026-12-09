# Season simulation: the standings PROJ column

Model 15 in the registry. Code: `nba/season_sim.py` (`ratings`, `strength`, `run`, `validate`), called by
`nba/standings.py` line 319. Review: December 9, 2026. Review scripts: `nba/review/season_sim_check.py`,
`hist_ratings.py`, `hist_tune.py`, `shared_rating.py`.

## Summary
PROJ on the standings graphic is the average record of 10,000 simulated seasons. Each simulation plays every remaining
game from a team rating with a fading preseason prior, home court, back-to-backs and a per-season rating shock. Tested
from four cut dates in each of four held-out seasons (480 team-cuts), the projected rest-of-season wins miss by 5.12 on
average against 5.01 for the retired one-line formula, so the simulation does not beat its simplest baseline on the mean.
Its 10th to 90th percentile range is honest: it contains the real result 79% of the time (80% is the target). Its rating
is the best of the three house ratings at single games (held-out Brier 0.2144 against 0.2174 for the recap's), which is
why the model 13 paper recommends it as the shared rating. Ratings without recency decay project the season slightly
better (4.99).

## What it feeds
The standings graphic's PROJ column (rounded mean wins and 82 minus that), the footer "the average of 10,000 simulated
seasons", and the 10th and 90th percentiles kept in the output.

## Data
2026-27 finals from `nba/data/`, the remaining schedule in `nba/data/schedule.csv` (ESPN), the morning standings file
for official records, the cached shot-quality margins, and `nba/ref/prior_2025_26.csv`: each team's 2025-26 adjusted net
rating from Basketball-Reference (NRtg/A). For validation, 2021-22 to 2025-26 from the sportsdataverse-data GitHub
releases; there the prior is half of each team's previous-season ridge rating, computed from the same data.

## The model
Ratings $r_t$ (points per 100) solve the ridge problem of model 13 with target $0.7\,\mathrm{Net} + 0.3\,\mathrm{xNet}$
and a prior mean $m_t = f \cdot 0.5 \cdot \mathrm{NRtg}^{2025\text{-}26}_t$ (centered), penalty weight
$\lambda = 6f + 8(1 - f)$, where $f = \max(0,\ 1 - \overline{GP}/25)$ fades the prior to nothing by 25 games played:

$$\min \sum_g w_g (y_g - \eta - r_h + r_a)^2 + \lambda \sum_t (r_t - m_t)^2 + 0.1\,\eta^2 .$$

Home court used in the simulation is $\tfrac12 \hat\eta + \tfrac12 \cdot 2.5$ per 100. Each team's rating uncertainty is

$$s_t = \sqrt{\frac{(13.5 \cdot 100/\bar P)^2}{n^{\mathrm{eff}}_t + 8} + 1.5^2},$$

with $n^{\mathrm{eff}}_t$ the sum of its decay weights and 1.5 per 100 for in-season drift. In simulation $k$ every team
draws one shock $z_{tk} \sim N(0, s_t^2)$ for the whole season, and each remaining game's home margin is

$$M_{gk} = (r_h - r_a + \eta)\frac{\bar P}{100} + 1.5\,(b_a - b_h) + (z_{hk} - z_{ak})\frac{\bar P}{100} + \varepsilon_{gk},\qquad \varepsilon \sim N(0, 13.5^2).$$

A team short of 82 listed games (NBA Cup knockout dates) gets the missing games against an average opponent on a
neutral floor; a team listed over 82 has its extra December game dropped. PROJ is the mean of 10,000 seasons, rounded,
with seed 7.

### Why these choices
The prior is last season's rating regressed halfway to the mean, because rosters change and last season only partly
predicts this one; the 0.5 was not tuned in this review. Fading it lets the current season take over once it has
information. The per-season shock carries the uncertainty in the rating itself
into the range, which a game-by-game coin flip would understate; drawing it once per season (not per game) keeps a
team's good or bad luck in strength correlated across its games, as it is in reality. Monte Carlo is the simplest exact
way to get a distribution of wins under a schedule with back-to-backs and home and away games.

## Assumptions
Strength is constant for the rest of the season apart from one shock; games are independent given strength; the
prior file's teams map to this season's franchises; the schedule file is complete apart from Cup reslotting.

## Validation
Held-out seasons 2022-23 to 2025-26, cuts on day 21, 42, 70 and 100 of each season, 120 team-cuts per cut day. The
production `run()` is called with the real remaining schedule and ratings built the production way except for the
shot-quality share (no shot data for those seasons) (`season_sim_check.py`). Mean absolute error in rest-of-season wins:

| Cut | Games left (mean) | Simulation | Old PROJ formula | Pythagorean | Current win % | .500 | 10-90 range covers |
|---|---|---|---|---|---|---|---|
| Day 21 | 71.8 | 6.69 | 6.79 | 7.82 | 8.87 | 9.23 | 82.5% |
| Day 42 | 61.8 | 5.45 | 5.28 | 5.72 | 5.96 | 7.99 | 82.5% |
| Day 70 | 49.5 | 4.67 | 4.54 | 4.63 | 4.72 | 6.78 | 76.7% |
| Day 100 | 34.6 | 3.65 | 3.41 | 3.39 | 3.34 | 5.17 | 75.8% |

Over all 480 team-cuts the range covers 79.4% of results. Below the 10th percentile: 8% to 13% by cut; above the 90th:
7.5% to 12%.

This season, from November 10, 17 and 24 to December 8 (`python nba/season_sim.py --validate`, 90 team-cuts): wins MAE
1.34 (simulation), 1.37 (old formula), 1.56 (.500), 1.64 (current win %); per-game Brier 0.2319, 0.2345, 0.2500, 0.2360.

Single games, the simulation's rating with its own home court and back-to-backs: 0.2162 this season (290 games) against
0.2203 for the recap and 0.2216 for Pythagorean; 0.2144 on 4,923 held-out games against 0.2174 and 0.2166 for the other
two house ratings (`ratings_compare.py`, `shared_rating.py`). On the held-out seasons the per-game chances are too
close to 50% (best probit scale 11.3, shipped 13.5): games given 26% were won 16% of the time (`hist_tune.py`).

## Stability
- Seeds: across seeds 1 to 5 at 10,000 simulations on the Dec 9 inputs, a team's mean wins moves by at most 0.26, and 6
  teams' rounded records change by one win between seeds. At 2,000 simulations the spread is 0.67. Production fixes the
  seed at 7, so the published record is reproducible; the last digit of a team near a half-win is not meaningful.
- Drift term: on the day-42 and day-70 cuts, coverage is 76.2% with no drift, 79.6% with 1.5 (shipped) and 86.3% with 3.0;
  mean error barely moves (5.05, 5.06, 5.10).
- Recency: the 40-day half-life helps single-game forecasts but not season totals. Rest-of-season MAE over the 480
  team-cuts is 5.115 at 40 days, 5.042 at 80 and 4.989 with no decay; coverage 79.4%, 80.4%, 81.7%.

## Sanity checks
Every simulated team plays exactly its remaining games (the code raises if the schedule lists more than a team has left).
League wins and losses balance in every simulated season by construction. The Dec 9 run plays 888 listed games with home
court 1.67 per 100 and league pace 101.4.

## Errors found in this review
- The probit scale 13.5 is wider than the data support (findings 6). Affects the per-game chances kept for validation; the
  simulated margins use the same 13.5 as game noise on top of the rating shocks, and the range coverage above shows the
  combination is about right, so PROJ itself is not biased by it. Held for Eric.
- Back-to-back 1.5 against a measured 2.7 (findings 8). Held for Eric.
- The 30% shot-quality share imported from `predict.py` is not supported (findings 10). Held for Eric.
- On opening night, with no games played, league pace was the mean of an empty table (NaN). Fixed Dec 9:
  `season_sim.ratings` uses last season's 102.5 possessions, as the other two ratings now do. Did not affect any
  published PROJ, which began after games had been played.
- None of the published PROJ numbers were found wrong.

## Limitations
No injuries, trades or tanking, which drive most large late-season misses. The prior file comes from a site we cannot
reach from the review sandbox, so it was taken as given. The range is a range of wins, not of seeds; playoff odds are
not computed.

## Improvements tested and proposed
- Use no recency decay (or 80 days) for the simulation's ratings: MAE 5.115 to 4.989.
- Switch the target to the real margin and the back-to-back to 2.5, as in the shared rating.
- Keep the drift term at 1.5.
- Not tested: playoff and play-in odds from the same simulations, which the standings graphic could show.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/season_sim.py --validate
python nba/review/season_sim_check.py
python nba/review/shared_rating.py         # after hist_ratings.py and hist_tune.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): opening-night pace fallback; the 13.5 scale, the 1.5 back-to-back and the 30% shot-quality share
  are held for Eric. Validation unchanged.
