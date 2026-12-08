---
title: "Deserve to Win"
dek: "Replay the game thousands of times from what each team created, and count who wins."
sport: all
version: "1.1"
updated: 2026-12-08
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
$\pi_{OT}$, the league's observed home overtime-and-shootout win rate (0.524). With $S = 10{,}000$ replays,

$$
\mathrm{DTW}_H = \frac{1}{S}\sum_{s=1}^{S}\Big[\mathbf{1}\{G_H^{(s)} > G_A^{(s)}\} + \pi_{OT}\,\mathbf{1}\{G_H^{(s)} = G_A^{(s)}\}\Big],
\qquad \mathrm{DTW}_A = 1 - \mathrm{DTW}_H .
$$

Each $G$ is a Poisson-binomial count, so the sum could be computed exactly by convolution; we simulate because the
replays also feed the charts. With $S = 10{,}000$ the Monte Carlo standard error is at most $\sqrt{0.25/S} = 0.5$
percentage points.

Empty-net shots are left out because they only happen once a team is already trailing late; replaying them would
count the same deficit twice.

### What it implies
FP-xG assumes league-average shooters and goaltending, so Deserve to Win is "what this game looks like with average
finishing at both ends." The difference between it and the result is finishing plus goaltending plus luck, and we
report goaltending separately (goals saved above expected).

### Validation (NHL, 2026-27 to Dec 6, 481 games)
Using xG from a model that never saw these games:

| Home Deserve to Win | Games | Mean | Home actually won |
|---|---|---|---|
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
NHL: `nhl/game/gamedata.py` (`build`), checks in `nhl/game/validate.py`. NFL: `nfl/dtw_model.py` (train, validate, replay).

## Changelog
- **1.1 (Dec 8, 2026):** NFL version replaced by possession replay.
- **1.0 (Dec 7, 2026):** NHL version added; NFL version unchanged since Week 12.

## References
- Efron, B. (1979). Bootstrap methods: another look at the jackknife. *Annals of Statistics* 7(1), 1-26.
- Hong, Y. (2013). On computing the distribution function for the Poisson binomial distribution. *Computational Statistics and Data Analysis* 59, 41-51.
- See also our papers on FP-xG and NFL expected points.
