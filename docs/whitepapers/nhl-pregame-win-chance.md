# Pregame win chance

Model 2 in the registry. Version 3.0 shipped 2026-12-11: code `nhl/game/pregame_v3.py` (`slate` for production;
`build`, `features_v3`, `fit`, `walk_forward`, `win_prob`), used by `tonight.py` (the card and, through it, `gotn.py`)
and the single-game previews (`nhl/game/preview.py`, which tilts its 10,000-game score simulation to this number).
Version 2 (`nhl/game/pregame.py`) stays as the fallback when v3 cannot run, and when the recap has no card number for a game. The live win probability model is still fit on version 2 chances
(`nhl/game/gamedata.py`). Review: December 9, 2026 (v2) and December 11,
2026 (v3, [review/nhl-pregame-v3.md](review/nhl-pregame-v3.md)).

## Version 3.0 (December 11, 2026)
The win chance counts goalies, the lineup, rest and special teams, with xG driving it. v3 is a standardized L2 logistic regression (C = 0.01, intercept = home ice) on five home-minus-away gaps,
refit before every game date on every finished game from earlier dates back to 2021-22, inputs computed only from
games on earlier dates:

| Input | What it is |
|---|---|
| `xg_gap` | v2's rating: 5v5 xG share this season, shrunk toward last season's share regressed halfway to .500 |
| `gk_gap` | the starting goalie's GSAx per unblocked shot (this season and earlier ones, shrunk with 1,500 shots) x 30 |
| `st_gap` | special teams: net xG per game on the power play and penalty kill, shrunk with 20 games |
| `lu_gap` | lineup vs usual: dressed skaters' value minus the team's last-10 regulars (injuries, scratches, call-ups) |
| `b2b_gap` | played the day before |

Walk-forward log loss, each game predicted by a model fit only on earlier dates:

| | 2026-27 | All seasons | 2024-25 |
|---|---|---|---|
| v3 | 0.6513 | 0.6599 | 0.6603 |
| v2 | 0.6574 | 0.6653 | 0.6707 |

Pooled paired gain -0.0053 (95% interval -0.0084 to -0.0020), better in five of six seasons; 2025-26 is worse by
+0.0041 (interval -0.0025 to +0.0106). No single input cleared the per-season test on its own; the five-input
model has been in use since December 11. Calibration is within 4 points in every decile.
Starters for a game not yet played are ESPN's published probable starters (`nhl/game/news.py`, from v3.2, Dec 29), read
when the number is made, unless a starter is entered by hand. The model never projects a starter. With none
published, no goalie is named and the input is the average rating of the goalies who started the team's earlier games
this season, weighted by starts. Against the old projection this shows no accuracy gain (actual starters +0.23
thousandths [-0.45, +0.90], positive is worse); it ships because the input is a published fact.
If last night's starter is missing from the lineups file, `slate()` refuses instead of using a stale goalie. Past games that never
finished (postponements) are dropped before rest and back-to-backs are counted. Until the game is played, the lineup is
the team's last one, minus any skater now listed out, suspended or off the NHL roster (from v3.4, Jan 1, 2027; details below).

Fit on games before 2026-12-10 (6,733 games), coefficients per natural unit: xG gap 6.85, goalie 0.47, special teams
0.90, lineup 0.31, back-to-back -0.31, intercept 0.115 (52.9% for the home side at even inputs). On the Dec 10 slate
v3 moved the home side's chance by -7.3 to +4.8 points from v2 (Vegas at Ottawa 57.7% to 50.4%).

Data: `nhl/game/data/games_*.csv`, `lineups_*.csv.gz` and `scratches_*.csv.gz` refresh every morning at 4:30 AM ET
(`.github/workflows/nhl-daily-data.yml`, `python3 nhl/game/fetch_games.py`); play-by-play for finished games arrives
with the live recaps. If tonight's games are missing from `games_*.csv` the card falls back to v2 and says so in the log.

Win chances are shown as whole percents (Dec 12): fit noise alone is about +-1 to 1.5 points (95% range about 6
points wide) and projected inputs add about 1.6 more, so a decimal claims precision the model does not have.

### Limits of version 3
- **About even with version 2 on unseen games.** Log loss against v2, with the information we have before a game: 2025-26 +2.70 thousandths [-3.97, +9.48],
  2026-27 -8.06 [-16.42, -0.16], both test seasons -0.31 [-5.94, +5.59]. The development seasons (2022-25) favor v3
  clearly; the test seasons are a wash. We use it because it accounts for goalies, lineups, rest and special teams.
