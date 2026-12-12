---
title: "NBA ratings, expected wins and pregame odds"
dek: "How we turn scoring margins into a team rating, a projected record and a chance to win tonight."
sport: nba
version: "3.0"
updated: 2026-12-12
order: 40
---

## Summary
Our NBA standings show each team's expected wins from its scoring margin and a projected final record, and every NBA
graphic that gives a chance to win uses one team rating. Since December 9, 2026 the tonight preview, the recap's
pregame line and the standings projection all read the same rating, so they give the same chance for the same game on
the same day. Since version 3 the rating describes each team at full strength, and the preview, the recap and the
projection all charge the same expected absences for each game, read from the same morning injury report (a daily check
holds the preview if the projection and the preview still disagree after one re-run). Tested on four past seasons the rating had never seen (4,923 games), version 2's Brier
score is 0.2136, against 0.2174 and 0.2166 for the two ratings it replaced; version 3 improves on version 2 with a
simulated morning report (log loss -0.0056, 95% interval -0.0084 to -0.0029, all 5,278 test games).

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

Each past game's margin is first corrected for the players a team was missing that night: 0.95 times the drop in team
strength from those absences (see "Who plays tonight" below), in points per 100 possessions. A team that has played
weeks without its best player is rated as it is with him, and a player traded away no longer counts in his old team's
games.

## Pregame win probability
Home court used is half this season's fitted $\hat\eta$ and half the long-run 2.5 points per 100 (currently 1.8 per 100).
With league pace $\bar P$ possessions per game, $b = 1$ for a team that played the day before, and $D$ each team's
expected strength tonight minus its full strength (below), the expected home margin and the chance are

$$
\mu = \Big(\hat r_h - \hat r_a + \tfrac12\hat\eta + \tfrac12 \cdot 2.5\Big)\frac{\bar P}{100} - 2.5\,b_h + 2.5\,b_a + 0.7\,\mathrm{clip}(D_h - D_a, \pm 12) ,
\qquad
\Pr(\text{home win}) = \Phi\!\left(\frac{\mu}{11.5}\right).
$$

The 11.5 is narrower than the 13.5-point spread of real margins around the forecast because the ridge pulls forecasts
toward zero; it was chosen by log loss on the 2017-18, 2018-19 and 2021-22 seasons and then tested on later seasons.
The 2.5-point back-to-back cost is what past seasons show (2.7 points, standard error 0.5).

The tonight preview prints this chance, and its projected score is built from both teams' pace, offense and defense,
then shifted so the projected margin equals $\mu$. The recap header prints the same chance for the same game, using the
injury report saved when the preview was made (never a later one). The standings simulation uses the same $\mu$ for
each remaining game, with absences carried forward as described below.

## Who plays tonight
**Player value.** Each player gets a value in points per 48 minutes from his Game Score (John Hollinger's box-score
summary) per 48 minutes, this season plus earlier seasons at half weight. We also tested a half-and-half mix with a
regularized plus-minus built from every lineup stretch; on games the model had not seen it did no better than Game
Score alone, so the simpler value is used.

**Chance he sits.** Listed out or suspended on ESPN's report: certain, except 86% for a player listed out with no
return date who has missed his team's last five or more games (31 of 36 such players sat on two days we checked; the
ones who played were coming back from long absences). A player whose report gives a return date still ahead, or says
he is out for the season, counts as certain until that date. Listed day-to-day: 45% (7 of 16 sat on the same two days), or more if he has been
missing games. Not listed but missed his team's last game: 54%; the chance rises with the run of missed games, to 89%
after 6 to 10 and 97% after 21 or more (from the 2017-18 to 2021-22 seasons). Everyone else plays. The roster is every
player with minutes for the team this season. Report entries are matched by ESPN player id, or by team and name when
the report has no id.

**Minutes.** A team at full strength fills 240 minutes from the top of its rotation. A missing player's minutes go down
the depth chart to the players behind him, and the team's strength is the minute-weighted value of who plays. $D$ is the
difference from full strength, and the margin moves 0.7 points per point of the gap between the two teams (counted
at most 12 points, a limit no game has reached). The two multipliers, 0.95 and 0.7, were fitted on the 2017-18 to
2021-22 seasons with simulated morning reports, the same kind of information the preview has.

