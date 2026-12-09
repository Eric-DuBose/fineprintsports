---
title: "NFL expected points, EPA and field goals"
dek: "What a down-and-distance is worth in points, how much each play changed it, and how makeable each kick was."
sport: nfl
version: "1.2"
updated: 2026-12-09
order: 30
---

## Summary
Expected points (EP) put a value on every snap: given the down, distance, field position and clock, how many points
does the offense expect the *next* score in the half to be worth? Expected points added (EPA) is the change in EP
caused by a single play. Every offense, defense and player number on our NFL recaps is built on our own EP model, fit
on four seasons of NFL play-by-play. We also fit a field-goal make model and a leverage index.

## Notation
| Symbol | Meaning |
|---|---|
| $\mathbf{s}$ | Pre-snap state of a play |
| $Y$ | Value of the next score in the half, from the offense's side |
| $\mathcal{Y} = \{7, 3, 2, 0, -2, -3, -7\}$ | Possible values of $Y$ (0 = no more scoring in the half) |
| $\mathrm{EP}(\mathbf{s})$ | Expected points of state $\mathbf{s}$ |

## Expected points
The model estimates the probability of each next-score outcome and takes the expectation:

$$
\mathrm{EP}(\mathbf{s}) = \sum_{y \in \mathcal{Y}} y \cdot \Pr(Y = y \mid \mathbf{s}).
$$