- **Overconfident in 2025-26.** Calibration slope 0.77 [0.50, 1.03] on the posted (projected-input) number, 0.73
  [0.48, 0.99] with confirmed inputs; 2026-27 is 1.14 [0.84, 1.52]. Reliability is checked per season, not pooled.
- **Special teams carries the most weight of the secondary inputs**: up to 0.33-0.37 logit (about 9 points) at its
  1st/99th percentile gap. A heavier penalty on the secondary inputs
  calibrates 2025-26 but loses in four of five seasons and
  was picked with the test seasons in view, so it is not used; it is tracked on games after Dec 12.
- **Starters are ESPN's published list**, which can change before puck drop. The post watch flags a posted preview
  whose starter changed. ESPN's morning accuracy can't be backtested (its past pages show the final starter).
- From v3.4 (Jan 1, 2027), a skater who dressed for the last game and is now listed out, suspended or off the NHL roster is taken out. One listed
  day-to-day still counts as playing, and a returning star counts as absent for one game. A player ruled out after the
  number is made still counts. Skater value is offense only (no shift data), and past games show the model underrates a
  missing star, by about 4 points a game. The season simulation behind the playoff odds does not count absences.

### Injuries, lineups and goalies (December 12)
The lineup input is

$$
\text{lu}_t = \sum_{i \in \text{tonight}} v_i - \frac{18}{\sum_j c_j/k} \sum_{j \in \text{last } k \le 10} \frac{c_j}{k} v_j, \qquad
\text{lu\_gap} = \text{lu}_h - \text{lu}_a,
$$

where $c_j$ counts skater $j$'s games in the team's last $k$ lineups and $v$ is the skater's shrunk offense per game
(individual xG plus half the assists). Its weight is 0.315 logit per unit: about 2.3 points for a one-SD gap, 5.5 to 5.7
points at the 1st/99th percentile, 5.8 points for Connor McDavid ruled out at Ottawa on Dec 12.

`nhl/game/availability.py` and `nhl/game/news.py` (Dec 12) add three options, tested walk-forward with the development
seasons choosing (`nhl/review/injuries_review.py`):
- **Tonight's lineup from the injury report.** Last lineup, minus players the ESPN report lists out, plus players back
  on the NHL roster from an unlisted absence, refilled from the last 10 games' most used spares; goalies listed out are
  not projected. On a simulated midday report it cuts lineup misses from 1.03 to 0.90 per team-game and lifts the
  goalie projection from 63-66% to 64-67% right. Log loss: -0.14 [-0.69, +0.44] thousandths on 2022-25, +0.47 [-0.49,
  +1.49] on 2025-27. This full version, returning players included, is logged to
  `data/models/nhl_pregame_news_shadow.csv` and not posted (`pregame_v3.USE_NEWS = False`).
- **Newly missing players only** (posted from v3.3, Jan 1, 2027; `pregame_v3.newly_out`). Last lineup, minus skaters who
  dressed for it and are now listed out or suspended, refilled the same way; nobody is put back in. No accuracy gain is
  shown: log loss +0.58 thousandths [-0.10, +1.30] on 1,845 games in 2025-27 with simulated reports (positive is worse),
  and -1.11 [-4.71, +2.61] on 115 games with the saved real reports, Dec 13 to 30. It moved 40 of 123 games there, by
  1.2 points on average and 4.7 at most. It is used so that a player already ruled out is not counted as playing. Version 3.4 (same day) also takes out skaters
  who left the NHL roster, and fills holes only with players available that day (from v3.5, never one listed day-to-day who missed the last game). Against who dressed on Dec 13 to 30 (230
  lineups), skaters wrong per lineup fell from 0.89 to 0.67, and exactly right lineups rose from 31% to 44%.
- **Skater value from ice time** ($v_i = \beta_{pos}\,\text{TOI}_i$ per game, $\beta$ from the within-team-season
  regression of 5v5 xG differential on the dressed skaters' ice time, earlier seasons only; 2026-27: 0.0079 forwards,
  0.0056 defensemen per minute). Predicts the xG differential change from a lineup change better than offense (+1.74
  [+0.76, +2.66] thousandths of R squared) but not wins (+0.50 dev, +0.16 test). No skater stat predicts xG against.
  Dropped.
