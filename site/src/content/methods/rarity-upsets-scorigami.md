---
title: "How rare was that? Upsets, comebacks and scorigami"
dek: "We only call it a comeback or a thriller when the numbers say it was one."
sport: all
version: "1.0"
updated: 2026-12-07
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
$\rho = 0.04$ reads "only 4% of games were at least this extreme" and is printed as "Top 4%". We call a game a comeback
or thriller only when $\rho \le 0.10$.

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
- **NFL:** every decided game from 2022 through the current week (nflverse play-by-play; win probability includes the
  spread). The upset rank on the hero line ranks the winner's pregame probability among this season's decided games.
- **NBA:** every final of the current season, with walk-forward pregame odds from our ratings.
- **NHL:** in progress; the swing chart's peak probability is reported, and season ranks will follow once every game
  has been run through the live win-probability model.

## Scorigami
A final score is a *scorigami* if no NFL or AFL game since 1920 has ended with that score (winner's points, loser's
points). We check the score against every final from 1920 to the present (1920-1998 from FiveThirtyEight's historical game file, 1999 on
from nflverse). When it is not new, the card says how many times it has happened.

## Limitations
- Rarity depends on the reference set. "Top 5% this season" in December is a smaller set than it will be in April.
- Win-probability-based measures inherit the errors of the win-probability model.

## Reproduce
`nfl/build_game_table.py`, `nfl/recap.py` (Rarity meter, Scorigami), `nba/models.py` (`swing_profile`,
`season_swings`, `rarity`).

## Changelog
- **1.0 (Dec 2026):** first published version.

## References
- Bois, J. (2016). Scorigami. *SB Nation.*
- Pro-Football-Reference: game scores database.
- Carl, S. and Baldwin, B. nflfastR. R package, nflverse.