The preview names each player whose own absence is worth half a point or more, in whole points. Tested walk-forward on
2022-23 to 2026-27 (5,278 games) with ten simulated morning reports per game, log loss improved by 0.0056 (95% interval
0.0029 to 0.0084); with only the run of missed games and no report, by 0.0038 (0.0006 to 0.0071). Knowing exactly who
sat, the gain is 0.0077. The 2024-25 season came out worse than version 2. This season the simpler value and roster
rule we ship do slightly worse than the first draft of version 3 (log loss 0.0035 higher, interval 0.0010 to 0.0060,
355 games); over all five test seasons the two are level.

**Standings projection.** A player listed out with a time frame in the report ("re-evaluated in two weeks", "out for
the season") counts as out until then, counted from the day the news first appeared (not from
today), and the time frame is dropped once he has played since; anyone else who is missing games comes back at the
rates above, so a player who missed one game is likely back within a week and one who has missed 20 stays out for
weeks.

## Validation
Walk-forward: each game is predicted from ratings fit only on earlier games. The table below is version 2 (no
availability); version 3's tests are above and in the whitepaper.

| Games | This rating | Recap rating before Dec 9 | Preview rating before Dec 9 |
|---|---|---|---|
| 2022-23 to 2025-26 (4,923) | 0.2136 | 0.2174 | 0.2166 |
| 2026-27, Oct 27 to Dec 8 (290) | 0.2190 | 0.2203 | 0.2211 |

Brier score, lower is better; a coin flip scores 0.250. On the past seasons the gain is clear (95% interval for the
difference from the old recap rating: -0.0052 to -0.0024). This season's sample is too small to separate the three, and
from November 10 the new rating is slightly behind (0.229 against 0.224). A betting line still does better than any of
our ratings (0.194 on 2025-26).

## Limitations
- The morning report goes stale: players listed out sometimes play, and late scratches after the preview are missed.
- Past seasons have no saved injury reports, so the report was simulated from two days of real ones. From December 13
  both versions' numbers are logged for every game and compared each month.
- 2024-25 came out worse than version 2: rating a team at full strength credits it for players it chooses to sit
  (several teams rested stars for long stretches that season).
- Return dates are read from the report's wording; our saved reports start December 8, 2026, so older news is dated
  no earlier than that unless the report says when it happened.
- If ESPN's report cannot be reached in the morning, the preview, the recap and the projection all use each player's
  run of missed games only. A star ruled out that day who has not yet missed a game is not counted.
- Calibration: home teams won less often than predicted in 2023-24, 2024-25 and so far this season; 3 of the 5 test
  seasons pass our calibration test. The fix belongs to the home edge in the shared rating and is a separate change.
- On about one night in nine a team rates slightly above full strength, when a low-value player sits and his minutes go
  to bench players the value rates higher.
- A betting line is still more accurate than our number.
- No travel, time zones or rest beyond back-to-backs.
- The preseason prior file is replaced each summer; until it is, last season's ratings stand in.
- This season's home edge is small (home teams have won 51%), and home favorites have come in below their chances.

## Reproduce
`nba/model.py` (xW, FPR, the old projection formula), `nba/models.py` (`rating`, `pregame_wp`; run it to print the
validation), `nba/predict.py` (preview, `pregame`; run it to print its walk-forward validation), `nba/availability.py` and
`nba/players.py` (player values, who plays, minutes), `nba/season_sim.py` (projection),
`nba/review/upgrades_check.py` (the tests above).

## Changelog
- **3.0 (Dec 12, 2026):** ratings describe each team at full strength; tonight's absences are priced once with each
  player's Game Score value, a chance that each player sits from the report and his recent missed games, and his
  minutes passed down the depth chart. The standings projection carries long absences forward, with return dates
  counted from the news, and reads the same morning report as the preview. The recap's pregame chance is shown in whole
  percents. Replaces the Game Score injury cost. Revised the same day after a second review: a player out with a
  return date still ahead counts as certain to sit until then.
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
- Rosenbaum, D. T. (2004). Measuring how NBA players help their teams win. 82games.com. (Adjusted plus-minus.)
- Sill, J. (2010). Improved NBA adjusted +/- using regularization and out-of-sample testing. MIT Sloan Sports Analytics Conference.
- Hollinger, J. (2005). *Pro Basketball Forecast.* Potomac Books. (Game Score.)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1-3.