- **Season lineup reference** (compare tonight with the average lineup behind the season xG rating, against double
  counting a long absence): -1.87 [-2.96, -0.74] on 2022-25, +1.01 [-0.97, +3.18] on 2025-26, +0.67 on both test
  seasons; lineup push up to 0.39 logit. Dropped.

Posting from the last lineup and projected goalies instead of the real
ones changes test-season log loss by -0.64 [-3.07, +1.84] thousandths; with the report, -0.17 [-2.24, +1.94]. Published
starting goalies come from ESPN's scoreboard (`news.GOALIES_ESPN`, on from v3.2); the NHL's own starter flag
(`news.GOALIES_NHL`) is empty until play starts and stays off.

The sections below document version 2, which v3 builds on.

## Summary
In version 2, which the Tonight card used until December 11, 2026, the "Modeled winner" and win chance came from a logistic regression on one number per team: its share
of 5-on-5 expected goals (FP-xG) this season, shrunk toward last season's share while the season is young, with an
intercept for home ice. Since version 2.0 (December 9) it is fit on every earlier game in the data, earlier seasons
included, and the recap used the same model for its puck-drop win chance until December 26, 2026.

We tested every change walk-forward on 2021-22 to date, each game predicted by a model fit only on earlier games, and
paired each candidate against the model it would replace. On the 5,615 games the December 9 model (v1.1) can score,
v2.0 lowers log loss from 0.6683 to 0.6646 (paired difference -0.0038, 95% interval -0.0063 to -0.0012, better in five
of six seasons). It also gives a usable number from opening night: on the 528 early-season games where v1.1 as run in
production would have shown a number, log loss falls from 0.6990 to 0.6708 (-0.0282, interval -0.0515 to -0.0053).
Adding points percentage helped from mid-November on but hurt in the first weeks, and over every game the model
publishes it did not clear zero, so it is left out.

## What it feeds
The tonight graphic ("Modeled winner, X%" and the footer line "Win chance is our model"), the closeness part of the
Game of the Night score, the morning-story rule in `RUNBOOK.md` that looks for upsets where the winner's pregame
chance was under 35%, and since v2.0 the recap: the puck-drop row of the swing chart, `pregame_win_chance_pct` in the
facts file, and the prior of the live win probability (model 3). Under v1.0 the upset rule could almost never fire
(walk-forward home chances on 2026-27 ran from 42.5% to 63.7%). Under v2.0, 90% of walk-forward home chances fall
between 33.1% and 72.7%.

## Data
NHL play-by-play for 2021-22 to 2026-27 (through December 8, 2026). Results include overtime and shootouts. In
production the team ratings use xG from `nhl/game/data/xg_model.pkl` on the card, and from the recap run's own xG model
(three completed seasons plus the current one to date, without the recapped night) on the recap. Both include the
current season in training (in-sample xG). The validation below uses out-of-sample xG (see the
FP-xG paper), so its ratings are slightly more conservative than production's.

## The model (v2.0, shipped 2026-12-09)
For team $t$ before a game, let $X^F_t, X^A_t$ be its 5-on-5 xG for and against over the season to date (0 before its
first game) and $s_{t,-1}$ its final 5-on-5 xG share last season. The prior and the rating are

$$\mu_t = 0.5 + (1 - \rho)\,(s_{t,-1} - 0.5), \qquad R_t = \frac{X^F_t + M \mu_t}{X^F_t + X^A_t + M},$$

with $\rho = 0.5$ (last season regressed halfway to .500) and $M = 20$ xG of prior weight; $\mu_t = 0.5$ when there is
no last season in the data (2021-22) or the team did not play in it. A game produces about 4.2 5-on-5 xG between the
two teams, so the prior counts for about as much as 5 games of the team's own play: all of the rating on opening night,
a third after 10 games, a fifth after 20, a tenth after 40. This is the beta-binomial form of Efron and Morris (1975)
applied to a share.

The home team's win chance is

$$\Pr(\text{home wins}) = \sigma\big(\beta_0 + \beta_1 (R_h - R_a)\big), \qquad \sigma(z) = \frac{1}{1 + e^{-z}},$$

