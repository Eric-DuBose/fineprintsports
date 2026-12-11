# NHL pregame win chance v3: results note

**Decision (December 11, 2026):** Eric adopted the five-input model (`FEATS_ERIC`). It runs the tonight card and the
previews from the next run; see [../nhl-pregame-win-chance.md](../nhl-pregame-win-chance.md).

Statistician, December 11, 2026. Candidate model `nhl/game/pregame_v3.py`; every number below comes from
`OMP_NUM_THREADS=1 python nhl/review/pregame_v3_review.py` (about 2 minutes with `--skip-tune`, writes
`/tmp/nhl-review/pregame_v3.md`). Nothing that posts was changed. `pregame.py` (v2) still runs the tonight card.

## What was built

Each game's inputs come only from games on earlier dates; the model refits before every game date on all earlier
games back to 2021-22. xG is out of sample (`common.oos_shots`). Starters and lineups are taken as known (we publish
after the NHL confirms them), and part 4 of the review repeats the test with projections instead.

| Input | What it is |
|---|---|
| 5v5 xG rating (v2) | 5v5 xG share this season, shrunk toward last season's share |
| Starting goalie | starter's GSAx per unblocked shot, this season and the two before, shrunk with 1,500 shots |
| Special teams | net xG per game in power-play and penalty-kill play, shrunk with 20 games |
| Lineup vs usual | dressed skaters' value (individual xG + half of assists per game) minus the team's last-10 regulars; covers injuries, scratches and call-ups |
| Regulars missing | count of players who dressed in 8 of the last 10 and are out |
| Back-to-back, rest days, time zones, road trip length | from the schedule and rink time zones |
| Lineup talent level, finishing | tested as extras |

Development seasons 2022-23 to 2024-25 were used to pick the shrinkage settings. The grid was flat (no setting moved
log loss by more than 0.0005), so the choice adds little optimism. Test seasons are 2025-26 and 2026-27 (498 games).

## Forward steps (gain = new minus current log loss in thousandths, negative is better)

| Step | Input | 2026-27 log loss | 2026-27 gain [95%] | 2025-26 gain [95%] | Kept |
|---|---|---|---|---|---|
| 0 | 5v5 xG rating (v2) | 0.6579 | | | base |
| 1 | starting goalie | 0.6573 | -0.7 [-4.9, +3.7] | +1.4 [-1.0, +3.8] | no |
| 2 | special teams | 0.6558 | -2.1 [-8.4, +4.2] | +4.5 [+0.8, +8.2] | no |
| 3 | lineup vs usual | 0.6568 | -1.1 [-4.9, +2.9] | +0.8 [-2.6, +4.1] | no |
| 4 | regulars missing | 0.6581 | +0.2 [-2.5, +3.0] | -0.1 [-2.1, +2.0] | no |
| 5 | back-to-back | 0.6551 | -2.9 [-7.7, +2.2] | -1.2 [-5.5, +3.0] | no |
| 6 | rest days | 0.6575 | -0.4 [-5.2, +4.3] | -1.0 [-3.8, +1.8] | no |
| 7 | time zones | 0.6583 | +0.3 [-1.2, +1.9] | -0.2 [-1.2, +0.7] | no |
| 8 | road trip length | 0.6579 | +0.0 [-0.5, +0.6] | +0.1 [-0.3, +0.6] | no |
| 9 | lineup talent level | 0.6568 | -1.2 [-8.5, +6.1] | +2.3 [-3.1, +7.7] | no |
| 10 | finishing | 0.6591 | +1.2 [-0.9, +3.3] | +0.7 [-1.2, +2.8] | no |

Under the agreed rule, nothing passes, so the gated v3 is v2's single input. Two reasons. The gate cannot detect a
plausible single-input gain: on 498 games the interval is 4 to 9 thousandths wide, and no single input is worth that
much. And 2025-26 went against almost everything. Goalie, special teams and lineup inputs all predicted much less that
season (goalie correlation with the result -0.01 against 0.08 to 0.12 in every other season), with most of the loss in
January and March 2026, around the Olympic break.

