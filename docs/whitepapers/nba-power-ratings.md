# The shared team rating and the pregame win chance

Model 13 in the registry. Code: `nba/models.py` (`rating`, `prior`, `back_to_back`, `pregame_wp`, `win_prob`; `power`
is the same function under its old name). Since December 9, 2026 it is the only team rating in the NBA code: the recap
(through `predict.pregame`), the tonight card (`predict.ratings`, model 14) and the season simulation
(`season_sim.ratings`, model 15) all call it. Review scripts: `nba/review/upgrades_check.py` (acceptance test for the
Dec 9 upgrade), `ratings_compare.py`, `hist_ratings.py`, `hist_tune.py`, `shared_rating.py`, `hca_path.py`, `common.py`.

## Summary
Every team gets a rating in points per 100 possessions from a recency-weighted ridge regression on game margins that
starts the season from half of last season's rating and lets that prior fade out by 25 games. Home court is half this
season's fitted edge and half a fixed 2.5 per 100, a team on the second night of a back-to-back loses 2.5 points, and the
margin becomes a win chance through a normal curve with scale 11.5. Until December 9 the recap, the card and the
simulation each had their own rating and disagreed by 5 or more points in a quarter of games. Tested walk-forward on four
seasons it never saw (4,923 games, 2022-23 to 2025-26), the shared rating beats both: Brier 0.2136 against 0.2174 for
the old recap rating (paired difference -0.0038, 95% interval -0.0052 to -0.0024) and 0.2166 for the old card rating
(-0.0030, interval -0.0041 to -0.0019), and it is better in each of the four seasons. On this season's 290 games it
scores 0.2190 against 0.2203 and 0.2211, a sample too small to separate them (intervals include zero). The betting
market is still well ahead (0.1942 against about 0.203 on 2025-26).

Version 3 (Dec 12, 2026, proposed; waits for Eric's OK): with `models.AVAILABILITY` on, each past game's margin is first
corrected for the players each team was missing that night, so the rating means "at full strength" and the card charges
tonight's absences once (model 14 version 3). The rating alone is worse than version 2 (+0.0051 log loss on the test
seasons) and the pair together is better (-0.0045 [-0.0083, -0.0008] with a simulated morning report); see
`docs/whitepapers/review/nba-injuries.md`.

## What it feeds
- Recap header: "Pregame win chance: Spurs 64% (1:1.8, -178)" (whole percents since Dec 12, 2026), through `predict.pregame`, which adds the injury cost
  of model 14 when the day's injury report was cached by the card.
- The tonight card's chance and projected margin (model 14), the start of the recap's swing chart and every player's WPA
  (model 16), the rarity table's pregame margins (model 20) and the Game of the Night's closeness term (model 21).
- The season simulation's per-game margins and PROJ (model 15).
For the same game on the same day the recap and the card print the same chance, and the simulation's per-game chance
equals the card's (with version 3 the sim adds the same availability term, so it equals the card's final chance; before,
the card's chance before injuries): on all 355 games of this season the largest difference is 1e-16
(`upgrades_check.py`, `same_game_check`).

## Data
2026-27 finals through December 8 from `nba/data/` (team box scores for possessions, games for dates and scores) and
`nba/ref/prior_2025_26.csv`, each team's 2025-26 adjusted net rating from Basketball-Reference (NRtg/A). For validation,
regular seasons 2016-17 to 2025-26 from ESPN box scores republished in the sportsdataverse-data GitHub releases; 2017-18
has scores only, so its possessions are set to 100 a game. There the prior is half of each team's ridge rating over the
previous full season. ESPN's posted point spread for 2025-26 comes from the same project's play-by-play file.

## The model
Possessions for one game, the simple estimate of Kubatko, Oliver, Pelton and Rosenbaum (2007), averaged over both teams:

$$\mathrm{Poss} = \tfrac12\big[(FGA - ORB + TOV + 0.44\,FTA)_{\text{home}} + (FGA - ORB + TOV + 0.44\,FTA)_{\text{away}}\big].$$

The target for game $g$ is the home team's net rating $y_g = 100\,(PTS_h - PTS_a)/\mathrm{Poss}_g$. Before date $d$,
with $n$ the number of home games already played by the 30 teams, the prior fades with games played,

$$f = \max\!\Big(0,\ 1 - \frac{2n/30}{25}\Big), \qquad m_t = f\,\big(0.5\,\mathrm{NRtg}^{\text{last}}_t - \overline{0.5\,\mathrm{NRtg}^{\text{last}}}\big),$$

