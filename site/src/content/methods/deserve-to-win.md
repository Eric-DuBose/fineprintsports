---
title: "Deserve to Win"
dek: "Replay the game thousands of times from what each team created, and count who wins."
sport: all
version: "2.0"
updated: 2026-12-22
order: 5
---

## Summary
The final score is one draw from a game full of luck: a post, a bounce, a 50-yard field goal into the wind. Deserve to
Win asks how often each team wins if we keep everything a team *created* and re-roll how it turned out. We publish it
for the NHL (from expected goals) and the NFL (from what each play was worth). It does not say a result was wrong. It says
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

## NFL: play replay
From Week 16 of 2026 the NFL version deals each team's plays again. Every play is worth its house expected points added
$v_i$, with the luckiest parts set to the league average: a fumble costs the same whoever falls on it (the yards still count), a field goal is worth
what an average kicker would get from there, a kickoff is measured against an average one, which the kicking team pays for on the score before it, and extra points, two-point
tries and kneel-downs count for nothing. A replay draws as many plays as each team ran, with replacement, and
$$
\mathrm{DTW}_H = P\Big(\sum_{i \in H} v_i^{(s)} > \sum_{i \in A} v_i^{(s)}\Big), \qquad S = 20{,}000 .
$$
The Verdict on the recap adds up the same values: each team with the ball, plus special teams. Games through Week 15 keep the
number we posted, from the possession replay we used before.

### Validation (NFL)
We split each game's possessions into odd and even ones. If the replays move as much as real games do, the gap between the halves,
divided by the replay's standard deviation, has a standard deviation of 1.00.

| Season | Games | Spread (1.00 is right) | Winner under 50% |
|---|---|---|---|
| 2019 | 266 | 0.89 | 10% |
| 2020 | 268 | 0.91 | 8% |
| 2021 | 284 | 0.94 | 10% |
| 2022 | 282 | 1.00 | 8% |
| 2023 | 285 | 0.88 | 9% |
| 2024 | 285 | 0.89 | 9% |
| 2025 | 284 | 0.88 | 14% |
| 2026 | 222 | 0.90 | 8% |

The replays move about 10% more than real games, which pulls the percentages a point or two toward 50%.

Over 2021 to 2025 a team's average edge so far missed its rest-of-season margin by 6.47 points a game. The actual margin missed by 6.50
and our earlier possession replay by 6.61. The gain over the possession replay is likely but not certain: its 95% interval runs
from -0.331 to +0.033.

The new version follows the score more closely than the old one, because a team now gets credit for finishing its drives. Read 60%
as "ahead in 60 of 100 re-deals of these plays". It is no forecast.

## Limitations
- Shots (and plays) are treated as independent. In hockey a rebound only exists because the first shot was saved, so
  replaying both slightly overstates the spread of outcomes.
- Score effects are baked in: a team that leads early tends to give up more shots later. Deserve to Win does not undo
  that.
- NFL plays are dealt independently, with no memory of score, clock or field position. Interceptions stay at full value, and
  opponent strength is not included.

## Reproduce
NHL: `nhl/game/gamedata.py` (`deserve`, `build`), checks in `nhl/game/validate.py`. NFL: `nfl/play_replay.py`, checks in `nfl/review/play_replay_review.py`.

## Changelog
- **2.0 (Dec 22, 2026):** NFL version replaced by the play replay, so Deserve to Win and The Verdict use the same numbers.
- **1.2 (Dec 9, 2026):** NHL value computed exactly instead of from 10,000 simulated replays; NHL xG now from the
  documented training window; the NHL validation table, which had shown NFL numbers, replaced with the NHL checks
  above, and the NFL table moved under its own heading.
- **1.1 (Dec 8, 2026):** NFL version replaced by possession replay.
- **1.0 (Dec 7, 2026):** NHL version added; NFL version unchanged since Week 12.

## References
- Efron, B. (1979). Bootstrap methods: another look at the jackknife. *Annals of Statistics* 7(1), 1-26.
- Hong, Y. (2013). On computing the distribution function for the Poisson binomial distribution. *Computational Statistics and Data Analysis* 59, 41-51.
- See also our papers on FP-xG and NFL expected points.
