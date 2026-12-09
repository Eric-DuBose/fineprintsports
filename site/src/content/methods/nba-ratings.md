---
title: "NBA ratings, expected wins and pregame odds"
dek: "How we turn scoring margins into a team rating, a projected record and a chance to win tonight."
sport: nba
version: "1.1"
updated: 2026-12-09
order: 40
---

## Summary
Our NBA standings show each team's expected wins from its scoring margin, a shrunk rating that is honest about small
samples, and a projected final record. Two pregame win chances are published, from two related ratings. The recap's
header uses the power rating below with $\sigma = 13.3$. The tonight preview uses a second rating whose target mixes the
real margin with the margin the shots deserved, with $\sigma = 13.5$ (see "Tonight preview"). Walk-forward since
November 10, the recap's pregame odds pick 63% of winners with a Brier score of 0.224. The two can differ by a few
points for the same game; we plan to merge them into one rating.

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

## Power rating (recap pregame chance)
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
court per 100 possessions (currently +1.1). On opening night, before any game has been played, every rating and $\eta$
are zero, league pace is last season's 102.5 possessions, and the recap marks the 50% chance as opening night.

## Pregame win probability
In the recap header, the expected home margin in points, with league pace $\bar P$ possessions per game, is

$$
\mu = (\hat r_h - \hat r_a + \hat\eta)\,\frac{\bar P}{100},
\qquad
\Pr(\text{home win}) = \Phi\!\left(\frac{\mu}{\sigma}\right), \quad \sigma = 13.3 .
$$

$\sigma$ is the standard deviation of actual margins around the forecast, measured walk-forward. The recap does not
apply a back-to-back term.

## Tonight preview
The tonight card fits the same ridge regression ($\lambda = 8$, 40-day half-life) to a different target: 70% of each
game's real net rating plus 30% of the net rating its shots deserved (expected points from shot quality and each
shooter's free-throw rate, per 100 possessions). The expected home margin is

$$
\mu = (\hat r_h - \hat r_a + \hat\eta)\,\frac{\bar P}{100} - 1.5\,b_h + 1.5\,b_a - I_h + I_a ,
\qquad
\Pr(\text{home win}) = \Phi\!\left(\frac{\mu}{13.5}\right),
$$

where $b = 1$ for a team that played the day before (read from the previous day's finals) and $I$ is the injury cost:
for each player ESPN's report lists as out, 0.22 times his Game Score per game above 5, scaled by minutes (half for
questionable or day-to-day), capped at 6 points. The injury cost counts only players the report identifies by ESPN
player id. The report saved for December 8 carried no ids, so no injury has moved a published chance yet. The card
says injuries were counted only when at least one player was priced. Walk-forward from October 27 (290 games) the card's
Brier score is 0.221.

## Validation
Walk-forward: each day's games are predicted from ratings fit only on earlier games. From November 10 to December 6,
2026 (182 games): picks 63.2% correct, Brier 0.224 (coin flip 0.250), mean absolute margin error 10.5 points, residual
standard deviation 13.3.

## Limitations
- The recap's chance has no injury or rest term. The card's injury term has not yet fired (see above), so a star
  sitting out moves a real line by several points while ours does not move.
- Early-season ratings lean hard on the ridge penalty.
- $K$, $\lambda$ and the half-life are reasonable starting values, not yet tuned on past seasons.

## Reproduce
`nba/model.py` (xW, FPR, projection), `nba/models.py` (`power`, `pregame_wp`; run it to print the validation),
`nba/predict.py` (tonight preview; run it to print its walk-forward validation).

## Changelog
- **1.1 (Dec 9, 2026):** corrected which rating each chance uses: the tonight preview uses `predict.py` with
  $\sigma = 13.5$, the recap header uses the power rating with $\sigma = 13.3$ and no back-to-back term. Added the
  opening-night rule.
- **1.0 (Dec 2026):** first published version.

## References
- James, B. (1980). *The Bill James Baseball Abstract.* (Pythagorean expectation.)
- Morey, D. Pythagorean expectation for basketball, as described in Basketball-Reference's glossary and Oliver (2004).
- Oliver, D. (2004). *Basketball on Paper: Rules and Tools for Performance Analysis.* Potomac Books.
- Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. *Technometrics* 12(1), 55-67.
- Stern, H. (1991). On the probability of winning a football game. *The American Statistician* 45(3), 179-183. (Normal margin model.)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
