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
holds the real total 80.7% of the time.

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
game's home win chance is $\mathrm{logistic}(c\,(\beta_0 + s_h - s_a) + \delta_h - \delta_a)$ with team strength
$s_t = \sum_{f \in \{\mathrm{xg},\,\mathrm{gk},\,\mathrm{st}\}} \beta_f\,x_{f,t}$ (the model's team terms at the
team's next game, centered), and a series is solved exactly for the 2-2-1-1-1 format given the chances at home and on
the road.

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
- **Playoff rounds and the Cup are not backtested.** The backtest scores making the playoffs and final points. Round and
  Cup chances come from the same team strengths run through best-of-seven series, with no extra shrinkage for playoff
  hockey. They run hot for a team far above the field: on Dec 23, 2026 Carolina (projected 128 points) is at 36% to win
  the Cup, a number to read with care. Read round and Cup numbers as "how the regular
  season says they would do", and treat a backtest of rounds (needs more seasons of playoff results) as open work.

## Review
No separate Statistician or Model Reviewer agent was available in the session that built this; the checks above were
run by the Webmaster as a self-review: the backtest, the tiebreaker rebuild of two past seasons, the forced-result
average check, the browser-against-Python check and the day-to-day stability check. A full review by the Model
Reviewer is the next step before anything outside the website uses these numbers.
