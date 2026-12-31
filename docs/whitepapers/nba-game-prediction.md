# Game prediction: the tonight card's modeled winner and projected score

Model 14 in the registry. Code: `nba/predict.py` (`ratings`, `profile`, `predict`, `pregame`; the Dec 9 cost
`player_values`, `status_share`, `injury_cost` is kept for `models.AVAILABILITY = False`), `nba/availability.py` and
`nba/players.py` (version 3), called from `nba/tonight.py` `prepare()`; the recap calls `predict.pregame` for its
header; `nba/one_number.py` checks each morning that the season sim and the card print the same chance. Reviews: December 9, 2026; December 12, 2026 (injuries and availability,
`docs/whitepapers/review/nba-injuries.md`). Review scripts: `nba/review/upgrades_check.py`, `injury_check.py`,
`injury_card_dec8.py`, `xfg_check.py`, `ratings_compare.py`, `audit_checks.py`, and for version 3 `inj_rapm.py`,
`inj_games.py`, `inj_eval.py`, `inj_streaks.py`, `inj_report_check.py`, `inj_sim_check.py`, and after the Model
Reviewer's Dec 12 block `inj_retest.py`, `inj_retest_report.py`, `inj_prod_check.py`, `nba/test_availability.py`.

## Summary
**Version 3 (Dec 12, 2026, revised the same day after the Model Reviewer's block; waits for Eric's OK before it
posts).** The team rating becomes a full-strength rating (each past game corrected for the players a team was
missing), and tonight's absences are charged once, valued by each player's Game Score per 48 minutes, with the absent
player's minutes handed down the depth chart. On 5,278 test games (2022-23 to Dec 10, 2026) it beats the version 2
card by -0.0056 [-0.0084, -0.0029] in log loss averaged over ten simulated morning reports (each draw alone excludes a
loss), -0.0038 [-0.0071, -0.0006] with no report at all, and -0.0077 [-0.0114, -0.0041] with who actually sat.
2024-25 is worse, and this season the shipped simplifications (Game Score value, minutes-this-season roster) are
worse than the first pass with its multipliers refit the same way (+0.0035 [+0.0010, +0.0060], 355 games; level over
all test seasons). The Model Reviewer's re-review passed it with four conditions, all met (review, "Response to the re-review").
The version 2 description follows the version 3 sections.

**Version 2.** The tonight card prints "Modeled winner: San Antonio 64% · projected 114-110" for each game. Since December 9 the
chance comes from the shared team rating (model 13: fading preseason prior, real margin, home edge half fixed,
back-to-back 2.5 points, scale 11.5) minus each side's injury cost, and the projected score is built from pace,
offense and defense and then shifted so its margin equals the model margin. The recap calls the same function for the
same game and day, so the two print one number. Against the card as it was until December 8, the shared rating cut the
held-out Brier score from 0.2166 to 0.2136 (paired difference -0.0030, 95% interval -0.0041 to -0.0019, 4,923 games of
2022-23 to 2025-26). The injury cost now matches the report by team and name (the feed has no player ids) and counts
suspensions as out; priced from box-score absences on the same four seasons it cut Brier from 0.2136 to 0.2105
(-0.0031, interval -0.0050 to -0.0011). On this season's 290 games neither change can be told apart from the old card.

## What it feeds
- Tonight card: "Modeled winner: X N% · projected A-B" on every game, the injury notes ("without ... (out, -2)"),
  the footer's model description (injuries are named there only when a player was priced).
- Recap header chance and the start of its swing chart (through `predict.pregame`, which reads the injury report cached
  when the card rendered and never fetches a later one), the rarity table's pregame margins (model 20).
- Game of the Night closeness (model 21) through `pred["margin"]`.

## Data
2026-27 finals from `nba/data/`, ESPN's public injury report saved as `nba/data/injuries_<date>.json`, and player box
scores (games before the date) for player values. For validation, 2017-18 to 2025-26 games and 2022-23 to 2025-26 player
box scores from the sportsdataverse-data GitHub releases (player boxes from the CSV assets since Dec 9).

## The model, version 3 (availability)
Full detail and every table: `docs/whitepapers/review/nba-injuries.md` (the response section supersedes the first pass).

Player value, points per 48 minutes on the floor: $v_i = 0.393\,\mathrm{GS48}_i$, Game Score per 48 minutes with 300
minutes of shrinkage, this season plus earlier seasons at half weight per season back (`players.Chain`, values before a
date from earlier games only). The first pass blended this half and half with a ridge-regularized lineup plus-minus;
on production-like inputs the blend and Game Score alone tie on unseen games (+0.0001 [-0.0006, +0.0009]), so the
simpler value ships (`availability.W_RAPM = 0`).

Roster: every player with minutes this season, on the team of his latest box-score row, or on his new team as soon as ESPN's rosters or injury report list him there (nba/rosters.py, from Dec 30 2026). Typical minutes: an
exponentially weighted average of his rows (half-life 10, a DNP counts 0). Strength with availability $a$:
$S(a) = \sum_i m_i(a)\,v_i/48$, where the missing minutes go down the depth chart (42 at most each, the rest to a bench
value). Gap $D = S(a) - S(\mathbf 1)$.