## The five inputs Eric asked for, together

Eric's five: xG rating, starting goalie, special teams, lineup vs usual and back-to-back, with C = 0.01. Same games for
every model:

| Model | 2021-22 | 2022-23 | 2023-24 | 2024-25 | 2025-26 | 2026-27 | All |
|---|---|---|---|---|---|---|---|
| v2 as shipped | 0.6598 | 0.6571 | 0.6629 | 0.6707 | 0.6781 | 0.6574 | 0.6653 |
| v3, Eric's five | 0.6517 | 0.6535 | 0.6543 | 0.6603 | 0.6822 | 0.6513 | 0.6599 |
| points % | 0.6630 | 0.6758 | 0.6817 | 0.6798 | 0.6946 | 0.6868 | 0.6799 |
| home rate | 0.6921 | 0.6924 | 0.6901 | 0.6867 | 0.6928 | 0.6927 | 0.6909 |

Eric's five minus v2: all seasons -5.3 [-8.4, -2.0], development -7.6 [-11.5, -3.6], 2026-27 -6.1 [-15.5, +3.0],
2025-26 +4.1 [-2.5, +10.6]. It is better in 5 of 6 seasons, early in the season and later. Calibration by decile is
within 4 points everywhere. MoneyPuck reported about 0.658 for 2024-25, against 0.6603 for v3 and 0.6707 for v2 on that
season. This is not a paired comparison, because we have no game-level MoneyPuck numbers.

Production coefficients per unit of each home-minus-away gap (fit without a penalty): xG share +7.4, goalie +0.46 per
goal per game, special teams +0.92 per xG per game, lineup +0.33, back-to-back -0.33, home ice 0.529. A one-SD edge moves
an even game by 9.3 (xG), 1.7 (goalie), 3.7 (special teams), 2.5 (lineup) and 3.7 (back-to-back) points. Across fits
made before each of the last four seasons, the coefficients stay within these ranges: xG 7.0 to 7.7, goalie 0.46 to
0.53, special teams 0.87 to 1.21, lineup 0.29 to 0.39, back-to-back -0.33 to -0.37. No sign flips.

## Overfitting checks

- The inputs were set before testing (Eric's list), and shrinkage was chosen on the development seasons only.
- The per-season C chosen on the prior season moved between 0.002 and no penalty. A fixed C = 0.01 scores the same (0.6598 against 0.6599), so the shipped code uses it.
- Refitting every 7 game dates instead of nightly changes 2026-27 by +0.05 [-0.11, +0.22].
- Lineup talent level gained 4.9 on the development seasons and lost 2.3 on 2025-26. That pattern looks like overfitting, so it is out.
- With projected starters and lineups (the top starter of the last 10 is right in 56% of team-games), log loss rises by 0.4 [-1.4, +2.2] thousandths. That is still 5.1 better than v2.

## Not yet captured

- Defensive value of skaters. There are no shift data, so lineup value is offense only.
- Injuries are seen only through who dressed. No injured-reserve or practice reports.
- Travel distance (only time zones), altitude, and the opponent's schedule density beyond back-to-back.
- Goalie fatigue (starts in a row), backup quality on back-to-backs, and the EDGE data (current season only).
- Betting market prices. We have none to compare against or blend.

## Decision for Eric

The rule as written keeps v3 equal to v2. Eric's five meets his "always consider" requirement and is better overall
with a significant interval, but it did worse in 2025-26. Options:

1. Ship Eric's five, and add a weekly paired check against v2.
2. Keep v2, and re-gate when 2026-27 has about 1,000 games.

`pregame_v3.FEATS` holds the gated set and `pregame_v3.FEATS_ERIC` the five. Nothing is wired to a post.
