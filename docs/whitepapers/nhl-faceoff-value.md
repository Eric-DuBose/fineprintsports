# Faceoff value

Model 7 in the registry. Code: `nhl/game/validate.py` (season table), `nhl/game/gamedata.py:242-269` (per-game dots
and impact), `nhl/game/recap.py` (`fo_story`). Review: December 9, 2026.

## Summary
Winning a draw gives a team the puck for a moment. We measure what that moment is worth with expected goals: the net
FP-xG the winner creates in the 20 seconds after the draw, compared with what the same team nets when it loses a draw
at the same spot. Over six seasons the swing is worth one goal for every 54 to 75 extra wins (this season 75, with a
95% interval of 64 to 91), more in the offensive zone and very little at center ice. Two problems: the season table
counts shots taken in the same second as the draw, which are mostly the shot that caused the stoppage, and the
per-game "did the draw drive it?" headline rests on two Monte Carlo runs whose noise changes the headline in about one
game in ten. Both were fixed on December 9: the season figure is now 66 wins per goal (shots in the draw's second left
out, xG with the corrected rush flag) and the per-game impact is computed exactly. Both were fixed on December 9: the season figure is now 66 wins per goal (shots in the draw's second left
out, xG with the corrected rush flag) and the per-game impact is computed exactly.

## What it feeds
The recap's faceoff rink (draws won by dot, xG within 10 seconds of each team's wins), the faceoff headline and
sentence (`fo_story`), `faceoff_impact_win_chance_points_to_away` in the facts file, the "winner came N seconds after
a won draw" line, and the Methods page figure of about 73 wins per goal.

## Data
NHL play-by-play, 2021-22 to 2026-27 (through December 8, 2026): every faceoff outside the shootout (28,302 this
season, about 74,000 in each full season) and every unblocked shot with out-of-sample FP-xG (see the FP-xG paper). The
faceoff zone code is written from the winner's view; this review checked it against the coordinates and the attacking
direction and it agrees on 100% of draws.

## The model
For draw $f$ at time $t_f$, won by team $W_f$, with the next draw at $t_{f+1}$, the window is
$\mathcal{W}_f = (t_f,\ \min(t_f + 20\text{ s},\ t_{f+1})]$ and the winner's net xG is

$$N_f = \sum_{i \in \mathcal{W}_f,\ \text{team}_i = W_f} \hat p_i - \sum_{i \in \mathcal{W}_f,\ \text{team}_i \ne W_f} \hat p_i .$$

Grouping draws by zone $z \in \{O, N, D\}$ from the winner's view, with means $\bar N_z$: losing an offensive-zone
draw is the same event as the other team winning a defensive-zone draw, so the value of winning instead of losing is

$$
V_O = V_D = \bar N_O + \bar N_D,\qquad V_N = 2\,\bar N_N,\qquad \bar V = \frac{\sum_z n_z V_z}{\sum_z n_z},\qquad
\text{wins per goal} = 1/\bar V .
$$

The swing compares the same team at the same dot under both outcomes, which removes the dot's own value (an offensive
zone draw is worth something to both sides).

Per game, the recap removes every shot taken within 20 seconds after a team's own won draw (and before the next draw),
replays the game without those shots (Deserve to Win, model 4) and reports the difference in each team's chance.
Since December 9 both Deserve to Win values are exact, so the difference carries no simulation noise. The recap's
"an edge worth about X goals" line divides the draw margin by the season figure (`gamedata.FO_WINS_PER_GOAL`, 66).
Since December 9 both Deserve to Win values are exact, so the difference carries no simulation noise. The recap's
"an edge worth about X goals" line divides the draw margin by the season figure (`gamedata.FO_WINS_PER_GOAL`, 66).

## Assumptions
- 20 seconds captures most of a draw's effect. The window test below shows the value keeps growing slowly to 45
  seconds, so this is a convention.
- Who wins a draw is not otherwise related to the chances that follow. It is: better teams win more draws and create
  more chances anyway, so the swing is an upper bound on the causal value.

## Validation
`python nhl/review/faceoff_review.py` (output `/tmp/nhl-review/faceoff.md`), validate.py's rules, 20-second window,
95% intervals from 300 bootstrap resamples of games:

