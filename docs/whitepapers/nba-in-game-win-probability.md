# In-game win probability and WPA

Model 16 in the registry. Code: `nba/models.py` (`secs_left`, `ingame`, `player_wpa`, `stints`), used by `nba/recap.py`
(swing chart, "The swings", winner's low point, WPA column) and by the swing measures of model 20. Review: December 9,
2026. Review scripts: `nba/review/ingame_check.py`, `ingame_tables.py`, `ingame_prescale.py`, `ordering_fix_test.py`,
`audit_checks.py`.

## Summary
After every play the recap gives the home team a win chance from the score, the time left, who has the ball, pending
free throws and the pregame rating edge, treating the rest of the game as a random walk. Each player is credited with the
change in win chance on the plays he made. Scored once per game minute, it is clearly better than a score-and-time model
fitted on another season (Brier 0.1489 against 0.1633 on 2025-26, 0.1607 against 0.1723 this season) and close to
calibrated in the tails; most of the edge comes from the pregame term. Two problems matter more than the model's form.
The play-by-play scores are wrong on some rows (13 of 342 finals disagree with the box score, and 54 games have a score
that goes backwards), which creates false swings; rebuilding the score from the scoring plays fixes 341 of 342 games. And
the curve starts 2 points (up to 4.5) away from the pregame chance printed above it; scaling the pregame edge fixes this
and improves accuracy.

## What it feeds
The recap's "How it swung" chart, the five numbered swings with before and after chances, the "Winner's low point" chip,
the WPA column of the rotation table, the facts file the story writer uses (captions such as "Golden State had a 13%
chance with 4:25 left"), and the swing and rarity measures (model 20).

## Data
ESPN play-by-play for each final (`nba/data/plays.csv.gz`): period, clock, team, play type, text, running score, scoring
flag and points, shooting flag and points attempted, first two players. For validation, the full 2025-26 regular season
in the same fields from the sportsdataverse-data GitHub releases (1,230 games).

## The model
Let $t$ be seconds left (regulation: $(4 - \text{period}) \cdot 720$ plus the clock; overtime: the clock only),
$\tau = \max(t, 1)/2880$, $M$ the home margin, $c \in \{+1, 0, -1\}$ possession (home ball, loose or dead, away ball),
$F$ the expected points of free throws still to come in a trip (0.77 per attempt, signed for the shooting team), and
$\mu_0$ the pregame expected home margin from model 13. Then

$$\mu = M + F + c \cdot 0.55\sqrt{\min(t/24, 1)} + \mu_0 \tau, \qquad
W = \Phi\!\left(\frac{\mu}{16\,\tau^{0.45}}\right),$$

and at $t = 0$, $W$ is 1, 0 or 0.5 (tied, overtime to come). Possession is read from play types: a made field goal or a
turnover gives the ball to the other team, a rebound to the rebounder's team, a free-throw trip to the defense after the
last shot (the shooting team on a flagrant), a jump ball or the end of a period makes it neutral. A foul that leads into a
free-throw trip adds $F$ before the shots and hands the ball to the defense.

WPA: with $W_0 = \Phi(\mu_0/16)$ and $W_i$ after play $i$, the change $\Delta_i = W_i - W_{i-1}$ is credited to the
play's first player, signed for his team. A player's WPA is the sum over his plays.

### Why these choices
The random-walk view of a game score is Stern (1994): if the margin over the remaining time is approximately normal with
variance proportional to time left, the win chance is a normal probability of the current margin plus the expected
remaining margin. The exponent 0.45 instead of Stern's 0.5 lets the spread shrink a little more slowly late in games.
Possession value and pending free throws matter most in the last minutes, when a single possession decides games.
0.77 per free throw matches this season's league rate (77.8%). Crediting the actor is the simplest WPA rule; it gives no
credit to passers, screeners or defenders except through rebounds and fouls.

## Assumptions
Scoring over the remaining time is normal with a spread that depends only on time left; the pregame edge accrues evenly
over the game; possession is worth the same at any score; the play-by-play order and scores are right.

## Validation
Method: each game's pregame margin comes from model 13 fitted only on games before that date. States are sampled once per
game minute (the last play at or before each minute mark, overtime minutes included), so long games do not count more.
The baseline is a logistic model on $M/\sqrt{t/60 + 1}$ and $M$, fitted on the other season. Bootstrap intervals below
resample states, which are correlated within a game, so they are too narrow; the differences are many times their
width.

| Season | Games | States | House Brier | Log loss | House without pregame term | Score-and-time baseline |
|---|---|---|---|---|---|---|
| 2025-26 | 1,230 | 59,349 | 0.1489 | 0.4439 | 0.1631 | 0.1633 (log loss 0.4791) |
| 2026-27 to Dec 8 | 342 | 16,491 | 0.1607 | 0.4726 | 0.1714 | 0.1723 (log loss 0.5010) |

By stage of the game, Brier (`ingame_tables.py`):

| Stage | 2025-26 house | 2025-26 baseline | 2026-27 house | 2026-27 baseline |
|---|---|---|---|---|
| 1st quarter | 0.2033 | 0.2327 | 0.2215 | 0.2413 |
| 2nd quarter | 0.1760 | 0.1935 | 0.1941 | 0.2081 |
| 3rd quarter | 0.1387 | 0.1464 | 0.1507 | 0.1588 |
| 4th, first 7 minutes | 0.0973 | 0.1006 | 0.0962 | 0.1018 |
| 4th, minutes 43 to 47 | 0.0600 | 0.0617 | 0.0559 | 0.0593 |
| Last minute | 0.0136 | 0.0157 | 0.0117 | 0.0158 |
| Overtime | 0.1457 | 0.1536 | 0.2053 | 0.2165 |

Calibration, all states:

| Bin | 2025-26 states | Predicted | Home won | 2026-27 states | Predicted | Home won |
|---|---|---|---|---|---|---|
| 0.0-0.1 | 7,823 | 0.027 | 0.033 | 1,989 | 0.028 | 0.037 |
| 0.1-0.2 | 3,753 | 0.151 | 0.188 | 1,105 | 0.151 | 0.170 |
| 0.2-0.3 | 4,292 | 0.252 | 0.284 | 1,319 | 0.251 | 0.268 |
| 0.3-0.4 | 4,962 | 0.351 | 0.377 | 1,500 | 0.351 | 0.349 |
| 0.4-0.5 | 5,640 | 0.450 | 0.484 | 1,758 | 0.452 | 0.428 |
| 0.5-0.6 | 5,770 | 0.550 | 0.575 | 1,764 | 0.550 | 0.491 |
| 0.6-0.7 | 5,619 | 0.650 | 0.650 | 1,589 | 0.649 | 0.595 |
| 0.7-0.8 | 5,547 | 0.750 | 0.774 | 1,486 | 0.749 | 0.709 |
| 0.8-0.9 | 5,275 | 0.849 | 0.852 | 1,285 | 0.849 | 0.826 |
| 0.9-1.0 | 10,668 | 0.973 | 0.973 | 2,696 | 0.973 | 0.971 |

The middle bins lean toward the home team in 2025-26 (home teams won 55.5%) and away from it this season (51.2%). The
largest gaps by state: in 2025-26, home teams given 10% to 30% with 5 to 12 minutes left won 27.9% (predicted 19.4%,
1,031 states).

Refitting the spread, the time exponent and the possession value on one season and testing on the other changes nothing:
0.1607 with the 2025-26 fit on this season, 0.1491 with this season's fit on 2025-26.

## Sanity checks
- The changes add up: for every game, the sum of $\Delta_i$ equals the final value minus $W_0$ to machine precision.
- The last row equals the result in 341 of 342 games; the exception is a game whose play-by-play score is wrong (below).
- Credited WPA does not add up to the team's change. Plays without a player (timeouts, period ends, team rebounds,
  substitutions) carry the rest: 6.8 win-probability points per game on average, a median 9% of a game's total movement.
- Clock parsing handles "12:00" and sub-minute "4.0" forms; overtime periods use their own clock and $\tau$ is small, so
  the spread there is about a third of a full game's.

## Errors found in this review
- Wrong scores in the play-by-play (findings 4). 13 games end with a score different from the final (401909869: the curve
  ends at 0% for the team that won 127-125), and 54 games have a running score that goes down at least once. On
  free-throw rows the home score often repeats an earlier value. In 401909977 two free throws were each credited with
  swings of 72 and 80 points and a timeout with +70. Ordering rows within a clock does not fix it; rebuilding the running
  score from each scoring play's team and points matches the final in 341 of 342 games, removes every backwards step and
  cuts games with a single play over 50 points from 7 to 5 (`ordering_fix_test.py`). Could publish; none of the 13 games
  had a recap. Open.
- The curve does not start at the printed pregame chance (findings 7): $W_0$ uses a spread of 16, the header 13.3. Mean
  gap 2.06 points, largest 4.46. Scaling the pregame edge by 16/13.3 inside `ingame` makes them equal and improves
  Brier from 0.1489 to 0.1476 (2025-26) and 0.1607 to 0.1600 (this season) (`ingame_prescale.py`). Published. Open.
- The validation printed by `python nba/models.py` uses full-season ratings, so its calibration table, and the copy on
  the public Methods page, are in-sample. Cosmetic. Open.
- The public Methods page gives the possession value as 1.1 points; the code uses 0.55 (`nba/models.py:172`). Open.

## Limitations
No timeouts, fouls to give, bonus situations or lineup strength; possession is inferred from play types and can be wrong
after unusual sequences; the actor-only WPA rule leaves assists, steals, blocks and defense uncredited. The pregame term
inherits model 13's shrinkage, which the scaling above partly undoes.

## Improvements tested and proposed
1. Rebuild scores from scoring plays in `models.plays()` and hold a recap whose rebuilt final does not match. Tested.
2. Scale the pregame edge so the curve starts at the pregame chance. Tested, -0.0013 Brier on 2025-26.
3. When the shared rating (model 13 paper) ships, use its margin and scale by 16/11.5 the same way.
4. Not tested: a possession-level model with a time-varying spread fitted directly on the 2025-26 states, and splitting
   WPA on steals, blocks and assisted shots.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/ingame_check.py        # about 2 minutes
python nba/review/ingame_tables.py
python nba/review/ingame_prescale.py
python nba/review/ordering_fix_test.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