with $\beta_0$ carrying home ice, the paired-comparison form of Bradley and Terry (1952). `pregame.fit_features`
estimates $(\beta_0, \beta_1)$ by maximum likelihood (scikit-learn `LogisticRegression(C=1e6)`, in effect no penalty)
on every earlier game in the data in which both teams had played at least 3 games that season, each with ratings as of
that morning. The tonight card fits on every game through the night before; on December 8 data that is 6,731 games,
$\hat\beta_1 = 9.12$, $\hat\beta_0 = 0.153$. A fit with fewer than 100 qualifying games raises an error rather than
publish a number (only possible in the first weeks of 2021-22, the first season in the data).

The card still prints each team's raw season and last-10 5-on-5 xG shares; they are display only.

**On the recap.** For games from December 26, 2026 on, the recap uses the number the Tonight card posted. What follows is
the version 2 calculation, used before that date and when the card has no number.
`pregame.chance_before(T, game_id, home, away, season)` computes the recapped game's chance from the
games with a lower game id only: ratings from each team's earlier games, coefficients from every earlier game. The
live win probability (model 3) starts exactly at this number, and the facts file carries it as
`pregame_win_chance_pct`, rounded the way the swing chart prints its puck-drop row. It can differ slightly from the
morning card: the recap uses its own xG model and any games played since the card was made (not yet measured). For training the
live model, `pregame.walk_forward` gives every game in the data a chance from a model refit every 16 games on earlier
games only; the first weeks of 2021-22 have none and are left out of that fit.

### Before v2.0
v1.0 (December 8) and v1.1 (December 9, morning) used $R_t = 0.6\,s_t + 0.4\,s_{t,10}$, the raw season share blended
with the last-10 share, fit on this season's games only with both teams at 8 or more games. v1.0 also used
scikit-learn's default ridge penalty (`C=1.0`) on the unscaled gap, which shrank the slope to about a quarter of what
the data supports (next section).

### Why the v1.0 penalty was a problem
The penalty is on the raw slope, and the rating gap is a small number: its standard deviation across games is 0.059
(0.065 this season). The curvature the data adds to the objective at the slope is roughly
$n\,\bar p(1-\bar p)\,\operatorname{Var}(R_h - R_a) \approx 343 \times 0.25 \times 0.0042 \approx 0.36$ with this
season's 343 training games, against a curvature of 1 from the penalty. The penalty therefore outweighed the data about
three to one and pulled the slope to roughly $0.36/1.36 \approx 0.27$ of its unpenalized value: 1.86 against 6.58 on the
last 2026-27 refit.

## Assumptions
- 5-on-5 xG share summarizes team strength. It is reliable (split-half $r = 0.86$, FP-xG paper) but it ignores special
  teams, finishing and goaltending.
- Last season says something about this season, less as games accumulate. $M = 20$ and $\rho = 0.5$ were set in the
  review, not fit; the results barely move between $M = 10$ and 40 or $\rho$ from 0.33 to 0.67 (below).
- The relation between the rating gap and the result is the same across seasons, so earlier seasons can train it.
- A team's roster carries over between seasons well enough for last season's share to be a fair prior. Big offseason
  changes break this for a few weeks.

## Validation

### Acceptance test for v2.0 (2026-12-09)
Method (`python nhl/review/upgrade_review.py`, output `/tmp/nhl-review/upgrade.md`; it calls the production functions
`pregame.games`, `features` and `walk_forward`): xG out of sample; each game predicted by a model refit every 16 games
on earlier games only. The main test scores the 5,615 games where v1.1 has a number (both teams 8 or more games, 100 or
more training games that season, roughly mid-November on). Every candidate is paired against the model it would
replace, with 95% intervals from 2,000 bootstrap resamples of games. The rule set in advance: a part ships only if it
is better and its interval excludes zero on every game both versions publish a number for.

Candidates: A is v1.1 as merged; B is A trained on all earlier games; C0 is the shrunk rating $R_t$ fit on this
season only; C is C0 trained on all earlier games (v2.0); D is C plus the points-percentage gap.

| Model | Brier | Log loss | Picks the winner |
|---|---|---|---|
| Coin flip | 0.2500 | 0.6931 | |
| Home team at home rate | 0.2491 | 0.6913 | 53.3% |
| Points % gap (logistic) | 0.2402 | 0.6732 | 58.3% |
| A: v1.1 | 0.2378 | 0.6683 | 59.0% |
| B: A on all earlier games | 0.2372 | 0.6670 | 58.8% |
| C0: shrunk rating, this season | 0.2365 | 0.6656 | 59.4% |
| **C: v2.0** | 0.2361 | 0.6646 | 59.3% |
| D: C plus points % | 0.2354 | 0.6632 | 59.4% |

