---
title: "How rare was that? Upsets, comebacks and scorigami"
dek: "We only call it a comeback or a thriller when the numbers say it was one."
sport: all
version: "1.1"
updated: 2026-12-09
order: 6
---

## Summary
Every recap can call a game an upset, a comeback, a back-and-forth thriller or a blowout. We only use those words when
the game ranks among the most extreme in a reference set of real games, and we print where it ranked. The rarity of a
game on a measure is the share of reference games that were at least as extreme.

## The general rule
For a measure $X$ where larger is more extreme, game $g$, and a reference set $\mathcal{R}$,

$$
\rho(g) = \frac{1}{|\mathcal{R}|}\sum_{h \in \mathcal{R}} \mathbf{1}\{X_h \ge X_g\}.
$$

For a measure where smaller is more extreme (for example the winner's lowest win probability), the inequality flips.
$\rho = 0.04$ reads "only 4% of games were at least this extreme" and is printed as "Top 4%"; when $\rho$ is 0.5 or
more the cell says "Typical". Shares of 10% or less are highlighted in color. On the NFL card a measure becomes a candidate when the game qualifies for it (an upset
needs a winner who was under 50% before kickoff, a comeback a low point at least 5 points under the winner's pregame
chance, a blowout a margin of 14 or more), and the four candidates with the smallest $\rho$ are shown. So a comeback cell
can appear with a large $\rho$ when nothing else about the game was rarer; the number printed beside it says how rare it was.

## Measures
With $W_k$ the winner's win probability before play $k$:

| Measure | Definition | Extreme is |
|---|---|---|
| Upset | Winner's pregame probability $W_0$ | Low |
| Comeback | Winner's lowest in-game probability $\min_{k \ge 1} W_k$ | Low |
| Back-and-forth | Number of times $W$ crosses 50% | High |
| Total swing | $\sum_k \lvert W_{k+1} - W_k \rvert$ | High |
| Late swing (NBA) | Total swing in the last five minutes | High |
| Biggest moment | $\max_k \lvert W_{k+1} - W_k \rvert$ | High |
| Versus the spread (NFL) | $\lvert \text{actual margin} - \text{spread} \rvert$ | High |
| Blowout / shootout / slog | Margin; combined points (high or low) | High / High / Low |

The NFL card shows the four rarest measures for the game. The NBA card ranks swings within the current season.

## Reference sets
- **NFL:** every decided game from 2022 that kicked off no later than the game on the card (nflverse play-by-play,
  scored with our own win probability model, which includes the pregame spread; the same model draws the card's chart
  and hero line). The upset rank on the hero line ranks the winner's pregame probability among this season's decided
  games up to and including this one. A recap rendered again later prints the same numbers.
- **NBA:** every final of the current season, with walk-forward pregame odds from our ratings.
- **NHL:** in progress; the swing chart's peak probability is reported, and season ranks will follow once every game
  has been run through the live win-probability model.

## Scorigami
A final score is a *scorigami* if no NFL or AFL game since 1920 has ended with that score (winner's points, loser's
points). We check the score against every final from 1920 up to and including this game (1920-1998 from FiveThirtyEight's historical
game file, 1999 on from nflverse). When it is not new, the card says how many times it had happened by then (for example "182nd").

## Limitations
- Rarity depends on the reference set. "Top 5% this season" in December is a smaller set than it will be in April.
- Win-probability-based measures inherit the errors of the win-probability model.

## Reproduce
`nfl/build_game_table.py`, `nfl/recap.py` (Rarity meter, Scorigami), `nba/models.py` (`swing_profile`,
`season_swings`, `rarity`).

## Changelog
- **1.1 (Dec 9, 2026):** NFL reference sets, upset rank and scorigami count use only games that kicked off no later than
  the recapped game (a recap rebuilt later could print a different count before). The rarity meter now uses our own win
  probability model, so its upset line matches the hero line (they printed different pregame chances on most cards
  before). Ordinal suffixes fixed ("51st", not "51th"). Wording of when a comeback is shown corrected.
- **1.0 (Dec 2026):** first published version.

## References
- Bois, J. (2016). Scorigami. *SB Nation.*
- Pro-Football-Reference: game scores database.
- Carl, S. and Baldwin, B. nflfastR. R package, nflverse.
