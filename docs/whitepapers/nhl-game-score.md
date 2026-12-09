# Game Score and the Fine Print Three Stars

Model 6 in the registry. Code: `nhl/game/gamedata.py:208-240` (Game Score and ranking), `nhl/game/recap.py:540-542`
(the stars panel) and `recap.py:626-627` (facts file). Review: December 9, 2026.

## Summary
Each recap names three stars: the three players in the game with the highest Game Score. Game Score is Dom
Luszczyszyn's published single-game rating, a weighted sum of box-score events. We use his weights. Public
play-by-play does not say who was on the ice, so two on-ice terms are handled differently from the published formula:
5-on-5 goals for and against are replaced by plus-minus, and 5-on-5 shot attempts for and against are left out. On the
15 saved target games the goals and assists we credit match the NHL box score for every player. The weights
themselves cannot be validated with our data, and the dropped attempt term is often larger than the margin that
separates the third star from the fourth (median gap 0.10 Game Score points).

## What it feeds
The "Fine Print Three Stars" panel on the recap graphic, the first star's Game Score as a candidate call-out
(`recap.py:491`), and `three_stars_by_game_score` in the facts file.

## Data
NHL box score (goals, shots, blocked shots, plus-minus, saves, goals against) and play-by-play (assist order,
penalties taken and drawn, faceoff winner and loser) for the game being recapped. For the checks below: the 15 saved
target games in `nhl/game/data/target/` and every 2026-27 game in the event files (495 games).

## The model
For skater $j$, as implemented:

$$
\begin{aligned}
\mathrm{GS}_j ={} & 0.75\,G + 0.70\,A_1 + 0.55\,A_2 + 0.075\,\mathrm{SOG} + 0.05\,\mathrm{BLK}
+ 0.15\,\mathrm{PD} - 0.15\,\mathrm{PT} \\
& + 0.01\,\mathrm{FOW} - 0.01\,\mathrm{FOL} + 0.15 \times (\pm)
\end{aligned}
$$

where $G$ is goals, $A_1$ and $A_2$ primary and secondary assists (from the play-by-play), SOG shots on goal, BLK shots
blocked, PD and PT penalties drawn and taken, FOW and FOL faceoffs won and lost, and $\pm$ the box-score plus-minus.
For a goalie, $\mathrm{GS}_g = -0.75\,\mathrm{GA} + 0.10\,\mathrm{SV}$. Every skater and every goalie with time on ice is
ranked by GS, and the top three are the stars (`gamedata.py:240`, a stable sort, so an exact tie goes to whoever
comes first in the box score: home forwards, home defense, home goalies, then the away team in the same order).

The published formula (Luszczyszyn 2016) has two on-ice terms where we have one:

$$
\ldots + 0.05\,\mathrm{CF} - 0.05\,\mathrm{CA} + 0.15\,\mathrm{GF} - 0.15\,\mathrm{GA},
$$

with CF, CA, GF and GA counted while the skater is on the ice at 5-on-5. We substitute $0.15 \times (\pm)$ for the
goal term and drop the attempt term.

The case for using Game Score at all is that it is a published, documented single-game measure that a reader can
check against a box score. Its weights were set by its author; we have not re-estimated them.

## Assumptions
- Plus-minus is close to 5-on-5 on-ice goal differential. It differs in two ways: power-play goals do not count in
  plus-minus but shorthanded, empty-net, 4-on-4, 3-on-3 overtime and extra-attacker goals do. Of 3,118 goals this
  season, 65.4% were 5-on-5 with both goalies in; 13.3% move plus-minus without being 5-on-5 goals
  (`gamescore_review.py`).
- The dropped attempt term is small. It is bounded by 0.05 times the team's whole 5-on-5 attempt differential, since a
  skater cannot be on the ice for more than all of it. Across this season's games that bound has a median of 0.55,
  a 90th percentile of 1.30 and a maximum of 2.60 Game Score points. A skater is usually on the ice for about a third
  of his team's 5-on-5 time, so his own term is normally well under the bound, but no number for it can be computed
  without shift charts.

