# Tonight scenarios

Model 10 in the registry. Code: `scenarios.py`. Review: December 9, 2026.

## Summary
Before each slate, `scenarios.py` lists what each game can change in the standings. It plays out every combination of
results for every game that touches a conference, runs each combination through both the official and the 3-2-1
tables, and records, for each team and each result of its own game, the set of division ranks and playoff positions
that remain possible. A statement such as "Dallas stays 3rd in the Central either way" is true in every combination or
it is not printed. The method is exhaustive enumeration, so the only ways it can be wrong are a wrong starting table,
a wrong ranking rule or a missing game. A back-test over 23 nights found the actual next-morning rank and playoff
status inside the predicted set in 344 of 344 team checks.

## What it feeds
The IF and WATCH bullets on the tonight card, the ★ 3-2-1 line, and the Stakes and Narrative terms of the Game of the
Night score (model 11).

## Data
The previous morning's standings snapshot (`data/standings_D-1.csv`) and tonight's slate (away and home teams).

## The model
Each game $g$ has four outcomes $o_g \in \{\text{away REG}, \text{away OT}, \text{home OT}, \text{home REG}\}$. A
shootout is scored as overtime: it awards the same official and 3-2-1 points. For the $n_c$ games that involve
conference $c$, `scenarios.py` enumerates all $4^{n_c}$ combinations $\omega$. For each $\omega$ it applies the
results to the starting table ($+2$ and $+3$ or $+2$ points to the winner, $+1$ to an overtime loser, games played,
regulation wins), ranks both tables with the same keys as `build.py`, and records for each team $t$ and each outcome
$o$ of $t$'s own game:

$$
R_t(o) = \{\text{division rank of } t \text{ under } \omega : \omega \text{ contains } o\},\qquad
S_t(o) = \{\text{playoff status of } t \text{ under } \omega : \omega \text{ contains } o\}.
$$

A one-element set is a guarantee. It also stores the flip share, the fraction of combinations in which $t$'s playoff
status differs between the official and 3-2-1 tables, and the list of other games whose result changes $R_t$ or
$S_t$ (the `pivotal` field, used for WATCH lines).

Why enumeration: with at most a handful of games per conference the state space is small enough to cover completely,
so no sampling error and no probability model are involved. Run time grows as $4^n$: in the back-test, on a shared
machine, a night whose busiest conference had 8 games took about 10 seconds, 9 games 30 to 60 seconds and 10 games
about 160 seconds (`/tmp/nhl-review/scen_run.log`).

## Assumptions
- The starting snapshot is correct (validated daily by `history.py`, see the 3-2-1 standings paper).
- The ranking keys match the NHL's through total wins (points, games played, regulation wins, regulation plus overtime
  wins, total wins). Head-to-head points and goal differential are not modeled.
- Every game that can move a team in the conference is in the slate given on the command line.

## Validation
Back-test (`python nhl/review/scenarios_review.py`, output `/tmp/nhl-review/scenarios.md`): for every night with a
games file and a prior snapshot, run `scenarios.main` on the prior snapshot and that night's slate, then compare each
team's actual next-morning division rank and playoff status (from `build.compute` on the next snapshot) with the set
predicted for the result that actually happened.

| Nights tested | Skipped (more than 10 games in one conference) | Team checks | Inside the predicted set |
|---|---|---|---|
| 23 | 1 | 344 | 344 |

Ranking agreement: on 300 random standings tables, `scenarios.rank` and `build.compute` agree on division rank and
playoff status in both tables for 9,600 of 9,600 team-rows.

## Sanity checks
- Conservation: each enumerated game adds exactly three points to the 3-2-1 table and two or three to the official one
  (`scenarios.run`, lines 35-41), the same rule `history.py` validates every morning.
- Symmetry: outcomes are enumerated for both teams of each game, and the guarantees reported for the two teams come
  from the same combinations.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Same missing tiebreaker as the standings (ROW, then wins): when an enumerated combination leaves two teams level on points, games played and regulation wins, the order is file order. A guarantee can then be printed that the NHL's table would not show. No case appeared in the back-test. | `scenarios.py:17-18` | could publish wrong | fixed Dec 9: `scenarios.rank` uses `build.official_key` / `build.key_321`, and `run` now adds the win and, for an "OT" result, an overtime win. Scenarios fold shootouts into "OT", so the ROW key assumes an overtime win; a tie decided by the overtime or shootout split can still differ from the NHL. Back-test rerun: see Validation |
| The test for games that change the outcome, `len(by) < len(OUTCOMES)` can never be true, because every outcome of every other game is enumerated. Harmless dead code. | `scenarios.py:77` | cosmetic | fixed Dec 9: removed |

## Limitations
- It reports what is possible, not how likely it is. A ★ flip that happens in one combination out of 65,536 is
  printed the same way as one that happens in most of them; the stored `flip_share` could be used to qualify it.
- Run time limits slates to about 10 games per conference. The largest NHL nights (15 or 16 games) can put 10 or
  more games in one conference.
- Shootouts are scored as overtime, which is exact for points and regulation wins. A shootout win does not count toward
  regulation plus overtime wins, so on a rare night a shootout can leave a tie ordered differently from the NHL's table.

## Improvements
1. Add ROW and wins to the sort keys and split OT from SO in the outcomes (5 outcomes per game, $5^n$ combinations).
   Gain: correctness in ties. Cost: run time grows by $(5/4)^n$, about 6x for 8 games, so it also needs item 2.
2. Prune: a team's rank can only be affected by teams within reach on points. Enumerating only games among teams that
   can reach each other would cut most nights to a few hundred combinations.
3. Use `flip_share` to word ★ lines ("in a few of the possible results") when it is small.

## How to reproduce
```
MAXG=10 python nhl/review/scenarios_review.py    # about 10 minutes; writes /tmp/nhl-review/scenarios.md
```

## Version history
- 1.0 (November 2026): first version.
- Review (December 9, 2026): back-test and rank agreement above; tiebreaker and dead-code notes logged.
- 1.1 (2026-12-09): ROW and total-wins tiebreakers shared with the standings; dead pivotal-game test removed.
