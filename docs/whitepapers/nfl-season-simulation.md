# NFL season simulation: ratings, playoff odds, seeds and likely scores

Version 1.2 (review of December 9, 2026). Registry entry 27. Code: `nfl/sim.py` (ratings, simulation, seeding,
playoffs), `nfl/weekly.py` (seed badges, graphics, leverage and flags), `nfl/pick_record.py` (walk-forward record of
the PR 91 carry-over). Review scripts: `nfl/review/sim_review.py`, `nfl/review/sim_seeding.py`, `nfl/review/nfl_tiebreak.py`.

## Summary

The Tuesday standings and Wednesday preview graphics come from one Monte Carlo engine. It rates every team with a ridge
regression on this season's margins, starting from half of last season's rating, plays the rest of the regular season
10,000 times, seeds each conference, plays the playoffs and counts outcomes. This review found one error that changes
published numbers today: the head-to-head tiebreaker inside the simulation never runs, because the sort key reads the
list that Python empties while it sorts it. Fixed, it moves Kansas City's chance of the AFC's #1 seed from 18% to 9%
and Cleveland's playoff chance from 36% to 43% on today's data. Even with that fix, the simplified tiebreaker chain
seeds four of the last six seasons wrongly when replayed on their final results; a fuller implementation written for
this review gets all 84 seeds right. Out of sample, the game picks beat a coin flip and the home team, and the PR 91
carry-over helps, but they lose clearly to the closing point spread on every measure, every season and every block of weeks.

## What it feeds

| Graphic and line | Code | Quantity |
|---|---|---|
| Tuesday standings: projected record | `sim.run` | rounded mean simulated wins |
| Tuesday standings: playoff, division, #1 seed, conference, Super Bowl odds | `sim.run` | share of simulated seasons |
| Tuesday standings and Wednesday preview: seed badges | `weekly.seed` | current seeds from today's standings |
| Wednesday preview: modeled winner and win chance | `sim.run` (`p_home`) | share of simulated wins |
| Wednesday preview: Fine Print line | `sim.run` (`margin_med`) | median simulated margin, to the half point |
| Wednesday preview: score prediction | `sim.run` (`score`) | most common simulated (winner, loser) score among the favorite's wins |
| Wednesday preview: Game of the Week, pills and flags ("NEAR-LOCK", "LONG SHOT") | `weekly.leverage`, `weekly.pill`, `weekly.team_flags` | win-versus-loss swing in each team's odds |

## Data

The nflverse schedule file (`nfl/raw/games.csv`, from `nflverse/nfldata`): scores, home and away rest days, site,
roof, temperature, wind, closing spread, total and moneylines, and starting quarterbacks. The closing lines are used
only as baselines in this review; the house ratings never read them.

## The model

### Ratings

For regular-season game $g$ with home team $H(g)$, away team $A(g)$, home margin $y_g$ and $n_g = 1$ unless the site is
neutral, the power ratings $r$ and home edge $h$ solve

$$\min_{r,h}\ \sum_g \big(y_g - h\,n_g - r_{H(g)} + r_{A(g)}\big)^2 + \lambda \sum_i \big(r_i - c\,r_i^{\text{prev}}\big)^2 + \lambda_h (h - 1.5)^2,$$

with $\lambda = 8$, $\lambda_h = 20$ and $c = 0.5$. In matrix form, $\hat\beta = (X^\top X + \Lambda)^{-1}(X^\top y + \Lambda \beta_0)$.
The ratings are then centered to mean zero. Last season's ratings $r^{\text{prev}}$ come from the same regression with
$\lambda = 3$ toward zero. Scoring ratings for the total use $\text{points} = \mu + o_{\text{team}} + d_{\text{opp}} + h_p\,[\text{home}]$,
penalty 15 toward zero, with $\mu$ the season's mean points per team-game.

Why: least squares on margins with a home term is the oldest rating method for the NFL with a published record (Harville
1980). The ridge penalty (Hoerl and Kennard 1970) is the same as a normal prior on each rating; $\lambda = 8$ means the
prior weighs about as much as eight games. Carrying a shrunk share of last season's rating follows the state-space view
of team strength that persists but decays between seasons (Glickman and Stern 1998).

### One game

$$m_g = h\,n_g + r_{H} - r_{A} + 0.35\,\mathrm{clip}(\text{rest}_H - \text{rest}_A, -3, 3),$$
$$t_g = \mathrm{clip}\big(2\mu + 0.75\,(o_H + d_A + o_A + d_H) - w_g,\ 34,\ 60\big),$$

where $w_g$ removes up to 5 points for wind above 12 mph and up to 3 for cold below 40 degrees outdoors.

### One simulated season

