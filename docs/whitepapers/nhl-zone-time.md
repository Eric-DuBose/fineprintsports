# Offensive-zone time estimate

Model 8 in the registry ("Offensive-zone time" on the recap). Code: `nhl/game/gamedata.py:271-282`. Review:
December 9, 2026.

## Summary
The NHL's public play-by-play does not record where the puck is between events, so the recap estimates each team's
offensive-zone time from the gaps between consecutive events: the clock time from one event to the next is credited
to the zone the first event happened in. The method is reasonable, but it has a parsing error. For a blocked shot the
NHL writes the zone from the blocking team's point of view while naming the shooting team as the event's owner, so the
code credits the shooter's attacking time to the team that blocked the shot. Blocked shots are 12% of the events that
carry zone time. Fixing it changes a team's share by 3.2 points on average (up to 13), flips which team is shown with
more zone time in 18% of this season's games, and raises the estimate's correlation with shot-attempt share from 0.59
to 0.77.

## What it feeds
The recap's "Offensive-zone time" row (each team's share), one of the automatic call-outs ("Estimated
offensive-zone time for X"), and `offensive_zone_time_pct` in the facts file.

## Data
NHL play-by-play for the game being recapped. For this review, every 2026-27 game (495) from the event files, which
carry the same plays in the same order.

## The model
Let events $e_1, e_2, \dots$ be the game's plays in order, each with a clock time $t_j$, an owner $o_j$ and a zone code
$z_j \in \{O, N, D\}$ written from the owner's view. Skip $e_j$ if it is a stoppage, period end, goal, game end,
penalty or delayed penalty, if $e_{j+1}$ is in another period, or if $\Delta_j = t_{j+1} - t_j$ is not in
$(0, 60]$ seconds. Otherwise credit $\Delta_j$ to

$$\text{team}(e_j) = \begin{cases} o_j & z_j = O \\ \text{opponent of } o_j & z_j = D \\ \text{neutral} & z_j = N \end{cases}$$

and report each team's share of the non-neutral total, $\mathrm{OZ}_A / (\mathrm{OZ}_A + \mathrm{OZ}_H)$.

The idea is the one behind most public zone-time estimates from play-by-play: the puck tends to stay where the last
event happened until the next one. The 60-second cap drops long gaps where that assumption is weakest.

## Assumptions
- Every zone code is written from its event owner's view. This holds for faceoffs, shots, goals, hits, giveaways and
  takeaways (97% to 100% agreement with coordinates) and fails for blocked shots (6% agreement): their zone code is the
  blocking team's view (table below).
- The puck stays in the zone of the last event until the next event. Zone exits and entries between events are
  invisible.

## Validation
There is no zone-time ground truth in the public data, so the checks are internal
(`python nhl/review/labels_review.py`, sections C and F, output `/tmp/nhl-review/labels.md`).

Whose view is each zone code written from? Share of events whose code matches the zone computed from the coordinates
and the owner's attacking direction, all seasons:

| Event | Events | Agrees with the owner's view |
|---|---|---|
| Faceoff | 399,192 | 1.000 |
| Shot on goal | 377,066 | 0.999 |
| Missed shot | 189,626 | 0.999 |
| Goal | 44,731 | 1.000 |
| Hit | 310,689 | 0.997 |
| Giveaway | 161,700 | 0.984 |
| Takeaway | 85,040 | 0.987 |
| Blocked shot | 218,299 | 0.057 |

Since 2023-24 the NHL also logs shots that hit the shooter's own teammate as blocked shots ("teammate-blocked", about
8% of blocked shots); those carry the shooter's view and need no correction.

Effect of the correction on 2026-27 (495 games): mean absolute change in the home share 3.2 points, largest 13.0; the
team with more estimated zone time changes in 18.2% of games. Correlation with the home share of all shot attempts:
0.59 as coded, 0.77 corrected. Zone time and shot attempts measure different things, but a team that spends more time
in the attacking zone should take more of the attempts, so the higher correlation is evidence the corrected version is
closer to the truth.

## Sanity checks
- The credited time covers 90% of each game's clock on average.
- Cap on the gap between events (corrected version): correlation with the 60-second version 0.80 at 20 s, 0.88 at
  30 s, 0.94 at 120 s; correlation with shot-attempt share 0.80, 0.79, 0.77 and 0.75 for caps of 20, 30, 60 and 120 s.
  A shorter cap tracks shot attempts slightly better, but the choice moves the number less than the blocked-shot fix.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Blocked shots are credited to the wrong team: the zone code is the blocker's view, the owner is the shooter. | `nhl/game/gamedata.py:277-282` | wrong number published (zone-time share on recaps; the leader is wrong in about 18% of games) | fixed Dec 9 in `gamedata.py`: O and D are flipped for blocked shots unless `reason` is `teammate-blocked`, the rule measured above (share moves 3.2 points on average, leader changes in 18.2% of games, correlation with attempt share 0.59 to 0.77). On the 15 saved recap games the home share moved by 0.7 to 13.0 points; recaps from Dec 10 on use it, earlier posts are not redone |

## Limitations
- It is an estimate from event gaps, labeled with an asterisk on the recap. The NHL's tracking data has real zone time
  but is not public.
- Events cluster in the offensive zone (shots, hits on the forecheck), so time in the neutral zone and on zone entries is
  under-sampled.
- The cap and the list of skipped event types are judgment calls; the sensitivity check above bounds their effect.

## Improvements
1. Fix the blocked-shot view (15 minutes). Measured effect above.
2. Use the faceoff after a stoppage to close the previous gap at the stoppage, not the next event (small; not tested).
3. A 30-second cap tracks shot-attempt share about as well (0.79 against 0.77); not worth a change on its own.

## How to reproduce
```
python nhl/review/labels_review.py    # writes /tmp/nhl-review/labels.md (sections C and F)
```

## Version history
- 1.0 (Dec 7, 2026): first version.
- Review (December 9, 2026): blocked-shot error found and measured.
- 1.1 (2026-12-09): blocked-shot zone flip in production.
