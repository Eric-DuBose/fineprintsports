# In-game win probability and WPA

Model 16 in the registry. Code: `nba/models.py` (`secs_left`, `ingame`, `player_wpa`, `stints`), used by `nba/recap.py`
(swing chart, "The swings", winner's low point, WPA column) and by the swing measures of model 20. Review: December 9,
2026. Review scripts: `nba/review/ingame_check.py`, `ingame_tables.py`, `ingame_prescale.py`, `ordering_fix_test.py`,
`audit_checks.py`.

## Summary
After every play the recap gives the home team a win chance from the score, the time left, who has the ball, pending
free throws and the pregame rating edge, treating the rest of the game as a random walk. Each player is credited with the
change in win chance on the plays he made. Scored once per game minute, it is clearly better than a score-and-time model
fitted on another season (Brier 0.1458 against 0.1633 on 2025-26, 0.1552 against 0.1720 this season) and close to
calibrated in the tails; most of the edge comes from the pregame term. Since December 9 that term is the shared pregame
margin of models 13 and 14 (scaled by 16/11.5), which improved Brier from 0.1476 to 0.1458 on 2025-26 and from 0.1597 to
0.1552 this season. The review found two problems that mattered more
than the model's form, and both were fixed on December 9. The play-by-play scores were wrong on some rows (13 of 342
finals disagreed with the box score, and 54 games had a score that went backwards), which created false swings; the
running score is now rebuilt from the scoring plays, which matches the final in 341 of 342 games, and the recap is held
for the one that does not. The curve started 2 points (up to 4.5) away from the pregame chance printed above it; the
pregame edge is now scaled so the two are equal, which also improved accuracy (Brier 0.1489 to 0.1476 on 2025-26).