By season, log loss:

| Season | Games | Points % | v1.1 (A) | v2.0 (C) | D |
|---|---|---|---|---|---|
| 2021-22 | 1,072 | 0.6619 | 0.6616 | 0.6568 | 0.6534 |
| 2022-23 | 1,072 | 0.6619 | 0.6619 | 0.6552 | 0.6537 |
| 2023-24 | 1,072 | 0.6745 | 0.6646 | 0.6611 | 0.6607 |
| 2024-25 | 1,072 | 0.6737 | 0.6716 | 0.6725 | 0.6709 |
| 2025-26 | 1,072 | 0.6908 | 0.6784 | 0.6759 | 0.6764 |
| 2026-27 | 255 | 0.6863 | 0.6833 | 0.6703 | 0.6679 |

Paired differences in log loss, main test (negative means the first model is better):

| Part | Comparison | Difference | 95% interval | Seasons better |
|---|---|---|---|---|
| Shrink the xG rating | C0 vs A | -0.0027 | -0.0047 to -0.0008 | 5 of 6 |
| Shrink the xG rating, given all earlier games | C vs B | -0.0024 | -0.0044 to -0.0005 | 5 of 6 |
| All earlier games, v1.1 rating | B vs A | -0.0013 | -0.0028 to +0.0002 | 4 of 6 |
| All earlier games, shrunk rating | C vs C0 | -0.0010 | -0.0023 to +0.0002 | 4 of 6 |
| Add points % | D vs C | -0.0013 | -0.0024 to -0.0002 | 5 of 6 |
| v2.0 against v1.1 | C vs A | -0.0038 | -0.0063 to -0.0012 | 5 of 6 |
| v2.0 against the points % baseline | C vs points % | -0.0086 | -0.0129 to -0.0039 | 6 of 6 |

The main test leaves out each season's first weeks, where the parts behave differently. There are 1,280 such games
from opening night to about mid-November:

| Early-season games | Games | Log loss |
|---|---|---|
| Coin flip | 1,280 | 0.6931 |
| Home team at home rate | 1,280 | 0.6892 |
| v2.0 (C) | 1,280 | 0.6688 |
| D (C plus points %) | 1,280 | 0.6791 |

- v2.0 against the home rate: -0.0204 (-0.0335 to -0.0075).
- v2.0 against v1.1 as production runs it (a fit as soon as 10 training games exist), on the 528 early games where
  v1.1 has a number: 0.6708 against 0.6990, -0.0282 (-0.0515 to -0.0053).
- Points % in the early games: D vs C +0.0103 (+0.0032 to +0.0171), worse. With two or fewer games behind the less
  experienced team, D scores 0.6950, worse than the home rate (0.6895); C scores 0.6692.

The deciding tests, on every game both versions publish a number for:

| Part | Games | Difference | 95% interval | Decision |
|---|---|---|---|---|
| Shrink the xG rating | 5,615 (C0 vs A, main test) | -0.0027 | -0.0047 to -0.0008 | shipped |
| Train on all earlier games (C vs C0, C0 run as production would run it) | 6,559 | -0.0035 | -0.0058 to -0.0011 | shipped |
| Add points % (D vs C) | 6,895 | +0.0008 | -0.0007 to +0.0023 | left out |

On the main test alone, training on all earlier games does not clear zero (its interval reaches +0.0002); its gain is in
the first weeks (C vs C0 on 944 early games: -0.0179, -0.0318 to -0.0037), and 336 more early games get a number only
from the pooled fit. Points % is the reverse: it helps from mid-November on and hurts before.

Calibration of v2.0, main test (calibration slope 0.946, against 1.086 for v1.1):

| Predicted home win | Games | Mean predicted | Home won |
|---|---|---|---|
| under 30% | 163 | 0.264 | 0.276 |
| 30 to 35% | 220 | 0.328 | 0.355 |
| 35 to 40% | 372 | 0.377 | 0.382 |
| 40 to 45% | 599 | 0.427 | 0.451 |
| 45 to 50% | 812 | 0.476 | 0.469 |
| 50 to 55% | 899 | 0.525 | 0.506 |
| 55 to 60% | 852 | 0.575 | 0.561 |
| 60 to 65% | 727 | 0.624 | 0.630 |
| 65 to 70% | 505 | 0.671 | 0.653 |
| over 70% | 466 | 0.746 | 0.768 |

