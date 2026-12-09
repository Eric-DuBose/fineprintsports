---
title: "NBA ratings, expected wins and pregame odds"
dek: "How we turn scoring margins into a team rating, a projected record and a chance to win tonight."
sport: nba
version: "2.0"
updated: 2026-12-09
order: 40
---

## Summary
Our NBA standings show each team's expected wins from its scoring margin and a projected final record, and every NBA
graphic that gives a chance to win uses one team rating. Since December 9, 2026 the tonight preview, the recap's
pregame line and the standings projection all read the same rating, so they give the same chance for the same game on
the same day (the preview and the recap also subtract the same injury cost). Tested on four past seasons the rating had
never seen (4,923 games), its Brier score is 0.2136, against 0.2174 and 0.2166 for the two ratings it replaced.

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

using the rule of thumb that one point of margin per game is worth about 2.7 wins over a season. This formula is
kept as a comparison; the PROJ column itself comes from the season simulation (see that page).

## Team rating
For every game $g$ before the date, with home team $h$, away team $a$ and net rating $y_g$ (home points minus away
points per 100 possessions), we fit

$$
y_g = \eta + r_h - r_a + \varepsilon_g
$$

by weighted ridge regression that pulls each team toward a preseason prior $m_t$:

$$
\hat{\mathbf{r}}, \hat\eta = \arg\min \sum_g w_g\,(y_g - \eta - r_h + r_a)^2 + \lambda \sum_t (r_t - m_t)^2 + 0.1\,\eta^2,
\qquad w_g = 0.5^{\,\text{age}_g / 40}.
$$

The prior $m_t$ is half of the team's 2025-26 adjusted net rating from Basketball-Reference, centered, times a fade
$f$ that falls from 1 on opening night to 0 once the average team has played 25 games. The penalty is
$\lambda = 6f + 8(1 - f)$: worth six games of last season at the start, then a plain pull toward an average team. Recent
games count more (40-day half-life). Ratings are centered to mean zero. On opening night the ratings are the prior and
league pace is last season's 102.5 possessions.

## Pregame win probability
Home court used is half this season's fitted $\hat\eta$ and half the long-run 2.5 points per 100 (currently 1.8 per 100).
With league pace $\bar P$ possessions per game, $b = 1$ for a team that played the day before, and $I$ the injury cost
below, the expected home margin and the chance are

$$
\mu = \Big(\hat r_h - \hat r_a + \tfrac12\hat\eta + \tfrac12 \cdot 2.5\Big)\frac{\bar P}{100} - 2.5\,b_h + 2.5\,b_a - I_h + I_a ,
\qquad
\Pr(\text{home win}) = \Phi\!\left(\frac{\mu}{11.5}\right).
$$

The 11.5 is narrower than the 13.5-point spread of real margins around the forecast because the ridge pulls forecasts
toward zero; it was chosen by log loss on the 2017-18, 2018-19 and 2021-22 seasons and then tested on later seasons.
The 2.5-point back-to-back cost is what past seasons show (2.7 points, standard error 0.5).

The tonight preview prints this chance, and its projected score is built from both teams' pace, offense and defense,
then shifted so the projected margin equals $\mu$. The recap header prints the same chance for the same game, using the
injury report saved when the preview was made (never a later one). The standings simulation uses $\mu$ without the
injury term.

## Injury cost
For each player ESPN's report lists for a team, the cost is 0.22 times his Game Score per game above 5, scaled by his
minutes per game over 32, from his games this season before the date (at least 5 games). A player listed out or
suspended counts in full; questionable, doubtful or day-to-day counts half. Players worth under 0.5 points are left out
and a team's total is capped at 6 points. The report has no player ids, so players are matched by team and name. The
preview names priced players and says injuries were counted only when at least one was. Tested on four past seasons with
the players who actually sat, the cost improved the Brier score from 0.2136 to 0.2105; that test knows who sat after the
fact, so it is an upper bound.

## Validation
Walk-forward: each game is predicted from ratings fit only on earlier games.

| Games | This rating | Recap rating before Dec 9 | Preview rating before Dec 9 |
|---|---|---|---|
| 2022-23 to 2025-26 (4,923) | 0.2136 | 0.2174 | 0.2166 |
| 2026-27, Oct 27 to Dec 8 (290) | 0.2190 | 0.2203 | 0.2211 |

Brier score, lower is better; a coin flip scores 0.250. On the past seasons the gain is clear (95% interval for the
difference from the old recap rating: -0.0052 to -0.0024). This season's sample is too small to separate the three, and
from November 10 the new rating is slightly behind (0.229 against 0.224). A betting line still does better than any of
our ratings (0.194 on 2025-26).

## Limitations
- The injury cost is a box-score value; it ignores defense and cannot see late scratches after the preview is made.
- No travel, time zones or rest beyond back-to-backs.
- The preseason prior file is replaced each summer; until it is, last season's ratings stand in.
- This season's home edge is small (home teams have won 51%), and home favorites have come in below their chances.

## Reproduce
`nba/model.py` (xW, FPR, the old projection formula), `nba/models.py` (`rating`, `pregame_wp`; run it to print the
validation), `nba/predict.py` (preview, injuries, `pregame`; run it to print its walk-forward validation),
`nba/review/upgrades_check.py` (the tests above).

## Changelog
- **2.0 (Dec 9, 2026):** one rating for the preview, the recap and the standings simulation: preseason prior that fades
  by 25 games, real margin only, home court half fitted and half 2.5 per 100, back-to-back 2.5 points, chance scale
  11.5. Injuries now matched by team and name, suspensions count as out.
- **1.1 (Dec 9, 2026):** corrected which rating each chance uses: the tonight preview uses `predict.py` with
  $\sigma = 13.5$, the recap header uses the power rating with $\sigma = 13.3$ and no back-to-back term. Added the
  opening-night rule.
- **1.0 (Dec 2026):** first published version.

## References
- James, B. (1980). *The Bill James Baseball Abstract.* (Pythagorean expectation.)
- Morey, D. Pythagorean expectation for basketball, as described in Basketball-Reference's glossary and Oliver (2004).
- Oliver, D. (2004). *Basketball on Paper: Rules and Tools for Performance Analysis.* Potomac Books.
- Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. *Technometrics* 12(1), 55-67.
- Massey, K. (1997). Statistical models applied to the rating of sports teams. Undergraduate thesis, Bluefield College.
- Stern, H. (1991). On the probability of winning a football game. *The American Statistician* 45(3), 179-183. (Normal margin model.)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