## What it feeds
The recap's "How it swung" chart, the five numbered swings with before and after chances, the "Winner's low point" chip,
the WPA column of the rotation table, the facts file the story writer uses (captions such as "Golden State had a 13%
chance with 4:25 left"), and the swing and rarity measures (model 20).

## Data
ESPN play-by-play for each final (`nba/data/plays.csv.gz`): period, clock, team, play type, text, running score, scoring
flag and points, shooting flag and points attempted, first two players. For validation, the full 2025-26 regular season
in the same fields from the sportsdataverse-data GitHub releases (1,230 games). Since December 9, `models.plays()`
replaces the feed's running-score columns with a running sum of each scoring play's points by team, in file order
(the feed's values are kept as `home_score_feed` and `away_score_feed`), and `nba/recap.py` exits before rendering, with
a "HELD" message, when that rebuilt final differs from the official final.

## The model
Let $t$ be seconds left (regulation: $(4 - \text{period}) \cdot 720$ plus the clock; overtime: the clock only),
$\tau = \max(t, 1)/2880$, $M$ the home margin, $c \in \{+1, 0, -1\}$ possession (home ball, loose or dead, away ball),
$F$ the expected points of free throws still to come in a trip (0.77 per attempt, signed for the shooting team), and
$\mu_0$ the pregame expected home margin the recap prints, from `predict.pregame` (model 13's shared rating with
back-to-backs, minus model 14's injury costs when the day's report was cached). Then

$$
\mu = M + F + c \cdot 0.55\sqrt{\min(t/24, 1)} + \mu_0 \frac{16}{11.5} \tau, \qquad
W = \Phi\!\left(\frac{\mu}{16\,\tau^{0.45}}\right),
$$

and at $t = 0$, $W$ is 1, 0 or 0.5 (tied, overtime to come). Possession is read from play types: a made field goal or a
turnover gives the ball to the other team, a rebound to the rebounder's team, a free-throw trip to the defense after the
last shot (the shooting team on a flagrant), a jump ball or the end of a period makes it neutral. A foul that leads into a
free-throw trip adds $F$ before the shots and hands the ball to the defense.

The factor 16/11.5 (`SIGMA_LIVE / SIGMA` in `models.ingame`) makes the curve at the tip equal $\Phi(\mu_0/11.5)$, the
pregame chance the recap header prints. WPA: with $W_0 = \Phi(\mu_0/11.5)$ and $W_i$ after play $i$, the change $\Delta_i = W_i - W_{i-1}$ is credited to the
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
Method: each game's pregame margin is the shared margin built only from games before that date: production
`predict.pregame` this season, and the parametric copy of the shared rating for 2025-26 (prior: half of 2024-25's final
rating; back-to-backs from the schedule; no injuries). States are sampled once per
game minute (the last play at or before each minute mark, overtime minutes included), so long games do not count more.
The baseline is a logistic model on $M/\sqrt{t/60 + 1}$ and $M$, fitted on the other season. Bootstrap intervals below
resample states, which are correlated within a game, so they are too narrow; the differences are many times their
width.

| Season | Games | States | House Brier | Log loss | House without pregame term | Score-and-time baseline |
|---|---|---|---|---|---|---|
| 2025-26 | 1,230 | 59,349 | 0.1458 | 0.4371 | 0.1631 | 0.1633 (log loss 0.4791) |
| 2026-27 to Dec 8 | 342 | 16,491 | 0.1552 | 0.4577 | 0.1711 | 0.1720 (log loss 0.5002) |

History of the house column (`ingame_prescale.py`):

| Version | 2025-26 Brier | This season Brier |
|---|---|---|
| Before Dec 9 (old recap margin, unscaled) | 0.1489 | 0.1605 |
| Dec 9 fixes (old recap margin, scaled 16/13.3, rebuilt scores) | 0.1476 | 0.1597 |
| Dec 9 upgrade (shared margin, scaled 16/11.5), production | 0.1458 | 0.1552 |

The upgrade's difference is -0.0018 on 2025-26 and -0.0046 this season (state-level bootstrap intervals -0.0021 to
-0.0016 and -0.0053 to -0.0039, too narrow because states within a game are correlated, but far from zero). The 2025-26
history file keeps the feed's scores.

By stage of the game, Brier (`ingame_tables.py`):

| Stage | 2025-26 house | 2025-26 baseline | 2026-27 house | 2026-27 baseline |
|---|---|---|---|---|
| 1st quarter | 0.1979 | 0.2328 | 0.2122 | 0.2412 |
| 2nd quarter | 0.1716 | 0.1935 | 0.1873 | 0.2082 |
| 3rd quarter | 0.1366 | 0.1464 | 0.1466 | 0.1584 |
| 4th, first 7 minutes | 0.0963 | 0.1007 | 0.0940 | 0.1009 |
| 4th, minutes 43 to 47 | 0.0595 | 0.0618 | 0.0545 | 0.0586 |
| Last minute | 0.0136 | 0.0156 | 0.0116 | 0.0153 |
| Overtime | 0.1443 | 0.1535 | 0.1832 | 0.2056 |

Calibration, all states:

| Bin | 2025-26 states | Predicted | Home won | 2026-27 states | Predicted | Home won |
|---|---|---|---|---|---|---|
| 0.0-0.1 | 8,073 | 0.027 | 0.034 | 2,117 | 0.029 | 0.032 |
| 0.1-0.2 | 3,861 | 0.151 | 0.187 | 1,289 | 0.151 | 0.157 |
| 0.2-0.3 | 4,201 | 0.251 | 0.265 | 1,253 | 0.251 | 0.261 |
| 0.3-0.4 | 4,458 | 0.351 | 0.377 | 1,254 | 0.351 | 0.358 |
| 0.4-0.5 | 4,877 | 0.451 | 0.464 | 1,402 | 0.450 | 0.406 |
| 0.5-0.6 | 5,266 | 0.551 | 0.561 | 1,562 | 0.550 | 0.492 |
| 0.6-0.7 | 5,235 | 0.650 | 0.636 | 1,463 | 0.650 | 0.558 |
| 0.7-0.8 | 5,366 | 0.750 | 0.739 | 1,471 | 0.749 | 0.659 |
| 0.8-0.9 | 5,876 | 0.851 | 0.838 | 1,584 | 0.850 | 0.802 |
| 0.9-1.0 | 12,136 | 0.971 | 0.964 | 3,096 | 0.971 | 0.967 |

ECE 0.014 (2025-26) and 0.033 (this season). This season the bins from 40% to 90% run 4 to 9 points high: home teams
have won 51.2% of games against 55.4% in 2025-26, and the pregame term carries the usual home edge into the first half.
The largest gaps by state: this season, home teams given 50% to 70% in the first quarter won 52.3% (predicted 60.0%,
1,217 states); in 2025-26, home teams given 10% to 30% with 5 to 12 minutes left won 27.0% (predicted 19.4%, 1,007
states).

Refitting the spread, the time exponent and the possession value on one season and testing on the other does not help:
0.1563 with the 2025-26 fit on this season and 0.1481 with this season's fit on 2025-26, both a little worse than the
house model (the refit search uses the shared margin without the 16/11.5 scaling).

## Sanity checks
- The changes add up: for every game, the sum of $\Delta_i$ equals the final value minus $W_0$ to machine precision.
- The curve's starting value equals the header's pregame chance in all 342 games (largest gap 0.0 points; before the
  fix, mean 2.06 and largest 4.46).
- The last row equals the result in 342 of 342 games (341 before the score rebuild). Game 401910021 ends level with the
  result but its rebuilt score (97-102) is 2 points short of the official final (99-102), so the recap holds it.
- Credited WPA does not add up to the team's change. Plays without a player (timeouts, period ends, team rebounds,
  substitutions) carry the rest: 5.8 win-probability points per game on average (6.8 before the fixes), a median 9% of a
  game's total movement.