Rating: model 13's ridge on $\text{net}_g - 0.95\,(z_{g,h} - z_{g,a})\times 100/\text{poss}_g$, with $z_{g,t}$ the gap
of the players team $t$ had in game $g$ (`availability.past_adjustment`, `models.AVAILABILITY`).

Tonight: chance each rostered player sits is 1 for ESPN "Out" or a suspension (0.86 for an open-ended Out after
missing his team's last 5+ games: 31 of 36 Out-after-5+ listings sat on the Dec 8 and Dec 10 reports; an Out whose
comment gives a return date still ahead, or season-ending news, counts 1 until the date, re-review C2: 11 of 11 such
listings sat, the open-ended ones 20 of 25), 0.45 for "Day-To-Day" (or the streak chance if higher),
$q(k)$ for an unlisted player who missed his team's last $k$ games (0.54, 0.69, 0.76, 0.83 for 4-5, 0.89 for 6-10,
0.946 for 11-20, 0.966 for 21+), else 0. Margin $\mu = \mu_0 + 0.7\,\mathrm{clip}(D_h - D_a, \pm 12)$, chance
$\Phi(\mu/11.5)$. The cap has never bound (largest gap this season 7.9). The card names each player whose own absence is
worth 0.5 points or more after the 0.7, in whole points.

0.95 and 0.7 were fitted on 2017-18 to 2021-22 with the log loss averaged over ten simulated morning reports (the first
pass's 1.3 and 0.9 used who actually played, which production never knows). 0.393 and $q(k)$ come from the same
seasons; 0.45, 0.86 and the report simulation from the Dec 8 and Dec 10 2026 reports. The score projection below is
unchanged.

## The model, version 2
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

## Validation, version 3
Walk-forward, test seasons 2022-23 to 2025-26 and this season to Dec 10; log loss new minus version 2, both fed the
same ten simulated morning reports (averaged per game):

| | 2022-23 | 2023-24 | 2024-25 | 2025-26 | 2026-27 | All (5,278) |
|---|---|---|---|---|---|---|
| Ten simulated reports | -0.0079 | -0.0096 | +0.0027 | -0.0075 | -0.0057 | -0.0056 [-0.0084, -0.0029] |
| Streaks only | -0.0093 | -0.0071 | +0.0031 | -0.0020 | -0.0039 | -0.0038 [-0.0071, -0.0006] |
| Who sat (upper bound) | -0.0120 | -0.0134 | -0.0012 | -0.0031 | -0.0116 | -0.0077 [-0.0114, -0.0041] |

The first row includes the re-review's C2 rule (dated Out counts 1; the simulated report draws whether an Out listing
after 5+ missed games is dated from the Dec 8 and Dec 10 reports): against the same model without it, 0.0000 [-0.0001,
+0.0001]. Brier -0.0023 [-0.0035, -0.0011]; margin RMSE 13.85 against 13.92. Baselines (all test): coin 0.6931, home team
0.6878, plain rating 0.6165, version 2 0.6157, version 3 0.6101; ESPN's closing spread 0.5894 (2022-23 to 2025-26), so
the model is 0.019 behind it. Calibration by season: slope 0.87, 1.07, 1.04, 1.06, 0.93; intercept +0.03, -0.15,
-0.11, -0.05, -0.22. Item 2 as Eric amended it on Dec 12 (slope interval contains 1, intercept interval contains 0,
no 100+ game bin off by more than 5 points) passes 3 of 5 seasons: 2022-23, 2025-26 and 2026-27; 2023-24 fails on the
intercept (-0.145 [-0.275, -0.014]) and 2024-25 on a bin (-6.6 points, 118 games). Version 2 passes 1 of 5 (2026-27).
Per draw, 2025-26 passes in 6 of 10 and 2022-23 in 7 of 10. The intercepts beyond +-0.10 (-0.15, -0.11, -0.22) come
from the shared rating's home edge, a separate fix. The market moves 0.95 points of spread per
point of the availability term. This season in production form (`python nba/predict.py`, 267 games): log loss 0.6281
against 0.6328, winner 64.4% against 63.3%.

## Validation, version 2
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
Version 3: `predict.pregame` equals the review's walk-forward margin on all 340 games of this season with no saved
report (largest difference 1.1e-9 points); on all 355 games the card and the recap agree exactly and the season sim's
chance equals the card's (1.1e-16) when both read the same report; the rating equals the review's parametric copy
(3.6e-15). In production the sim used to run before the day's report was fetched (Model Reviewer, Dec 12); nba-daily
now fetches the report first and `nba/one_number.py` compares the sim and the card every morning. A slate game
missing from the schedule is a warning; a real difference triggers one re-run of the projection, and a second failure
(or a crash of the check) holds only the tonight card in `graphics/nba/held/` while the standings and the day's data
commit; the job then ends red. Tested by running the workflow step verbatim on a fresh copy
(`nba/review/workflow_replay.py`): ESPN up, ESPN down all day, ESPN late, a game missing from the schedule (with and
without ESPN), a mismatch that survives the re-run and a crash of the check, each as expected. Rendered Dec 12 to a
scratch file, not posted: notes read "Portland without Jrue Holiday (out, -2), Damian Lillard (out, -1)".