A slope a little under 1 means the chances are a touch too far from 50%; v1.1's 1.086 meant a touch too close.

Stability: log loss on the main test is 0.6644 to 0.6648 for every prior weight $M$ in {10, 20, 40} and every $\rho$ in
{0.33, 0.5, 0.67}; refitting every 8 games instead of 16 gives 0.6646. The shipped values sit in the middle of that
range, so the choice was not tuned to this test.

### Review of v1.0 (December 9)
Method (`python nhl/review/pregame_review.py`, output `/tmp/nhl-review/pregame.md`): for each season, ratings use only
earlier games of that season; every model is refit every 16 games on games before the prediction; games are scored once
both teams have 8 games and the production model has at least 100 training games (about mid-November). All models and
baselines are scored on the same 5,646 games.

Models compared: prod (as shipped); prod_noC (same, no penalty); pts_lr and goal_lr (baselines: logistic on the
points-percentage gap or the goal-share gap, same refits); pooled (prod features, trained on all earlier games including
earlier seasons); shrunk (5-on-5 xG share shrunk toward last season's share, regressed halfway to .500, with a prior
weight of 20 xG); multi_nogk (shrunk xG share gap plus points-percentage gap); multi (plus a starting-goalie edge from
shrunk goals saved above expected per shot). Fixed baselines: coin flip, and the home team at the home win rate of all
earlier games.

| Model | Brier | Log loss | Picks the winner |
|---|---|---|---|
| Coin flip | 0.2500 | 0.6931 | |
| Home team at home rate | 0.2491 | 0.6913 | 53.4% |
| Points % gap (logistic) | 0.2404 | 0.6738 | 58.2% |
| Goal share gap (logistic) | 0.2400 | 0.6729 | 58.2% |
| Shipped (prod) | 0.2432 | 0.6795 | 57.6% |
| Shipped without penalty | 0.2379 | 0.6684 | 59.1% |
| Pooled seasons | 0.2371 | 0.6668 | 59.1% |
| Shrunk xG share | 0.2361 | 0.6646 | 59.2% |
| Shrunk xG share + points % | 0.2355 | 0.6634 | 59.2% |
| Same + starting goalie | 0.2351 | 0.6625 | 59.3% |

Picking the team with the better points percentage wins 58.6% of the 5,587 scored games with no tie in points
percentage.

By season, log loss:

| Season | Games | Coin | Points % | Shipped | Without penalty | Shrunk + points % + goalie |
|---|---|---|---|---|---|---|
| 2021-22 | 1,077 | 0.6931 | 0.6628 | 0.6772 | 0.6615 | 0.6545 |
| 2022-23 | 1,078 | 0.6931 | 0.6634 | 0.6740 | 0.6615 | 0.6532 |
| 2023-24 | 1,077 | 0.6931 | 0.6745 | 0.6777 | 0.6646 | 0.6586 |
| 2024-25 | 1,076 | 0.6931 | 0.6740 | 0.6782 | 0.6723 | 0.6704 |
| 2025-26 | 1,080 | 0.6931 | 0.6917 | 0.6872 | 0.6792 | 0.6757 |
| 2026-27 | 258 | 0.6931 | 0.6842 | 0.6930 | 0.6800 | 0.6640 |

Paired differences in log loss, all 5,646 games (negative means the first model is better; 95% intervals from 2,000
bootstrap resamples of games):

| Comparison | Difference | 95% interval |
|---|---|---|
| Shipped vs coin flip | -0.0136 | -0.0163 to -0.0110 |
| Shipped vs home rate | -0.0118 | -0.0139 to -0.0098 |
| Shipped vs points % | +0.0057 | +0.0029 to +0.0083 |
| Without penalty vs shipped | -0.0111 | -0.0143 to -0.0079 |
| Pooled vs without penalty | -0.0016 | -0.0030 to -0.0001 |
| Shrunk vs pooled | -0.0022 | -0.0041 to -0.0002 |
| Best (with goalie) vs shipped | -0.0170 | -0.0219 to -0.0118 |
| Best vs points % | -0.0113 | -0.0157 to -0.0069 |
| With goalie vs without | -0.0009 | -0.0023 to +0.0005 |

Calibration, all scored games:

| Predicted home win | Shipped: games | predicted | home won | Best model: games | predicted | home won |
|---|---|---|---|---|---|---|
| under 35% | | | | 426 | 0.299 | 0.338 |
| 35 to 40% | 11 | 0.380 | 0.273 | 361 | 0.378 | 0.380 |
| 40 to 45% | 154 | 0.432 | 0.312 | 595 | 0.426 | 0.434 |
| 45 to 50% | 880 | 0.482 | 0.401 | 784 | 0.477 | 0.478 |
| 50 to 55% | 2,783 | 0.526 | 0.525 | 904 | 0.525 | 0.491 |
| 55 to 60% | 1,530 | 0.570 | 0.623 | 842 | 0.574 | 0.562 |
| 60 to 65% | 273 | 0.616 | 0.667 | 711 | 0.624 | 0.633 |
| over 65% | 15 | 0.669 | 0.867 | 1,023 | 0.711 | 0.715 |

The calibration slope (Cox 1958: the coefficient from regressing the result on the model's log-odds, 1 when the
spread is right) is 2.24 for the shipped model, 1.08 without the penalty and 0.95 for the best model. The shipped
model's chances would need to be more than twice as far from 50% to be right.

## Sanity checks
- The two teams' chances add to 100% by construction (the card prints $p$ and $100 - p$).
- v2.0 with equal ratings returns the home-ice intercept: on December 8 data $\sigma(0.153) = 53.8\%$, close to the
  home win rate over all seasons (53.3% in the scored games). The v1.1 fit on this season alone had $\sigma(0.055) =
  51.4\%$; home teams have won 48.1% of this season's scored games, and pooling seasons stops one season's home rate
  from setting home ice.
- A team with no games yet gets its prior: on opening night the gap is $(1-\rho)(s_{h,-1} - s_{a,-1})$, half of last
  season's gap in xG share.
- The rating cannot leave $[0, 1]$, and it equals the raw share in the limit of many games.
- Spread on December 8 data, every pairing of two teams with either at home: v2.0 16.5% to 87.3% for the home team
  (v1.1 20.4% to 81.4%). Walk-forward, 90% of v2.0's home chances fall between 33.1% and 72.7% (SD 0.119; v1.1 36.9% to
  69.3%, SD 0.097).
- Tonight's (December 9) three home teams, v1.1 against v2.0 on the same data: New Jersey 63.6% to 66.7% (Detroit),
  Dallas 59.0% to 65.2% (Toronto), Los Angeles 55.3% to 64.0% (San Jose). Shrinkage barely moves these ratings (Los
  Angeles 50.6% raw and shrunk, San Jose 45.7% and 46.0%); the change comes mostly from the pooled fit's steeper slope
  (9.12, against 6.65 for v1.1 on its blended gap) and larger home-ice term (0.153 against 0.055).