and ratings $r_t$ and the fitted home edge $\eta$ solve

$$\min_{r,\eta} \sum_{g:\ \text{date}_g < d} w_g\,(y_g - \eta - r_{h(g)} + r_{a(g)})^2 + \lambda \sum_t (r_t - m_t)^2 + 0.1\,\eta^2,
\qquad w_g = 0.5^{(d - \text{date}_g)/40},\quad \lambda = 6f + 8(1-f).$$

The ratings are centered to mean zero. The home edge used is $\eta^* = \tfrac12 \hat\eta + \tfrac12 \cdot 2.5$ per 100.
With league pace $\bar P$ (mean possessions per game before $d$; last season's 102.5 on opening night) and $b_t = 1$ for a
team that has a final on the previous Eastern day,

$$\mu = (\hat r_h - \hat r_a + \eta^*)\,\frac{\bar P}{100} - 2.5\,b_h + 2.5\,b_a, \qquad \Pr(\text{home wins}) = \Phi(\mu / 11.5).$$

**Availability correction (version 3).** With `AVAILABILITY` on, $y_g$ above is replaced by
$y_g - 0.95\,(z_{g,h} - z_{g,a})\times 100/\mathrm{Poss}_g$, where $z_{g,t}$ is team $t$'s strength with the players it
had in game $g$ minus its full-strength roster, in points per game, every player valued as of $d$
(`availability.past_adjustment`; values, roster and minutes rule in the model 14 paper). A player traded away drops out
of his old team's games, since full strength is the current roster. The multiplier 0.95 was fitted on 2017-18 to
2021-22 together with the card's 0.7, with the log loss averaged over ten simulated morning reports (leave one season
out: 0.80 to 1.15). The first pass fitted 1.3 and 0.9 with who actually played, which production never knows; the
Model Reviewer blocked it on Dec 12. In 2024-25 the realized coefficient was 0.13 (se 0.31): the correction credits a
team for players it sits on purpose (see the model 14 review).

The card and the recap then add each side's availability term (model 14) to $\mu$ before taking $\Phi$. Fair odds
against are $(1-p)/p$; the moneyline is $+100(1-p)/p$ for an underdog and $-100\,p/(1-p)$ for a favorite. On opening
night the ratings are the prior itself, so a game has a real chance rather than 50%; the recap says "opening night, rated
on last season".

### Why these choices
Least-squares team ratings on margins are the Massey (1997) approach; the ridge penalty (Hoerl and Kennard, 1970) is a
normal prior, here centered on last season's rating regressed halfway, which matters in October when a team has played
five games. Fading the prior hands the rating to this season once it has information. Exponential decay lets the ratings
follow real changes in strength, the idea of Glickman and Stern (1998). Margins per 100 possessions take pace out of the
target. The normal link follows Stern (1994). The scale 11.5 is smaller than the 13.5-point spread of real margins around
the forecast because the ridge shrinks the forecasts: real margins move about 1.18 points per forecast point, so a
calibrated chance needs a narrower curve (fitted by log loss, below). The home edge is half fixed because a few hundred
games pin it down poorly; the fitted edge alone swung from -3.0 to +9.4 points in the first two nights of this season
(`hca_path.py`). The real margin is the target because adding 30% shot-quality margin made 2025-26 forecasts worse
(model 14 paper).

## Assumptions
Team strength is additive and the same at home and away except for one league-wide home edge; margins are normal around
the forecast; a game played 40 days ago carries half the weight of last night's; last season's rating, halved, is a fair
starting point; a back-to-back costs the same for every team. Player-level information enters through the availability correction
above and model 14's availability term (version 2: only through model 14's box-score injury cost).

## Validation
Method: walk-forward. Before every game date the rating is refitted with games strictly before that date, exactly as
production does: `common.check_against_repo` and `upgrades_check.same_game_check` reproduce `models.rating` to 1e-14 on
every date of this season. The scale was fitted by log loss on 2017-18, 2018-19 and 2021-22 only (11.5 on a 0.1 grid) and
then frozen. "Recap before" is the old `models.power` (no prior, home edge fully fitted, no back-to-back, scale 13.3);
"card before" is the old `predict.ratings` (70% real and 30% shot-quality margin this season, the real margin where no
shot data exist, back-to-back 1.5, scale 13.5). Intervals are 95% paired bootstrap intervals of the per-game difference,
shared minus old; a negative value favors the shared rating.

Held out, 2022-23 to 2025-26, 4,923 games from opening night (`upgrades_check.py`):

