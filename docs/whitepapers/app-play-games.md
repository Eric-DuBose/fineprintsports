# The app's Play tab: Fine Print Fantasy and Build Your Own Model

Code: `app/scripts/play.py` (numbers), `app/src/lib/play.ts` (scoring and the model builder). Prototype, December 27, 2026.
Private. The Statistician and the Model Reviewer have not signed off yet; they need to before the public plays either one.

## Fine Print Fantasy
Pick four forwards and two defensemen each NHL night. A skater scores ten points per expected goal of his own (FP-xG, empty
nets and shootouts left out). Goals never count. A player can be used once per Monday-to-Sunday week. The opponent is
"our picker", which takes the best projections it hasn't used that week and ignores who they play.

**Why there are no weights.** The score is one house number on a friendlier scale, so nobody picked how much a shot or a
hit is worth.

**Projection.** The skater's expected goals per game this season, pulled toward last season and toward the average at his
position. The shrinkage is the one the pregame model already uses for skater value (`pv_k`, `pv_w`, `pv_rep`). Only earlier
games are used.

**Does skill show?** `python3 app/scripts/play.py --check`, seasons 2023-24 to 2025-26:

| Check | Deserved scoring | Goals only |
|---|---|---|
| Best projections beat a random lineup from the top half (424 nights with four or more games) | 86.3% ± 1.8 | 70.8% ± 2.6 |
| Player average, odd games against even games (20 or more each) | r = 0.93 | r = 0.76 |

**Can our picker be beaten?** A lineup that also adjusts each projection for the chances the opponent allows (shrunk by 20
games) gains 0.60 points a night (± 0.48) and wins 56.7% of the 443 nights where the two lineups differ, in the same three seasons.
The 20 was set once and not tuned. The app shows every opponent's rank in chances allowed, so the edge is there to
be found. It is small and the interval nearly reaches zero.

**Left out.** Goalies: one night's goals saved swings about 1.5 goals, which would swamp six skaters. Setups: the feed names
a passer only when a goal is scored. Both are questions for the Statistician.

## Build Your Own Model
The reader sets ten stats from 0 to 5. Each stat is a home-minus-away gap known before the game, divided by its spread over
the practice seasons. The phone adds them up, then fits two numbers on practice games: home ice and overall boldness.
"Tune my stats" fits the weights too, by logistic regression, with negative weights dropped.

- Practice: 2022-23 to 2024-25, 3,773 games. The reader's model is fit on these same games, so a win here proves little.
- Exam: 2025-26, 1,259 games, locked until asked for. The app counts attempts.
- This season: 556 games through December 26.
- Our side is `pregame_v3` refit on earlier dates only, on the same games.

A win or loss is called only when the gap in average miss (Brier score) is more than 1.96 standard errors of the per-game
difference. Otherwise the app says the gap is too small to call.

Tuned on all ten stats: 55.4% of exam winners against our 55.2%, and 61.0% against 62.4% this season. Both are too close to
call. **Known soft spots:** this season's games can be seen while tuning, so they stop being a clean test for a reader who
adjusts to them. Past games use the goalies and lineups that actually played.

## Before the public plays
Statistician and Model Reviewer sign-off; a decision on setups; a licensed data feed that updates daily (the prototype
replays nights from November 30 on); a legal look at any prize. No cash, entry fees or prizes until then.
