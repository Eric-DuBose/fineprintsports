# Ridge power ratings and the recap's pregame win chance

Model 13 in the registry. Code: `nba/models.py` (`power`, `pregame_wp`), called by `nba/recap.py` lines 36-37.
Review: December 9, 2026. Review scripts: `nba/review/ratings_compare.py`, `hist_ratings.py`, `hist_tune.py`,
`shared_rating.py`, `hca_path.py`, `common.py`.

## Summary
Every team gets a rating in points per 100 possessions from a recency-weighted ridge regression on game margins, with a
home-court term, and the recap turns the rating gap into a pregame win chance, fair odds and a moneyline. Walk-forward
over this season (290 games) it beats a coin flip and the home-team rate and edges a Pythagorean comparison (Brier 0.2203
against 0.2216). On four held-out seasons (4,923 games) it is the weakest of the three house rating systems (0.2174
against 0.2144 for the season simulation's rating) and its chances are pulled too close to 50%, because the probit scale
13.3 is the residual spread of margins while the ridge has already shrunk the forecasts; the best scale is 11.3. The
recap and the tonight card use different ratings and disagree by 5 or more points in a quarter of games. We recommend
one shared rating for every pregame number, described below with its evidence.

## What it feeds
- Recap header: "Pregame win chance: Celtics 54.9% (1:1.2, -122)".
- The start of the recap's swing chart and every player's WPA (through `pre_margin`, model 16).
- The rarity table's walk-forward pregame margins (`season_swings`, model 20).
- `nba/tonight.py` `win_probs` was meant to use it for the card; that function is never called (the card uses model 14).

## Data
2026-27 finals through December 8 from `nba/data/` (team box scores for possessions, games for dates and scores). For
validation, regular seasons 2016-17 to 2025-26 from ESPN box scores republished in the sportsdataverse-data GitHub
releases; 2017-18 has scores only, so its possessions are set to 100 a game. ESPN's posted point spread for 2025-26
comes from the same project's play-by-play file.

## The model
Possessions for one game, the simple estimate of Kubatko, Oliver, Pelton and Rosenbaum (2007), averaged over both teams:

$$\mathrm{Poss} = \tfrac12\big[(FGA - ORB + TOV + 0.44\,FTA)_{\text{home}} + (FGA - ORB + TOV + 0.44\,FTA)_{\text{away}}\big].$$

The target for game $g$ is the home team's net rating $y_g = 100\,(PTS_h - PTS_a)/\mathrm{Poss}_g$. With ratings
$r_1, \dots, r_{30}$ and home court $\eta$, all games before the date $d$ are fitted by weighted ridge regression:

$$(\hat r, \hat\eta) = \arg\min \sum_{g:\ \text{date}_g < d} w_g\,(y_g - \eta - r_{h(g)} + r_{a(g)})^2 + \lambda \sum_t r_t^2 + 0.1\,\eta^2,
\qquad w_g = 0.5^{(d - \text{date}_g)/40},$$

with $\lambda = 8$; the ratings are then centered to mean zero. The expected home margin in points with league pace
$\bar P$ (mean possessions before $d$), optionally with a back-to-back term $b$, is

$$\mu = (\hat r_h - \hat r_a + \hat\eta)\,\frac{\bar P}{100} - 1.5\,b_h + 1.5\,b_a, \qquad \Pr(\text{home wins}) = \Phi(\mu / \sigma),\quad \sigma = 13.3 .$$

The recap passes no back-to-back flags. Fair odds against are $(1-p)/p$; the moneyline is $+100(1-p)/p$ for an underdog
and $-100\,p/(1-p)$ for a favorite.

### Why these choices
Least-squares team ratings on margins are the Massey (1997) approach; the ridge penalty (Hoerl and Kennard, 1970) is a
normal prior that pulls every team toward average until games accumulate, which matters in October. Exponential decay
lets the ratings follow real changes in strength, the idea of the state-space model of Glickman and Stern (1998).
Margins per 100 possessions take pace out of the target. The normal link follows Stern's (1994) treatment of point
margins as roughly normal around a forecast.

## Assumptions
Team strength is additive and the same at home and away except for one league-wide home edge; margins are normal around
the forecast with a constant spread; a game played 40 days ago carries half the weight of last night's; no player-level
information (injuries, trades) enters.

## Validation
Method: walk-forward. Before every game date the ratings are refitted with games strictly before that date, exactly as
production does (`common.py` reproduces `models.power` to 1e-9). Baselines use only earlier results.

This season, October 27 to December 8, 290 games (`ratings_compare.py`):

| Method | Brier | Log loss | Picks right | Margin RMSE |
|---|---|---|---|---|
| Recap (power, sd 13.3) | 0.2203 | 0.6315 | 64.8% | 14.20 |
| Card (model 14) | 0.2211 | 0.6332 | 64.8% | 14.11 |
| Season-sim rating (model 15) | 0.2162 | 0.6213 | 65.2% | 13.89 |
| Pythagorean log5 + home edge | 0.2216 | 0.6383 | 66.9% | |
| Better record log5 + home edge | 0.2282 | 0.6611 | 63.4% | |
| Home team at the league rate | 0.2511 | 0.6953 | 48.6% | 15.21 |
| Coin flip | 0.2500 | 0.6931 | | |

From November 10 (188 games): recap 0.2242, card 0.2246, sim 0.2252, Pythagorean 0.2276. On this season's sample the
three house systems cannot be told apart: the paired bootstrap interval for recap minus card is -0.0055 to +0.0048.

Calibration of the recap chance this season (home win probability bins):

| Bin | Games | Predicted | Home won |
|---|---|---|---|
| 0.00-0.20 | 3 | 0.190 | 0.333 |
| 0.20-0.35 | 32 | 0.292 | 0.188 |
| 0.35-0.50 | 80 | 0.432 | 0.388 |
| 0.50-0.65 | 91 | 0.577 | 0.516 |
| 0.65-0.80 | 73 | 0.710 | 0.753 |
| 0.80-1.00 | 11 | 0.824 | 0.818 |

Held-out seasons. Six normal seasons (2018-19, 2021-22 to 2025-26; 7,383 games, every day of each season) as published:
recap 0.2185, card without shot data 0.2176, season-sim rating 0.2156 (`hist_ratings.py`). By stage of season:

| Days into season | Games | Recap | Card (no shot data) | Sim rating |
|---|---|---|---|---|
| 0-13 | 613 | 0.2485 | 0.2479 | 0.2309 |
| 14-41 | 1,216 | 0.2183 | 0.2172 | 0.2138 |
| 42-83 | 1,746 | 0.2239 | 0.2224 | 0.2223 |
| 84+ | 3,808 | 0.2113 | 0.2106 | 0.2107 |

Tuning. A grid over $\lambda \in \{2, 4, 8, 16, 32\}$ and half-life $\in \{20, 40, 80, \infty\}$ on 7,899 games from day 14
(`hist_ratings.py`) puts the house setting ($\lambda = 8$, 40 days) near the top once the probit scale is refitted
(log loss 0.6189 at sd 10.75; best 0.6188 for $\lambda = 4$ at sd 12.5). At the shipped sd of 13.3 it scores 0.6212.
Real margins move 1.145 points per forecast point (slope over the six seasons), so the forecasts are shrunk and the
probit scale must be smaller than the residual spread (14.0) to give calibrated chances. Fitted on 2017-18, 2018-19 and
2021-22 and tested on 2022-23 to 2025-26 (`hist_tune.py`): best sd 11.3; Brier 0.2169 at 11.3 against 0.2174 at 13.3.

Home court, fitted on each full season (points per game): 2.11, 2.71, 2.21, 0.95, 1.76, 2.48, 2.07, 1.60, 1.73 for
2017-18 through 2025-26 (2020-21 had few fans). This season's fit is 1.1 points, and the home team has won 51.2% of
342 games.

The market. ESPN's posted spread for 2025-26, turned into a chance with sd 12.0, scores 0.1942 on 1,230 games; the recap
system scores 0.2076 on the same games. The house rating is well behind a betting line.

## Sanity checks
Two teams' chances add to 1 by construction ($\Phi(\mu/\sigma) + \Phi(-\mu/\sigma) = 1$). The fair odds and moneyline on
the Dec 8 Celtics-Hawks recap match the stated 54.9% (odds against 0.82, so 1:1.2 and -122). Ratings sum to zero.
Dates: `date_et` equals the true Eastern date for all 342 games and the fit uses `date < asof`, so a game never rates
itself (`audit_checks.py`).

## Errors found in this review
- Recap and tonight card disagree on the same game (findings 5): mean 3.4 points, 5 or more in 24.5% of games, different
  favorite in 20 of 290. On Dec 8 the card said Spurs 57% and Celtics 53%; the recaps said 52.3% and 54.9%. Published.
  Fix: shared rating. Held for Eric (method change); the Methods page now says plainly which rating each chance uses.
- Probit scale too wide (findings 6). Published chances are too close to 50%. Held for Eric (refit to 11.3 to 11.5).
- No back-to-back term in the recap, and the term elsewhere is 1.5 points against a measured 2.7. Held for Eric; it goes
  with the shared rating.
- Home court is almost unpenalized (`nba/models.py:87`, weight 0.1). After three games of the season the fitted edge was
  -3.0 points and after the second night +9.4 (`hca_path.py`), so early-season chances swing on a handful of home
  results. On opening night there are no earlier games, league pace is undefined and `pregame_wp` returns NaN, which the
  recap would print as "nan%". Could publish (each October). Proposed fix: put a prior on $\eta$ of 2.0 per 100 with the
  weight of about 30 games, and use last season's pace when no game has been played. The opening-night part was fixed
  Dec 9: `power()` uses last season's pace (102.5 possessions, `models.PACE_LAST_SEASON`) when there are no earlier games,
  so the chance is 50% rather than NaN (checked for October 20), and the recap adds "opening night, no games yet to rate
  teams" beside it; `recap.py` also stops rather than render if the chance is ever not a number. The home-court prior is
  a method change and is held for Eric.
- The public Methods page (`site/src/content/methods/nba-ratings.md`) said the tonight chance comes from this model with
  sd 13.3; the card uses model 14. Fixed Dec 9: the page now describes both, the recap's chance (this model, sd 13.3, no
  back-to-back term) and the card's (model 14, 70/30 target, back-to-backs, injuries when priced, sd 13.5).

