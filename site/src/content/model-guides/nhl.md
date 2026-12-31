---
title: "NHL models"
dek: "How every NHL number on the site is made, from one shot's expected-goal value up to a team's season, with the math and the tests behind each."
updated: 2026-12-20
---

## How the numbers fit together

Almost everything starts from one model. **FP-xG** gives every unblocked shot a probability $\hat p_i$ of becoming a
goal. Add those up and you get a team's expected goals for a game, $\text{xG}_T = \sum_{i \in T} \hat p_i$. From there:

- **Deserve to Win** treats each shot as a coin with heads probability $\hat p_i$ and works out exactly how often each
  team wins the replayed game.
- **Goals saved above expected** for a goalie is $\text{GSAx} = \sum_{i \in \text{faced}} \hat p_i - \text{GA}$.
- A team's **5-on-5 xG share** is $\text{xGF}_{5} / (\text{xGF}_{5} + \text{xGA}_{5})$, the main input to the
  **pregame win chance**, which in turn seeds the **live win probability** and the preview's **score simulation**.

The standings side is arithmetic: **3-2-1 points** re-score each game at a constant three points, and the
**tonight scenarios** enumerate every combination of results.

| Where you see it | Number | Model |
|---|---|---|
| Today, previews | Modeled winner and win chance | [Pregame win chance](/nhl/models/pregame-win-chance/) (v3 on previews; v2 walk-forward on game and team pages) |
| Previews | Grid of 10,000 simulated finals | Pregame win chance plus the goal simulation in the same paper |
| Game pages | How it swung | [Live win probability](/nhl/models/live-win-probability/) |
| Game pages, team pages | xG, xG share, shot maps, heat maps | [FP-xG](/nhl/models/expected-goals/) |
| Game pages, team pages, standings | Deserve to win, deserved wins | [Deserve to Win](/nhl/models/deserve-to-win/) |
| Game pages, team pages | Goalie GSAx and percentiles | [GSAx](/nhl/models/goalie-gsax/) |
| Game pages | Three stars, Game Score | [Game Score](/nhl/models/game-score/) |
| Game pages | Faceoff value | [Faceoffs](/nhl/models/faceoff-value/) |
| Game pages | Offensive-zone share | [Zone time](/nhl/models/zone-time/) |
| Standings, team pages | 3-2-1 points and ranks | [3-2-1 standings](/nhl/models/321-standings/) |

## Notation

| Symbol | Meaning |
|---|---|
| $i$ | one unblocked shot attempt (shot on goal, missed shot or goal) |
| $y_i \in \{0, 1\}$ | whether shot $i$ was a goal |
| $\hat p_i$ | FP-xG: the model's probability that shot $i$ is a goal |
| $d, \theta$ | shot distance (feet) and angle from the center of the net |
| $\delta, \lambda$ | depth in front of the goal line and lateral position (feet) |
| $\text{xGF}, \text{xGA}$ | expected goals for and against, $\sum \hat p_i$ over a team's shots or its opponent's |
| $s_T$ | a team's 5-on-5 xG share, shrunk toward last season early in the year |
| $p_h$ | the home team's pregame win chance |
| $W_t$ | the live win probability at game time $t$ |
| $\text{DTW}$ | Deserve to Win: $P(\text{home goals} > \text{away goals})$ in the shot replay, plus the overtime share |

## How we test a model

Every model that makes a forecast is tested **walk-forward** or **leave-one-season-out**: each game is predicted by a
version of the model fit only on games it could have seen, then scored. The scores:

$$
\text{Log loss} = -\frac{1}{n}\sum_{g=1}^{n}\Big[y_g \log \hat p_g + (1 - y_g)\log(1 - \hat p_g)\Big],
\qquad
\text{Brier} = \frac{1}{n}\sum_{g=1}^{n} (\hat p_g - y_g)^2 .
$$

Both are lower for better forecasts. A coin flip scores 0.6931 in log loss and 0.2500 in Brier. To compare a new
version $B$ with the version $A$ it would replace, we take the paired difference per game,
$\Delta_g = \ell_g(B) - \ell_g(A)$, and resample games with replacement 2,000 times for a 95% interval on
$\bar\Delta$. The rule since December 9: a change ships only when $\bar\Delta < 0$ and the whole interval is below
zero. **Calibration** is checked by fitting $\text{logit}(y) = a + b\,\text{logit}(\hat p)$; a calibrated model has
$b \approx 1$. For shot models we also report **AUC**, the chance a random goal got a higher $\hat p$ than a random
non-goal.

## Results at a glance

Each number below comes from the model's paper, where the script that produced it is named.

| Model | Test | Result | Baseline |
|---|---|---|---|
| FP-xG | 2026-27 shots it never saw | log loss 0.2247, AUC 0.788; 3,146 xG against 3,118 goals | distance and angle only: 0.2537, AUC 0.688 |
| Pregame win chance v3 | walk-forward, 2026-27 | log loss 0.6513 | v2: 0.6574. Over 2025-26 and 2026-27 together the two are about even |
| Pregame win chance v2 | walk-forward, 5,615 games | log loss 0.6646, 59.3% picked right | points-percentage gap: 0.6732 |
| Live win probability v2 | leave one season out, 412,998 game states | log loss 0.4824, calibration slope 1.007 | v1: 0.4937 (paired $-0.0113$, interval $-0.0143$ to $-0.0080$) |
| Deserve to Win | 7,055 games | standardized SD of the real goal difference 1.009; 79.1% inside the central 80% | a calibrated spread would give 1.000 and 80% |
| GSAx | 1,013 starts this season | SD 1.49 goals against 1.56 from chance alone; split-half $r$ = 0.19 | |
| Faceoff value | six seasons | one goal per 66 extra wins this season (fixed version) | |
| Tonight scenarios | 23 nights | actual rank inside the predicted set in 344 of 344 checks | |

## Measures computed for these pages

A few numbers on the team and preview pages are simple summaries of the models above, computed by
`site/scripts/export/nhl_season.py`:

- **League rank** sorts all 32 teams on the season value (rank 1 is best; for goals against, lower is better).
- **Last 10 and the trend arrow** compare the last 10 games with the season value. The arrow is flat when the two are
  within $0.02\,|v| + 0.01$ of each other (for GSAx, within 0.3 goals per 10 games), up when the last 10 are better.
- **Heat maps** sum 5-on-5 xG in 6-by-6-foot cells of the offensive half, per game played, and show the team's value
  minus the league average for the same cell. The page then smooths each cell with its neighbors (weight 4 for
  the cell, 2 for each side neighbor, 1 for each corner) so one lucky shot does not paint a hot spot.
- **Rolling shares** average the per-game 5-on-5 xG share and goal share over the last 10 games.
- **Deserved wins** are $\sum_g \text{DTW}_g$ over a team's games; the standings scatter compares them with real wins.
- **Standings by date** are rebuilt from every final score, with ties broken by points percentage and then
  regulation wins (a simplification of the NHL's full tiebreakers).
