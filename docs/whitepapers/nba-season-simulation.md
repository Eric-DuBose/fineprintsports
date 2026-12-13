# Season simulation: the standings PROJ column

Model 15 in the registry. Code: `nba/season_sim.py` (`ratings`, `strength`, `run`, `validate`), called by
`nba/standings.py` line 319; version 3 adds `availability_terms` (from `nba/availability.py` `future`). Reviews:
December 9, 2026; December 12, 2026 (availability, `docs/whitepapers/review/nba-injuries.md`). Review scripts:
`nba/review/season_sim_check.py`, `hist_ratings.py`, `hist_tune.py`, `shared_rating.py`, `inj_sim_check.py`.

## Summary
PROJ on the standings graphic is the average record of 10,000 simulated seasons. Each simulation plays every remaining
game from the shared team rating of model 13 (the same rating the recap and the tonight card use since December 9),
with home court, back-to-backs and a per-season rating shock, and with game noise set so that each game's chance,
averaged over the shocks, equals the card's. Tested from four cut dates in each of four held-out seasons (480
team-cuts), projected rest-of-season wins miss by 4.98 on average, against 5.12 for the simulation as it was until
December 8 (paired difference -0.14, 95% interval -0.22 to -0.05) and 5.01 for the retired one-line formula. Its 10th to
90th percentile range now contains the real result 85.6% of the time, a little wider than the 80% it is meant to cover.
Ratings without recency decay were tested again after the upgrade and did not clear the bar (below), so the simulation
keeps the 40-day half-life and stays on the one shared rating.

Version 3 (Dec 12, 2026, proposed; waits for Eric's OK; revised the same day after the Model Reviewer's block): the
shared rating becomes a full-strength rating, so each remaining game also gets the card's availability term, with long
absences carried and short ones fading. On the same 480 team-cuts the revised model scores 4.936 wins MAE against
4.986 for version 2 (difference -0.049, interval -0.161 to +0.061) and game log loss -0.0013 (-0.0026 to 0.0000):
level on wins, slightly better per game. The sim now reads the same morning report as the card: nba-daily fetches it
before `standings.py` runs, and `nba/one_number.py` checks that the two print one number. A slate game missing from
the schedule is a warning only; if the sim and the card still differ after one re-run of the projection, only the
tonight card is held and the standings and the day's data commit (Model Reviewer C1, Dec 12).

## What it feeds
The standings graphic's PROJ column (rounded mean wins and 82 minus that), the footer "the average of 10,000 simulated
seasons", and the 10th and 90th percentiles kept in the output.

## Data
2026-27 finals from `nba/data/`, the remaining schedule in `nba/data/schedule.csv` (ESPN), the morning standings file
for official records, and `nba/ref/prior_2025_26.csv`: each team's 2025-26 adjusted net
rating from Basketball-Reference (NRtg/A). For validation, 2021-22 to 2025-26 from the sportsdataverse-data GitHub
releases; there the prior is half of each team's previous-season ridge rating, computed from the same data.

## The model
Ratings $r_t$, the home edge $\eta^*$ (half fitted, half 2.5 per 100) and league pace $\bar P$ are model 13's
(`season_sim.ratings` relabels `models.rating` to house abbreviations). Each team's rating uncertainty is

$$s_t = \sqrt{\frac{(13.5 \cdot 100/\bar P)^2}{n^{\mathrm{eff}}_t + 8} + 1.5^2},$$

with 13.5 the spread of real margins around the forecast, $n^{\mathrm{eff}}_t$ the sum of the team's 40-day decay weights
and 1.5 per 100 for in-season drift. In simulation $k$ every team draws one shock $z_{tk} \sim N(0, s_t^2)$ for the whole
season, and each remaining game's home margin is

$$M_{gk} = \mu_g + (z_{hk} - z_{ak})\frac{\bar P}{100} + \varepsilon_{gk},\qquad
\mu_g = (r_h - r_a + \eta^*)\frac{\bar P}{100} + 2.5\,(b_a - b_h),\qquad
\varepsilon_{gk} \sim N\!\Big(0,\ 11.5^2 - (s_h^2 + s_a^2)\big(\tfrac{\bar P}{100}\big)^2\Big),$$

