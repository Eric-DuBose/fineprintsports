---
title: "3-2-1 standings"
dek: "What the NHL table would look like if every game were worth three points."
sport: nhl
version: "1.1"
updated: 2026-12-09
order: 20
---

## Summary
The NHL awards two points for any win and one point for an overtime or shootout loss. A regulation game is
therefore worth 2 points in total, while a game that reaches overtime is worth 3. The 3-2-1 table re-scores every
game so that each one is worth exactly three points. We publish it next to the official table every morning.

## Definition
For team $i$ with $RW_i$ regulation wins, $OTW_i$ overtime wins, $SOW_i$ shootout wins, $OTL_i$ overtime losses and
$SOL_i$ shootout losses:

$$
P^{321}_i = 3\,RW_i + 2\,(OTW_i + SOW_i) + 1\,(OTL_i + SOL_i).
$$

A regulation loss is worth 0. Official points are $P_i = 2\,(RW_i + OTW_i + SOW_i) + OTL_i + SOL_i$.

## Ranking and playoff positions
Within each division, teams are ordered by $P^{321}$, then fewer games played, then more regulation wins, then
official points, then regulation plus overtime wins (ROW), then total wins. The official table uses the NHL's order:
points, fewer games played, regulation wins, ROW, total wins. Playoff positions follow the NHL format: the top three in each division plus two wild cards per
conference from the remaining teams, using the same ordering. A team whose position differs between the two tables
is marked ★.

## Scenarios
Before each slate, `scenarios.py` enumerates every outcome of every game that touches a conference. Each game has
four outcomes (away or home, in regulation or in overtime), so $n$ games produce $4^n$ combinations. Every
combination is run through both tables. A statement like "Tampa Bay stays 3rd no matter what" means it holds in all
$4^n$ cases. A ★ line appears only where a playoff flip is possible in at least one of them. Head-to-head points
and goal differential, the NHL's later tiebreakers, are not modeled. Shootouts are treated as overtime, so an "OT"
result counts toward ROW; on the rare night a tie comes down to whether a game ends in overtime or a shootout, the
scenario can differ from the NHL table.

## Validation
Every morning `history.py` replays the season game by game from opening night and must reproduce the official
standings exactly (wins, losses, overtime losses, points) for all 32 teams. If any team differs, nothing is
published.

## Why it matters
Three-point games reward teams that get to overtime, and that inflates the standings of teams that play a lot of
them. Re-scoring every game at a constant three points removes that effect. It is a lens, not a claim about how the
league should award points. Early in the season the gaps are small and positions move day to day, so we describe
them as positioning, not as a decided race.

## Data
Official results from the NHL feed, checked every morning against the NHL's standings. Changelog: v1.0, November 2026. v1.1, December 9, 2026: ROW and
total wins added as tiebreakers; before this, teams level on points, games played and regulation wins kept file order,
which put the wrong team ahead on four division-days in October, all before the daily graphic started.
