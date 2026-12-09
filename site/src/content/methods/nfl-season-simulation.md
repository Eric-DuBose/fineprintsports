---
title: "NFL season simulation: projected records, playoff odds and likely scores"
dek: "How we play out the rest of the season 10,000 times to get final records, seeds, Super Bowl odds, the most likely score of each game and which games matter most."
sport: nfl
version: "1.2"
updated: 2026-12-09
order: 40
---

## Summary
Every Tuesday and Wednesday graphic leans on one engine: a Monte Carlo simulation of the rest of the NFL season. It rates every team,
plays every remaining regular-season game 10,000 times, seeds the playoffs with the NFL's tiebreaking procedure, plays the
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
| $q_i$ | 1 if team $i$'s listed starting quarterback is not its usual starter, else 0 |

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
three days), minus 3.3 points for a team starting a quarterback who is not its usual starter:

$$m_g = h\cdot[\text{not neutral}] + (r_{\text{home}}+\varepsilon_{\text{home}}) - (r_{\text{away}}+\varepsilon_{\text{away}}) + 0.35\cdot\Delta\text{rest} + 3.3\,(q_{\text{away}} - q_{\text{home}})$$

**Quarterback change.** A team's usual starter is the quarterback with the most starts in its finished games this
season. $q = 1$ when the nflverse schedule file names a different starter for the game and the usual one has at least
three starts. The schedule file lists the coming week's starters before kickoff and leaves later weeks blank, so only
next week's games carry the adjustment; the rest of the season is simulated with the usual starters. The 3.3 points
were fit on 2013 to 2025 results. Tested on 2016 to 2026, each season with a value fit only on earlier seasons, it
made our win chances better in every season.

The expected total is $t_g = 2\mu + 0.75\,(o_{\text{home}} + d_{\text{away}} + o_{\text{away}} + d_{\text{home}})$, clipped to 34 to 60. The 0.75 shrinks the scoring
ratings a quarter further, because adding offense and defense ratings overshoots at the extremes. When the schedule file lists
wind or temperature for an outdoor game, the total drops by 0.25 points per mph of wind above 12 (up to 5) and 0.08 points per degree
below 40°F (up to 3). Domes and closed roofs are unaffected.

A simulated game draws margin $\sim \mathcal{N}(m_g, 13^2)$ and total $\sim \mathcal{N}(t_g, 13.5^2)$, floored at 20. The 13.5
is how far real totals have landed from our expected total (13.7 points, 2016 to 2026). The home team wins if the margin is above zero. Points
are $(\text{total} \pm \text{margin})/2$, rounded.

## One season
Before any game is played, each simulated season draws one rating shock per team, $\varepsilon_i \sim \mathcal{N}(0, 2^2)$, and keeps it for all that team's games. This is
the honest version of "we may have this team wrong": a team that is secretly better wins more of its games *together*, so the
spread of final records is realistic and long shots are not over-penalized. Every remaining game is then drawn and added to the
real standings: wins, losses and ties against each opponent, and points scored against each opponent, which the
tiebreakers need.

## Seeding
Teams are ranked by win percentage: wins plus half of ties, divided by the games that team plays (17 for everyone
unless a game is canceled). Ties in percentage are broken with the NFL's own procedure, the same code for the simulation
and for the seed badges on the standings page.

**Two or more teams in one division:** head-to-head, division record, record in common games, conference record,
strength of victory, strength of schedule, rank in points scored and allowed within the conference, the same rank
across the league, net points in common games, net points.

**Wild cards, and ordering the four division winners:** first only the best tied team from each division stays in (by
the division steps above). Then head-to-head (with three or more teams, it counts only if one team beat all the others
or lost to all of them), conference record, record in common games (at least four), strength of victory, strength of
schedule, the two point ranks, net points in conference games, net points.

When a step separates some teams but leaves two or more still tied, the steps start again from the top for those
teams. After one team is placed, the rest start over. We leave out net touchdowns and the coin toss; when a tie
gets that far, teams are taken in alphabetical order of their abbreviations. In a simulated season each game's points are the simulated
margin (rounded, at least 1 for the winner) split around the simulated total.

The four division winners are seeds 1 to 4, the next three teams in the conference are wild cards 5 to 7. Replayed on
the final results of 2020 to 2025, this gives all 84 real playoff seeds.

## Playoffs
Seven teams per conference; seed 1 gets a bye; the higher seed hosts and the bracket reseeds each round. Each game uses the same
rating gap with the shocked ratings: $P(\text{home wins}) = \Phi\big((h + r_{\text{home}} - r_{\text{away}})/13\big)$. The Super Bowl is on a neutral field.

## What we publish
- **Most likely final record.** The mean simulated win total, rounded, shown as a record over the games that team plays. Ties already in the books stay.
- **Playoffs, division, #1 seed, conference, Super Bowl.** The share of the 10,000 seasons in which each happened.
- **Modeled line.** The median simulated margin, to the nearest half point. The **win chance** is the share of simulated games won.
- **Final score pick.** A score that really happens in the NFL, close to our line and expected total. For every (winner, loser)
  score with the winner between 10 and 49, we add the log of how often that final has happened since 2010 (smoothed) and
  subtract $\big((w-l) - |\tilde m|\big)^2/(2\cdot1.5^2)$ and $\big((w+l) - \tilde t\big)^2/(2\cdot3^2)$, where $\tilde m$ and $\tilde t$
  are the median simulated margin and total; the highest score wins. The team we pick always wins it. Exact scores are rarely
  right, so treat it as the center of the range, not a prediction.
- **Leverage.** For each team in a game, how far its playoff, division, #1 seed and Super Bowl odds move between "wins this game" and
  "loses this game," added over both teams. The biggest is the Game of the Week, the next three are High Leverage.
- **Flags.** "Near-lock" means a win takes a team to 99% or more of simulated seasons, "long shot" a loss drops it under 1%. These are
  simulation results, not a mathematical clinch; we never call a clinch unless the league has.

## Changes
- **1.2 (Dec 9, 2026):** a listed change of starting quarterback now costs a team 3.3 points in the coming week's games, and
  simulated totals spread wider (sd 13.5, was 9.5). Each was kept only after it beat the old version on seasons it had
  not seen. Today's playoff and seed odds moved by less than 2 points; win chances in Week 14 games with a quarterback
  change moved by up to 10 points. A wider spread of the rating shock was tested and not adopted.
- **1.1 (Dec 9, 2026):** seeding now uses the NFL's full tiebreaking procedure in both the simulation and the badges. Before,
  a five-step short chain was used, and inside the simulation the head-to-head step never ran because of a coding error.
  The fix moved several published odds by more than 2 points (for example Kansas City's #1 seed chance from 19% to 8%)
  and changed two division leaders on the Dec 8 standings (Denver and Pittsburgh, not Kansas City and Cincinnati).
  Win percentage now uses each team's own number of games.
- **1.0 (Dec 8, 2026):** first version.

## Limits and what comes next
Injuries, depth charts and weather forecasts are **not in the model yet**; a change of starting quarterback enters only for the coming week
and as one flat number, whoever the quarterbacks are. Weather enters only when the schedule file has it (usually game day). Ratings
start from half of last season's rating and then follow this season's games. The market
spread shown beside our number is the point spread column of the nflverse schedule file, which is not our model and not an endorsement.
Because ratings are fit on this year's games, early-season outputs are shrunk heavily toward average.
