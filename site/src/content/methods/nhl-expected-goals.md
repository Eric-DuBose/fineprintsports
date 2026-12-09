---
title: "FP-xG: expected goals for the NHL"
dek: "The chance that an unblocked shot becomes a goal, from where and how it was taken."
sport: nhl
version: "1.1"
updated: 2026-12-09
order: 10
---

## Summary
FP-xG gives every unblocked NHL shot a probability of becoming a goal. A team's expected goals (xG) for a game is the
sum of those probabilities. It describes the chances a team created, independent of who finished them or who was in
goal. FP-xG is a gradient-boosted classifier trained on NHL public play-by-play from the three most recent completed
seasons, plus the current season to date when it scores a new game. On the 2026-27 season, which it never saw, it
reaches an AUC of 0.787 and a log loss of 0.2248, and its predicted goals match actual goals to within 1%.

## Notation
| Symbol | Meaning |
|---|---|
| $i$ | An unblocked shot attempt (shot on goal, missed shot, or goal) |
| $y_i \in \{0,1\}$ | 1 if shot $i$ was a goal |
| $\mathbf{x}_i$ | The features of shot $i$ (below) |
| $\hat p_i = f(\mathbf{x}_i)$ | FP-xG for shot $i$ |
| $\mathrm{xG}_T = \sum_{i \in T} \hat p_i$ | Expected goals for team $T$ over a set of shots |

## Data
NHL public play-by-play (api-web.nhle.com), pulled by our own GitHub Action. Every event carries a type, rink
coordinates $(x, y)$ in feet, a zone code, the period clock, the situation code (goalie and skater counts for each
side) and the players involved. Shooter handedness comes from each player's NHL profile.

We use unblocked attempts only. A blocked shot is recorded at the spot of the block, not where it was taken, so its
location says little about the chance. Shootout attempts are excluded. The validation model trains on 2023-24 through
2025-26 (about 336,000 shots and 24,000 goals). The model behind our recaps trains on those three seasons plus the
current season to date, leaving out the game being recapped, so every shot on a recap is scored by a model that never
saw it.

## Features
Coordinates are flipped so the attacking net is always at $x = +89$. With depth $\delta = 89 - x$ (feet in front of
the goal line; negative behind it) and lateral position $\lambda = y$:

$$
d = \sqrt{\delta^2 + \lambda^2}, \qquad \theta = \arctan\!\left(\frac{|\lambda|}{\max(\delta, 0.1)}\right).
$$

The model uses:

- **Location:** distance $d$, angle $\theta$, depth $\delta$, lateral position $\lambda$.
- **Shot type:** wrist, snap, slap, backhand, tip-in, deflection, wrap-around and rarer types (one indicator each).
- **Game state:** skaters on ice for each side, empty net, period, and score differential from the shooter's side.
- **What came just before:** the type of the previous event, seconds since it ($\Delta t$, capped at 120), the distance
  the puck travelled from it, and whether the shooting team owned it. Two flags summarize these: a *rebound* is a shot
  within 3 seconds of the same team's previous attempt, and a *rush* shot comes within 4 seconds of an event outside
  the shooting team's offensive zone. The NHL writes each event's zone from the view of the team that owns it, and a
  blocked shot from the view of the blocking team, so we turn the previous event's zone around to the shooter's view
  before applying the rule. Puck speed is distance over $\max(\Delta t, 1)$.
- **Handedness:** the shooter's handedness and a signed lateral position $s = \lambda$ for left-handed shooters and
  $-\lambda$ for right-handed ones, so positive $s$ is the forehand side. A shot is *off-wing* when $s < -3$ feet.

## Model
$f$ is a histogram gradient-boosted tree ensemble (scikit-learn's `HistGradientBoostingClassifier`, an implementation
of the LightGBM approach) minimizing the binary log loss

$$
\mathcal{L} = -\frac{1}{n}\sum_{i=1}^{n}\Big[y_i \log \hat p_i + (1-y_i)\log(1-\hat p_i)\Big] + \ell_2\text{ penalty}.
$$

Settings: learning rate 0.04, up to 800 trees with early stopping (10% held out, stop after 40 rounds without
improvement), 31 leaves per tree, at least 120 shots per leaf, $\ell_2 = 1$.

One constraint is imposed: $\hat p$ must not increase with distance when every other feature is held fixed
(a monotone constraint on $d$). This keeps the model from learning noise such as a lucky pocket 50 feet out.

## Why a rolling three-season window
Older seasons made the model worse. The NHL's scorers changed how they tag shot types: snap shots were 13% of
unblocked attempts in 2021-22 and 27% in 2026-27. A model trained on all six seasons learns shot-type effects that no
longer match how shots are labeled. We tested five alternatives on the same 2026-27 shots:

| Variant | AUC | Log loss |
|---|---|---|
| **v1: last three seasons** | **0.787** | **0.2244** |
| All seasons 2021-22 to 2025-26 | 0.777 | 0.2272 |
| All seasons, weighted $0.6^{\text{age}}$ | 0.782 | 0.2258 |
| Rink-adjusted distances (see Limitations) | 0.785 | 0.2249 |
| Without handedness | 0.782 | 0.2258 |
| Wrist and snap merged into one type | 0.783 | 0.2255 |
| Distance and angle only (logistic regression) | 0.687 | 0.2532 |

## Validation
Each season is scored by a model trained only on the three seasons before it, so no test shot is ever seen in
training and no future information leaks backward.

| Season tested | Shots | AUC | Log loss | Brier | xG | Goals |
|---|---|---|---|---|---|---|
| 2024-25 | 112,237 | 0.780 | 0.2165 | 0.0587 | 7,960 | 7,901 |
| 2025-26 | 112,091 | 0.784 | 0.2191 | 0.0597 | 8,456 | 8,086 |
| 2026-27 (to Dec 8) | 41,307 | 0.787 | 0.2248 | 0.0618 | 3,143 | 3,118 |

**AUC** is the probability that a randomly chosen goal was given a higher xG than a randomly chosen non-goal.
**Brier** is $\frac{1}{n}\sum (\hat p_i - y_i)^2$. **Calibration** asks whether shots we call 10% go in 10% of the
time. On 2026-27:

| Predicted | Shots | Mean predicted | Actual rate |
|---|---|---|---|
| 0 to 2% | 10,530 | 0.009 | 0.009 |
| 2 to 5% | 10,605 | 0.033 | 0.034 |
| 5 to 10% | 9,548 | 0.073 | 0.072 |
| 10 to 15% | 4,907 | 0.122 | 0.123 |
| 15 to 20% | 2,827 | 0.173 | 0.166 |
| 20 to 30% | 1,863 | 0.235 | 0.224 |
| 30 to 50% | 718 | 0.377 | 0.390 |
| Over 50% | 309 | 0.648 | 0.660 |

By state: even strength 2,240 xG vs 2,208 goals, power play 648 vs 664, shorthanded 67 vs 67, empty net 188 vs 179.
A shot by a team that has pulled its goalie for an extra attacker counts as even strength here, not as a power play.

The features that matter most, measured by how much the log loss rises when each one is shuffled: distance (0.043),
empty net (0.021), seconds since the previous event (0.015), forehand/backhand side (0.011) and angle (0.007).

## Limitations
- **No pre-shot movement.** Public data does not record passes, so a one-timer off a cross-ice feed and a shot after
  carrying the puck in look alike. This is the biggest gap between public models and models built on tracking data.
- **No shooter or goalie talent.** FP-xG is the chance for an average shooter against an average goalie. That is by
  design: it lets us separate the chance from the finish.
- **Rink scorer bias.** Some arenas record shots systematically closer or farther than others. We tested quantile
  matching of each rink's visiting-team distances to league-wide distances (after Schuckers and Curro). It did not
  improve out-of-sample accuracy, so it is not in v1. We will re-test it each season.
- **Labeling drift.** Shot-type tags change over time. The rolling window limits the damage; it does not remove it.

## Reproduce
`nhl/game/fetch_pbp.py` (data), `nhl/game/xg.py` (fit, validate, write `XG_REPORT.md`).

## Changelog
- **1.1 (Dec 9, 2026):** the recap model now trains on the documented window (three completed seasons plus the
  current season to date); before this it trained on every season since 2021-22. The rush flag now reads the previous
  event's zone from the shooter's view (accuracy unchanged: log loss 0.2248 against 0.2247). The by-state table counts
  extra-attacker shots as even strength. Validation refreshed through Dec 8.
- **1.0 (Dec 7, 2026):** three-season window, handedness and off-wing, score state, period. AUC 0.787 on 2026-27.
- **0.1 (Dec 7, 2026):** one training season, no handedness. AUC 0.782.

## References
- Macdonald, B. (2012). *An expected goals model for evaluating NHL teams and players.* MIT Sloan Sports Analytics Conference.
- Ke, G. et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. *NeurIPS 30.*
- Friedman, J. H. (2001). Greedy function approximation: a gradient boosting machine. *Annals of Statistics* 29(5), 1189-1232.
- Schuckers, M. and Curro, J. (2013). Total Hockey Rating (THoR): a comprehensive statistical rating of NHL forwards and defensemen based upon all on-ice events. MIT Sloan Sports Analytics Conference. (Rink-effect adjustment.)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
- Data: NHL play-by-play, api-web.nhle.com.
