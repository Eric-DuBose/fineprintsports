# Deserve to Win (NHL shot replay)

Model 4 in the registry. Code: `nhl/game/gamedata.py:168-174` (the replay), `nhl/game/recap.py:38`, `495` and
`501-505` (the meter, the sentence and the verdict line), `recap.py:617` (facts file). Review: December 9, 2026.

## Summary
Deserve to Win replays every unblocked, non-empty-net shot of a game with its FP-xG as the chance of a goal and
reports how often each team wins. The replay's spread is right: across 7,055 games the actual goal difference lands
where the replay says it should (standardized SD 1.009; 79.1% of games inside the central 80%). As a measure of which
team played better, a team's average Deserve to Win over half a season predicts its points percentage in the other
half about as well as its xG share does (r = 0.678 for both, odd against even games), and better than its actual
points percentage (0.588), though the interval on that gain touches zero. Two things make the published number less
precise than its one decimal suggests: the 10,000-replay simulation is off the exact value by 0.38 points (SD), and
small, arbitrary changes to the xG model (its random seed) move it by 1.3 points on average and change the verdict line
in 9% of games. Production also runs an xG model trained on all seasons, not the documented one; that moves the number
by 2.6 points on average and changes the verdict line in 18% of games. As of December 9 the recap computes the
value exactly and uses the documented xG window; the xG seed sensitivity remains.

## What it feeds
The Deserve to Win meter on the recap graphic, the sentence "Replaying every shot at league-average goaltending, X
wins N% of the time", the verdict line ("X carried the play" at 70% or more, "X had the better of it" at 57% to 70%,
"A coin flip on the shots" below 57%), the faceoff-impact story (model 7 reruns the replay without shots off won
draws), and `deserve_to_win_pct` in the facts file.

## Data
FP-xG for every unblocked shot in the game (see the FP-xG paper). For this review, every game from 2021-22 to
December 8, 2026, each season scored by an xG model that never saw it (`nhl/review/common.py`, `oos_shots`).

## The model
Let $p_1, \dots, p_{n_H}$ be the home team's shot probabilities and $q_1, \dots, q_{n_A}$ the away team's. The replayed
goal counts are

$$
G_H = \sum_{i=1}^{n_H} B_i, \quad B_i \sim \operatorname{Bernoulli}(p_i), \qquad
G_A = \sum_{j=1}^{n_A} C_j, \quad C_j \sim \operatorname{Bernoulli}(q_j),
$$

all independent, so each is a Poisson-binomial count. A tie goes to the home team with probability $\pi_{OT}$, the
home win rate in games decided in overtime or a shootout (0.528 over all seasons in our data):

$$
\mathrm{DTW}_H = P(G_H > G_A) + \pi_{OT}\, P(G_H = G_A), \qquad \mathrm{DTW}_A = 1 - \mathrm{DTW}_H.
$$

Until December 9 production estimated this with 10,000 simulated replays from a fixed seed. It now computes it
exactly (`gamedata.deserve`): the probability mass function of each count is the convolution of its shots' two-point
distributions,

$$
f_H = \bigotimes_{i=1}^{n_H} (1 - p_i,\ p_i), \qquad
\mathrm{DTW}_H = \sum_{a > b} f_H(a) f_A(b) + \pi_{OT} \sum_{a} f_H(a) f_A(a),
$$

which is cheap to compute for any game's shot count. The review uses the exact value throughout.

Replaying shot outcomes with xG as the probability is a common public device for "who deserved to win"; it asks what
the result looks like with league-average finishing and goaltending at both ends.

## Assumptions
- Shots are independent. A rebound only exists because the previous shot was saved, so the replay double counts
  rebound chances a little.
- FP-xG is calibrated. It runs high on tips, rebounds and shots within 10 feet (see the FP-xG paper).
- Shot volume is taken as given, including score effects: a team that leads early tends to give up more shots late.

## Validation
`python nhl/review/dtw_review.py` (output `/tmp/nhl-review/dtw.md`) and `python nhl/review/dtw_seed_review.py`
(output `/tmp/nhl-review/dtw_seed.md`).

Deserve to Win is not a forecast of the winner of the game it describes, so scoring it against the winner is the wrong
test. Two tests fit what it claims.

### Is the replay's spread right?
If xG is calibrated and shots are independent, the actual goal difference (empty-net goals left out) should look
like a random draw from the game's own replay distribution. The randomized probability integral transform (Czado,
Gneiting and Held 2009) should then be uniform. All seasons, 7,055 games:

| PIT decile | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Share of games | 10.8% | 10.1% | 9.7% | 10.1% | 10.2% | 9.2% | 10.2% | 9.9% | 9.8% | 10.1% |

The standardized goal difference (actual minus expected, over the replay SD) has mean -0.017 and SD 1.009, and 79.1%
of games fall inside the replay's central 80%. By season:

| Season | Games | SD of standardized difference | Goals | xG |
|---|---|---|---|---|
| 2021-22 | 1,312 | 0.992 | 7,674 | 7,759 |
| 2022-23 | 1,312 | 0.985 | 7,810 | 8,038 |
| 2023-24 | 1,312 | 1.060 | 7,639 | 7,517 |
| 2024-25 | 1,312 | 1.041 | 7,377 | 7,426 |
| 2025-26 | 1,312 | 0.990 | 7,578 | 7,917 |
| 2026-27 | 495 | 0.937 | 2,939 | 2,957 |

### Does it say who played better?
A measure of who deserved to win should predict future results better than the results themselves. For each of the
160 full team-seasons from 2021-22 to 2025-26, the team's average Deserve to Win in one set of games is correlated with
its points percentage in the other set. Intervals are 95% bootstrap intervals over team-seasons.

| Split | Predictor | r with other half's points % | 95% interval |
|---|---|---|---|
| Odd vs even games | Average Deserve to Win | 0.678 | 0.587 to 0.761 |
| Odd vs even games | xG share | 0.678 | 0.584 to 0.761 |
| Odd vs even games | Goal share | 0.604 | 0.482 to 0.694 |
| Odd vs even games | Points % | 0.588 | 0.490 to 0.670 |
| Odd vs even games | Win % | 0.582 | 0.471 to 0.673 |
| First half vs second half | Average Deserve to Win | 0.635 | 0.540 to 0.718 |
| First half vs second half | xG share | 0.635 | 0.545 to 0.722 |
| First half vs second half | Goal share | 0.669 | 0.573 to 0.745 |
| First half vs second half | Points % | 0.684 | 0.592 to 0.758 |
| First half vs second half | Win % | 0.699 | 0.622 to 0.769 |

Deserve to Win minus points %: +0.089 (interval -0.002 to +0.184) on odd and even games, and -0.047 (-0.120 to
+0.031) from the first half to the second. The odd and even split is the cleaner test of what a measure says about a
team, because both halves come from the same weeks; the first-to-second half split also picks up trades, injuries and
schedule, which help measures built on recent results. Deserve to Win carries the same information as xG share,
and on games from the same stretch it describes team quality at least as well as the standings do.

### Against the actual winner, for reference
All seasons: Brier 0.2426 (coin 0.2500, home rate 0.2487). The team below 50% won 40.5% of games. The calibration
table below is expected to be flat at the ends, because finishing and goaltending are left out on purpose.

| Home Deserve to Win | Games | Mean | Home won |
|---|---|---|---|
| 0 to 20% | 276 | 0.154 | 0.279 |
| 20 to 35% | 979 | 0.284 | 0.408 |
| 35 to 50% | 1,732 | 0.430 | 0.467 |
| 50 to 65% | 1,897 | 0.574 | 0.557 |
| 65 to 80% | 1,515 | 0.720 | 0.649 |
| 80 to 100% | 656 | 0.856 | 0.698 |

By season, 2021-22 to 2026-27: AUC 0.661, 0.651, 0.601, 0.601, 0.603 and 0.703; Brier 0.232, 0.237, 0.251, 0.250,
0.252 and 0.220. In three seasons the Brier score is no better than a coin's 0.250, which is what a measure that leaves
out finishing should do when scored as a forecast. `nhl/game/VALIDATION.md` quotes only the 2026-27 season, the best
of the six.

### How precise is the published number?

| Source of error | Effect on home DTW (points) | Verdict line changes |
|---|---|---|
| 10,000 simulated replays vs exact (2026-27) | SD 0.378, largest 1.33; 19.6% of games off by 0.5 or more | 8 of 495 games |
| Same simulation, 20 different seeds (60 games) | SD 0.40 per game | |
| xG model random seed 1 instead of 7 | mean absolute 1.34, largest 5.58 | 45 of 495 games |
| Production's all-seasons xG instead of the documented model | mean absolute 2.55, largest 13.48 | 88 of 495 games |
| Rebound-aware replay (a rebound cannot happen after a goal) | mean +0.05, mean absolute 0.45, largest 3.73 | not computed |