- Clock parsing handles "12:00" and sub-minute "4.0" forms; overtime periods use their own clock and $\tau$ is small, so
  the spread there is about a third of a full game's.

## Errors found in this review
- Wrong scores in the play-by-play (findings 4). 13 games end with a score different from the final (401909869: the curve
  ends at 0% for the team that won 127-125), and 54 games have a running score that goes down at least once. On
  free-throw rows the home score often repeats an earlier value. In 401909977 two free throws were each credited with
  swings of 72 and 80 points and a timeout with +70. Ordering rows within a clock does not fix it; rebuilding the running
  score from each scoring play's team and points matches the final in 341 of 342 games, removes every backwards step and
  cuts games with a single play over 50 points from 7 to 5 (`ordering_fix_test.py`). Could publish; none of the 13 games
  had a recap. Fixed Dec 9: `models.plays()` rebuilds the running score for every reader. Finals that disagree with the
  box score went from 13 to 1, games with a backwards step from 54 to 0 (`audit_checks.py`). The one left, 401910021
  (rebuilt 97-102 against the official 99-102), is held: `recap.py` exits with code 3 before rendering and `live.py`
  records it as held so it is never posted.
- The curve does not start at the printed pregame chance (findings 7): $W_0$ uses a spread of 16, the header 13.3. Mean
  gap 2.06 points, largest 4.46. Scaling the pregame edge by 16/13.3 inside `ingame` makes them equal and improves
  Brier from 0.1489 to 0.1476 (2025-26) and 0.1607 to 0.1600 (this season) (`ingame_prescale.py`). Published. Fixed
  Dec 9 in `models.ingame`: the gap is now 0.0 in all 342 games, and with the rebuilt scores this season's Brier is 0.1597.
  The eight published recaps move by up to 2.7 points at the winner's low point (Wizards-Knicks 23% to 21%,
  Raptors-Hornets 41% to 43%, Nets-Bulls 37% to 36%, Celtics-Hawks 50% to 51%).
- The validation printed by `python nba/models.py` uses full-season ratings, so its calibration table, and the copy on
  the public Methods page, are in-sample. Cosmetic. Open: the Methods page now says so plainly and also gives the
  out-of-sample Brier scores above.
- The public Methods page gave the possession value as 1.1 points; the code uses 0.55. Fixed Dec 9 on the page, which
  also now shows the free-throw term and the scaling (16/11.5 since the Dec 9 upgrade).

## Limitations
No timeouts, fouls to give, bonus situations or lineup strength; possession is inferred from play types and can be wrong
after unusual sequences; the actor-only WPA rule leaves assists, steals, blocks and defense uncredited. The pregame term
inherits model 13's shrinkage, which the scaling above partly undoes, and this season's small home edge.

## Improvements tested and proposed
1. Rebuild scores from scoring plays in `models.plays()` and hold a recap whose rebuilt final does not match. Done Dec 9.
2. Scale the pregame edge so the curve starts at the pregame chance. Done Dec 9, -0.0013 Brier on 2025-26.
3. Use the shared pregame margin and scale by 16/11.5. Done Dec 9 (table above).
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
- 1.1 (Dec 9, 2026): scores rebuilt from scoring plays and the pregame scaling are in production; validation tables,
  calibration and sanity checks rerun on the fixed code.
- 2.0 (Dec 9, 2026): the pregame term now uses the shared pregame margin (models 13 and 14) scaled by 16/11.5, so the
  curve starts at the shared chance; the in-game model itself is unchanged. Validation, stage and calibration tables
  rerun on production.