- Review of v1.0, for reference: 90% of v1.0's home chances fell between 46.4% and 60.1% (SD 0.041).

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| The default L2 penalty (`C=1.0`) on an unscaled rating gap shrinks the slope to about a quarter of its fitted value. The published win chances on Dec 8 and Dec 9 (all between 46% and 54% on Dec 8) are too close to even, and the model does not beat the points-percentage baseline. | `nhl/game/pregame.py:67` | wrong number published | fixed Dec 9 (`C=1e6`). Production refit on Dec 8 data: slope 1.96 to 6.65 (n = 358; the review's 1.86 to 6.58 used out-of-sample xG and 343 games). Tonight's three home teams, old and new fit on the same data: New Jersey 54.7% to 63.6%, Dallas 53.2% to 59.0%, Los Angeles 52.1% to 55.3%. Walk-forward log loss 0.6795 to 0.6684 (prod_noC above) |
| The model trains on the current season only, so early in a season it rests on a few hundred games or fewer. | `nhl/game/pregame.py:61-68` | could publish wrong | fixed 2026-12-09 in v2.0 (trains on every earlier game; acceptance test above) |
| Ratings use the production xG model, which was trained on the current season's shots (in-sample xG). Small effect on a team share, but it is not out of sample. | `pregame.table` | cosmetic | accepted; the recap's pregame number uses the recap run's own xG model, which has the same property |
| A failure anywhere in the model (missing pickle, a new team id) is caught and printed, and the card carries no win chance; `gotn.py` then scores closeness as 5 for every game. | `tonight.py:51-59` | could publish wrong | fixed Dec 9: see the Game of the Night paper. No stand-in number is ever shown; the card reads "win chance unavailable" with a WARNING in the log |
| `pregame.fit` recomputes every team's ratings for every training game (quadratic time). Not wrong, only slow. | `pregame.py:62-66` | cosmetic | fixed Dec 9: one pass in game order (0.1 s); same 358 training rows and coefficient as the old path |

## Limitations (v2; v3's are listed under its caveats above)
- The v2 rating ignores power plays, goaltending and finishing (v3 adds goalies and special teams). The goalie edge tested in the review added little once
  points percentage was in.
- Points percentage helps from mid-November on (-0.0013, interval -0.0024 to -0.0002) but hurts in a season's first
  weeks, so v2.0 leaves it out. A points percentage shrunk toward .500 might keep the later gain without the early
  loss; not tested.
- The prior treats every team as last season's team. A rebuilt roster or a new goalie is invisible until the games
  show it.
- v2 has no rest, travel or back-to-back terms (v3 adds back-to-back from the schedule files).
- "Before the recapped game" means a lower game id. Game ids follow the schedule, so a game postponed and replayed
  later is scored with the games that came before its original date's id; games earlier the same night with a lower id
  enter the coefficient fit (never either team's rating, since a team plays once a night).
- The 2026-27 numbers rest on 255 games, so the season row has wide error bars.

## Improvements (tested, ranked by gain per hour)
1. Remove the penalty (`C=1e6`): log loss -0.0111 (95% interval -0.0143 to -0.0079). Done December 9 (v1.1).
2. Shrink the 5-on-5 xG share toward last season's share regressed halfway to .500, with 20 xG of prior weight, and
   train on all earlier games: -0.0038 (-0.0063 to -0.0012) on the main test and -0.0282 in the first weeks. Done
   2026-12-09 (v2.0).
3. Points-percentage gap: helps after mid-November, hurts before; left out (deciding test +0.0008, -0.0007 to +0.0023).
   Next to try: points percentage shrunk toward .500, or entered only once both teams have 8 games.
4. Starting-goalie edge from shrunk goals saved above expected per shot: -0.0009, interval crosses zero (review). Not
   worth it until it can use a projected starter.

5. MoneyPuck expected goals (December 12, 2026; `docs/whitepapers/review/nhl-moneypuck.md`): swapping the house 5v5
   rating for MoneyPuck's is worse (+0.0030, +0.0010 to +0.0050 on 2025-26 and 2026-27); adding it on top changes
   nothing (+0.0001, -0.0005 to +0.0007). Not used.

Not tested: rest days and travel (needs game dates for past seasons), a time-decay weighting in place of the season to
date, and the betting market as a benchmark (not in the repo).

## How to reproduce
```
python nhl/review/upgrade_review.py    # v2.0 acceptance test, pregame and live win probability; about 4 minutes
python nhl/review/pregame_review.py    # review of v1.0; about 6 minutes single-threaded
python nhl/game/pregame.py             # walk-forward check and the production fit on the data at hand
```
The first review run also builds the out-of-sample xG cache (`common.oos_shots`, about 4 minutes). Outputs go to
`/tmp/nhl-review/`.

## Version history
- 1.0 (Dec 8, 2026): first use on the tonight card, replacing outside odds.
- Review (December 9, 2026): walk-forward validation above; over-shrinkage error logged; improvements tested.
- 1.1 (2026-12-09): penalty removed; power-play goals on the card count an extra attacker as even strength and leave
  out penalty shots; season derived from the data; loud failure.
- 2.0 (2026-12-09): xG rating shrunk toward last season's share ($M = 20$, $\rho = 0.5$); fit on every earlier game in
  the data (both teams 3 or more games); the 60/40 blend with the last 10 games dropped from the rating (still shown on
  the card); points percentage tested and left out; the recap computes the game's pregame chance from earlier games
  with the same code and passes it to the live win probability. Eric approved shipping the tested upgrades on December
  9 on the condition that each beats v1.1 on games it never saw.

## References
- Bradley, R. A. and Terry, M. E. (1952). Rank analysis of incomplete block designs: I. The method of paired
  comparisons. *Biometrika* 39(3/4), 324-345.
- Cox, D. R. (1958). Two further applications of a model for binary regression. *Biometrika* 45(3/4), 562-565.
- Efron, B. and Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. *Journal of the
  American Statistical Association* 70(350), 311-319.
- Gneiting, T. and Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the
  American Statistical Association* 102(477), 359-378.
- Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems.
  *Technometrics* 12(1), 55-67.
- Data: NHL play-by-play, api-web.nhle.com.