## Limitations
A season's first two weeks carry little information; without a preseason prior this rating starts every team at zero.
It knows nothing about injuries, rest beyond back-to-backs, travel or trades. Pace is the league mean, not the two
teams' pace (this only scales the margin). Season-level home edge changes are absorbed slowly.

## Improvements tested and proposed
One shared rating for the recap, the card and the simulation. Tested candidates in `hist_tune.py` (tuned on 2017-18,
2018-19, 2021-22; tested on 4,923 games of 2022-23 to 2025-26):

| Candidate | sd (tuned) | Brier | Log loss | Slope |
|---|---|---|---|---|
| Recap as shipped | 13.3 (shipped) | 0.2174 | 0.6243 | 1.165 |
| Recap, sd refitted | 11.3 | 0.2169 | 0.6231 | 1.165 |
| Sim rating as shipped | 13.5 (shipped) | 0.2144 | 0.6173 | 1.193 |
| Sim rating, back-to-back 2.5, sd refitted (recommended) | 11.5 | 0.2136 | 0.6153 | 1.177 |
| Fixed prior weight 6, back-to-back 2.5 | 12.7 | 0.2137 | 0.6159 | 1.014 |
| Same with home court fixed at 2.0 per 100 | 12.2 | 0.2121 | 0.6121 | 1.057 |
| Platt scaling on the last | | 0.2122 | 0.6122 | |

The recommended rating is `season_sim.ratings` (fading preseason prior, ridge 8, 40-day half-life, home court half
fitted and half 2.5 per 100) with the real margin as target, back-to-back 2.5 points and sd 11.5. Against the recap as
shipped its held-out Brier difference is -0.0038 (95% paired bootstrap interval -0.0052 to -0.0024); against the card
-0.0030 (-0.0041 to -0.0019); against the sim as shipped -0.0008 (-0.0015 to 0.0000). On this season's 290 games it
scores 0.2190 against 0.2203 (recap) and 0.2211 (card), intervals including zero, and from November 10 it is behind
(0.2288 against 0.2242), a sample of 188 games (`shared_rating.py`). The fixed home edge scored best held out but this
season's home edge is unusually small and it lost here (0.2196), so it waits for more evidence. Platt scaling adds
nothing once the scale is refitted.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/ratings_compare.py
python nba/review/hist_ratings.py      # about 4 minutes
python nba/review/hist_tune.py         # about 2 minutes
python nba/review/shared_rating.py
python nba/review/hca_path.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): opening-night pace fallback and Methods page fixed; the model and its validation are unchanged.
