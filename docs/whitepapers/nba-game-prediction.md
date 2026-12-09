# Game prediction: the tonight card's modeled winner and projected score

Model 14 in the registry. Code: `nba/predict.py` (`ratings`, `profile`, `player_values`, `name_key`, `status_share`,
`injury_cost`, `predict`, `pregame`), called from `nba/tonight.py` `prepare()`; the recap calls `predict.pregame` for
its header. Review: December 9, 2026. Review scripts: `nba/review/upgrades_check.py`, `injury_check.py`,
`injury_card_dec8.py`, `xfg_check.py`, `ratings_compare.py`, `audit_checks.py`.

## Summary
The tonight card prints "Modeled winner: San Antonio 64% · projected 114-110" for each game. Since December 9 the
chance comes from the shared team rating (model 13: fading preseason prior, real margin, home edge half fixed,
back-to-back 2.5 points, scale 11.5) minus each side's injury cost, and the projected score is built from pace,
offense and defense and then shifted so its margin equals the model margin. The recap calls the same function for the
same game and day, so the two print one number. Against the card as it was until December 8, the shared rating cut the
held-out Brier score from 0.2166 to 0.2136 (paired difference -0.0030, 95% interval -0.0041 to -0.0019, 4,923 games of
2022-23 to 2025-26). The injury cost now matches the report by team and name (the feed has no player ids) and counts
suspensions as out; priced from box-score absences on the same four seasons it cut Brier from 0.2136 to 0.2105
(-0.0031, interval -0.0050 to -0.0011). On this season's 290 games neither change can be told apart from the old card.

## What it feeds
- Tonight card: "Modeled winner: X N% · projected A-B" on every game, the injury notes ("without ... (out, -1.9)"),
  the footer's model description (injuries are named there only when a player was priced).
- Recap header chance and the start of its swing chart (through `predict.pregame`, which reads the injury report cached
  when the card rendered and never fetches a later one), the rarity table's pregame margins (model 20).
- Game of the Night closeness (model 21) through `pred["margin"]`.

## Data
2026-27 finals from `nba/data/`, ESPN's public injury report saved as `nba/data/injuries_<date>.json`, and player box
scores (games before the date) for player values. For validation, 2017-18 to 2025-26 games and 2022-23 to 2025-26 player
box scores from the sportsdataverse-data GitHub releases (player boxes from the CSV assets since Dec 9).

## The model
Rating and margin before injuries: model 13,
$\mu_0 = (\hat r_h - \hat r_a + \eta^*)\,\bar P/100 + 2.5\,(b_a - b_h)$, with $b$ = 1 for a team that has a final on the
previous Eastern day (`models.back_to_back`, the same test for the card and the recap).

Injury cost for team $t$:

$$C_t = \min\Big(6,\ \sum_{i \in \text{reported}(t),\ c_i \ge 0.5} c_i\Big), \qquad c_i = 0.22\,\max(0, \overline{GS}_i - 5)\,\min(1, \overline{MIN}_i/32)\,s_i,$$

