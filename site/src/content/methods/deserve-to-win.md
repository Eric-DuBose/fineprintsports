---
title: "Deserve to Win"
dek: "Replay the game thousands of times from what each team created, and count who wins."
sport: all
version: "1.0"
updated: 2026-12-07
order: 5
---

## Summary
The final score is one draw from a game full of luck: a post, a bounce, a 50-yard field goal into the wind. Deserve to
Win asks how often each team wins if we keep everything a team *created* and re-roll how it turned out. We publish it
for the NHL (from expected goals) and the NFL (from expected points added). It does not say a result was wrong. It says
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
| Under 20% | 23 | 0.154 | 0.043 |
| 20 to 35% | 55 | 0.277 | 0.418 |
| 35 to 50% | 111 | 0.428 | 0.369 |
| 50 to 65% | 146 | 0.567 | 0.514 |
| 65 to 80% | 98 | 0.721 | 0.714 |
| Over 80% | 48 | 0.852 | 0.812 |

AUC 0.699, Brier 0.2205 (a coin flip scores 0.2500). The team with the lower Deserve to Win still won 36% of games.
That is the point of the measure: in hockey the side that creates less wins often.

## NFL: play resampling
For each team $T$, let $e_{T,1}, \dots, e_{T,m_T}$ be its offensive plays' EPA (from our expected-points model). One
replay draws $m_T$ plays *with replacement* from that team's own plays and sums them:

$$
E_T^{(s)} = \sum_{k=1}^{m_T} e_{T,K_k^{(s)}}, \qquad K_k^{(s)} \sim \operatorname{Uniform}\{1,\dots,m_T\}.
$$

With $S = 20{,}000$ replays, the winner's Deserve to Win is the share of replays in which its total EPA beats the
loser's. This is a nonparametric bootstrap (Efron 1979): it keeps each team's actual mix of big plays, stuffs and
turnovers, and asks how much the order and timing of those plays decided the game.

## Limitations
- Shots (and plays) are treated as independent. In hockey a rebound only exists because the first shot was saved, so
  replaying both slightly overstates the spread of outcomes.
- Score effects are baked in: a team that leads early tends to give up more shots later. Deserve to Win does not undo
  that.
- The NFL version weights every play equally regardless of game situation.

## Reproduce
NHL: `nhl/game/gamedata.py` (`build`), checks in `nhl/game/validate.py`. NFL: `nfl/recap.py` (Verdict section).

## Changelog
- **1.0 (Dec 7, 2026):** NHL version added; NFL version unchanged since Week 12.

## References
- Efron, B. (1979). Bootstrap methods: another look at the jackknife. *Annals of Statistics* 7(1), 1-26.
- Hong, Y. (2013). On computing the distribution function for the Poisson binomial distribution. *Computational Statistics and Data Analysis* 59, 41-51.
- See also our papers on FP-xG and NFL expected points.