Version 2: for every game of this season the card's chance (as `tonight.prepare` builds it) and the recap's (`predict.pregame`)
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
Version 3 (detail in the review's response section): the production-like test rests on a report simulated from two
days of real reports (a forward test logs both versions from Dec 13); 2024-25 is worse because the full-strength
correction credits teams for players they sit on purpose; calibration fails item 2 as written in three test seasons
(one with a noise-aware intercept test), as version 2 does; each input's swing exceeds 10 points (the market moves with
it one for one); the morning report goes stale (an open-ended Out after 5+ missed games counts 0.86); return dates are
read from free text, anchored to the first saved report that carries them (the ledger starts Dec 8, so older news is
anchored no earlier than Dec 8; ESPN's entry date is saved when present but no saved report has one, so the feed is
unverified); on a day ESPN's report cannot be reached the card, recap and sim use missed-game streaks only (up to 1.4
win points on the Dec 12 slate; a star ruled out that day with no missed games is not counted; the only signal is a
warning in the Actions log); this season the shipped Game Score value and roster rule are worse than the refit first
pass (+0.0035 [+0.0010, +0.0060], 355 games) though level over all test seasons; 11% of team-nights rate a team above full
strength; players hurt since opening night join the roster only when they first get minutes.

Version 2: no minutes or lineup projection: a player listed questionable counts half whatever his status turns out to be. Player
value is box-score only and ignores defense. The score projection's offense and defense ratings are not opponent
adjusted. The card cannot price late scratches after the image is rendered.

## Improvements not yet tested
Travel distance and time zones, rest beyond one day; a historical injury report archive (the NBA's official daily
report, pending a Rights and Compliance review) to replace the simulated report; a correction for deliberate absences
(tanking, stars rested for weeks); a 4 PM report re-fetch and card re-render; the plus-minus blend back in the value
(scored again at the Jan 2 run, pre-registered).

## How to reproduce
```
python -I nba/review/fetch_history.py
python -I nba/review/fetch_history.py --player-box-only
python nba/predict.py                      # production walk-forward check
python nba/review/upgrades_check.py        # rating and injury acceptance tests, same-game check
python nba/review/injury_check.py
python nba/review/injury_card_dec8.py
python nba/review/xfg_check.py             # about 6 minutes
# version 3: see docs/whitepapers/review/nba-injuries.md, "How to reproduce"
python nba/review/inj_games.py 2018 2019 2020 2021 2022 2023 2024 2025 2026 2027
python nba/review/inj_eval.py
# version 3 as revised Dec 12 (ten simulated reports; INJ_* settings in the review's "How to reproduce")
python nba/review/inj_retest_report.py _v2s 0.0
INJ_DATED=1 ... INJ_SUFFIX=_v2sd python nba/review/inj_games.py ...   # re-review C2 tables
python nba/review/inj_retest_report.py _v2sd 0.0
python nba/review/inj_prod_check.py && python nba/test_availability.py
python nba/review/workflow_replay.py      # nba-daily's render step, seven scenarios
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): back-to-back source, injury footer and id parsing, cache order, opening night and dead code fixed.
  Validation tables unchanged: the review's walk-forward test already read back-to-backs from the game table, as the
  card now does, and applied no injuries.
- 2.0 (Dec 9, 2026): the card's own rating replaced by the shared rating (model 13); injuries matched by team and name,
  suspensions out, player values as of the date; `predict.pregame` added so the recap prints the card's number. Approved
  by Eric on the condition that each change beat the old card on held-out games; both did (tables above).
- 3.0 (Dec 12, 2026, proposed; waits for Eric): availability layer (full-strength rating, report and streak chances,
  minutes down the depth chart). First pass (plus-minus blend, K 1.3 and 0.9) blocked by the Model Reviewer; revised
  the same day: Game Score value, K_R 0.95 and K_T 0.7 fitted on simulated reports, Out 0.86 after 5+ missed games,
  roster by this season's minutes, report fetched before the season sim, whole points in the notes. The Dec 9 cost
  stays as the `models.AVAILABILITY = False` path. Re-review (PASS WITH CONDITIONS) conditions met the same day: a
  schedule gap or a twice-failed one-number check holds only the tonight card (C1); Out with a return date ahead counts
  1 until the date (C2); calibration graded under Eric's amended item 2, this season's cost of the simplifications,
  ESPN-down behaviour and the Cup final correction documented (C3); the recap facts carry the pregame margin in whole
  points (C4).
