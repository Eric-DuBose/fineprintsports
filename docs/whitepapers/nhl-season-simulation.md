# NHL season simulation and playoff odds

Code: `nhl/game/season_sim.py` (inputs, simulation, tiebreakers, bracket, rooting guide, backtest), exported for the site
by `site/scripts/export/nhl_deep.py`, rerun in the browser by `site/public/app/nhl-sim.js` (the what-if tool). Backtest:
[the backtest report](review/nhl-season-sim-backtest.md), written by `python3 nhl/game/season_sim.py --backtest`.
Added December 23, 2026. Site only: the /nhl/playoffs/ page and the team pages. Nothing posted reads it.

## Summary
Every morning we play the rest of the NHL regular season and all four playoff rounds 10,000 times. Each remaining game
starts from the house pregame model's win chance for the home team (the five-input model that prints on the tonight
card), fit on every game before that morning. Each run moves every team's rating by a random amount, plays every game
to a regulation, overtime or shootout finish, builds the standings with the NHL's tiebreakers, seeds the bracket in the
current format and plays best-of-seven series. Rerun from 16 past mornings (four seasons, four dates each) using only
the games before each, the playoff chances score a Brier of 0.0988 against 0.1201 for a coin-flip schedule, final
points miss by 5.57 on average against 6.98 for each team keeping its points pace, and the middle-80% points range
holds the real total 80.7% of the time. Round and Cup chances were backtested on Dec 23, 2026 against the 60 playoff
series of 2021-22 to 2024-25: they beat every-series-50/50 and home-ice-only baselines, and no playoff shrinkage beat
the regular-season chances out of sample (section "Playoff rounds: backtest" below).

## What it feeds
The /nhl/playoffs/ page (odds table, 30 mornings of trend lines, final-place heat table, the rooting guide, the
what-if simulator) and each team page (playoff odds with the trend, round by round, the final-place row, win chances
for every remaining game, and the "if they met tonight" number in head to head).

## Data
`nhl/game/data/games_*.csv` (schedule and finals), `lineups_*.csv.gz` (starting goalies and dressed skaters),
`events_*.csv.gz` with FP-xG from the production fit (`data/xg_model.pkl`), all read through `pregame_v3.build()`.

## As of a morning
Everything is computed as of a date $D$: every game that started on an earlier date is final and nothing later is
known. `masked()` turns every game on or after $D$ back into an unplayed game and drops its shots and lineups before
any input is built, so the 30 mornings of history on the site, and every backtest date, are true reruns.

## Win chance for each remaining game
For game $g$ with home team $h$ and away team $a$, the model's home win chance is

$$p_g = \mathrm{logistic}\Big(\beta_0 + \sum_f \beta_f\,(x_{f,h} - x_{f,a})\Big),$$

with the five inputs of pregame v3 as shipped (`pregame_v3.SHIP`): the 5-on-5 xG share rating, the starting
goalie's shrunk goals saved above expected, special teams, the lineup gap and the back-to-back flag, and $\beta$ fit by
`pregame_v3.fit` on every finished game before $D$ (6,824 games on December 22). The paper for that model is
[pregame win chance](nhl-pregame-win-chance.md).

Two inputs are projections that make sense for tonight and not for March. A team's **next** game keeps the model's
projected starter and lineup. Every game after that uses (`far_inputs`):

- **Lineup gap 0**, the team's expected lineup. Otherwise one night's scratches would be copied into all of a
  team's remaining games.
- **The team's goalie mix**: each goalie's rating weighted by his share of the team's last 20 starts,
  $x_{\mathrm{gk},t} = \sum_k w_k\,\mathrm{rating}_k$.

On the 14 mornings before December 23 this cut the average day-to-day change in a team's projected points from 0.67 to
0.46. Roughly 0.4 of that is the real effect of a game played (a team plays about every other day and a result moves
its points by about 0.8 against expectation), so most of the noise is gone.

## Rating uncertainty
A rating is an estimate, and a team's true strength drifts. Each run $k$ draws one shift per team,
$\delta_{t,k} \sim N(0, \tau^2)$, used for all of that team's games in that run:

$$p_{g,k} = \mathrm{logistic}\big(c\,\mathrm{logit}(p_g) + \delta_{h,k} - \delta_{a,k}\big),\qquad c = \sqrt{1 + \pi\,2\tau^2/8}.$$

The factor $c$ (the probit approximation to a logistic averaged over a normal) keeps each game's chance, averaged over
runs, at the model's $p_g$: without it the shifts would pull every game toward 50%. $\tau = 0.2$ was chosen on the
backtest by log loss of the playoff chances (table below); it also brings the 80% points range closest to 80%.

## How a game ends
From the model's walk-forward chances on every earlier game (`game_endings`):

