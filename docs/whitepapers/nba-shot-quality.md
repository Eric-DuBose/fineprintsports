# Shot quality: xFG, expected points and the Fine Print Margin

Model 17 in the registry. Code: `nba/models.py` (`shots`, `xfg_table`, `expected_points`, `season_luck`,
`fine_print_margin`, `ft_pct_season`), the cache `nba/data/xmargin.csv` (written by `nba/tonight.py` `xmargins`).
Review: December 9, 2026. Review scripts: `nba/review/xfg_check.py`, `distance_check.py`, `audit_checks.py`.

## Summary
Every field-goal try gets an expected make rate (xFG) from its distance band and shot type, and every free-throw attempt
the shooter's own shrunk percentage. Summed, these give each team's expected points from the shots it took; the gap
between the two teams is the Fine Print Margin, the recap's "deserved to win" number. Out of sample the xFG table is
well calibrated in every zone and clearly better than distance bands alone (log loss 0.6416 against 0.6526 on 210,790
shots of 2025-26), and season totals reconcile with real points to within 0.1%. The shot-quality margin is a weaker
predictor of future results than the real margin, so it does not belong in the rating target at 30% (model 14). The
recap's Fine Print Margin chip prints the wrong sign in 132 of 342 games, and the facts file hands the story writer a
different quantity under the same name.

## What it feeds
- Recap "Deserved to win?" block: verdict ("On the shots they took, Hawks by 10"), xFG%, FG%, shots and free-throw
  plus/minus, xPTS, the shot-making swing strip and its "flipped X% of results" note, and the Fine Print Margin chip.
- Tonight card "Shot quality" row (YTD, rank, last 10) through `xmargin.csv`.
- Until Dec 9, 2026: the 30% shot-quality share of the rating target in `predict.py` and `season_sim.py`. Since the
  shared rating (model 13 version 2.0) the rating uses the real margin only, and xFG feeds no pregame number.

## Data
ESPN play-by-play: shot type and text ("Jayson Tatum makes 25-foot three point step back"), points attempted, made or
missed, court coordinates; player box scores for free throws. For out-of-sample checks, 2025-26 play-by-play and player
box scores from the sportsdataverse-data GitHub releases.

## The model
Distance $d$ comes from the play text when it states one; otherwise from coordinates, $d = \sqrt{(x - 25)^2 + y^2}$
(27.2% of this season's 60,276 tries have no distance in the text; where both exist they agree to 0.64 feet on average,
`distance_check.py`). Each try falls in a band $b$: 0-3, 4-9, 10-15 feet, 16 feet to the arc, corner three ($y < 9$),
above-the-break three under 27 feet, deep three under 35, heave. Its family $f$ is the first match in the text among
dunk, tip, layup, hook, floater, step-back, fadeaway, pull-up and jumper. With $m_{bf}$ makes in $n_{bf}$ tries this
season and band rate $\bar p_b$,

$$\mathrm{xFG}_{bf} = \frac{m_{bf} + 40\,\bar p_b}{n_{bf} + 40}.$$

Free throws: player $i$'s expected rate is $(FTM_i + 20\,\overline{FT\%})/(FTA_i + 20)$. Team expected points in a game:

$$\mathrm{xPTS} = \sum_{\text{tries}} \mathrm{xFG}\cdot\text{points attempted} + \sum_{\text{players}} FTA_i \cdot \widehat{FT\%}_i ,$$

and the Fine Print Margin is $\mathrm{xPTS}_{\text{winner}} - \mathrm{xPTS}_{\text{loser}}$. The shot-making swing is the real
margin minus that.

### Why these choices
Band-and-type tables are the simplest expected-make model that captures what matters most, distance and whether the shot
is at the rim. Shrinking each cell toward its band (40 tries of prior) and each shooter's free-throw rate toward the league
(20 attempts) is empirical-Bayes shrinkage in the sense of Efron and Morris (1975): small cells borrow strength from the
larger group. Free throws use the shooter's own rate because free-throw shooting is a stable individual skill and has no
defender.

## Assumptions
Make probability depends on band and family only: no defender distance, shooter, game state or fatigue. A shot's family
is read correctly from ESPN's text. Every try in a band is worth the points attempted.

## Validation
Walk-forward: tries on date $D$ are priced with a table built from tries before $D$ (from the 8th day of each season on).

| Model | 2025-26 log loss (210,790 tries) | Brier | 2026-27 log loss (50,928) | Brier |
|---|---|---|---|---|
| House xFG (band x family) | 0.6416 | 0.2262 | 0.6423 | 0.2264 |
| House plus shooter adjustment, 300 tries of prior | 0.6406 | 0.2257 | 0.6419 | 0.2261 |
| House plus shooter adjustment, 100 tries | 0.6407 | 0.2257 | 0.6422 | 0.2262 |
| Distance band only | 0.6526 | 0.2304 | 0.6528 | 0.2304 |
| Two-pointer or three only | 0.6725 | 0.2398 | 0.6719 | 0.2395 |
| League rate | 0.6912 | 0.2490 | 0.6897 | 0.2483 |

By zone, 2025-26 (house xFG, walk-forward):