The next score is found by walking each half backward from its end: a touchdown is 7 for the team that scored it,
a made field goal 3, a safety 2 for the team that scored it (almost always the defense; on a punt muffed into the
receiving team's own end zone, the punting team), and each earlier play is labeled with the next score relative to its
own offense (positive if the same team scores next, negative if the opponent does). Plays are put in game order
(quarter and clock) first, since the feed sometimes logs a play late.

**State features:** yards to the end zone, down, yards to go and its logarithm, a goal-to-go flag, seconds left in the
half, each team's timeouts, and a second-half flag.

**Model:** a gradient-boosted multiclass classifier (scikit-learn `HistGradientBoostingClassifier`; learning rate 0.05,
200 trees, 31 leaves, at least 1,000 plays per leaf, an L2 penalty of 10 on leaf values, no early stopping) minimizing
multinomial log loss. The large leaves and the penalty keep rare outcomes such as a safety from getting large
probabilities in small corners of the field. Training data: every scrimmage,
punt and field-goal snap of the 2022 through 2025 regular and postseasons from nflverse. Yurko, Ventura and Horowitz
(2019) use the same seven-outcome structure with a multinomial logistic regression; boosting lets the effect of
field position bend with down and clock without hand-made interactions.

## Expected points added
For play $k$ by offense $T$ in a half, with next scrimmage play $k'$:

$$
\mathrm{EPA}_k =
\begin{cases}
7 - \mathrm{EP}_k & \text{offensive touchdown} \\
-7 - \mathrm{EP}_k & \text{defensive touchdown} \\
3 - \mathrm{EP}_k & \text{made field goal} \\
-2 - \mathrm{EP}_k & \text{safety against the offense} \\
2 - \mathrm{EP}_k & \text{safety for the offense (punt muffed into the end zone)} \\
0 - \mathrm{EP}_k & \text{last play of the half} \\
\mathrm{EP}_{k'} - \mathrm{EP}_k & \text{same offense on } k' \\
-\mathrm{EP}_{k'} - \mathrm{EP}_k & \text{possession changes}
\end{cases}
$$

Kickoffs after scores are not modeled as separate states; the 7 for a touchdown is the conventional value with the
extra point assumed.

**Check against the public standard.** On every 2026 pass and run, our EPA correlates with nflverse's published EPA
at $r \approx 0.97$, with a similar league mean. Scored on seasons it never saw (each refit on the four seasons
before), our model predicts the next score with lower log loss than nflverse's in four of the six seasons 2020 to
2025 and in 2026; nflverse's is slightly closer in squared error. The difference is mostly our simpler treatment of kickoffs and
two-point tries.

## Success, explosive plays and units
A play is a *success* when $\mathrm{EPA} > 0$. A pass of 20+ yards or a run of 10+ is *explosive*. Unit numbers on the
recap are averages per play: offense EPA per play, defense EPA allowed per play. Special teams combine field-goal points
over expected (below) with average drive start.

## Field-goal make probability
For kick distance $x$ in yards,

$$
\Pr(\text{make} \mid x) = \sigma(\alpha + \beta_1 \tilde x + \beta_2 \tilde x^2), \qquad \tilde x = \min\Big(x,\ -\frac{\beta_1}{2\beta_2}\Big), \qquad \sigma(u) = \frac{1}{1 + e^{-u}},
$$

fit by logistic regression on every 2022-2025 attempt. Current estimates: $\alpha = 8.69$, $\beta_1 = -0.224$,
$\beta_2 = 0.00142$, giving 96% at 30 yards, 87% at 41, 74% at 50, 67% at 54 and 59% at 60. The curve bottoms out at
79 yards and is held flat from there, so a longer kick is never rated easier than a shorter one. No kick on record is
that long. Field-goal points over
expected for a kicker is $\sum 3\,(\text{made} - \Pr(\text{make}))$.

## Leverage index
How much is riding on this snap? We fit a gradient-boosted regression of $|\mathrm{WPA}|$ on the pre-snap state
(win probability, seconds left, score difference, down, distance, field position, timeouts) and divide by the league
mean:

$$
\mathrm{LI}(\mathbf{s}) = \frac{\mathbb{E}\,[\,|\mathrm{WPA}| \mid \mathbf{s}\,]}{\mathbb{E}\,|\mathrm{WPA}|}, \qquad \mathbb{E}\,|\mathrm{WPA}| = 0.0255 .
$$

LI = 1 is an average snap; LI = 4 means four times the usual win probability is at stake. This follows Tango's
leverage index for baseball.

## Limitations
- No team strength, weather or roster in EP: it is the value of the situation for an average team.
- Penalties are credited to the play on which they occur.
- The field-goal model ignores weather, altitude and the kicker, and it rates kicks of 60 yards and more as easier
  than they have been: a curve that falls faster at long range fit those kicks better but predicted the much more
  common 40 to 60 yard kicks worse on seasons it had not seen, so we kept the curve.

## Reproduce
`nfl/models.py` trains all three models and writes `data/house_models.pkl`.

## Changelog
- **1.2 (Dec 9, 2026):** the expected-points model is refit with larger leaves and a penalty (200 trees, at least
  1,000 plays per leaf, L2 penalty 10). On every season from 2020 to 2026, refit on the four seasons before, it
  predicts the next score better than the earlier setting, and it no longer gives a defensive safety a large chance
  far from the end zone. Every EPA number on recaps built from today on uses it. The field-goal curve is held flat
  past 79 yards.
- **1.1 (Dec 9, 2026):** a safety on a punt is credited to the team that scored it (it was always charged to the
  offense of the play). No 2026 play is affected so far; the training labels change at the next retrain, which also
  puts plays in game order before labeling.
- **1.0 (Dec 2026):** first published version.
- **1.0.1 (Dec 8, 2026):** EP now also feeds our own win-probability model and the special-teams credit; see *NFL win
  probability, swing plays and player credit*.

## References
- Burke, B. (2014). Expected points and EPA explained. *Advanced Football Analytics.*
- Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in football. *Journal of Quantitative Analysis in Sports* 15(3), 163-183.
- Carl, S. and Baldwin, B. nflfastR: functions to efficiently access NFL play by play data. R package, nflverse.
- Tango, T. M., Lichtman, M. and Dolphin, A. (2007). *The Book: Playing the Percentages in Baseball.* (Leverage index.)
- Ke, G. et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. *NeurIPS 30.*
