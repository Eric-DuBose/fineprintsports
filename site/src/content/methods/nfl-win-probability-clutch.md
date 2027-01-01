---
title: "NFL win probability, swing plays and player credit"
dek: "Our own win-probability model, how we pick a game's biggest swings, and how each play's value is split among players."
sport: nfl
version: "3.3"
updated: 2027-01-01
order: 31
---

## Summary
Version 1 of our NFL recaps borrowed the nflverse win-probability model and gave the targeted receiver the full value
of every pass, interceptions included. In Week 13 that put CeeDee Lamb (5 catches, 99 yards, a touchdown) at −5.9
expected points and, because the Player of the Game was simply "most win probability added, either team", on top of a
36–10 loss. Version 2 replaces all three pieces: a house win-probability model (FP-WP) built on our expected-points
model and the pregame spread; a fixed rule for picking the game's swing plays; and a player-credit system that splits
interceptions, adds special teams and discounts garbage time. Every recap now passes an automatic model check before
it can post (see *NFL recap quality control*).

## 1. FP-WP: house win probability
### Model
For each snap $k$ (and each kickoff), let the offense have score differential $s_k$, game time elapsed share
$e_k \in [0,1]$ ($e_k = 1$ in overtime), house expected points $\mathrm{EP}_k$ for the snap (our EP paper), and
pregame point spread $v$ (points the offense was favored by; the market's view, the industry-standard prior). The
model estimates

$$
W_k = \Pr(\text{offense wins} \mid x_k), \qquad
x_k = \big(s_k,\ s_k + \mathrm{EP}_k,\ \tfrac{s_k}{e^{-4 e_k}},\ v\,e^{-4 e_k},\ v,\ e_k,\ t_k,\ h_k,\ \text{half},\ \text{OT},\ d_k,\ y_k,\ \ell_k,\ \tau^{o}_k,\ \tau^{d}_k,\ r_k,\ \kappa_k\big)
$$

where $s_k + \mathrm{EP}_k$ is the *expected* score differential (the EPA link: the value of the current drive is
already on the scoreboard in expectation), $s_k/e^{-4e_k}$ is the diff-time ratio of Baldwin (2021), $v\,e^{-4e_k}$ is
a spread term that fades as the clock runs, $t_k, h_k$ are game and half seconds left, $d_k, y_k, \ell_k$ down,
distance and yards to the end zone, $\tau$ timeouts, $r_k$ whether the offense receives the second-half kickoff and
$\kappa_k$ a kickoff flag (kickoff states use the league-average kickoff value, 1.12 expected points for the receiving
team).

The estimator is a gradient-boosted classifier (histogram GBM, 300 trees, 15 leaves, at least 2,000 snaps per leaf,
L2 = 1) with **monotone constraints**: $W$ can never fall when $s$, $s+\mathrm{EP}$, the diff-time ratio or the spread
rise. Training data: every snap and kickoff of 2016–2025 (435,375 states), label = the offense won (ties dropped).

The spread comes from the play-by-play, or from the schedule file when a live feed lacks it. If neither has it, the
game gets no win probability at all and its recap is held; it is never scored as a pick'em.

### The last 10 minutes
Late in a close game the expected score can mislead. Down 7 at the goal line, a touchdown and extra point only tie it. So from
the 10:00 mark of the fourth quarter a second model takes over, trained only on late snaps since 2006 (blended in from 12:00).
It adds the chance that the next score puts the offense ahead or ties the game, and how much clock the offense could kneel
away. A leader who has the time and the room to kneel out the game gets 99.9%.

On 2023 to 2026 games it never saw, log loss in the last five minutes of one-score games fell from 0.454 to 0.442. The public
nflverse model scores 0.430.

### Field goal tries
Before a field goal try, the win chance weighs what a make and a miss would leave by how often kicks from that distance go in.
Earlier versions rated many of those snaps too high, so a team's own made field goal could lower its chance.

### Late third downs for a team in the lead
A win chance that is right does not move on average over all third downs. Ours fell about 2 points on late ones in field goal range
for a team up 1 to 5, so it was too high before the snap. The late model now gets a second fit for the team in the lead, trained on
how each game's chances moved as well as on who won. That cuts the fault by about half.

### A tied team that can run out the clock and kick
In the last two minutes, a team that is tied or down 1 or 2 can often kneel until fourth down and then try the field goal. The model used
to rate some of those teams too low. Now their win chance is never below what that plan is worth, using our own field goal odds.

### Validation (out of sample)
| Test season | Trained on | Snaps | Brier (FP-WP) | Brier (nflverse Vegas WP) | Log loss (FP-WP / nflverse) | AUC (FP-WP / nflverse) |
|---|---|---|---|---|---|---|
| 2025 | 2016–24 | 43,514 | 0.1597 | 0.1581 | 0.478 / 0.473 | 0.849 / 0.850 |
| 2026 to Week 13 | 2016–25 | 30,005 | 0.1579 | 0.1552 | 0.476 / 0.469 | 0.851 / 0.856 |

FP-WP is within 0.003 Brier of the public benchmark. Calibration on 2026 (predicted → observed): 15% → 19%,
35% → 35%, 55% → 54%, 75% → 76%, 85% → 79%, 96% → 93%. The model is slightly overconfident in the 80 to 95% band; we
report it rather than tune to it. Mean gap to the nflverse value on the opening snap: 2.5 points.

### Win probability added
For consecutive model states $k$ and $k'$ (the next snap or kickoff), the home team's
$\mathrm{WPA}_k = W^{H}_{k'} - W^{H}_{k}$; after the last state, $W^H$ is the final result (1, 0 or ½). Extra points
and two-point tries are folded into the scoring play before them.

## 2. Swing plays (the right-hand list next to the chart)
We list the plays that moved FP-WP the most, in either direction, and never fewer than three:

1. Candidates: every model state except kneels and spikes, ranked by $|\mathrm{WPA}_k|$.
2. Take them in that order, skipping any within 60 game-seconds of one already chosen, until there are five or the
   next one moved less than 2 points.
3. If that leaves fewer than three, relax the spacing to 20 seconds, then 0, until there are three.
4. Show them in game order with the winner's chance before and after.

From December 29, 2026, the list leaves out a play that cost the offense when its own field goal try came next. Sacks stay
listed, except in the last 12 minutes with the offense ahead by 1 to 5 points. Only 15 sacks from 2019 to 2026 fit that, we chose the
range after seeing one of them, and it will sometimes hide a real swing. The model still rates the snap before a try too high, so those drops can look bigger than they were. They stay on the chart.

## 3. Player credit
| Play | Who is credited | EPA | WPA |
|---|---|---|---|
| Dropback | QB | full | full |
| Pass target | receiver | full, **except interceptions**: what an incompletion from the same spot would have cost | same share of WPA |
| Designed run | ball carrier | full | full |
| Failed play (EPA < 0) | interceptor, else sacker(s), else tacklers and pass defender, split evenly | −EPA | −WPA |
| Field goal / extra point | kicker | $3(\text{made} - \hat p_{FG})$, $1(\text{made} - 0.945)$ | FG play's WPA |
| Punt | punter: receiving team's EP at the catch (or where the ball ended up) vs. punting team's EP before | see text | his share of the punt's WPA, split by EPA size |
| Punt return | returner: EP after the return vs. EP at the catch | | the rest of the punt's WPA, from the receiving team's side |
| Kickoff return | returner: EP after the return vs. league-average kickoff (1.12) | | kickoff WPA |

The incompletion counterfactual uses the house EP model: same yard line, next down (on 4th down, the opponent's
1st-and-10 at that spot). Each special-teams role is centred on its league average per play (2026: kicker +0.02,
kickoff returner +0.13, punter +0.15, punt returner +0.43), so an ordinary punt or return is worth zero.

On a punt the play's WPA is split between punter and returner in proportion to the size of their EPA; the punter's
share counts for the punting team and the returner's for the receiving team, so the two always add up to what the
play did. (Before Dec 9 each share took the sign of the man's own EPA, which reversed the play's direction on 222 of
920 punts that moved win probability in 2026.) A safety is credited to whichever team scored it: usually the
defense, but on a punt muffed into the receiving team's own end zone, the punting team.

**Garbage time.** A snap counts in full when the offense's FP-WP before it is between 5% and 95%, and at one quarter
outside that range. This affects only the Player of the Game score.

## 4. Player of the Game
$$
\text{Impact}_j = \sum_{k \in j} w_k\,\mathrm{EPA}_{jk} \;+\; \frac{\mathrm{WPA}_j}{b}, \qquad
b = \frac{\sum_i \mathrm{EPA}_i\,\mathrm{WPA}_i}{\sum_i \mathrm{EPA}_i^2} \approx 0.02,
$$

with $w_k \in \{1, \tfrac14\}$ the garbage-time weight and $b$ the league exchange rate between win probability and
expected points, fit through the origin over every 2026 player-game up to and including this game (refit for each
recap, so a recap rebuilt later gives the same pick). The Player of the Game is the highest-impact
player **on the winning team with positive EPA and positive WPA**. The losing side's highest-impact player is named
"best in a loss" when his impact is at least 60% of the winner's. Old rule vs. new over 192 decided 2026 games: the
old rule picked a player from the losing team 18 times and a player with negative EPA twice; v2 changes the pick in
42 games.

The *Who won it* chart plots each player's EPA percentile against his WPA percentile, both against every 2026 game at
his position up to and including this one. It replaces v1's "clutch" axis (WPA minus EPA × exchange rate), which rewarded mistakes made after the
game was decided.

## Limitations
- Offensive linemen and coverage players who are not named in the play-by-play get no credit.
- On an interception the defender still gets the full value of the play, return included, so one pick can make a
  defensive back Player of the Game.
- Kickoff coverage units and penalties are not credited to individuals.
- FP-WP has no team-strength term beyond the pregame spread.

## Reproduce
`nfl/wp_model.py` (train and validate FP-WP; writes `data/house_wp.pkl`, `data/wp_validation.json`),
`nfl/credit.py` (player and special-teams credit, impact, Player of the Game), `nfl/recap.py` (swing plays).

## Changelog
- **3.3 (Jan 1, 2027):** a tied or barely trailing team that can run the clock down and kick is rated at least that high. Recaps already
  posted keep their numbers.
- **3.2 (Dec 29, 2026):** a second late fit for a team in the lead. Recaps already posted keep their numbers.
- **3.1 (Dec 29, 2026):** field goal tries are priced from a make and a miss. Recaps already posted keep their numbers.
- **3.0 (Dec 27, 2026):** a separate model for the last 10 minutes and a kneel-out rule. Recaps posted before December 28 keep
  their numbers.
- **2.2 (Dec 9, 2026):** refit on the retrained expected-points model (see *NFL expected points, EPA and field goals*).
  Scored on seasons it never saw, the refit is as accurate as before (2024 to 2026 Brier within 0.0001). Because EPA and
  win probability added both moved, rebuilding the 192 decided 2026 recaps names a different Player of the Game in
  about 34 of them; recaps already posted are not rebuilt.
- **2.1 (Dec 9, 2026):** punt WPA now adds up to the play; safeties on punts credited to the team that scored; the
  exchange rate $b$ and the percentiles use only games through the recapped one; a game with no pregame spread is held
  instead of scored as a pick'em. Against a rebuild of all 192 decided 2026 recaps, three Player of the Game picks change.
- **2.0 (Dec 8, 2026):** house win probability; swing-play rule; interception split; special teams; garbage-time
  weight; impact-based Player of the Game; clutch axis retired.
- **1.0 (Dec 7, 2026):** nflverse win probability, full credit to QB and receiver, clutch residual.

## References
- Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. *Open Source Football.*
- Lock, D. and Nettleton, D. (2014). Using random forests to estimate win probability before each play of an NFL game. *Journal of Quantitative Analysis in Sports* 10(2), 197-205.
- Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in football. *Journal of Quantitative Analysis in Sports* 15(3), 163-183.
- Ke, G. et al. (2017). LightGBM: a highly efficient gradient boosting decision tree. *NeurIPS 30.*