| Zone | Tries | Predicted | Made | Log loss | Band-only log loss |
|---|---|---|---|---|---|
| 0-3 ft | 56,624 | 0.681 | 0.682 | 0.5891 | 0.6256 |
| 4-9 ft | 35,203 | 0.442 | 0.446 | 0.6829 | 0.6875 |
| 10-15 ft | 20,351 | 0.443 | 0.440 | 0.6851 | 0.6860 |
| 16 ft to arc | 10,475 | 0.399 | 0.401 | 0.6735 | 0.6734 |
| Corner three | 22,290 | 0.383 | 0.388 | 0.6676 | 0.6678 |
| Above-break three | 48,798 | 0.358 | 0.358 | 0.6519 | 0.6521 |
| Deep three | 15,865 | 0.330 | 0.327 | 0.6315 | 0.6321 |
| Heave | 1,184 | 0.025 | 0.036 | 0.1214 | 0.1574 |

This season the same table: 0-3 feet predicted 0.679, made 0.671 (13,490 tries); corner threes 0.361 against 0.370
(5,888); every other zone within 0.006. The shot type adds most at the rim, where dunks and contested layups differ most.

Calibration by predicted rate, 2025-26: 0.30-0.40 predicted 0.365, made 0.367 (98,330 tries); 0.40-0.50 0.443 against
0.442 (51,340); 0.60-0.70 0.638 against 0.643 (35,020); 0.70-1.00 0.897 against 0.900 (12,018).

Does shot quality predict future results? See the model 14 paper for the rating-target test. On all of 2025-26, a
30% share made next-day margin forecasts worse (RMSE 14.68 to 14.79). Split at mid-season, a team's first-half real
margin correlates 0.768 with its second-half real margin, its first-half shot-quality margin 0.698 (this season, 11 to 12
games a half: 0.507 and 0.511).

## Sanity checks
- Season totals reconcile (in-sample table): this season 64,264 points on tries against 64,324.4 expected, 12,756 free
  throws made against 12,815.0; 2025-26 239,156 against 239,210.6 and 45,225 against 45,359.0.
- No three is under 22 feet by its text and no two is 24 feet or more (`distance_check.py`).
- The cached margins in `xmargin.csv` differ from margins priced with the table as of each game's date by 0.58 points on
  average (largest 4.65), because each value was priced with whatever table existed when it was cached. Two games from
  December 8 were not yet cached on the review date; the next tonight render adds them.
- The recap's "shot-making flipped X% of results" equals the share of games won by the team with the worse
  shot-quality margin: 132 of 342 this season.

## Errors found in this review
- Fine Print Margin chip sign (findings 2): `nba/recap.py` printed the winner's signed margin next to the leading
  team's name. Wrong in 132 of 342 games; published on three recaps (Celtics-Hawks "-9.9 / Hawks", Pacers-Heat,
  Raptors-Hornets). Fixed Dec 9: the chip prints the leader's margin with a plus sign beside the leader's name
  (Celtics-Hawks now "+9.9 / Hawks", Pacers-Heat "+4.4 / Heat", Raptors-Hornets "+12.8 / Hornets"). Negative chip values:
  132 games before, 0 after.
- Two different "Fine Print Margins" (findings 11): `nba/recap.py` wrote `models.fine_print_margin` (threes at the league
  rate, free throws at the shooter's rate) into the facts file as `fpm`, while the graphic shows expected points from
  every shot. They differ by 7.8 points per game on average, up to 27.6. Fixed Dec 9: the facts file now carries
  `fine_print_margin: {team, points}`, the same team and number the chip shows (Celtics-Hawks: ATL, 9.9), and `fpm` is
  gone. The 3-point and free-throw luck fields (`luck3`, `luckft`) stay, under their own names.
- Shot-quality share in the rating target not supported (findings 10). Fixed Dec 9 with the shared rating: the share is
  now 0 and `W_SHOT` is gone.
- `nba/tonight.py` dropped any game whose pricing raised, without a message. Cosmetic. Fixed Dec 9: each skip is now
  printed with the game id, teams, date and error. No game was skipped this season. `prepare()` also refreshes the cache
  before the stat tables are built (since Dec 9 the cache no longer enters the rating).

## Limitations
No defender, shot-clock or shooter information, so a team that creates open looks and a team that takes contested shots
from the same spot get the same xFG. ESPN's shot types are recorded by scorers and vary between arenas. Within the season
the table includes the game it prices, which is fine for a descriptive recap number and would be leakage in a forecast.

## Improvements tested and proposed
- Shooter adjustment with 300 tries of prior: log loss 0.6416 to 0.6406 (2025-26). Small; about two hours of work.
- Start each season's table from last season's (cells shrunk toward last season's rates) so October numbers are stable.
  Not tested.
- Fix the chip sign and the facts field (both one line).

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/xfg_check.py        # about 6 minutes; writes xm_asof_2026.csv and xm_asof_2027.csv
python nba/review/distance_check.py
python nba/review/audit_checks.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): chip sign, facts field and silent skips fixed; the model and its validation are unchanged.
- 1.2 (Dec 9, 2026): xFG no longer enters any rating (shared rating, real margin only). The shooter adjustment tested in
  the review was not adopted, so xFG stays a pure shot-quality measure. The model and its validation are unchanged.