Each run draws one shock per team, $\varepsilon_i \sim N(0, 2^2)$, kept for all its games and its playoff games. Each
remaining game draws $M_g \sim N(m_g + \varepsilon_H - \varepsilon_A, 13^2)$ and $T_g \sim N(t_g, 9.5^2)$ floored at 20; the
home team wins when $M_g > 0$ and the points are $(T_g \pm M_g)/2$, rounded. Averaging over the shocks, the published win chance is

$$P(\text{home wins}) = \Phi\!\left(\frac{m_g}{\sqrt{13^2 + 2\cdot 2^2}}\right) = \Phi\!\left(\frac{m_g}{13.30}\right).$$

Why normal margins: Stern (1991) showed NFL margins around the point spread are close to normal with a standard
deviation near 14 points. The residual standard deviation of our own margins, 13.07 points over 2021 to 2026 (below),
supports 13 plus the shock.

### Seeds and playoffs

`sim.seeds_for` ranks each division and then the conference by win percentage, breaking ties by head-to-head among the
tied teams, division record (division ties only), conference record and point differential. Seeds 1 to 4 are division
winners, 5 to 7 the next best. The playoff bracket reseeds, the higher seed hosts and the Super Bowl is neutral.
`weekly.seed` (the badges) uses the same chain with one extra rule: only the top remaining team of each division can
win a wild-card tie.

## Assumptions

* A team's strength is one number for the season plus one shock per simulated season. Injuries, quarterback changes
  and late-season resting are not in the model.
* Margins and totals are independent normals. Ties are never simulated.
* Home edge is shared by all teams.

## Validation

All results are walk-forward: every game of week $w$ is predicted from ratings fit on weeks before $w$ of that season
plus the carry-over from last season. 1,547 decided regular-season games from 2021 through Week 13 of 2026 with a
closing spread and moneyline (`python nfl/review/sim_review.py games`). The spread is turned into a win chance with a
normal margin whose standard deviation, 13.19, is fit on 2011 to 2020.

| Win chance | Brier | Log loss | Picks right |
|---|---|---|---|
| House (sim.py with PR 91 carry-over) | 0.2259 | 0.6429 | 62.7% |
| House before PR 91 (no carry-over) | 0.2325 | 0.6569 | 59.9% |
| Closing spread | 0.2121 | 0.6119 | 66.8% |
| Closing moneyline, vig removed | 0.2118 | 0.6111 | 66.8% |
| Home team at its 2011 to 2020 rate (56.1%) | 0.2489 | 0.6911 | 53.9% |
| Coin flip | 0.2500 | 0.6931 | 46.1% |

By block of weeks (log loss, house vs closing spread): weeks 1 to 4, 0.6665 vs 0.6397; weeks 5 to 9, 0.6467 vs
0.6215; weeks 10 to 14, 0.6203 vs 0.6015; weeks 15 to 18, 0.6388 vs 0.5791. The gap is widest at the end of the season,
when resting starters and quarterback changes move the market and not the ratings. By season the house log loss is
0.6559, 0.6456, 0.6497, 0.6271, 0.6488 and 0.6254 for 2021 to 2026; the spread's is lower in every season.

| Margins and totals (1,552 games) | RMSE (points) |
|---|---|
| House margin | 13.08 |
| House margin before PR 91 | 13.33 |
| Closing spread | 12.54 |
| Pick'em (zero) | 14.24 |
| House total | 13.64 |
| Closing total | 13.10 |

The house total runs 0.55 points low on average.

### Playoff odds

For 2021 to 2025, the season was cut after Weeks 4, 8, 12 and 15, later scores were hidden, and the simulation was
run with 2,000 seasons (`python nfl/review/sim_review.py playoffs`). Outcomes are the real playoff field, division
winners and #1 seeds. 640 team-cuts per variant.

| Variant | Playoffs Brier | Playoffs log loss | Division Brier | #1 seed Brier |
|---|---|---|---|---|
| As shipped | 0.1271 | 0.3867 | 0.1134 | 0.0390 |
| Head-to-head fixed | 0.1258 | 0.3833 | 0.1125 | 0.0383 |
| Fixed, shock sd 0 | 0.1264 | 0.3868 | 0.1132 | 0.0385 |
| Fixed, shock sd 3 | 0.1248 | 0.3786 | 0.1119 | 0.0383 |
| Fixed, shock sd 4 | 0.1240 | 0.3755 | 0.1113 | 0.0380 |
| Records only (all ratings 0) | 0.1272 | 0.3872 | 0.1216 | 0.0389 |

