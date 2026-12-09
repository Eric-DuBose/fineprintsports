---
title: "Deserve to Win"
dek: "Replay the game thousands of times from what each team created, and count who wins."
sport: all
version: "1.2"
updated: 2026-12-09
order: 5
---

## Summary
The final score is one draw from a game full of luck: a post, a bounce, a 50-yard field goal into the wind. Deserve to
Win asks how often each team wins if we keep everything a team *created* and re-roll how it turned out. We publish it
for the NHL (from expected goals) and the NFL (from where each possession got to). It does not say a result was wrong. It says
how the chances were split.

## NHL: shot replay
Let $p_1, \dots, p_{n_H}$ be the FP-xG values of the home team's unblocked, non-empty-net shots and
$q_1, \dots, q_{n_A}$ the away team's. In one replay $s$,

$$
G_H^{(s)} = \sum_{i=1}^{n_H} B_i^{(s)}, \quad B_i^{(s)} \sim \operatorname{Bernoulli}(p_i), \qquad
G_A^{(s)} = \sum_{j=1}^{n_A} C_j^{(s)}, \quad C_j^{(s)} \sim \operatorname{Bernoulli}(q_j),
$$

all independent. A replay tied after the shots counts as an overtime game won by the home team with probability
$\pi_{OT}$, the league's home overtime-and-shootout win rate, recomputed from all games each time a recap is built
(0.528 on December 8 data). Then

$$
\mathrm{DTW}_H = P(G_H > G_A) + \pi_{OT}\,P(G_H = G_A), \qquad \mathrm{DTW}_A = 1 - \mathrm{DTW}_H .
$$

Each $G$ is a Poisson-binomial count, so we compute these probabilities exactly: the distribution of a team's goals is
the convolution of its shots' two-point distributions $(1 - p_i,\ p_i)$. The published number carries no simulation
noise. Until December 9, 2026 we estimated it from 10,000 simulated replays, which put it off the exact value by about
0.4 points on a typical game.

The xG behind it comes from the model trained on the three most recent completed seasons plus the current season to
date, without the game being replayed.

Empty-net shots are left out because they only happen once a team is already trailing late; replaying them would
count the same deficit twice.

### What it implies
FP-xG assumes league-average shooters and goaltending, so Deserve to Win is "what this game looks like with average
finishing at both ends." The difference between it and the result is finishing plus goaltending plus luck, and we
report goaltending separately (goals saved above expected).

### Validation (NHL)
Deserve to Win is not a forecast of who won, so we do not grade it on picking the winner. We check two things, with
each season's shots scored by an xG model trained only on the three seasons before it (`nhl/game/validate.py`, rerun
December 9, 2026).

**Is the replay's spread right?** If it is, the actual goal difference (empty-net goals left out), measured against the
replay's expected difference and standard deviation, has a standard deviation of 1.00, and about 80% of games land
inside the replay's central 80%.

| Season | Games | SD of standardized goal difference | Inside the central 80% |
|---|---|---|---|
| 2024-25 | 1,312 | 1.040 | 77.1% |
| 2025-26 | 1,312 | 0.990 | 80.8% |
| 2026-27 (to Dec 8) | 495 | 0.941 | 80.8% |
| All three | 3,119 | 1.004 | 79.3% |

**Does it say who played better?** A team's average Deserve to Win over its odd-numbered games, set against its points
percentage in its even-numbered games (2024-25 and 2025-26, 64 team-seasons):

| Measured in odd games | Correlation with points % in even games |
|---|---|
| Average Deserve to Win | 0.579 |
| xG share | 0.587 |
| Points % | 0.432 |

In these seasons it tracked a team's other results more closely than points percentage did, and about as well as xG
share. Our model review found the same pattern over 160 team-seasons (0.678, 0.678 and 0.588), with an interval on the
gain over points percentage that just reaches zero.

For reference only: in 2026-27 the team under 50% won 37% of games.

### Validation (NFL)

| Home Deserve to Win | 2025 games | Mean | Home won | 2026 games | Mean | Home won |
|---|---|---|---|---|---|---|
| Under 20% | 71 | 0.077 | 0.141 | 50 | 0.086 | 0.080 |
| 20 to 35% | 38 | 0.285 | 0.316 | 19 | 0.271 | 0.105 |
| 35 to 50% | 21 | 0.408 | 0.429 | 17 | 0.426 | 0.412 |
| 50 to 65% | 27 | 0.576 | 0.481 | 26 | 0.565 | 0.654 |
| 65 to 80% | 35 | 0.736 | 0.686 | 20 | 0.730 | 0.800 |
| Over 80% | 92 | 0.931 | 0.913 | 60 | 0.927 | 0.917 |

2025: AUC 0.867, Brier 0.149, 284 games (playoffs included); the team with the lower DTW won 21% of games.
2026 to Week 13: AUC 0.896, Brier 0.128, 192 games; lower-DTW team won 17%. For comparison, v1 (resampling each
team's play EPA) scored AUC 0.953 on 2026: it tracks the result more closely because EPA already contains the
touchdowns and turnovers that happened. That is the wrong property for this measure, which is meant to strip out how
possessions *finished*.

## Limitations
- Shots (and plays) are treated as independent. In hockey a rebound only exists because the first shot was saved, so
  replaying both slightly overstates the spread of outcomes.
- Score effects are baked in: a team that leads early tends to give up more shots later. Deserve to Win does not undo
  that.
- NFL possessions are replayed independently: a replayed touchdown does not change the field position or clock of
  the possessions after it.
- The NFL drive model does not know who the kicker or quarterback is; it is a league-average finish.

## Reproduce
NHL: `nhl/game/gamedata.py` (`deserve`, `build`), checks in `nhl/game/validate.py`. NFL: `nfl/dtw_model.py` (train, validate, replay).

## Changelog
- **1.2 (Dec 9, 2026):** NHL value computed exactly instead of from 10,000 simulated replays; NHL xG now from the
  documented training window; the NHL validation table, which had shown NFL numbers, replaced with the NHL checks
  above, and the NFL table moved under its own heading.
- **1.1 (Dec 8, 2026):** NFL version replaced by possession replay.
- **1.0 (Dec 7, 2026):** NHL version added; NFL version unchanged since Week 12.

## References
- Efron, B. (1979). Bootstrap methods: another look at the jackknife. *Annals of Statistics* 7(1), 1-26.
- Hong, Y. (2013). On computing the distribution function for the Poisson binomial distribution. *Computational Statistics and Data Analysis* 59, 41-51.
- See also our papers on FP-xG and NFL expected points.