| Season | Draws | Swing, offensive zone | Swing, neutral | Swing, all draws | Wins per goal | 95% interval |
|---|---|---|---|---|---|---|
| 2021-22 | 74,251 | 0.0196 | 0.0094 | 0.0165 | 61 | 56 to 67 |
| 2022-23 | 74,659 | 0.0218 | 0.0090 | 0.0180 | 56 | 52 to 61 |
| 2023-24 | 74,188 | 0.0223 | 0.0092 | 0.0184 | 54 | 51 to 59 |
| 2024-25 | 74,296 | 0.0192 | 0.0060 | 0.0152 | 66 | 60 to 73 |
| 2025-26 | 73,496 | 0.0193 | 0.0087 | 0.0160 | 62 | 57 to 69 |
| 2026-27 | 28,302 | 0.0172 | 0.0050 | 0.0134 | 75 | 64 to 91 |

The Methods page's "about 73" was computed on 481 games of this season; this season is at the high end of the six,
and the earlier seasons put the figure nearer 55 to 65.

After the fix (`python nhl/game/validate.py`, December 9, 495 games, 28,302 draws): 66 wins per goal (offensive and
defensive zones 56, neutral 115). The window change alone moves the review's xG from 75 to 69, exactly as in the table
below; the retrained xG with the corrected rush flag (FP-xG paper) moves it the rest of the way to 66, because the old
flag marked a team's shots right after it lost a draw in its own offensive zone as rushes.

After the fix (`python nhl/game/validate.py`, December 9, 495 games, 28,302 draws): 66 wins per goal (offensive and
defensive zones 56, neutral 115). The window code alone moves the review's xG from 75 to 69, exactly as in the table
below; the retrained xG with the corrected rush flag (FP-xG paper) moves it the rest of the way to 66, because the old
flag marked shots right after a lost offensive-zone draw as rushes.

Window and boundary, 2026-27:

| Window | Wins per goal, counting shots in the draw's own second | Not counting them |
|---|---|---|
| 10 s | 105 | 94 |
| 20 s | 75 | 69 |
| 30 s | 71 | 66 |
| 45 s | 65 | 61 |

Five-on-five draws only: swing 0.0093, 107 wins per goal. Much of the average value comes from draws on special teams.

## Sanity checks
- Zone codes agree with coordinates on every draw.
- The swing is positive in every zone and every season, and largest in the offensive and defensive zones, as expected.
- Recap impact, 2026-27: the exact difference in win chance averages 4.89 points in absolute value (90th percentile
  10.58).

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| The season table counts shots in the same clock second as the draw (`ts >= t0`). The shot that caused the stoppage is logged in the same second as the draw that follows it, so these are mostly pre-draw shots. Excluding them moves this season from 75 to 69 wins per goal. `gamedata.py:260` already uses `>`. | `nhl/game/validate.py:97` | wrong number published (Methods page) | fixed Dec 9: `validate.py` uses `>` like `gamedata.py`. Methods page 73 to 66 (69 from the window alone, 66 with the retrained xG); the recap's "edge worth about X goals" line used a hard-coded 73 and now reads `gamedata.FO_WINS_PER_GOAL` (66) |
| The recap impact is the difference of two independent 10,000-replay Monte Carlo runs. Against the exact value its error has SD 0.51 points (largest 1.74), and the headline category (under 2, 2 to 5, over 5 points, and which team) differs from the exact one in 52 of 495 games (10.5%). | `gamedata.py:268-269`, `recap.py:327-353` | could publish wrong | fixed Dec 9: both values exact (`gamedata.deserve`); matches the review's exact computation to machine precision |

## Limitations
- Selection: draw winners are on average the better team, so part of the swing is team quality.
- The window ends at the next draw, so an icing right after a won draw cuts the window short for both teams.
- Per game, removing the chances off won draws is a counterfactual of "those chances never happened", which is not the
  same as "the draw was lost" (the opponent's chances off that loss are not added). The sentence on the recap says
  "chances off won draws", which matches what is computed.

## Improvements
1. Exact replay for the per-game impact: done December 9.
2. Window by event order instead of clock seconds: the December 9 fix drops shots in the draw's own second instead,
   which removes the same pre-draw shots.
3. Report a pooled multi-season figure on the Methods page with its interval rather than the current season alone.
4. Control for team quality (for example, compare each team's wins and losses at the same dot against the same
   opponent), which would turn the upper bound into an estimate. Not tested.

## How to reproduce
```
python nhl/review/faceoff_review.py    # about 10 minutes; writes /tmp/nhl-review/faceoff.md
```

## Version history
- 1.0 (Dec 7, 2026): first version.
- Review (December 9, 2026): six-season table with intervals, window and boundary tests, Monte Carlo error.
- 1.1 (2026-12-09): same-second shots left out (66 wins per goal on Dec 8 data); exact per-game impact; the recap reads
  the figure from one constant.
