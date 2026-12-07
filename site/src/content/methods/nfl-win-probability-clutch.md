---
title: "NFL win probability, WPA and clutch"
dek: "How we chart a game's swings and separate a player's big moments from his volume."
sport: nfl
version: "1.0"
updated: 2026-12-07
order: 31
---

## Summary
Our NFL swing charts and player credit use the nflverse win-probability model that includes the pregame point spread.
We did not build our own NFL win probability: the public model is well documented and well tested, and the value we
add is in how we use it. On top of it we compute win probability added (WPA) for each player and a *clutch* number:
how much win probability a player added beyond what his production would normally buy.

## Win probability
$W_k$ is the home team's win probability before play $k$, from nflverse (`vegas_home_wp`). It is a gradient-boosted
model of score difference, time, field position, down and distance, timeouts, possession and the pregame spread,
documented by Baldwin (2021). Because it includes the spread, the first snap starts at the betting market's view of the
game. The swing chart plots $W$ after every play.

## Win probability added
For play $k$, $\mathrm{WPA}_k = W_{k+1} - W_k$, signed from the offense's side.

## Player credit
Each play's EPA and WPA are credited to players:

- **Dropbacks:** the quarterback and the targeted receiver each receive the play's full EPA and WPA.
- **Designed runs:** the ball carrier.
- **Defense:** when a play loses value for the offense ($\mathrm{EPA} < 0$), the defenders who made it (the interceptor;
  otherwise the sacker or half-sackers; otherwise the tacklers and pass defender) split $-\mathrm{EPA}$ and $-\mathrm{WPA}$
  evenly.

Players are compared with others at their position across the season (percentiles).

## Clutch
Win probability and expected points mostly move together: a 40-yard catch adds both. The *exchange rate* between them
in a game is the least-squares slope through the origin over the players in that game,

$$
b_g = \frac{\sum_j \mathrm{EPA}_j \cdot \mathrm{WPA}_j}{\sum_j \mathrm{EPA}_j^2},
$$

and a player's clutch number is the part of his WPA not explained by his EPA:

$$
\mathrm{Clutch}_j = \mathrm{WPA}_j - b_g\,\mathrm{EPA}_j .
$$

A positive number means his production came when the game was on the line; a negative one means it came when the
result was already settled. Fit across the whole season, the league slope is $b = 0.0188$ win probability per expected
point. We use the game's own $b_g$ so that a high-scoring game and a defensive slog are each judged on their own terms.

## Limitations
- Splitting full credit between quarterback and receiver double-counts a passing play by design; the totals describe
  involvement, not a partition of value.
- Offensive linemen and coverage defenders who are not named in the play-by-play get no credit.
- Clutch in one game is mostly noise as a talent measure; we use it to describe the game, not to rate players.

## Reproduce
`nfl/recap.py` (Player credit and Scatter sections).

## Changelog
- **1.0 (Dec 2026):** first published version.

## References
- Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. *Open Source Football.*
- Carl, S. and Baldwin, B. nflfastR. R package, nflverse.
- Burke, B. (2010). Win probability added. *Advanced NFL Stats.*
- Lock, D. and Nettleton, D. (2014). Using random forests to estimate win probability before each play of an NFL game. *Journal of Quantitative Analysis in Sports* 10(2), 197-205.