## Validation
The weights are a published input, so validation here is reconciliation: do the counts we feed them match the
official box score? `python nhl/review/recap_facts_review.py` rebuilds the facts for the 15 saved target games with
`gamedata.build` unmodified and compares:

| Check | Result |
|---|---|
| Players whose goals differ from the box score | 0 |
| Players whose assists ($A_1 + A_2$) differ from the box score | 0 |
| Goalies whose goals against used differ from the box score | 0 of 34 goalie lines |

How the stars fall on those games (same script, section "Three stars"):

| Measure | Value |
|---|---|
| Stars who are goalies | 4 of 45 (9%) |
| First stars who are goalies | 2 of 15 |
| Gap between first and second star, median | 0.285 |
| Gap between first and second star, smallest | 0.000 (an exact tie, WSH@VAN, 1.95 each) |
| Gap between third and fourth, median | 0.100 |
| Gap between third and fourth, smallest | 0.005 (COL@NYR) |

A median gap of 0.10 between third and fourth is two faceoffs' difference or less than one shot on goal. It is
smaller than the median bound on the attempt term we drop (0.55), so on a typical night the shift charts could change
who is named third star.

There is no outside measure of "who played best" in our data to score the stars against. The NHL's own three stars are
picked by broadcasters or the home team and are not in the play-by-play we store.

## Sanity checks
- Goalie Game Score rewards volume: a goalie who stops 40 of 43 scores $4.0 - 2.25 = 1.75$, the same as a goalie who
  stops 25 of 26 ($2.5 - 0.75 = 1.75$). The card shows goals saved above expected next to the stars, which accounts for
  shot quality.
- On the 15 target games the first star's Game Score runs from 1.80 to 5.23, and 14 of 15 are between 1.80 and 2.90.
  A skater with a goal, an assist and a few shots lands near 2, so the scale is what the published measure intends.

## Errors found in this review
None in the Game Score arithmetic. Two notes for the methods page:

| Issue | Where | Severity | Status |
|---|---|---|---|
| The site says the dropped attempt term "is usually under 0.3". No data supports a number; the team-level bound has a median of 0.55. | `site/src/content/methods/nhl-game-score.md`, "What we compute today" | cosmetic (methods text) | fixed Dec 9: the methods page now says the term needs shift charts and gives the 0.55 median bound |
| Exact ties are broken by box-score order, which favors home players. | `gamedata.py:240` | cosmetic | fixed Dec 9: Game Score, then goals, points, shots on goal, then the winning team's player (`gamedata.py`, written on the methods page) |

## Limitations
- Game Score counts events and cannot see defensive positioning, zone exits or passes that do not end in a recorded
  assist.
- Plus-minus is a noisy stand-in for on-ice goals, and the attempt term is missing. Both need shift charts.
- The weights come from one author's 2016 analysis and are applied unchanged. Scoring levels and event recording have
  changed since then (blocked shots and hits are tallied differently by arena).

## Improvements
1. Pull NHL shift charts and compute CF, CA, GF and GA at 5-on-5 as published (about a day of work, mostly the
   shift-chart parser and on-ice joins). This removes both substitutions. Gain not measurable without the data.
2. State a tie-break rule (minutes).
3. Correct the methods page sentence on the size of the dropped term (minutes).

## How to reproduce
```
python nhl/review/recap_facts_review.py   # reconciliation and star gaps, /tmp/nhl-review/recap_facts.md
python nhl/review/gamescore_review.py     # attempt-term bound and plus-minus coverage, /tmp/nhl-review/gamescore.md
```

## Version history
- 1.0 (Dec 7, 2026): first version.
- Review (December 9, 2026): reconciliation, size of the substitutions, tie behavior.
- 1.1 (2026-12-09): written tie-break; methods text on the omitted attempt term corrected.

## References
- Luszczyszyn, D. (2016). Measuring single game productivity: an introduction to Game Score. Hockey Graphs, July 13,
  2016.
