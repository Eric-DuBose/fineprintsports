---
title: "NBA ratings, expected wins and pregame odds"
dek: "How we turn scoring margins into a team rating, a projected record and a chance to win tonight."
sport: nba
version: "1.0"
updated: 2026-12-07
order: 40
---

## Summary
Our NBA standings show each team's expected wins from its scoring margin, a shrunk rating that is honest about small
samples, and a projected final record. Our tonight preview gives each game a win probability from a recency-weighted
ridge-regression power rating. Walk-forward since November 10, the pregame odds pick 63% of winners with a Brier score
of 0.224.

## Expected wins (xW)
For a team with points scored $PF$ and allowed $PA$ over $GP$ games,

$$
\mathrm{xW} = GP \cdot \frac{PF^{14}}{PF^{14} + PA^{14}} .
$$

This is Bill James's Pythagorean expectation with the exponent Daryl Morey found for the NBA (about 13.9; we use 14).
$\pm\mathrm{xW} = W - \mathrm{xW}$: positive means a team is winning more close games than its margin supports, which
tends not to last.

## Fine Print Rating (standings)
A team's average margin $\Delta$ after $GP$ games is shrunk toward zero as if it had also played $K = 12$ average games:

$$
\mathrm{FPR} = \Delta \cdot \frac{GP}{GP + K}.
$$

This is the posterior mean of a normal model in which true margins have prior mean 0 and the ratio of game-to-game
noise variance to true-talent variance is $K$. The projected final record over 82 games is

$$
\widehat{W}_{82} = W + (82 - GP)\cdot \operatorname{clip}\big(0.5 + 0.033\,\mathrm{FPR},\ 0.05,\ 0.95\big),
$$

using the rule of thumb that one point of margin per game is worth about 2.7 wins over a season.

## Power rating (tonight preview)
For every game $g$ before the date, with home team $h$ and away team $a$ and net rating $y_g$ (home points minus away
points per 100 possessions), we fit

$$
y_g = \eta + r_h - r_a + \varepsilon_g
$$

by weighted ridge regression:

$$
\hat{\mathbf{r}}, \hat\eta = \arg\min \sum_g w_g\,(y_g - \eta - r_h + r_a)^2 + \lambda \sum_t r_t^2 + 0.1\,\eta^2,
\qquad w_g = 0.5^{\,\text{age}_g / 40},
$$

with $\lambda = 8$ and a 40-day half-life so recent games count more. Ratings are centered to mean zero. $\eta$ is home
court per 100 possessions (currently +1.2).

## Pregame win probability
The expected home margin in points, with league pace $\bar P$ possessions per game and a 1.5-point penalty for a team on
the second night of a back-to-back, is

$$
\mu = (\hat r_h - \hat r_a + \hat\eta)\,\frac{\bar P}{100} - 1.5\,b_h + 1.5\,b_a ,
\qquad
\Pr(\text{home win}) = \Phi\!\left(\frac{\mu}{\sigma}\right), \quad \sigma = 13.3 .
$$

$\sigma$ is the standard deviation of actual margins around the forecast, measured walk-forward.

## Validation
Walk-forward: each day's games are predicted from ratings fit only on earlier games. From November 10 to December 6,
2026 (182 games): picks 63.2% correct, Brier 0.224 (coin flip 0.250), mean absolute margin error 10.5 points, residual
standard deviation 13.3.

## Limitations
- No injuries or rest beyond back-to-backs. A star sitting out moves a real line by several points; ours does not move.
- Early-season ratings lean hard on the ridge penalty.
- $K$, $\lambda$ and the half-life are reasonable starting values, not yet tuned on past seasons.

## Reproduce
`nba/model.py` (xW, FPR, projection), `nba/models.py` (`power`, `pregame_wp`; run it to print the validation).

## Changelog
- **1.0 (Dec 2026):** first published version.

## References
- James, B. (1980). *The Bill James Baseball Abstract.* (Pythagorean expectation.)
- Morey, D. Pythagorean expectation for basketball, as described in Basketball-Reference's glossary and Oliver (2004).
- Oliver, D. (2004). *Basketball on Paper: Rules and Tools for Performance Analysis.* Potomac Books.
- Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. *Technometrics* 12(1), 55-67.
- Stern, H. (1991). On the probability of winning a football game. *The American Statistician* 45(3), 179-183. (Normal margin model.)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