with $b$ = 1 for a team on the second night of a back-to-back (from the schedule and the finals). The noise variance is
floored at $6^2$, which never binds with these settings (the shock variance of a pair is at most about 50). Averaged over
the shocks, $\Pr(M_{gk} > 0) = \Phi(\mu_g / 11.5)$, the chance the card prints for that game before injuries;
`run()` returns these per-game chances in `_games`. Until December 8 the noise was $N(0, 13.5^2)$ on top of the shocks,
which put every game's chance closer to 50% than the card's.

**Availability (version 3).** $\mu_g$ gains $0.7\,\mathrm{clip}(D_{h,g} - D_{a,g}, \pm 12)$, the card's term
(model 14), with each team's gap $D$ at its $j$-th remaining game built from a per-player chance of being out. A player
on the day's ESPN report as out whose comment gives a time ("re-evaluated in two weeks", "will miss at least four
weeks", "out for the season") counts as out for sure (chance 1) until that many days after the news first appeared,
the same 1 the card uses while his date is still ahead (Model Reviewer C2, Dec 12; before that fix a player with 5+
missed games was held at 0.86 until his date): the earliest of the first saved report with the same comment for the same player
(`nba/data/injuries_<date>.json` is the ledger), the entry date ESPN gives, and a date written in the comment ("surgery
Nov. 18"). An unchanged comment therefore keeps its date from day to day, and a comment is ignored once the player has
played since the news (`availability.news_date`, `sure_out_until`). Until Dec 12 the time was counted from each day's
report, so the end date slid a day later every day. An open-ended Out (no date) after 5+ missed games starts at 0.86.
After the date, and for every
player who has missed his team's last $k$ games with no date, the chance he is still out at game $j$ is
$q(k)\,q(k+1)\cdots q(k+j-1)$ with $q$ = 0.54, 0.69, 0.76, 0.83 (4-5), 0.89 (6-10), 0.946 (11-20), 0.966 (21+), fitted
on 2017-18 to 2021-22. A player who missed one game is likely back within a week; one who has missed 20 is still expected
out for weeks. Everyone else plays. The report is read from the file saved for the day and never fetched here
(`availability.future`, `season_sim.availability_terms`); `run()["_meta"]["report"]` names the file it read. The
per-game chance `run()` returns in `_games` is the card's final chance for that day's games, checked every morning by
`nba/one_number.py`.

A team short of 82 listed games (NBA Cup knockout dates) gets the missing games against an average opponent on a
neutral floor; a team listed over 82 has its extra December game dropped. PROJ is the mean of 10,000 seasons, rounded,
with seed 7.

### Why these choices
The rating choices are in the model 13 paper; using that one rating keeps PROJ consistent with every single-game
number we publish. The game noise is set by the calibrated scale 11.5 rather than the residual spread 13.5 because the
rating's forecasts are shrunk: the total spread that gives honest game chances is 11.5, and the shocks take part of it.
The per-season shock carries the uncertainty in the rating itself
into the range, which a game-by-game coin flip would understate; drawing it once per season (not per game) keeps a
team's good or bad luck in strength correlated across its games, as it is in reality. Monte Carlo is the simplest exact
way to get a distribution of wins under a schedule with back-to-backs and home and away games.

## Assumptions
Strength is constant for the rest of the season apart from one shock and, in version 3, the availability term; games
are independent given strength; a game's chance is the card's; the prior file's teams map to this season's franchises; the schedule file is
complete apart from Cup reslotting.

## Validation
Held-out seasons 2022-23 to 2025-26, cuts on day 21, 42, 70 and 100 of each season, 120 team-cuts per cut day. The
production `run()` is called with the real remaining schedule and ratings built the production way (prior: half of the
previous season's final rating) (`season_sim_check.py`; `upgrades_check.py` runs the same comparison with its own copy
of the simulation and gets the same numbers). Mean absolute error in rest-of-season wins:

| Cut | Games left (mean) | Simulation | Simulation before Dec 9 | Old PROJ formula | Pythagorean | Current win % | .500 | 10-90 range covers |
|---|---|---|---|---|---|---|---|---|
| Day 21 | 71.8 | 6.58 | 6.69 | 6.79 | 7.82 | 8.87 | 9.23 | 88.3% |
| Day 42 | 61.8 | 5.32 | 5.45 | 5.28 | 5.72 | 5.96 | 7.99 | 88.3% |
| Day 70 | 49.5 | 4.48 | 4.67 | 4.54 | 4.63 | 4.72 | 6.78 | 82.5% |
| Day 100 | 34.6 | 3.53 | 3.65 | 3.41 | 3.39 | 3.34 | 5.17 | 83.3% |

Over all 480 team-cuts: MAE 4.979 against 5.115 before (paired difference -0.136, 95% interval -0.225 to -0.048) and
5.006 for the old formula. The range covers 85.6% of results (79.0% before); 7% to 9% fall below the 10th percentile and
4% to 9% above the 90th, so the range is now somewhat too wide.

This season, from November 10, 17 and 24 to December 8 (`python nba/season_sim.py --validate`, 90 team-cuts): wins MAE
1.37 (simulation), 1.37 (old formula), 1.56 (.500), 1.64 (current win %); per-game Brier 0.2383, 0.2345, 0.2500, 0.2360.
Before the upgrade the simulation scored 1.34 and 0.2319 here. These cuts fall in the stretch where the shared rating
trails the old ratings (model 13 paper, from November 10), and three weeks of results is a small sample.

Version 3, first pass (`inj_sim_check.py`, same four seasons and cut days, 13,055 game predictions, streaks only
since no past reports exist; the revised model's line is below the table):

| Variant | Wins MAE | Game log loss | Day 21 | Day 42 | Day 70 | Day 100 |
|---|---|---|---|---|---|---|
| Version 2 | 4.986 | 0.63312 | 6.59 | 5.32 | 4.49 | 3.53 |
| Full-strength rating, absences fade (shipped) | 4.973 | 0.63324 | 6.64 | 5.35 | 4.50 | 3.40 |
| Full-strength rating, tonight's absences held all season | 4.984 | 0.63464 | 6.64 | 5.39 | 4.49 | 3.42 |
| Full-strength rating, everyone back at once | 5.084 | 0.63615 | 6.74 | 5.43 | 4.65 | 3.52 |

First pass minus version 2: -0.013 wins (interval -0.159 to +0.133), log loss +0.0001 (-0.0016 to +0.0019). Revised
(Game Score value, K 0.95 and 0.7, roster by this season's minutes; `INJ_SIM_W=0 INJ_SIM_KR=0.95 INJ_SIM_KT=0.7
INJ_MINUTES=season`): wins MAE 4.936 (day 21 6.55, day 42 5.31, day 70 4.45, day 100 3.44), minus version 2 -0.049
(-0.161 to +0.061), game log loss 0.63182, minus version 2 -0.0013 (-0.0026 to 0.0000). Report return dates are
untested on past seasons. This season (`--validate`, which since Dec 12 scores the chance `run()` prints, with
back-to-backs and availability): wins MAE 1.42 against 1.38 for version 2, Brier 0.2432 against 0.2432.

Single games: the simulation's per-game chances are the card's (version 2: before injuries). Held out the shared rating scores
0.2136 against 0.2144 for the simulation's rating as it was (difference -0.0008, interval -0.0015 to 0.0000); the full
tables are in the model 13 paper.

## Stability
- Seeds: across seeds 1 to 5 at 10,000 simulations on the Dec 9 inputs, a team's mean wins moves by at most 0.27, and 8
  teams' rounded records change by one win between seeds. At 2,000 simulations the spread is 0.73. Production fixes the
  seed at 7, so the published record is reproducible; the last digit of a team near a half-win is not meaningful.
- Drift term: on the day-42 and day-70 cuts, coverage is 81.7% with no drift, 85.4% with 1.5 (used) and 91.7% with 3.0;
  mean error barely moves (4.90, 4.90, 4.89). With the new noise rule a drift near 0 would put coverage back at about
  80%; that is a tuning change and has not been made.
- Recency (the third Dec 9 upgrade, tested and not adopted). Rest-of-season MAE over the 480 team-cuts: 4.979 at 40 days,
  4.936 at 80, 4.923 with no decay; no decay minus 40 days is -0.058 (interval -0.130 to +0.015), so the interval does
  not exclude a loss. Grouped by season and cut day, no decay is better in 10 of 16 groups. Per game it is slightly worse
  (held-out Brier +0.0004, interval -0.0006 to +0.0013), and using it only here would give the simulation a different
  rating from the card and the recap.

## Sanity checks
Every simulated team plays exactly its remaining games (the code raises if the schedule lists more than a team has left).
League wins and losses balance in every simulated season by construction. The Dec 9 run plays 888 listed games with home
court 1.80 per 100 and league pace 101.4. For every game date this season the per-game chance from `run()` equals
`models.pregame_wp` for the same game (largest difference 0 over 342 games, `upgrades_check.py`); with version 3 it
equals the card's final chance (largest difference 1e-16 over 355 games).

## Errors found in the review and their status
- Probit scale 13.5 wider than the data support (findings 6), back-to-back 1.5 against a measured 2.7 (findings 8), 30%
  shot-quality share not supported (findings 10). Fixed Dec 9 by moving to the shared rating and the matched game noise.
- On opening night league pace was the mean of an empty table (NaN). Fixed Dec 9 (version 1.1).
- None of the published PROJ numbers were found wrong.

## Limitations
Version 2: no injuries, trades or tanking, which drive most large late-season misses. Version 3 covers injuries
known on the morning report or seen in recent box scores; return dates come from free-text comments, anchored to the
first saved report that carries them (the archive starts Dec 8, 2026, so older news is anchored no earlier than Dec 8
unless the comment gives a date; ESPN's entry date is saved when the feed carries it, but no saved report has one yet,
so whether the feed carries it is unverified); on a day ESPN's report cannot be reached the sim, like the card, uses
missed-game streaks only; a new injury after the cut is not foreseen;
tanking is still not modeled, and the full-strength rating credits a team for players it sits on purpose (2024-25). The prior file comes from a site we cannot
reach from the review sandbox, so it was taken as given. The range is a range of wins, not of seeds; playoff odds are
not computed.

## Improvements tested and proposed
- No recency decay for the simulation: tested, not adopted (Stability).
- Drift term near 0 to bring the 10-90 range back to 80%: measured above, not yet applied (a method change for Eric).
- Not tested: playoff and play-in odds from the same simulations, which the standings graphic could show.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/season_sim.py --validate
python nba/review/season_sim_check.py
python nba/review/upgrades_check.py        # Dec 9 acceptance test (simulation part: season_sim section)
python nba/review/inj_sim_check.py         # version 3 (after inj_games.py and inj_eval.py)
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): opening-night pace fallback; the 13.5 scale, the 1.5 back-to-back and the 30% shot-quality share
  are held for Eric. Validation unchanged.
- 2.0 (Dec 9, 2026): ratings from the shared rating (model 13: real margin, back-to-back 2.5); game noise set so each
  game's chance equals the card's, Phi(margin / 11.5). Recency decay kept at 40 days after the no-decay test failed the
  acceptance bar. Approved by Eric on the condition that it beat the old simulation on held-out seasons; it did.
- 3.0 (Dec 12, 2026, proposed; waits for Eric): availability term per remaining game (report return dates, fading
  streaks), shipped together with models 13 and 14 version 3. Level with version 2 on held-out seasons. `validate()`
  now scores the per-game chance `run()` prints. Revised the same day after the Model Reviewer's block: the report is
  fetched before the sim runs (it used to run without it), return dates counted from the news, K_T 0.7. After the
  re-review (PASS WITH CONDITIONS): Out with a return date still ahead counts 1 until the date (was 0.86 after 5+
  missed games; Dec 12 projections move up to 0.38 wins, Oklahoma City, and three projected records by one win), and a
  schedule gap or a check that fails twice holds only the tonight card, never the standings.
