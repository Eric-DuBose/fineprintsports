# Four Factors in points

Model 18 in the registry. Code: `nba/models.py` (`team_games`, `ff_weights`, `four_factor_points`), used by
`nba/recap.py` (offensive rebounds chip, facts file). Review: December 9, 2026. Review script:
`nba/review/box_checks.py`, `audit_checks.py`.

## Summary
Dean Oliver's Four Factors (shooting, turnovers, offensive rebounding, free throws) explain almost all of a game's margin
per 100 possessions. The house version fits one weight per factor by least squares on this season's games and converts
each factor's gap into points of margin. The fit explains 94.8% of the variance in net rating, the weights barely move
between halves of the season or across six seasons, and the factor points add up to within 2.9 points of the real margin
on average. The model is sound. The recap chip that reported it was not: it said the winner "won the glass" in every
game, which was false in 183 of 342 games and in four of the eight published recaps. The chip was fixed on December 9.

## What it feeds
The recap's "Offensive rebounds" chip ("7-14 · Worth 4.7 points to the Hawks"; before December 9 it read "Celtics won
the glass, worth -4.7 points") and the `four_factors` field of
the facts file the story writer reads.

## Data
Team box scores for every 2026-27 final (`nba/data/team_box.csv`): field goals, threes, free throws, offensive and
defensive rebounds, total turnovers (player and team). For stability checks, 2018-19 and 2021-22 to 2025-26 team box
scores from the sportsdataverse-data GitHub releases.

## The model
For each team in a game, with its opponent's numbers marked $o$:

$$
\mathrm{eFG} = \frac{FGM + 0.5\,3PM}{FGA},\quad \mathrm{TOV\%} = \frac{TOV}{FGA + 0.44\,FTA + TOV},\quad
\mathrm{ORB\%} = \frac{ORB}{ORB + DRB_o},\quad \mathrm{FTR} = \frac{FTM}{FGA}.
$$

Possessions are the two-team average of $FGA - ORB + TOV + 0.44\,FTA$ (Kubatko, Oliver, Pelton and Rosenbaum, 2007). The
weights $\beta$ come from an ordinary least-squares fit over the season's games of the home team's net rating on the
four home-minus-away gaps and an intercept:

$$\mathrm{Net}_g = \beta_0 + \sum_{k} \beta_k\,(F_{k,h} - F_{k,a}) + e_g .$$

A team's points from factor $k$ in one game are $\beta_k\,(F_{k} - F_{k,o})\cdot \mathrm{Poss}/100$.

### Why these choices
The four factors and their definitions are from Oliver (*Basketball on Paper*, 2004). Oliver gave rough importance
weights (40%, 25%, 20%, 15%) for the factors in standardized form; fitting the weights on game data instead puts each
factor directly in points per 100 per unit gap, which is what a recap needs to say "worth N points". Least squares on
hundreds of games is stable for four predictors.

## Assumptions
The relation between factor gaps and margin is linear and the same for every team; whatever the four gaps leave out
(about 3.5 points per 100 of residual) is treated as noise.

## Validation
Fit quality and stability (`box_checks.py`), weights in points per 100 per unit gap:

| Fit | eFG | TOV% | ORB% | FTR | R^2 |
|---|---|---|---|---|---|
| 2026-27, all 342 games (production) | 146.5 | -144.3 | 48.9 | 28.3 | 0.948 |
| 2026-27, first half of games | 147.6 | -146.6 | 49.4 | 30.5 | |
| 2026-27, second half | 145.0 | -141.8 | 48.2 | 25.9 | |
| 2018-19 | 148.2 | -131.7 | 47.1 | 28.2 | 0.948 |
| 2021-22 | 151.8 | -132.9 | 48.5 | 28.0 | 0.952 |
| 2022-23 | 146.8 | -132.8 | 46.4 | 26.8 | 0.939 |
| 2023-24 | 151.0 | -137.0 | 48.8 | 25.3 | 0.954 |
| 2024-25 | 150.5 | -139.0 | 49.4 | 25.1 | 0.952 |
| 2025-26 | 149.6 | -138.1 | 49.6 | 26.1 | 0.953 |

The residual standard deviation is 3.47 points per 100 this season. The intercept is 0.0 (home court shows up in the
factors themselves).

Points reconciliation: summing the four factor points for the home team gives the real margin to within 2.85 points on
average (90th percentile 5.58) this season. Example, Warriors at Pelicans, Dec 7 (Pelicans' side): eFG +8.58, turnovers
+4.10, offensive rebounds -14.47, free throws +0.57, total -1.22 against a real margin of -1.

## Sanity checks
Player box totals equal team box totals in all 684 team-games for points, field goals, threes and free throws, and
offensive rebounds; every player line has points equal to $2\,FGM + 3PM + FTM$ (`box_checks.py`). Every team's box points
equal the final (`models.team_games` checks this and stops on a mismatch). Possessions range from 87.1 to 117.5 a game
(mean 101.4; overtime games 111.6).

## Errors found in this review
- The chip always names the winner as having "won the glass" (findings 1, `nba/recap.py:337`). The winner had the same or
  fewer offensive rebounds in 183 of 342 games, and the chip printed a false sentence on four published recaps
  (Pacers-Heat, Raptors-Hornets, Celtics-Hawks, Spurs-Grizzlies). Published. Fixed Dec 9: the chip now names the team
  the offensive-rebound factor favored and the points it was worth ("Worth 4.7 points to the Hawks" on Celtics-Hawks,
  which read "Celtics won the glass, worth -4.7 points"), or "Even on the offensive glass" below 0.1 points. The named
  team has the better offensive rebound rate in all 338 games with a named team, against a false line in 183 of 342
  before (`audit_checks.py`, `after_fix_dec9`). In 32 games the named team had the better rate but fewer raw offensive
  rebounds than the count printed beside it, because the other team missed more shots; the sentence is true there but
  can read oddly, and showing the rate instead of the count is left for the Desk Editor.
- The weights are refit on every call over the whole season, including the game being described. For a descriptive recap
  number this is acceptable; it means a recap rerun later can show a slightly different value. Cosmetic.

## Limitations
The four factors describe how a margin was built, not why; ORB% depends on how many misses there were to rebound; the
free-throw factor counts makes, so it mixes drawing fouls with shooting them.

## Improvements tested and proposed
- Fix the chip (one line).
- Freeze the weights at the start of each season from the previous seasons' fit (they are stable to within a few points
  per 100), so a recap's numbers do not change when it is rerun. Not tested; no accuracy change expected.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/box_checks.py
python nba/review/audit_checks.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): offensive-rebound chip fixed; weights and validation unchanged.