The simulation error has a mean of -0.106 points across games, larger than chance would give for independent errors
(SD 0.378 over 495 games). With a fixed seed and the same number of replays, every game is played with the same
matrix of random numbers, so the errors are shared across games; this is consistent with that. The verdict lines on
the recap rest on thresholds (57% and 70%) that sit inside these error bands for a fair share of games. Over all
seasons, 25.5% of games are below 57% for the stronger side, 40.0% between 57% and 70%, and 34.5% above.

## Sanity checks
- On the 15 saved target games the production simulation and the exact value differ by 0.40 points on average
  (largest 0.85) (`recap_facts_review.py`).
- The replayed totals match the goals: non-empty-net goals and xG agree within 5% in every season (table above;
  the widest gap is 2025-26, 7,578 goals on 7,917 xG).

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Production xG is trained on every season, not the documented three-season window. Moves home DTW by 2.55 points on average and the verdict line in 88 of 495 games. | `gamedata.py:86`, `live.py:117` | wrong number published (the method page describes a different model from the one that ran) | fixed Dec 9: `xg.window` in `gamedata.py` and `live.py`. Recaps from Dec 10 on move by the amounts above; posted recaps are not redone |
| The NHL validation table on the methods page contains NFL numbers (its rows have seven columns, and its game counts sum to 284 and 192, the NFL counts quoted below it). | `site/src/content/methods/deserve-to-win.md:45-55` | wrong number published | fixed Dec 9: the page now shows the NHL replay calibration and split-half checks from `validate.py`; the NFL table moved under its own heading |
| Methods page: $\pi_{OT} = 0.524$; production computes it from the data each run (0.528 on all seasons now). | same file, line 26 | cosmetic | fixed Dec 9: the page says it is recomputed each run (0.528 on Dec 8 data) |
| Monte Carlo with a fixed seed where an exact value is cheap. | `gamedata.py:169-173` | could publish a wrong number (verdict line in 8 of 495 games) | fixed Dec 9: exact convolution (`gamedata.deserve`), identical to this review's exact value on 200 random test games (largest difference 0.0); the recap panel now says "Every shot replayed" instead of "10,000 replays" |
| `nhl/game/validate.py` scores Deserve to Win against the actual winner. That is a reference number, and the published AUC (0.70) is the best of six seasons. | `validate.py` DTW section | cosmetic (misleading validation) | fixed Dec 9: `validate.py` now reports replay calibration on the three forward-scored seasons (SD 1.004 over 3,119 games, 79.3% inside the central 80%) and the odd/even split half on 2024-25 and 2025-26 (64 team-seasons: average DTW 0.579, xG share 0.587, points % 0.432); the result against the winner stays as a reference line only |

## Limitations
- League-average finishing at both ends by design: a team with elite shooters or an elite goalie will look like it
  deserved less than it got, every night.
- Shot independence, score effects and xG's own blind spots (no pre-shot movement in public data) carry straight into
  the replay.
- The number is sensitive to the xG model at the level of one or two points, so the decimal on the meter is noise.

## Improvements
Measured by this review, ranked by gain per hour:

1. Done December 9. Compute the value exactly (an hour, including tests). Removes the 0.38-point simulation error and 8 verdict changes
   per 495 games. The charts that use replays can draw from the exact distribution.
2. Done December 9. Use the documented xG model (under an hour). Removes a 2.55-point average shift and puts the published method and
   the running code back in agreement.
3. Held for Eric. Average several xG fits with different seeds, or round the published number to whole percent (an hour). Seed noise
   alone moves the verdict in 45 of 495 games; averaging five fits would cut that SD by about $\sqrt{5}$ (not measured).
4. Rebound-aware replay: mean absolute change 0.45 points, about the size of the simulation noise. Not worth the
   added complexity now.
5. Done December 9. Replace the methods-page table and `validate.py` test with the PIT and split-half tests above.

## How to reproduce
```
python nhl/review/xg_review.py        # caches the production-style xG model (section 6 needs it)
python nhl/review/dtw_review.py       # /tmp/nhl-review/dtw.md
python nhl/review/dtw_seed_review.py  # /tmp/nhl-review/dtw_seed.md
```

## Version history
- 1.0 (Dec 7, 2026): NHL version added.
- Review (December 9, 2026): replay calibration, predictive test, precision of the published number, two published
  errors on the methods page.
- 1.1 (2026-12-09): exact value in production; documented xG window; `validate.py` tests replaced; methods page
  table corrected.

## References
- Czado, C., Gneiting, T. and Held, L. (2009). Predictive model assessment for count data. *Biometrics* 65(4),
  1254-1261.