where $\overline{GS}_i$ is the player's average Hollinger Game Score and $\overline{MIN}_i$ his minutes over his games
before the date (5 or more games, else he is skipped), and $s_i$ = 1 for "out" or a suspension, 0.5 for questionable,
doubtful or day-to-day, 0 otherwise (`status_share`). A report entry is matched to a player by ESPN id when the feed has
one (the athlete's id, uid or player link, `athlete_id`), else by team and name with accents, punctuation, case and
Jr./Sr./II/III/IV dropped (`name_key`). A player is matched only to the team that reports him, so a player traded before
he played for his new team is not priced (his absence is already in the new team's rating).

Margin and chance: $\mu = \mu_0 + C_a - C_h$ and $\Pr(\text{home wins}) = \Phi(\mu/11.5)$ (`models.win_prob`).

Score: possessions $\hat N = \bar P + 0.5\,[(P_h - \bar P) + (P_a - \bar P)]$, points per 100 for each side
$o_h = \bar O + 0.3\,[(O_h - \bar O) + (D_a - \bar O)]$ (and the mirror for the away side), total
$T = \hat N (o_h + o_a)/100$, then home $= (T + \mu)/2$ and away $= (T - \mu)/2$, rounded, with the modeled winner given
the extra point on a tie. The projected margin therefore equals $\mu$ up to rounding and always names the same winner
as the chance. On opening night, league pace and offense fall back to last season's 102.5 possessions and 112.8 points
per 100, and a team that has not played sits at the league average for the score.

### Why these choices
The rating and the normal link are justified in the model 13 paper. The injury cost uses Hollinger's Game Score as a
cheap box-score value over a replacement level of 5 per game; INJ_K = 0.22 predates the review and the held-out fit below
(0.211, se 0.017) agrees with it, so it was kept. Values come from games before the date so that re-rendering an old
card does not use later box scores. Shrinking pace and efficiency toward the league for the score follows the usual
regression of small-sample team stats toward the mean.

## Assumptions
As in model 13, plus: a missing player's value is his box-score value so far this season, the same for every opponent;
the replacement level is the same on every team; a questionable player misses half the time; offense and defense add
linearly for the score.

## Validation
Walk-forward: before every game date everything is refitted from games strictly before it. Intervals are 95% paired
bootstrap intervals of the per-game difference (new minus old).

Rating. The card's rating is model 13's; its tables are in that paper. Against the card as it was until December 8
(70/30 shot-quality target this season and the real margin where no shot data exist, back-to-back 1.5, scale 13.5),
without injuries (`upgrades_check.py`):

| Games | Card before | Shared rating | Brier difference | Log loss difference |
|---|---|---|---|---|
| Held out, 2022-23 to 2025-26 (4,923) | 0.2166 | 0.2136 | -0.0030 (-0.0041 to -0.0019) | -0.0073 (-0.0100 to -0.0046) |
| This season from Oct 27 (290) | 0.2211 | 0.2190 | -0.0021 (-0.0104 to 0.0069) | -0.0044 (-0.0253 to 0.0193) |
| This season from Nov 10 (188) | 0.2246 | 0.2288 | +0.0042 (-0.0059 to 0.0139) | +0.0102 (-0.0162 to 0.0382) |

Calibration of the card before, held out: games it called 10-20% were won 5.7% of the time (35 games), 20-30% won 16.6%
(199), 70-80% won 78.2% (652): its chances were too close to 50%. The shared rating's table is in the model 13 paper.

Injuries. There is no archive of injury reports, so the test prices absences from box scores: a regular (5 or more games
for the team before the date, played for it within its last 10 games) who does not play counts as "out", valued with
the production formula (0.22, the 0.5-point floor and the 6-point cap) from his games before the date. These absences
are known after the fact, so this is an upper bound on what a pregame report delivers. On top of the shared rating:

| Games | Without | With injuries | Brier difference | Log loss difference | Margin RMSE |
|---|---|---|---|---|---|
| Held out, 2022-23 to 2025-26 (4,923; 3,902 with an absence) | 0.2136 | 0.2105 | -0.0031 (-0.0050 to -0.0011) | -0.0073 (-0.0116 to -0.0027) | 13.96 to 13.76 |
| This season (290; 187 with an absence) | 0.2190 | 0.2200 | +0.0010 (-0.0058 to 0.0075) | +0.0024 (-0.0141 to 0.0182) | 14.04 to 13.90 |

By held-out season the Brier difference is -0.0007, -0.0021, -0.0065 and -0.0032 (2022-23 to 2025-26). Regressing the
forecast residual on the away-minus-home missing value gives 0.211 points per unit (se 0.017) held out and 0.218 (se
0.091) this season, against the 0.22 used. Squared margin error falls by 5.5 per game held out (interval 3.6 to 7.4).

Matching. The Dec 8 report has 93 entries, none with an id; 52 match a player with 5 or more games by team and name, and
the others are players with fewer than 5 games this season, mostly long-term absences already reflected in the team's
rating (`injury_check.py`). The report's one suspension (Washington's Felix Okpara) is now priced as out but falls under
the 5-game threshold.

The production check (`python nba/predict.py`, 254 games from the 13th game day, no injuries): margin RMSE 13.80, winner
right 63.8%, log loss 0.625, projected total off by 14.75 points on average against 15.12 for the league-average total.

Shot-quality share of the target (the reason the shared rating uses the real margin). With shot tables built only from
earlier games (`xfg_check.py`), next-day forecasts from day 14:

| Share | 2025-26 margin RMSE (1,128 games) | 2025-26 Brier at sd 13.5 | This season margin RMSE (235 games) |
|---|---|---|---|
| 0 | 14.68 | 0.2049 | 14.11 |
| 0.15 | 14.72 | 0.2059 | 14.05 |
| 0.30 (used until Dec 9) | 14.79 | 0.2074 | 14.03 |
| 0.50 | 14.92 | 0.2105 | 14.04 |
| 1.00 | 15.47 | 0.2239 | 14.33 |

On 2025-26 the 30% share is worse than none by 3.1 squared points per game (interval 1.0 to 5.3).

## Sanity checks
For every game of this season the card's chance (as `tonight.prepare` builds it) and the recap's (`predict.pregame`)
are identical, and the simulation's per-game chance equals the card's before injuries (largest difference 0 over 342
games, `upgrades_check.py`). Chances for the two teams add to 1. The projected score always has a winner, and it is the
modeled winner. The Dec 8 card as published (Spurs 57.0%, Celtics 53.3%) is reproduced exactly by the parametric copy
of the old card (`injury_card_dec8.py`); the same card now reads Spurs 63.8% (Memphis -3.7 points: Cameron Boozer out
1.9, Ty Jerome and Cedric Coward day-to-day 1.0 and 0.8) and Celtics 57.2% (Atlanta -1.0, CJ McCollum out). Re-rendered
on Dec 9 without posting, the card shows those numbers, the injury notes and the injury footer.

## Errors found in the review and their status
- Injury cost always zero because the feed has no ids (findings 3). Fixed Dec 9: matching by team and name; suspensions
  count as out; the footer sentence appears only when a player was priced; player values come from games before the date.
- Back-to-backs mostly missing (findings 9). Fixed Dec 9, now through `models.back_to_back`.
- Back-to-back 1.5 against a measured 2.7 (findings 8), shot-quality share not supported (findings 10), scale 13.5 too
  wide (findings 6), card and recap disagreeing (findings 5). Fixed Dec 9 by the shared rating.
- Opening night KeyError and NaN pace, cache order, unused `win_probs`. Fixed Dec 9 (version 1.1).

## Limitations
No minutes or lineup projection: a player listed questionable counts half whatever his status turns out to be. Player
value is box-score only and ignores defense. The score projection's offense and defense ratings are not opponent
adjusted. The card cannot price late scratches after the image is rendered.

## Improvements not yet tested
Travel distance and time zones, rest beyond one day, lineup-based (on/off) injury values from the play-by-play stints
already built in `models.stints`, and minutes projections for questionable players.

## How to reproduce
```
python -I nba/review/fetch_history.py
python -I nba/review/fetch_history.py --player-box-only
python nba/predict.py                      # production walk-forward check
python nba/review/upgrades_check.py        # rating and injury acceptance tests, same-game check
python nba/review/injury_check.py
python nba/review/injury_card_dec8.py
python nba/review/xfg_check.py             # about 6 minutes
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): back-to-back source, injury footer and id parsing, cache order, opening night and dead code fixed.
  Validation tables unchanged: the review's walk-forward test already read back-to-backs from the game table, as the
  card now does, and applied no injuries.
- 2.0 (Dec 9, 2026): the card's own rating replaced by the shared rating (model 13); injuries matched by team and name,
  suspensions out, player values as of the date; `predict.pregame` added so the recap prints the card's number. Approved
  by Eric on the condition that each change beat the old card on held-out games; both did (tables above).