| System | Brier | Log loss | Picks right | Margin RMSE | ECE |
|---|---|---|---|---|---|
| Shared rating (production) | 0.2136 | 0.6153 | 65.6% | 13.96 | 0.021 |
| Recap before | 0.2174 | 0.6243 | 64.8% | 14.12 | 0.018 |
| Card before (no shot data) | 0.2166 | 0.6226 | 65.2% | 14.07 | 0.022 |
| Simulation before | 0.2144 | 0.6173 | 65.8% | 13.97 | 0.023 |

| Difference, shared minus | Brier (interval) | Log loss (interval) |
|---|---|---|
| Recap before | -0.0038 (-0.0052 to -0.0024) | -0.0090 (-0.0123 to -0.0057) |
| Card before | -0.0030 (-0.0041 to -0.0019) | -0.0073 (-0.0100 to -0.0046) |
| Simulation before | -0.0008 (-0.0015 to 0.0000) | -0.0021 (-0.0039 to -0.0001) |

By season, Brier for shared, recap before and card before: 2022-23 0.2272, 0.2298, 0.2288; 2023-24 0.2134, 0.2170,
0.2157; 2024-25 0.2094, 0.2152, 0.2140; 2025-26 0.2042, 0.2077, 0.2078. The shared rating is ahead in every season.

Calibration held out (home win chance bins):

| Bin | Games | Shared: predicted | Shared: home won | Recap before: predicted | Recap before: home won |
|---|---|---|---|---|---|
| 0.0-0.1 | 9 | 0.082 | 0.111 | | |
| 0.1-0.2 | 82 / 40 | 0.167 | 0.110 | 0.169 | 0.050 |
| 0.2-0.3 | 254 / 197 | 0.255 | 0.205 | 0.259 | 0.183 |
| 0.3-0.4 | 518 / 535 | 0.354 | 0.309 | 0.355 | 0.305 |
| 0.4-0.5 | 737 / 868 | 0.451 | 0.449 | 0.454 | 0.448 |
| 0.5-0.6 | 1,032 / 1,280 | 0.553 | 0.548 | 0.551 | 0.558 |
| 0.6-0.7 | 1,034 / 1,118 | 0.647 | 0.603 | 0.645 | 0.650 |
| 0.7-0.8 | 758 / 649 | 0.746 | 0.753 | 0.745 | 0.777 |
| 0.8-0.9 | 424 / 228 | 0.841 | 0.835 | 0.838 | 0.842 |
| 0.9-1.0 | 75 / 8 | 0.921 | 0.907 | 0.913 | 1.000 |

(Games are shared / recap before.) The shared rating spreads its chances wider, which is where the gain comes from;
road underdogs below 30% still win a little less often than it says.

This season, October 27 to December 8, 290 games:

| System | Brier | Log loss | Picks right | Margin RMSE |
|---|---|---|---|---|
| Shared rating | 0.2190 | 0.6289 | 63.8% | 14.04 |
| Recap before | 0.2203 | 0.6315 | 64.8% | 14.20 |
| Card before | 0.2211 | 0.6332 | 64.8% | 14.11 |
| Pythagorean log5 + home edge | 0.2216 | 0.6383 | 66.9% | |
| Home team at the league rate | 0.2511 | 0.6953 | 48.6% | 15.21 |
| Coin flip | 0.2500 | 0.6931 | | |

Shared minus recap before: Brier -0.0013 (-0.0078 to 0.0055); minus card before: -0.0021 (-0.0104 to 0.0069). From
November 10 (188 games) the shared rating is behind, 0.2288 against 0.2242 and 0.2246 (intervals -0.0030 to 0.0123 and
-0.0059 to 0.0139), so the early-season prior carries this season's gain. Held out and this season together (5,213
games): -0.0037 (-0.0050 to -0.0023) against the recap, -0.0030 (-0.0041 to -0.0018) against the card.

Calibration this season (wide bins, few games):

| Bin | Games | Predicted | Home won |
|---|---|---|---|
| 0.00-0.20 | 12 | 0.151 | 0.083 |
| 0.20-0.35 | 43 | 0.281 | 0.326 |
| 0.35-0.50 | 57 | 0.438 | 0.404 |
| 0.50-0.65 | 68 | 0.575 | 0.471 |
| 0.65-0.80 | 71 | 0.727 | 0.676 |
| 0.80-1.00 | 39 | 0.856 | 0.795 |

Home teams have won 51.2% this season against 55.6% in the held-out seasons, so home favorites have come in below
their chances; that is the same small home edge that made a fixed 2.0 per 100 lose here (below).