By cut, playoff Brier as shipped vs records only: after Week 4, 0.1679 vs 0.1807; Week 8, 0.1431 vs 0.1478; Week 12,
0.1198 vs 0.1136; Week 15, 0.0776 vs 0.0667. The ratings help early. From Week 12 on, a simulation that treats every
remaining game as a coin flip with home edge does better, which says the late-season odds are too confident. The
calibration table agrees: playoff chances the model put between 90% and 98% (mean 94.8%) came true 83.3% of the time
(60 team-cuts).

| Predicted playoff chance | Team-cuts | Mean predicted | Made playoffs |
|---|---|---|---|
| 0 to 2% | 126 | 0.005 | 0.000 |
| 2 to 10% | 74 | 0.058 | 0.095 |
| 10 to 30% | 93 | 0.196 | 0.280 |
| 30 to 50% | 74 | 0.408 | 0.365 |
| 50 to 70% | 73 | 0.611 | 0.616 |
| 70 to 90% | 74 | 0.805 | 0.797 |
| 90 to 98% | 60 | 0.948 | 0.833 |
| 98 to 100% | 66 | 0.996 | 1.000 |

There is no market baseline for playoff odds in the data, so the closing line cannot be compared here.

### The PR 91 carry-over, checked independently

`sim_review.py games` refits the carry share $c$ and penalty $\lambda$ on a grid ($c \in \{0, 0.25, 0.5, 0.75\}$,
$\lambda \in \{3, 5, 8, 12, 20\}$), leaving each season of 2021 to 2025 out in turn. Every fold picks $c = 0.5$,
$\lambda = 8$, the shipped values, and the grid's best pooled margin RMSE is 13.19 at that point (13.41 with no
carry-over at $\lambda = 3$). On 2026, which the tuning never saw, log loss improves from 0.6393 to 0.6254 and Brier from
0.2248 to 0.2182, while the share of picks right falls from 65.6% to 61.5%. The carry-over is a real gain in
probability terms.

## Sanity checks

* Seeding replay (`python nfl/review/sim_seeding.py`). The final regular-season results of 2020 to 2025 were run
  through `sim.seeds_for` and `weekly.seed` and compared with the real bracket (the bye team is the #1 seed and each
  wild-card pairing fixes two seeds).

| Season | sim.seeds_for as shipped | with the head-to-head fix (and weekly.seed) | full NFL procedure (`nfl_tiebreak.py`) |
|---|---|---|---|
| 2020 | wrong field and seeds | NFC 7th seed wrong (Arizona instead of Chicago) | all 14 right |
| 2021 | seeds wrong | AFC 5 and 6 swapped | all 14 right |
| 2022 | Seattle left out | all 14 right | all 14 right |
| 2023 | AFC 2 and 3 swapped | all 14 right | all 14 right |
| 2024 | Rams left out | Rams left out (Seattle given the NFC West) | all 14 right |
| 2025 | #1 seed, field and seeds wrong | AFC #1 and #2 swapped (New England over Denver), NFC 5 and 6 swapped | all 14 right |

* Two teams' chances add to one by construction; every probability is in [0, 1].
* Stability on today's data (`python nfl/review/sim_review.py stability`), five seeds at 10,000 seasons: the largest
  range across seeds is 1.6 points for playoff odds, 1.8 for division, 1.6 for #1 seed and 0.8 for Super Bowl. One
  team's projected record changes with the seed. The game win chance moves up to 2.3 points. The Fine Print line
  (median margin rounded to a half point) changes with the seed in 60 of 79 remaining games and the score prediction
  in 79 of 79, because both are read off noisy simulated draws. 2,000 seasons (the command-line default) differ from
  10,000 by up to 1.8 points in playoff odds.
* Tuning sensitivity, largest change in any team's odds today: margin sd 12 or 14, about 1 point; rating shock sd 0
  or 3, up to 1.7 points of playoff odds and 2.0 of #1 seed odds.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| S1 | wrong number published | `sim.py` 97 | `grp.sort(key=key)` with a key that reads `grp`. CPython shows an empty list to the key while sorting, so head-to-head is always 0.5 and never breaks a tie. Today's effect: Kansas City #1 seed 18.3% to 8.9%, Buffalo #1 seed 59.3% to 67.9%, Cleveland playoffs 36.4% to 43.5%, Houston playoffs 10.0% to 5.8%. | fix proposed (one line) |
