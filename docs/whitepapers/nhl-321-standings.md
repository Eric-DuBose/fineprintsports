# 3-2-1 standings

Model 9 in the registry. Code: `build.py` (`compute`, `seed_playoffs`, `apply_games`), `history.py`. Review: December 9, 2026.

## Summary
The NHL gives two points for any win and one for an overtime or shootout loss, so a game that reaches overtime puts
three points into the standings and a regulation game puts in two. The 3-2-1 table re-scores every game at a constant
three points: three for a regulation win, two for an overtime or shootout win, one for an overtime or shootout loss.
It is arithmetic, with no fitted parameters, so the review checks the inputs, the identities and the ordering rules.
Every check against official data passed except one: when two teams are level on points, games played and regulation
wins, `build.py` did not apply the NHL's next tiebreaker (regulation plus overtime wins, ROW) until December 9, 2026; it now
does, and total wins after it. In the season replay
that left the lower-ROW team ahead on 4 division-days in October, all before the daily graphic started.

## What it feeds
The daily standings graphic (official table, 3-2-1 table, the ★ flag where playoff position differs, the "climb" and
"slip" lists), `data/history/` (streaks, last 10, flips), the tonight card's records and ranks, and the scenario engine
(model 10).

## Data
Daily standings snapshots `data/standings_YYYY-MM-DD.csv` (since Dec 22 2026 replayed from the NHL feed and checked against the NHL standings; before that, Hockey-Reference), daily results
`data/games_YYYY-MM-DD.csv` and the season log `nhl/game/data/games_20262027.csv`. For this review we also used the NHL API's
own standings, saved by `nhl/game/live.py` with each recap (`nhl/game/data/target/*_standings.json`, ten snapshots on
December 7 and 8), and NHL play-by-play for every 2026-27 game.

## The model
For team $i$, with $RW_i$ regulation wins, $OTW_i$ and $SOW_i$ overtime and shootout wins, and $OTL_i$ and $SOL_i$
overtime and shootout losses:

$$P_i = 2\,(RW_i + OTW_i + SOW_i) + OTL_i + SOL_i \qquad \text{(official)}$$

$$P^{321}_i = 3\,RW_i + 2\,(OTW_i + SOW_i) + OTL_i + SOL_i = P_i + RW_i .$$

The second form is useful: the 3-2-1 total is the official total plus regulation wins, so two teams level on points and
regulation wins are also level under 3-2-1.

Ordering within a division (`build.py:90-91`):

- official: points, then fewer games played, then more regulation wins, then more ROW, then more total wins;
- 3-2-1: $P^{321}$, then fewer games played, then more regulation wins, then official points, then more
  ROW, then more total wins.

Playoff positions (`seed_playoffs`, `build.py:106-116`): the top three in each division, then the two best of the
remaining teams in each conference by the same key. A team whose in-or-out status differs between the two tables gets
the ★.

Why these choices: the points-then-games-played rule is the NHL's own in-season order (a team with fewer games played
has the higher points percentage), and regulation wins is the NHL's first tiebreaker. Reusing the same keys for the
3-2-1 table keeps the comparison about the scoring rule alone.

## Assumptions
- Shootout and overtime results are separated correctly in the source (`ot_w`, `so_w`, `ot_l`, `so_l`).
- Ties beyond total wins are rare enough to ignore: head-to-head points and goal differential are not applied (below).

## Validation
All counts below come from `python nhl/review/standings_review.py` (output in `/tmp/nhl-review/standings.md`).

| Check | Result |
|---|---|
| `history.py` replay of 495 games from opening night (output redirected to /tmp) | "Validated: all 32 teams match standings_2026-12-08.csv on every field" |
| Identities on 25 snapshots x 32 teams: $W = RW + OTW + SOW$, $OTL = OT_L + SO_L$, $P = 2W + OTL$, $GP = W + L + OTL$ | 0 violations |
| Conservation: total $P^{321}$ equals 3 x games; total $P$ equals 2 x games + games past regulation | 25 of 25 snapshots, both |
| Every 2026-27 final in `data/history/games.csv` against NHL play-by-play (score and REG/OT/SO) | 495 of 495 match |
| Our records against the NHL API on December 7 and 8 | every field matches on both dates |
| Division rank from `build.compute` against the NHL API's `divisionSequence` (10 snapshots) | 320 of 320 team-rows match |
| Playoff position against the NHL API's division and wild-card sequences | 320 of 320 match |

The ten API snapshots are close together in time, so they test the ordering logic on live records but cover only two
nights of the season.

## Sanity checks
Because $P^{321} = P + RW$, two teams can swap places between the tables only if they differ in regulation wins, and
a team can pass a rival under 3-2-1 only by the margin $RW_i - RW_j$. The 3-2-1
ranks from `scenarios.rank` and `build.compute` agree on 9,600 of 9,600 team-rows of 300 randomly generated standings
tables (`nhl/review/scenarios_review.py`), so the two files sort identically.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Ties on points, games played and regulation wins keep file order instead of the NHL's next tiebreaker (ROW, then total wins, then head-to-head points, then goal differential). In the replay, 75 division-days had such ties; in 13 the teams differed on ROW, and `build.py` put the lower-ROW team ahead on 4 of them (Oct 13 and 14, Ottawa ahead of Boston; Oct 24, the Islanders ahead of Washington and Minnesota ahead of Utah). All four predate the daily graphic, so no published rank was wrong, but the same tie can recur on any day. | `build.py:90-91`, `:98-99`; `scenarios.py:17-18` | could publish wrong | fixed Dec 9: `build.official_key` and `build.key_321` add ROW, then total wins; `scenarios.py` uses the same keys. Rerun of `standings_review.py`: lower-ROW team ahead on 0 of the 13 days (was 4); `history.py` prints "Validated" and its replayed table now orders the four days correctly. Head-to-head points and goal differential are still not modeled |

## Limitations
- Head-to-head points and goal differential, the NHL's later tiebreakers, are not in the snapshot files. With ROW and
  wins added, the remaining ties are very rare, but a three-way tie can still come out in file order.
- The table answers "what if" about the scoring rule. Teams would play differently under a different rule, most of all
  late in tied games, and the table cannot model that.
- The source is the NHL feed (since December 22, 2026). All 584 games through December 20 match the Hockey-Reference log it
  replaced, and the replayed table matches the NHL's own on every field for 13 of 14 saved days; December 9 was saved
  before the last game ended.

## Improvements
1. Add ROW and total wins to every sort key (`build.py`, `scenarios.py`), and goal differential once it is added to
   the snapshot. Measured gain: fixes the 4 wrong orders in the replay. About 30 minutes with a regression check against
   the NHL API snapshots.
2. Save the NHL API standings every morning next to the Hockey-Reference snapshot and compare ranks in `history.py`.
   The API already gives `divisionSequence` and `wildcardSequence`, so the order itself becomes a validated field, not
   only the counts.

## How to reproduce
```
python nhl/review/standings_review.py      # writes /tmp/nhl-review/standings.md
python nhl/review/scenarios_review.py      # rank agreement check, writes /tmp/nhl-review/scenarios.md
```

## Version history
- 1.0 (November 2026): first version.
- Review (December 9, 2026): validation above; tiebreaker error logged.
- 1.1 (2026-12-09): ROW and total-wins tiebreakers added to the official and 3-2-1 tables (`build.py`, `scenarios.py`).