Back-to-backs. On 6,770 held-out games the forecast residual is -2.77 points (se 0.47) with the home team on the second
night and +2.68 (se 0.43) with the away team (`hist_ratings.py`), hence 2.5.

The market. ESPN's posted spread for 2025-26, turned into a chance with scale 12.0, scores 0.1942 on 1,230 games, well
ahead of any house rating on the same games (`hist_tune.py`). Using it in production would be a new data source.

## Stability
- Recency: with no decay (and its own scale, 12.6, fitted the same way) held-out Brier is 0.2139 against 0.2136, a
  difference of +0.0004 (-0.0006 to 0.0013); this season -0.0005 (-0.0023 to 0.0012). The 40-day half-life stays.
- Grid over ridge weight 2 to 32 and half-life 20, 40, 80 days or none (`hist_ratings.py`): with the scale refitted, the
  house setting is within 0.001 log loss of the best.
- The scale: 11.5 on the tuning seasons. Fitted on each test season alone it would be 12.8 (2022-23), 11.5, 11.2 and
  10.6 (2025-26), so the season-to-season spread of the best scale is about one point either side of the value used.
- No random seed is involved; the rating is a deterministic solve.

## Sanity checks
Two teams' chances add to 1 by construction. Ratings sum to zero. The Dec 8 recap of Spurs at Grizzlies prints 63.8%
(odds against 0.57, 1:1.8, -176) and its swing chart starts at the same 63.8%; the Dec 8 card prints 64% for the same
game. Dates: `date_et` equals the true Eastern date for all 342 games and the fit uses `date < asof`, so a game never
rates itself (`audit_checks.py`). Opening night (October 20) gives finite chances from the prior.

## Errors found in the review and their status
- Recap and card disagreed on the same game (findings 5). Fixed Dec 9 by this shared rating.
- Probit scale too wide (findings 6). Fixed Dec 9 (11.5).
- No back-to-back term in the recap and 1.5 elsewhere against a measured 2.7 (findings 8). Fixed Dec 9 (2.5 everywhere).
- Home court almost unpenalized early in the season (findings 15). Addressed by the half-fixed home edge; the ridge
  weight on the fitted edge is still 0.1. Opening night NaN fixed Dec 9 (last season's pace, and now the prior).
- The public Methods page described two ratings. Rewritten Dec 9 for the shared rating.

## Limitations
It knows nothing about rest beyond back-to-backs or travel. With version 3, trades and injuries enter through the player
values; a player hurt since before opening night joins the roster only when he first appears, and his return lifts the
team's rating at once.
Pace is the league mean, not the two teams' pace (this only scales the margin). The prior file has to be replaced each
summer. Home edges that change within a season are absorbed slowly. The market is far ahead.

## Improvements tested and not adopted
| Candidate | Held-out Brier | Why not |
|---|---|---|
| No recency decay | 0.2139 | no better per game (interval includes a loss) |
| Home court fixed at 2.0 per 100 | 0.2121 | lost this season (0.2196), when the home edge is small; wait for more data |
| Platt scaling on top of the refitted scale | 0.2122 against 0.2121 | no gain |
| Fixed (not fading) prior, weight 6 | 0.2137 | no better |

## How to reproduce
```
python -I nba/review/fetch_history.py
python -I nba/review/fetch_history.py --player-box-only
python nba/review/upgrades_check.py     # about 10 minutes: acceptance test, same-game check
python nba/review/hist_ratings.py       # grid and back-to-back effect
python nba/review/hist_tune.py          # candidate configurations, market
python nba/review/hca_path.py
python nba/review/inj_eval.py           # version 3 (after inj_games.py; see review/nba-injuries.md)
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review (old `models.power`, recap only).
- 1.1 (Dec 9, 2026): opening-night pace fallback and Methods page fixed; the model and its validation unchanged.
- 2.0 (Dec 9, 2026): replaced by the shared rating (fading prior, real margin, home edge half fixed at 2.5 per 100,
  back-to-back 2.5, scale 11.5), now used by the recap, the card and the simulation. Approved by Eric on the condition that
  it beat the old recap and card ratings on held-out games; it did (tables above).
- 3.0 (Dec 12, 2026, proposed; waits for Eric): availability correction of each game's margin (`models.AVAILABILITY`,
  K_R 0.95 after the Dec 12 retest; first pass 1.3), shipped together with model 14 version 3. `False` reproduces 2.0 exactly (`common.check_against_repo`).
