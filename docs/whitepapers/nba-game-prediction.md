# Game prediction: the tonight card's modeled winner and projected score

Model 14 in the registry. Code: `nba/predict.py` (`ratings`, `profile`, `injury_cost`, `predict`), called from
`nba/tonight.py` `prepare()` (lines 303-331). Review: December 9, 2026. Review scripts: `nba/review/ratings_compare.py`,
`xfg_check.py`, `injury_check.py`, `injury_card_dec8.py`, `hist_ratings.py`, `audit_checks.py`.

## Summary
The tonight card prints "Modeled winner: San Antonio 57% · projected 113-111" for each game. The chance comes from a
ridge rating whose target mixes the real margin (70%) with the shot-quality margin (30%), plus home court, a back-to-back
penalty and an injury cost; the score comes from pace and offense and defense ratings. Walk-forward this season it ties
a Pythagorean comparison (Brier 0.2211 against 0.2216) and is indistinguishable from the recap's rating. Three parts
did not work as intended: the injury cost has been zero for every player because the injury feed has no player ids, the
back-to-back flag was missing on most nights, and the 30% shot-quality share made forecasts worse on the full 2025-26
season. On December 9 the back-to-back flag was fixed, the card stopped saying injuries were counted when none were, and
the injury parser now reads an id wherever the feed carries one; matching by name and the shot-quality share wait for
Eric's decision. Fixed, the injury term is the largest gain found in this review: on 2025-26, pricing the regulars who actually
sat cut the Brier score from 0.2048 to 0.2000, with a fitted value per unit (0.232) that matches the shipped 0.22.

## What it feeds
- Tonight card: "Modeled winner: X N% · projected A-B" on every game, the injury notes ("without ... (out, -1.9)"),
  the footer's model description.
- Game of the Night closeness (model 21) through `pred["margin"]`.
- `nba/season_sim.py` imports its constants (`W_SHOT`, `SIGMA`, `B2B`, `HALF_LIFE`) and `_xm()`.

## Data
2026-27 finals from `nba/data/`, the cached shot-quality margins in `nba/data/xmargin.csv` (model 17), ESPN's public
injury report saved as `nba/data/injuries_<date>.json`, and player box scores for player values. For validation,
2025-26 box scores and play-by-play from the sportsdataverse-data GitHub releases.

## The model
Ratings: the same weighted ridge as model 13 ($\lambda = 8$, 40-day half-life, home court penalty 0.1), with target

$$y_g = 0.7\,\mathrm{Net}_g + 0.3\,\frac{100\,\mathrm{xM}_g}{\mathrm{Poss}_g},$$

where $\mathrm{xM}_g$ is the home team's expected-points margin from the shots both teams took (model 17); games without
a cached value use the real net rating. Since December 9 the card brings the cache up to date before it fits the rating.
On opening night, with no games yet, league pace and offense fall back to last season's 102.5 possessions and 112.8
points per 100, and a team that has not played yet sits at the league average, so every game reads 50%.

