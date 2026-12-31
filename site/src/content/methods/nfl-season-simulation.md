---
title: "NFL season simulation: projected records, playoff odds and likely scores"
dek: "How we play out the rest of the season 10,000 times to get final records, seeds, Super Bowl odds, the most likely score of each game and which games matter most."
sport: nfl
version: "1.4"
updated: 2026-12-28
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
penalty (25), because points scored and allowed are noisier than margin.

## One game
The expected margin is the rating gap plus home edge plus a rest adjustment of 0.35 points per day of rest advantage (capped at
three days), minus 3.3 points for a team starting a quarterback who is not its usual starter:

$$m_g = h\cdot[\text{not neutral}] + (r_{\text{home}}+\varepsilon_{\text{home}}) - (r_{\text{away}}+\varepsilon_{\text{away}}) + 0.35\cdot\Delta\text{rest} + 3.3\,(q_{\text{away}} - q_{\text{home}})$$

**Quarterback change.** A team's usual starter is the quarterback with the most starts in its finished games this
season. $q = 1$ when the nflverse schedule file names a different starter for the game and the usual one has at least
three starts. The schedule file lists the coming week's starters before kickoff and leaves later weeks blank, so only
next week's games carry the adjustment; the rest of the season is simulated with the usual starters. The 3.3 points
were fit on 2013 to 2025 results.

**The listed starter is often wrong on Wednesday.** We build the Tuesday and Wednesday graphics from the starters the
schedule file lists that morning. We rebuilt those listings for every week since 2021 from the file's history and
compared them with who actually started: about 8% of listed team-games named the wrong quarterback, and about 29% of
real changes of starter were not listed yet (22% to 24% in 2025 and 2026). That makes our posted win chances a little
less accurate than a test that uses the real starters: about 0.003 of log loss, the same for every version we tried. We
do not update a posted number when a listing changes later in the week.

**Tested, not in the number: a value for each quarterback.** We built a version that prices each change by the two
quarterbacks' expected points added per play this season and refits the ratings with past quarterback losses added
back. Fit only on information available before each game and replayed with the Wednesday listings on 1,803 games of
2020 to 2026, it improved log loss from 0.6391 to 0.6355, but the 95% interval of the gain (−0.0074 to +0.0002)
includes a loss, so it does not pass our test and the 3.3-point rule stays. The new version runs in the background:
its lines are logged next to every posted line so we can grade it on the games we actually post. Official injury
reports and snap counts for the other positions (line, receivers, backs, front seven, secondary, kicker) were tested
too and did not help with what we know on a Tuesday or Wednesday.

The expected total is $t_g = 2\mu^* + 0.34 + 1.14\,(o_{\text{home}} + d_{\text{away}} + o_{\text{away}} + d_{\text{home}}) + 2.06\,\text{roof} - 1.50\,\text{backups}$,
clipped to 34 to 60. $\mu^*$ is the league's scoring level this season, with last season counted as 20 more games. The scoring ratings
start from 20% of last season's, roof is 1 in a dome or a retractable-roof stadium, and backups counts listed starting quarterbacks who are
not the usual one. When the schedule file lists
wind or temperature for an outdoor game, the total drops by 0.25 points per mph of wind above 12 (up to 5) and 0.08 points per degree
below 40°F (up to 3). Domes and closed roofs are unaffected.

A simulated game draws margin $\sim \mathcal{N}(m_g, 13^2)$ and total $\sim \mathcal{N}(t_g, 13.5^2)$, floored at 20. The 13.5
is how far real totals have landed from our expected total (13.5 points, 2019 to 2026). The home team wins if the margin is above zero. Points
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
- **Playoffs, division, #1 seed, conference, Super Bowl.** The share of the 10,000 seasons in which each happened, as a whole percent.
- **Modeled line.** The median simulated margin, to the nearest half point. The **win chance** is the share of simulated games won,
  shown as a whole percent: with 10,000 simulations the share alone moves by about half a point from run to run.
- **Our record.** Each pick is graded as it was posted: the team we named to win, and our printed line against the market line
  printed beside it. Weeks 1 to 13 of 2026, before the preview launched, replay the model as it stood at launch, each week
  using only earlier games, and the graphic says so. A later change to the model never rewrites a posted pick.
- **Final score pick.** A score that really happens in the NFL, close to our line and expected total. The margin is
  the line we print, to the nearest whole point. Among scores with that margin we add the log of how often that final has happened
  since 2010 (smoothed) and subtract $\big((w+l) - \tilde t\big)^2/2$, where $\tilde t$ is the median simulated total; the highest
  score wins. The team we pick always wins it. Exact scores are rarely
  right, so treat it as the center of the range, not a prediction.
- **Leverage.** For each team in a game, how far its playoff, division, #1 seed and Super Bowl odds move between "wins this game" and
  "loses this game," added over both teams. The biggest is the Game of the Week, the next three are High Leverage.
- **Flags.** "Near-lock" means a win takes a team to 99% or more of simulated seasons, "long shot" a loss drops it under 1%. These are
  simulation results, not a mathematical clinch; we never call a clinch unless the league has.

## Changes
- **1.4 (Dec 28, 2026):** score picks were too alike, so the pick's margin now follows our printed line, and the expected total also
  uses last season's scoring, a roof and backup quarterbacks. On 2019 to 2026 games it had not seen, the typical miss on the total fell
  from 13.67 to 13.47 points. Win chances, lines and playoff odds did not change, and posted picks stay as posted.
- **1.3 (Dec 12, 2026):** no change to how win chances, lines or odds are computed. Win chances and Super Bowl odds now
  print as whole percents. The season record on the preview is graded from the picks as posted, with the weeks before
  launch labeled as a replay of the launch model (before, every week was recomputed with the current model). Each
  week's picks are saved the first time they are posted and are never changed after that, not by a repost and not by
  a later model. If the player data behind that background version fails to download, arrives incomplete or takes too long,
  the earlier copy is kept and the run says so. A value for each
  quarterback and injury values for other positions were tested and are not in the number (above).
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
Injuries are not in the number beyond the flat 3.3 points for a listed change of starting quarterback, and that trusts the
Wednesday listing, which missed about 29% of real changes since 2021. A per-player quarterback value and injury values for
other positions were tested and did not pass; the quarterback value is logged but not used. Depth charts and weather forecasts are not in the model. Weather enters only when the schedule file has it (usually game day). Ratings
start from half of last season's rating and then follow this season's games. The market
spread shown beside our number is the point spread column of the nflverse schedule file, which is not our model and not an endorsement.
Because ratings are fit on this year's games, early-season outputs are shrunk heavily toward average.
