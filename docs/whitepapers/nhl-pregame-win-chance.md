# Pregame win chance

Model 2 in the registry. Code: `nhl/game/pregame.py` (`table`, `ratings`, `fit`, `win_prob`), called by `tonight.py`.
Review: December 9, 2026.

## Summary
The tonight card's "Modeled winner" and win chance come from a logistic regression on one number per team: its share
of 5-on-5 expected goals (FP-xG), 60% season to date and 40% last 10 games, with an intercept for home ice. We tested
it walk-forward on every season from 2021-22 to date, 5,646 games, refitting before each night with only earlier games.
As shipped it beats a coin flip and the home-team rate, but it does not beat a simple logistic model on points
percentage (log loss 0.6795 against 0.6738), and on this season's 258 scored games it is indistinguishable from a coin
flip (0.6930 against 0.6931). The cause is a default regularization setting that shrinks the slope to about a quarter of
what the data supports, so the published chances are squeezed toward 50%: games it called 43% were won 31% of the time.
Removing the penalty fixes most of it (0.6684), and since December 9 that is the model on the card. A version that shrinks the xG share toward last season's level and adds
points percentage does best (0.6625) and is well calibrated.

## What it feeds
The tonight graphic ("Modeled winner, X%" and the footer line "Win chance is our model"), the closeness part of the
Game of the Night score, and the morning-story rule in `RUNBOOK.md` that looks for upsets where the winner's pregame
chance was under 35%. With the shipped model that rule can almost never fire: in the walk-forward run over 2026-27 its
home chances ran from 42.5% to 63.7%, so no team was ever given less than 36.3%.

## Data
NHL play-by-play for 2021-22 to 2026-27 (through December 8, 2026). Results include overtime and shootouts. In
production the team ratings use xG from `nhl/game/data/xg_model.pkl`, which includes the current season in its
training data; this review uses out-of-sample xG instead (see the FP-xG paper), so its ratings are slightly more
conservative than production's.

## The model
For team $t$ before a game, let $X^F_t, X^A_t$ be its 5-on-5 xG for and against over the season to date and
$X^F_{t,10}, X^A_{t,10}$ over its last 10 games. The rating is

$$R_t = 0.6\,\frac{X^F_t}{X^F_t + X^A_t} + 0.4\,\frac{X^F_{t,10}}{X^F_{t,10} + X^A_{t,10}},$$

and the home team's win chance is

$$\Pr(\text{home wins}) = \sigma\big(\beta_0 + \beta_1 (R_h - R_a)\big), \qquad \sigma(z) = \frac{1}{1 + e^{-z}} .$$

$\beta_0$ carries home ice. `pregame.fit` estimates $(\beta_0, \beta_1)$ on this season's games in which both teams had
played 8 or more, each with ratings as of that morning, using scikit-learn's `LogisticRegression(C=1.0)` until December 9 (now `C=1e6`, in effect no penalty), which
minimizes

$$\tfrac12 \beta_1^2 + C \sum_i \ell_i(\beta_0, \beta_1),$$

with $\ell_i$ the log loss of game $i$. This is the paired-comparison form of Bradley and Terry (1952) with a ridge
penalty (Hoerl and Kennard 1970) on the slope.

### Why the penalty is the problem
The penalty is on the raw slope, and the rating gap is a small number: its standard deviation across games is 0.059
(0.065 this season). The curvature the data adds to the objective at the slope is roughly
$n\,\bar p(1-\bar p)\,\operatorname{Var}(R_h - R_a) \approx 343 \times 0.25 \times 0.0042 \approx 0.36$ with this
season's 343 training games, against a curvature of 1 from the penalty. The penalty therefore outweighs the data about
three to one and pulls the slope to roughly $0.36/1.36 \approx 0.27$ of its unpenalized value. The refits confirm it:
on the last refit of 2026-27 the penalized slope is 1.86 and the unpenalized one 6.58. A slope of 1.86 moves the
log-odds by only $\pm 0.12$ for a one-SD rating edge.

## Assumptions
- 5-on-5 xG share summarizes team strength. It is reliable (split-half $r = 0.86$, FP-xG paper) but it ignores special
  teams, finishing and goaltending, and over half a season it predicts future goal share no better than goal share does.
- The 60/40 blend and the 10-game window are fixed by hand, not fit.
- The current season alone is enough data to fit two parameters. Early in a season it is not.