Margin: $\mu = (\hat r_h - \hat r_a + \hat\eta)\,\bar P/100 + 1.5\,(b_a - b_h) + C_a - C_h$, with $b$ = 1 for a team
that played the night before (since December 9 read from the previous Eastern day's finals in `games.csv`) and $C$ the
injury cost

$$C_t = \min\Big(6,\ \sum_{i \in \text{reported}(t)} 0.22\,\max(0, \overline{GS}_i - 5)\,\min(1, \overline{MIN}_i/32)\,s_i\Big),$$

where $\overline{GS}_i$ is the player's season average Hollinger Game Score, $\overline{MIN}_i$ his minutes, and $s_i$ = 1
for "out", 0.5 for questionable, doubtful or day-to-day, and 0 otherwise. Players under 5 games are skipped and a player
worth less than 0.5 points is dropped from the list. Players are matched to the report by ESPN player id: the athlete's
id field, else the id in its uid ("a:<id>"), else the id in its player-page link (`predict.athlete_id`, since
December 9).

Win chance: $\Phi(\mu/13.5)$. Score: possessions
$\hat N = \bar P + 0.5\,[(P_h - \bar P) + (P_a - \bar P)]$, points per 100 for each side
$o_h = \bar O + 0.3\,[(O_h - \bar O) + (D_a - \bar O)]$ (and the mirror for the away side), total
$T = \hat N (o_h + o_a)/100$, then home $= (T + \mu)/2$ and away $= (T - \mu)/2$, rounded, with the modeled winner given
the extra point on a tie.

### Why these choices
The ridge rating and the normal link are justified in the model 13 paper. Mixing in shot quality is an attempt to strip
shooting variance from the target, the logic of "deserve to win" measures; this review finds it does not pay off (below).
The injury cost uses Hollinger's Game Score as a cheap box-score value over a replacement level of 5 per game; there was
no injury history to fit it on when it was built, and this review supplies a fit. Shrinking pace and efficiency toward the
league for the score follows the usual regression of small-sample team stats toward the mean.

## Assumptions
As in model 13, plus: a missing player's value is his season box-score value, the same for every opponent; the replacement
level is the same on every team; offense and defense add linearly for the score.

## Validation
Walk-forward this season, games from October 27 (290), no injuries (none could be applied, see errors), back-to-backs
read from the schedule (`ratings_compare.py`):

| Method | Brier | Log loss | Picks right | Margin RMSE |
|---|---|---|---|---|
| Card (predict) | 0.2211 | 0.6332 | 64.8% | 14.11 |
| Recap rating (model 13) | 0.2203 | 0.6315 | 64.8% | 14.20 |
| Season-sim rating (model 15) | 0.2162 | 0.6213 | 65.2% | 13.89 |
| Pythagorean log5 + home edge | 0.2216 | 0.6383 | 66.9% | |
| Coin flip | 0.2500 | 0.6931 | | |

From November 10 (188 games): card 0.2246, recap 0.2242, Pythagorean 0.2276.

Calibration of the card this season:

| Bin | Games | Predicted | Home won |
|---|---|---|---|
| 0.20-0.35 | 26 | 0.290 | 0.231 |
| 0.35-0.50 | 95 | 0.442 | 0.368 |
| 0.50-0.65 | 106 | 0.578 | 0.566 |
| 0.65-0.80 | 61 | 0.702 | 0.770 |
| 0.80-1.00 | 2 | 0.827 | 0.500 |

The production check (`python nba/predict.py`, 254 games from the 13th game day): margin RMSE 13.88, winner right 65.7%,
log loss 0.628, projected total off by 14.75 points on average against 15.12 for the league-average total.

Held-out seasons, without shot data (the card's structure with the real margin, back-to-back 1.5, sd 13.5): 0.2166 on
4,923 games of 2022-23 to 2025-26, against 0.2174 for the recap rating and 0.2144 for the season-sim rating
(`shared_rating.py`).

Shot-quality share of the target. With shot tables built only from earlier games (`xfg_check.py`), next-day forecasts
from day 14:

| Share | 2025-26 margin RMSE (1,128 games) | 2025-26 Brier at sd 13.5 | This season margin RMSE (235 games) |
|---|---|---|---|
| 0 | 14.68 | 0.2049 | 14.11 |
| 0.15 | 14.72 | 0.2059 | 14.05 |
| 0.30 (shipped) | 14.79 | 0.2074 | 14.03 |
| 0.50 | 14.92 | 0.2105 | 14.04 |
| 1.00 | 15.47 | 0.2239 | 14.33 |

On 2025-26 the 30% share is worse than none by 3.1 squared points per game (95% interval 1.0 to 5.3). This season it is
slightly better (-2.2, interval -6.9 to 2.3). With the probit scale refitted for each share, log losses on 2025-26 fall
within 0.001 of each other (the fitted scale reaches the grid floor of 9 for every positive share, so that comparison is
loose). A split-half check on 2025-26 points the same way: first-half real margin correlates 0.768 with second-half real
margin, first-half shot-quality margin 0.698, and the 70/30 mix 0.787.

Injury value. The cached Dec 8 report has 93 entries and none has a player id, so `injury_cost` matched nobody
(`injury_check.py`). Matching by name finds 53. On 2025-26, using regulars who actually sat (5+ games for the team before
the date, played within its last 10 games) and the card's formula without the 0.22, the residual of the walk-forward
forecast rises 0.232 points per unit of missing value (standard error 0.031). The shipped 0.22 is inside one standard
error. Adding the term to the forecasts cut margin RMSE from 14.65 to 14.31 and Brier from 0.2048 to 0.2000 on 1,128 games
(paired difference in squared error -9.9, interval -14.8 to -5.2). This uses absences known after the fact, so it is an
upper bound on what a pregame report delivers.

Back-to-backs. On 6,770 held-out games the forecast residual is -2.77 points (se 0.47) with the home team on the second
night and +2.68 (se 0.43) with the away team (`hist_ratings.py`). The card uses 1.5.

## Sanity checks
The card's numbers reproduce exactly: our walk-forward run gives Spurs 57.0% (113-111) and Celtics 53.3% (112-111) for
Dec 8, as printed. Chances for the two teams add to 1. The projected score always has a winner. On an opening night
`ratings` has no games, pace is undefined and the card cannot be built (`hca_path.py` shows the same for model 13).

## Errors found in this review
- Injury cost always zero (findings 3): `nba/predict.py` matches on an empty id field. The published Dec 8 footer said
  injuries were priced. With names matched, Dec 8 would have read Spurs 67% (Memphis -3.7 points) and Celtics 56%
  (`injury_card_dec8.py`). Suspended players count as available. Partly fixed Dec 9: the footer and the model line
  mention injuries only when at least one reported player was actually priced (the Dec 8 card re-rendered without the
  injury sentence; its chances are unchanged at 57% and 53%), and `parse_injuries` now reads the id from the athlete's
  id, uid or player link. Matching by name, which changes win chances, and counting suspensions are held for Eric.
- Back-to-backs mostly missing (findings 9): the card read `games_<yesterday>.csv`, which exists for 2 of the season's 48
  game days. Fixed Dec 9: `prepare()` takes the teams from the previous Eastern day's finals in `games.csv`; applied to
  every game this season it flags all 92 games with a team on the second night, against 92 from the game table
  (`audit_checks.py`). It prints a note when that day has no finals loaded. Changes chances on back-to-back nights.
- Back-to-back penalty 1.5 against a measured 2.7 (findings 8). Held for Eric (method change).
- Shot-quality share not supported (findings 10); its claimed gain used shot tables with later games. Held for Eric.
- Probit sd 13.5 too wide (findings 6). Held for Eric.
- The card read `xmargin.csv` before `stat_tables` added last night's games, so those games entered the rating with the
  real margin only. Cosmetic. Fixed Dec 9: `prepare()` refreshes the cache first.
- Opening night: `predict.predict` raised a KeyError for a team with no game yet, and the league pace was undefined.
  Fixed Dec 9 (league averages from last season, a team without games at the average); checked for October 20 and 21,
  every game returns a chance and a score.
- Home court nearly unpenalized early in the season (see model 13). Held for Eric.
- `win_probs` in `nba/tonight.py` was never called and hid failures behind a broad `except`. Removed Dec 9.

## Limitations
No minutes or lineup projection: a player listed questionable counts half whatever his status turns out to be. Player
value is box-score only and ignores defense. The score projection's offense and defense ratings are not opponent
adjusted. The card cannot price late scratches after the image is rendered.

## Improvements tested and proposed
1. Match the injury report by team and name, count suspensions as out, and print the injury footer only when someone was
   priced. Measured gain above (upper bound -0.0048 Brier). About an hour.
2. Replace `ratings` with the shared rating recommended in the model 13 paper (real margin, preseason prior, back-to-back
   2.5, sd 11.5). Held-out Brier 0.2136 against 0.2166 for this structure.
3. Derive back-to-backs from the finals already in `M.GAMES` (diff in the findings, item 9).
4. Set `W_SHOT = 0`.
5. Not tested: travel distance and time zones, rest beyond one day, and lineup-based (on/off) injury values from the
   play-by-play stints already built in `models.stints`.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/predict.py                      # production walk-forward check
python nba/review/ratings_compare.py
python nba/review/xfg_check.py             # about 6 minutes
python nba/review/injury_check.py
python nba/review/injury_card_dec8.py
python nba/review/hist_ratings.py
python nba/review/shared_rating.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): back-to-back source, injury footer and id parsing, cache order, opening night and dead code fixed.
  Validation tables unchanged: the review's walk-forward test already read back-to-backs from the game table, as the
  card now does, and applied no injuries.