- past regulation: $\Pr(\mathrm{OT}) = \mathrm{logistic}(a + b\,(p - \tfrac12)^2)$, fit $a = -1.19$, $b = -4.04$
  (23% for an even game, 14% for a 90-10 game);
- the home side's chance once past regulation: $q = \mathrm{logistic}(c_0 + d\,\mathrm{logit}\,p)$, fit
  $c_0 = 0.05$, $d = 0.35$ (better teams win overtime more often, but much closer to a coin flip than in regulation);
- shootout share of games past regulation: 32.8%;
- regulation winning margins from their frequencies (1 goal 23%, 2 goals 25%, 3 goals 31% with empty nets, and so on).

The four endings then have probabilities
$\Pr(\mathrm{home\ in\ regulation}) = p - \Pr(\mathrm{OT})\,q$, $\Pr(\mathrm{home\ past\ regulation}) = \Pr(\mathrm{OT})\,q$,
and the mirror for the away side, renormalized (they sum to one by construction except at extreme $p$).

## Standings and tiebreakers
Points (2 for a win, 1 for an overtime or shootout loss), then in order: regulation wins, regulation plus overtime
wins (shootout wins excluded), wins, points earned in head-to-head games among the tied clubs (this season so far plus
that run's results), goal differential, then a coin flip. Goal differential counts a shootout win as one goal, as the
NHL feed's final scores do. Not modeled: goals for, and the rule that drops the odd home game from a head-to-head
comparison. Ties on points, regulation wins, regulation plus overtime wins and wins together are rare (2.4% of runs on
December 23 had one anywhere in the league), so these last steps barely move any number.

Checked against history: rebuilding the final 2023-24 and 2024-25 tables from the game files with this code gives
exactly the 16 playoff teams and the four division winners of each season.

## Playoffs
Top three in each division and two wild cards per conference. The division winner with the better record plays the
second wild card, the other winner plays the first; second plays third in each division; winners meet within the
division bracket, then the conference final and the Cup final. Home ice goes to the better regular season. A playoff
game's home win chance is

$$p^{\mathrm{po}}_{k} = \mathrm{logistic}\Big(\lambda\,\big[c\,(\beta_0 + s_h - s_a) + \delta_{h,k} - \delta_{a,k}\big]\Big)$$

with team strength $s_t = \sum_{f \in \{\mathrm{xg},\,\mathrm{gk},\,\mathrm{st}\}} \beta_f\,x_{f,t}$ (the model's
team terms at the team's next game, centered), the same run's shifts $\delta$ as its regular-season games (so a run
where a team's rating ran high in the standings also runs high in the playoffs), and the playoff scale
$\lambda$ = `PO_SCALE` = 1: playoff games use the regular-season chance as it stands. A series is solved exactly for
the 2-2-1-1-1 format given the chances at home and on the road.

A team with no regular-season game left (the last days of a season, and every team after the final day) is read at a
placeholder game after its last one (`placeholders()`), so its strength counts every game it played. Before Dec 23,
2026 such a team got strength 0, an average team, in the bracket; that affected only the last mornings of a season.

## Playoff rounds: backtest
Full tables: [the backtest report](review/nhl-season-sim-backtest.md), sections "Playoff series" and "Playoff rounds
and the Cup from in-season mornings". Results: `nhl/game/data/playoff_series.csv`, the 60 series of the 2021-22 to
2024-25 playoffs. The 2025-26 playoffs are not on disk yet (the game files hold regular-season games only, and this
workspace cannot reach the NHL API); `nhl/game/fetch_playoffs.py` pulls and checks them where the API is reachable.
`playoff_truth()` refuses the file unless all 32 first-round pairings are the ones the final standings in the game
files give, and every later round holds the previous round's winners; all four seasons pass.

**What was tested.** The playoff scale $\lambda$ above, on a grid from 0 (every playoff game a coin flip) to 2, and
an extra playoff-only strength shift (sd 0.2 or 0.4 on top of $\tau$, the case that a December rating says less about
April than $\tau$ allows). Baselines: every series 50/50 ($\lambda = 0$), home ice only (both teams even, home ice as
fit), and a coin-flip season (every remaining game and every playoff game a coin flip with home ice).

**Series, scored from the morning after each regular season** (60 series, log loss per series, lower is better):

| | Log loss | Brier | Highest series chance |
|---|---|---|---|
| Every series 50/50 | 0.6931 | 0.2500 | 50% |
| Home ice only | 0.6902 | 0.2485 | 51% |
| $\lambda = 0.7$ | 0.6292 | 0.2191 | 73% |
| $\lambda = 1$ (shipped) | 0.6155 | 0.2134 | 80% |
| $\lambda = 1.5$ | 0.6048 | 0.2098 | 88% |

The shipped model beats every-series-50/50 by 0.078 per series [0.015 to 0.140, resampling whole seasons] and home
ice only by 0.075 [0.010 to 0.139]. Its favorites were, if anything, too cautious: the 11 favorites at 70% or more
(mean 74.7%) won 10, and the 20 at 60 to 70% (mean 63.1%) won 15. Fit of $\lambda$ on all 60 series: 2.0, the top
of the grid; the 95% likelihood interval runs from 0.7 to past 2. Leave one season out, the $\lambda$ picked on the
other three seasons was 2, 2, 1.2 and 1.5, and that procedure scored +0.0044 per series against $\lambda = 1$
[-0.025 to +0.034]: no better on unseen seasons. Split by round, the first round (32 series) favors a larger
$\lambda$ and the later rounds (28) a smaller one, with log loss at $\lambda = 1$ of 0.6965 against 0.6931 for a coin
flip there; the later-round likelihood interval covers the whole grid, so that split is noise at this sample size.

**Rounds and the Cup from in-season mornings** (16 mornings: Nov 15, Dec 23, Feb 1 and Mar 15 of four seasons; each
team scored on won round 1, won round 2, won the conference final, won the Cup):

| | Log loss, four events | Cup log loss | Top team's Cup chance (average) |
|---|---|---|---|
| Coin-flip season | 0.2631 | 0.1219 | 6.6% |
| Every series 50/50 | 0.2473 | 0.1193 | 6.7% |
| Home ice only | 0.2459 | 0.1186 | 6.8% |
| $\lambda = 0.7$ | 0.2292 | 0.1131 | 14.4% |
| $\lambda = 1$ (shipped) | 0.2253 | 0.1124 | 17.7% |
| $\lambda = 1.5$ | 0.2226 | 0.1139 | 22.3% |

Paired against the shipped model, per team and event: $\lambda = 0.7$ is worse by 0.0039 [0.0012 to 0.0064 over
mornings; -0.0004 to +0.0081 over whole seasons], $\lambda = 0.5$ worse by 0.0076 [0.0002 to 0.0150 over seasons],
and the leave-one-season-out pick (2, 2, 1.5, 1.5) better by 0.0007 [-0.0085 to +0.0075]. An extra playoff-only shift
did not help either: sd 0.2 worse by 0.0008 [-0.0003 to +0.0020 over seasons], sd 0.4 worse by 0.0034 [0.0002 to
0.0067]. Cup chances were calibrated where the data are thick: 35 team-mornings at 10 to
20% (mean 13.2%) produced 5 Cups (14.3%); the 7 at 20% or more (mean 21.3%) produced none, which is what 7 draws at
21% give about a fifth of the time. On every one of the 16 mornings the model's Cup favorite was between 6% and 25%.

**The shipped value, a judgment call.** No playoff scale clears the house rule (better on unseen data with a 95%
paired interval excluding a loss): values below 1 lose on both tests, values above 1 win by amounts the intervals
cannot separate from zero. The cross-validated point estimate is above 1. We keep $\lambda = 1$ rather than ship a
sharper playoff: four playoffs cannot support it, and the outside evidence points the other way. The Presidents'
Trophy winner won the Cup in 2 of the 20 seasons from 2005-06 to 2024-25 (Detroit 2008, Chicago 2013): 10%, with a
95% interval of 3% to 30% (Wilson). On the past mornings the shipped model's top Cup chance averaged 17.7% and never
went above 24.8%, and the highest series chance at the end of a regular season was 80% (Carolina against the
Islanders, 2024; Carolina won 4-1). (Corrected Dec 23 by the Model Reviewer: an earlier draft gave an unsourced 15 to
25% for the best team's Cup rate.)

**Why Carolina is at 36% on Dec 23, 2026.** It is the team, not the playoff math. Carolina's strength is 0.91 in log
odds (5-on-5 xG share rating 0.590 after shrinkage, goal differential +66 in 36 games), 0.34 clear of New Jersey.
On the 20 backtest mornings of 2021-22 to 2025-26 the best team was never above 0.71 and never more than 0.23 clear
of the next. The 36% is four series it is favored in (86% to win round 1, then about 70%, 78% and 76% given it gets
there). It moves 35.7% to 37.0% across five random seeds, and to 27.6% with $\tau = 0.4$, which scores worse in the
regular-season backtest (Brier 0.1020 against 0.0988). With $\lambda = 0.7$ it would be 26.7%, at the out-of-sample
cost above. Read it as a team further ahead of the field than any the backtest has seen.

## Outputs
For each team: chance of a playoff spot, of winning the division, of first in the conference, of the best record in
the league, of reaching each round and winning the Cup; average final points with the 10th and 90th percentiles; and
the chance of each final place in the conference (1 to 16). All from 10,000 runs with a fixed seed (20262027), so the
same data always gives the same numbers and a change from one morning to the next comes from games, not dice. The site
shows odds as whole percents, "<1%" when no run (or almost none) gets there and ">99%" at the other end: a simulation
cannot prove a team is eliminated or clinched.

## Rooting guide
For every game on the next game day, each of the four endings is fixed in turn and the season rerun on the same random
draws (`force`, common random numbers: only that game's ending changes, so a 1.5-point gap is that game and not
noise). For a chosen team the page ranks the games by the gap between its best and worst ending. The four forced
results, weighted by how likely each ending is, average back to the unforced number to within 0.4 points for every team
playing on December 26 (the December 23 check; the gap is the ending weights, which are the model's chance before
the run's rating shifts).

## What-if in the browser
`site/public/app/nhl-sim.js` repeats the same simulation in the reader's browser, 5,000 runs, from the exported win
chance of every remaining game, the endings fit, the strengths, the table and head-to-head points so far. Picks are
forced the same way as in the rooting guide, and the comparison is always against the browser's own unforced run on
the same draws. On December 23 the browser's unforced run matched the published odds within 1.3 points of playoff
chance for every team (simulation error between two sets of draws).

## Backtest
Sixteen mornings: November 15, December 23, February 1 and March 15 of 2022-23, 2023-24, 2024-25 and 2025-26, each
rerun with only the games before it and compared with how that season ended (4,000 runs each). Full tables:
[the backtest report](review/nhl-season-sim-backtest.md).

| | Brier, playoff spot | Points MAE | 80% range holds the real total |
|---|---|---|---|
| This model ($\tau = 0.2$) | 0.0988 | 5.57 | 80.7% |
| Coin flip with home ice, same rules | 0.1201 | 7.35 | |
| Points pace | | 6.98 | |

The model beats the coin-flip schedule on Brier on 13 of the 16 mornings and the points pace on 12. Its worst stretch
is early 2025-26, when the mid-November chances scored 0.2045 (coin flip 0.2131): a season whose early results ran far
from the play. Pooled calibration (512 team-mornings, not independent):

| Predicted | Teams | Mean predicted | Made it |
|---|---|---|---|
| under 5% | 96 | 0.9% | 2.1% |
| 5 to 20% | 85 | 12.0% | 15.3% |
| 20 to 40% | 59 | 30.2% | 25.4% |
| 40 to 60% | 39 | 49.8% | 41.0% |
| 60 to 80% | 53 | 72.0% | 69.8% |
| 80 to 95% | 76 | 87.8% | 90.8% |
| 95% and up | 104 | 98.9% | 100.0% |

## Limits
- **xG in the backtest.** The past seasons' expected goals come from the production FP-xG fit, which was trained on
  shots from those seasons. xG describes shot quality and knows nothing about who won, but it is a small leak, and the
  backtest is a little kinder than a fully out-of-sample one would be.
- **One rating shift per team per run.** Real strength drifts within a season (trades, injuries, a goalie who gets
  hot). The shift stands in for all of that at once; the 80% coverage says its size is about right on average.
- **Injuries past the next game** are not modeled: everyone is assumed back. A star out for months makes the team's
  odds a little too high.
- **No schedule changes.** Postponed games are played on their listed date.
- **Playoff rounds rest on four playoffs.** 60 series and 16 mornings: enough to beat coin-flip and home-ice
  baselines, not enough to pin the playoff scale (95% interval 0.7 to past 2). A team far outside the range the
  backtest saw, like Carolina on Dec 23, 2026, is an extrapolation: the model has no past team that far ahead to check
  it against. Add the 2025-26 playoffs (`nhl/game/fetch_playoffs.py`) and refit after each Cup final.
- **Playoff strengths stop at the regular season.** The bracket does not update a team's strength with its own playoff
  games, and playoff injuries are unknown.

## Review
No separate Statistician or Model Reviewer agent was available in the session that built this; the checks above were
run by the Webmaster as a self-review: the backtest, the tiebreaker rebuild of two past seasons, the forced-result
average check, the browser-against-Python check and the day-to-day stability check.

Dec 23, 2026, Statistician: playoff rounds backtested (above), the end-of-season strength fixed, `PO_SCALE` added to
the Python and browser simulations (1, so today's numbers do not change), and `tests/test_nhl_season_sim.py` added
(top team's Cup chance 10 to 30% in a league shaped like the past seasons, an even league with no favorite, the scale
moving Cup odds the right way, exact series math, Python against the browser within 1.5 points on every round in
two synthetic leagues at 20,000 runs (largest gap 0.95 points), and the browser against the published playoff and Cup
odds within 1.5 points (largest gap on Dec 23: 1.05 points)).
Dec 23, 2026, Model Reviewer: independent review in [the reviewer's verdict](review/nhl-season-sim-review.md). Nothing outside the website uses these numbers until Eric decides on the conditions listed there.
