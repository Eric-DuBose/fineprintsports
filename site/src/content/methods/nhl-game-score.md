---
title: "Game Score and the Fine Print Three Stars"
dek: "One number for one player's night, and how we pick our three stars from it."
sport: nhl
version: "1.1"
updated: 2026-12-09
order: 13
---

## Summary
The Fine Print Three Stars are the three players with the highest Game Score in the game. Game Score is Dom
Luszczyszyn's single-game rating: a weighted sum of a player's box-score events, with weights chosen so the total
tracks how much the player helped his team win. We use the published weights with one substitution, explained below.

## Skaters
For skater $j$ in one game:

$$
\begin{aligned}
\mathrm{GS}_j ={} & 0.75\,G + 0.70\,A_1 + 0.55\,A_2 + 0.075\,\mathrm{SOG} + 0.05\,\mathrm{BLK} \\
& + 0.15\,\mathrm{PD} - 0.15\,\mathrm{PT} + 0.01\,\mathrm{FOW} - 0.01\,\mathrm{FOL} \\
& + 0.05\,\mathrm{CF} - 0.05\,\mathrm{CA} + 0.15\,\mathrm{GF} - 0.15\,\mathrm{GA}
\end{aligned}
$$

where $G$ is goals, $A_1$ and $A_2$ primary and secondary assists, SOG shots on goal, BLK blocked shots, PD and PT
penalties drawn and taken, FOW and FOL faceoffs won and lost, CF and CA shot attempts for and against while on the
ice at 5-on-5, and GF and GA goals for and against while on the ice at 5-on-5.

### What we compute today
NHL public play-by-play does not say who was on the ice for each event; that lives in the NHL's shift charts, which our recaps do not use yet. So:

- **GF and GA** are replaced by plus-minus: $0.15\,(\mathrm{GF} - \mathrm{GA}) \approx 0.15 \times (+/-)$. Plus-minus
  counts even-strength and shorthanded goals rather than 5-on-5 only, so it is a close but not exact stand-in.
- **CF and CA are left out** (weight 0.05 each). We cannot compute this term without shift charts. A rough bound is
  0.05 times the team's whole attempt differential for the game, since no skater is on the ice for more than all of
  it; across this season's games the median of that bound is 0.55, so the term can matter in a close star race.

Both gaps would close if the recaps used shift charts.

## Goalies

$$
\mathrm{GS}_g = -0.75\,\mathrm{GA} + 0.10\,\mathrm{SV}.
$$

A goalie who stops 30 of 32 scores $3.0 - 1.5 = 1.5$.

## The three stars
All skaters and goalies who played are ranked by Game Score and the top three are named. On an exact tie the
player with more goals goes first, then more points, then more shots on goal, then the player on the winning team. The card also prints each
skater's goals, assists, shots and individual expected goals (the FP-xG of his own shots) so readers can see why.
These are not the arena's three stars, which are chosen by a broadcaster or the home team.

## Why these weights
Luszczyszyn set the weights from how strongly each event relates to goals, so that Game Score stays readable from a
box score while tracking a player's contribution to scoring. The goal weight of 0.75 and the assist weights reflect how often
each event ties to a goal that wins games; the small faceoff weight (0.01 per draw) reflects how little a single draw
is worth (see our faceoff paper: about 66 wins per goal this season).

## Limitations
- Game Score counts events; it does not see defensive positioning, zone exits or passes that set up a shot.
- Goalie Game Score ignores shot quality. On the same card we show goals saved above expected (from FP-xG), which does.
- Weights were fit on earlier seasons and are not re-estimated by us.

## Reproduce
`nhl/game/gamedata.py` (`build`, stars). Data: NHL boxscore and play-by-play.

## Changelog
- **1.1 (Dec 9, 2026):** written tie-break for the three stars (before this, exact ties went to box-score order, home
  team first); corrected the note on the omitted attempt term.
- **1.0 (Dec 7, 2026):** first version.

## References
- Luszczyszyn, D. (2016). Measuring single game productivity: an introduction to Game Score. *Hockey Graphs*, July 13, 2016. hockey-graphs.com/2016/07/13/measuring-single-game-productivity-an-introduction-to-game-score/
- Hollinger, J. (2005). *Pro Basketball Forecast.* (The original Game Score for basketball.)