| S2 | could publish wrong | `sim.py` 84 to 114, `weekly.py` 182 to 218 | Tiebreak chain leaves out common games, strength of victory and schedule, the sweep rule for three-team wild-card ties, and (in `sim.py`) the one-team-per-division rule. Replays miss seeds in 2020, 2021, 2024 and 2025 even with S1 fixed. | full procedure written and validated in `nfl/review/nfl_tiebreak.py`; port proposed |
| S3 | could publish wrong | `sim.py` 33 | `SD_TOTAL = 9.5`, but totals miss the house expectation by 13.6 points (sd) and the closing total by 13.1. The simulated scores are too tightly packed, which shapes the score prediction. | change to 13.5 proposed |
| S4 | cosmetic | `sim.py` 234 to 236, `weekly.py` 620 to 621 | The Fine Print line and win chance are read from simulated draws, so they move with the random seed. The expected margin $m_g$ and $\Phi(m_g/13.30)$ give the same numbers without noise. | fix proposed |
| S5 | could publish wrong (rare) | `sim.py` 103 | Win percentage divides by 17 for every team; a canceled game (Buffalo at Cincinnati, 2022) understates those teams. | fix proposed: divide by games scheduled |
| S6 | cosmetic | `sim.py` 225 | The score prediction ignores every simulated loser score under 3, so 7-0 or 10-2 can never be predicted. | documented |

## Limitations

* The closing spread beats the house line in every season tested. The house line is an opinion from results alone;
  it should never be presented as a better forecast than the market.
* Late-season playoff odds are overconfident (see the calibration table and the records-only comparison).
* No injuries, quarterback changes, rest of starters or weather forecasts before game day.
* Exact-score predictions are weak by nature: the modal score is one cell among hundreds.

## Improvements

Tested walk-forward, fit on 2021 to 2023 and scored on 2024 to 2026 (735 games), unless noted.

| Idea | Result on held-out games | Verdict |
|---|---|---|
| Fix the head-to-head sort (S1) | playoff Brier 0.1271 to 0.1258, log loss 0.3867 to 0.3833 | ship; an error fix |
| Rating shock sd 4 instead of 2 (with S1 fixed) | playoff Brier 0.1258 to 0.1240, log loss 0.3833 to 0.3755; #1 seed Brier 0.0383 to 0.0380 | worth shipping; one constant |
| Quarterback change flag (starter is not the team's most frequent starter so far, at least three starts), fit −1.63 points per backup start | log loss 0.6347 to 0.6317, Brier 0.2222 to 0.2208, margin RMSE 12.93 to 12.83 | worth shipping; uses the starting quarterbacks already in `games.csv` |
| Blend the closing spread into the line | best weight on the spread is 1.0; log loss 0.6050 vs 0.6047 for the spread alone | the market makes the house line redundant; keep them separate and say so |
| Margin sd fit for log loss (14.0) | log loss 0.6352 vs 0.6347 | no gain |
| Margin sd rising with the closing total (variance fit on 2011 to 2020) | log loss 0.611631 vs 0.611643 on 2021 to 2025 | no gain; margin sd is flat across totals (12.7, 13.2, 13.2, 13.0 by quartile) |
| Opponent-adjusted EPA margin as a second rating, blended | weight 0 chosen on 2021 to 2023 | no gain in this form |
| Full NFL tiebreakers (S2) | seeds right in 6 of 6 replayed seasons instead of 2 of 6 | ship with S1 |
| Rest: the walk-forward residual implies 0.54 points per day of rest edge (0.35 shipped) | fit in sample on 2021 to 2026 | test before changing |

Home edge fitted at season's end was 1.45, 1.97, 2.53, 1.48 and 1.84 points for 2021 to 2025 and is 0.33 so far in
2026; the raw home margin in non-neutral games was 1.57, 2.12, 2.71, 1.72, 2.18 and 1.01. The prior of 1.5 is in range.

## Reproduce

```
python nfl/review/sim_review.py games        # game-level walk-forward and improvements
python nfl/review/sim_review.py playoffs     # playoff-odds calibration at cut weeks
python nfl/review/sim_review.py stability    # seeds, number of simulations, tuning, today's effect of the S1 fix
python nfl/review/sim_seeding.py             # replay 2020-2025 seeds through sim.py and weekly.py
python nfl/review/nfl_tiebreak.py            # the same replay through the full NFL procedure
```

## Version history

* 1.0 (December 8, 2026): simulation and methods page.
* 1.1 (December 9, 2026): PR 91, half of last season's rating carried into the new season.
* 1.2 (December 9, 2026): full review; S1 to S6 logged; PR 91 validated independently.

## References

* Glickman, M. E. and Stern, H. S. (1998). A state-space model for National Football League scores. Journal of the
  American Statistical Association 93, 25 to 35.
* Harville, D. (1980). Predictions for National Football League games via linear-model methodology. Journal of the
  American Statistical Association 75, 516 to 524.
* Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. Technometrics 12, 55 to 67.
* Stern, H. (1991). On the probability of winning a football game. The American Statistician 45, 179 to 183.
* National Football League. Tie-breaking procedures (league rule book).
* nflverse. nfldata schedule file (Lee Sharpe).
