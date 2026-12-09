---
title: "NFL season simulation: projected records, playoff odds and likely scores"
dek: "How we play out the rest of the season 10,000 times to get final records, seeds, Super Bowl odds, the most likely score of each game and which games matter most."
sport: nfl
version: "1.0"
updated: 2026-12-08
order: 40
---

## Summary
Every Tuesday and Wednesday graphic leans on one engine: a Monte Carlo simulation of the rest of the NFL season. It rates every team,
plays every remaining regular-season game 10,000 times, seeds the playoffs with the tiebreakers shown on the page, plays the
playoffs, and counts what happened. The standings page shows the most likely final record, playoff odds and Super Bowl odds. The
preview page shows each game's modeled margin, win chance and most likely final score, and ranks games by leverage.

## Notation
| Symbol | Meaning |
|---|---|
| $r_i$ | Power rating of team $i$: points of margin against an average team on a neutral field |
| $h$ | Home-field edge in points (fit each week, shrunk toward 1.5) |
| $o_i,\ d_i$ | Scoring ratings: points a team adds to, and a defense allows from, an average game |
| $\mu$ | League average points per team per game this season |
| $m_g,\ t_g$ | Expected margin (home minus away) and expected total points of game $g$ |
| $\varepsilon_i$ | Rating shock of team $i$ in one simulated season |

## Ratings
Ratings come from two ridge regressions on this season's played games.

**Margin.** For each game, $\text{home margin} = h\cdot[\text{not neutral}] + r_{\text{home}} - r_{\text{away}} + \text{error}$. Each rating is
pulled toward a starting value of half of that team's rating from last season (penalty 8, worth about eight games of evidence) and $h$
toward 1.5 points (penalty 20), then re-centered to mean zero. Last season's ratings come from the same regression with a lighter
penalty (3) toward zero. The carryover share and the penalty were picked by replaying 2021 to 2025 week by week, each week rated only
on earlier games, and keeping the pair with the smallest margin error. Early in a season this gives the model a real opinion; by
December this season's games carry most of the weight. `nfl/pick_record.py` replays any season the same way and prints the record.

**Scoring.** For each team-game, $\text{points} = \mu + o_{\text{team}} + d_{\text{opponent}} + h_{\text{pts}}\cdot[\text{home}] + \text{error}$, with a heavier
penalty (15), because points scored and allowed are noisier than margin.

## One game
The expected margin is the rating gap plus home edge plus a rest adjustment of 0.35 points per day of rest advantage (capped at
three days):

$$m_g = h\cdot[\text{not neutral}] + (r_{\text{home}}+\varepsilon_{\text{home}}) - (r_{\text{away}}+\varepsilon_{\text{away}}) + 0.35\cdot\Delta\text{rest}$$

The expected total is $t_g = 2\mu + 0.75\,(o_{\text{home}} + d_{\text{away}} + o_{\text{away}} + d_{\text{home}})$, clipped to 34 to 60. The 0.75 shrinks the scoring
ratings a quarter further, because adding offense and defense ratings overshoots at the extremes. When the schedule file lists
wind or temperature for an outdoor game, the total drops by 0.25 points per mph of wind above 12 (up to 5) and 0.08 points per degree
below 40°F (up to 3). Domes and closed roofs are unaffected.

A simulated game draws margin $\sim \mathcal{N}(m_g, 13^2)$ and total $\sim \mathcal{N}(t_g, 9.5^2)$. The home team wins if the margin is above zero. Points
are $(\text{total} \pm \text{margin})/2$, rounded.

## One season
Before any game is played, each simulated season draws one rating shock per team, $\varepsilon_i \sim \mathcal{N}(0, 2^2)$, and keeps it for all that team's games. This is
the honest version of "we may have this team wrong": a team that is secretly better wins more of its games *together*, so the
spread of final records is realistic and long shots are not over-penalized. Every remaining game is then drawn and added to the
real standings (record, head-to-head, division and conference records, point differential).

## Seeding
Seeds follow the tiebreaker order printed on the standings page, applied in the simulation exactly as shown:

1. Record
2. Head-to-head among the tied teams
3. Division record (teams in the same division only)
4. Conference record
5. Point differential

The four division winners are seeds 1 to 4, the next three teams in the conference are wild cards 5 to 7. This is a simplified
version of the NFL's rules (it leaves out common opponents, strength of victory and the other late tiebreakers), and we say so on the graphic.

## Playoffs
Seven teams per conference; seed 1 gets a bye; the higher seed hosts and the bracket reseeds each round. Each game uses the same
rating gap with the shocked ratings: $P(\text{home wins}) = \Phi\big((h + r_{\text{home}} - r_{\text{away}})/13\big)$. The Super Bowl is on a neutral field.

## What we publish
- **Most likely final record.** The mean simulated win total, rounded, shown as a record. Ties already in the books stay.
- **Playoffs, division, #1 seed, conference, Super Bowl.** The share of the 10,000 seasons in which each happened.
- **Modeled line.** The median simulated margin, to the nearest half point. The **win chance** is the share of simulated games won.
- **Most likely final score.** Among simulated games the favorite won, the most common exact (winner, loser) score, ignoring scores
  under 3 for the loser. Exact scores are spread thin (the top score usually shows up in 1% to 2% of runs), so treat it as the center of the distribution, not a prediction.
- **Leverage.** For each team in a game, how far its playoff, division, #1 seed and Super Bowl odds move between "wins this game" and
  "loses this game," added over both teams. The biggest is the Game of the Week, the next three are High Leverage.
- **Flags.** "Near-lock" means a win takes a team to 99% or more of simulated seasons, "long shot" a loss drops it under 1%. These are
  simulation results, not a mathematical clinch; we never call a clinch unless the league has.

## Limits and what comes next
Injuries, depth charts, starting quarterbacks and weather forecasts are **not in the model yet**. Weather enters only when the schedule file has
it (usually game day). The ratings use this season only; adding priors from past seasons and a quarterback adjustment are the next refinements. The market
spread shown beside our number is the point spread column of the nflverse schedule file, which is not our model and not an endorsement.
Because ratings are fit on this year's games, early-season outputs are shrunk heavily toward average.