## Validation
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
- With equal ratings the model returns the home-ice intercept: on the last 2026-27 refit $\sigma(0.022) = 50.5\%$
  (penalized) and $\sigma(0.036) = 50.9\%$ (unpenalized). Home teams have won 48.1% of this season's scored games, so a
  near-even intercept is what the data says this year; over all seasons the home rate in scored games is 53.3%.
- Probability spread: 90% of the shipped model's home chances fall between 46.4% and 60.1% (SD 0.041); without the
  penalty between 36.8% and 69.5% (SD 0.098); best model 32.6% to 73.3% (SD 0.123).

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| The default L2 penalty (`C=1.0`) on an unscaled rating gap shrinks the slope to about a quarter of its fitted value. The published win chances on Dec 8 and Dec 9 (all between 46% and 54% on Dec 8) are too close to even, and the model does not beat the points-percentage baseline. | `nhl/game/pregame.py:67` | wrong number published | fixed Dec 9 (`C=1e6`). Production refit on Dec 8 data: slope 1.96 to 6.65 (n = 358; the review's 1.86 to 6.58 used out-of-sample xG and 343 games). Tonight's three home teams, old and new fit on the same data: New Jersey 54.7% to 63.6%, Dallas 53.2% to 59.0%, Los Angeles 52.1% to 55.3%. Walk-forward log loss 0.6795 to 0.6684 (prod_noC above) |
| The model trains on the current season only, so early in a season it rests on a few hundred games or fewer. | `nhl/game/pregame.py:61-68` | could publish wrong | held for Eric (improvement 2) |
| Ratings use the production xG model, which was trained on the current season's shots (in-sample xG). Small effect on a team share, but it is not out of sample. | `pregame.py:25-26` | cosmetic | accepted for now; noted |
| A failure anywhere in the model (missing pickle, a new team id) is caught and printed, and the card carries no win chance; `gotn.py` then scores closeness as 5 for every game. | `tonight.py:51-59` | could publish wrong | fixed Dec 9: see the Game of the Night paper. No stand-in number is ever shown; the card reads "win chance unavailable" with a WARNING in the log |
| `pregame.fit` recomputes every team's ratings for every training game (quadratic time). Not wrong, only slow. | `pregame.py:62-66` | cosmetic | fixed Dec 9: one pass in game order (0.1 s); same 358 training rows and coefficient as the old path |

## Limitations
- The rating ignores power plays, goaltending and finishing. The goalie edge we tested adds little once points
  percentage is in, partly because points percentage already reflects goaltending.
- The starting goalie in the test is the goalie who actually started, which is known about an hour before puck drop in
  most games but not always when the card is made.
- No rest, travel or back-to-back terms: the event files carry no game dates for past seasons.
- The 2026-27 numbers rest on 258 games, so the season row has wide error bars.

## Improvements (tested, ranked by gain per hour)
1. Remove the penalty (`C=1e6`), five minutes of work: log loss -0.0111 (95% interval -0.0143 to -0.0079); beats the
   points-percentage baseline by 0.0054.
2. Train on all earlier games, earlier seasons included (about 30 minutes): a further -0.0016 (-0.0030 to -0.0001).
3. Shrink the 5-on-5 xG share toward last season's share regressed halfway to .500, with 20 xG of prior weight
   (about an hour): a further -0.0022 (-0.0041 to -0.0002). This also gives a usable rating in October.
4. Add the points-percentage gap as a second feature: a further -0.0012 (0.6646 to 0.6634).
5. Starting-goalie edge from shrunk goals saved above expected per shot: -0.0009, interval crosses zero. Not worth it
   until it can use a projected starter.

Not tested here: rest days and travel (needs game dates for past seasons), a time-decay weighting in place of the fixed
10-game window, and the betting market as a benchmark (not in the repo).

## How to reproduce
```
python nhl/review/pregame_review.py    # about 6 minutes single-threaded; writes /tmp/nhl-review/pregame.md
```
The first run also builds the out-of-sample xG cache (`common.oos_shots`, about 4 minutes).

## Version history
- 1.0 (Dec 8, 2026): first use on the tonight card, replacing outside odds.
- Review (December 9, 2026): walk-forward validation above; over-shrinkage error logged; improvements tested.
- 1.1 (2026-12-09): penalty removed (the "Shipped without penalty" rows above are now the shipped model); power-play goals on the card count an extra attacker as even strength and leave out penalty shots; season derived from the data; loud failure.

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
