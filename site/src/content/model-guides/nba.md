---
title: "NBA models"
dek: "How every NBA number on the site is made, from one shot's expected value up to a team's projected record, with the math and the tests behind each."
updated: 2026-12-20
---

## How the numbers fit together

Two models carry most of the weight. **The shared team rating** $r_T$, in points per 100 possessions, comes from a
recency-weighted ridge regression on game margins. For a game between home team $H$ and away team $A$ the expected
margin is

$$
\mu = r_H - r_A + h - 2.5\,\mathbb{1}[\text{home back-to-back}] + 2.5\,\mathbb{1}[\text{away back-to-back}],
\qquad p_h = \Phi\!\left(\frac{\mu}{11.5}\right),
$$

where $h$ is home court (half this season's fitted edge, half a fixed 2.5). The **game prediction** adds tonight's
absences, the **season simulation** plays the rest of the schedule 10,000 times from the same rating, and the
**in-game model** starts from the same margin.

**Shot quality** gives every field-goal try an expected make rate $\text{xFG}_i$ from its distance band and shot type,
and every free throw the shooter's shrunk percentage. A team's expected points are

$$
\text{xPts}_T = \sum_{i \in \text{FGA}_T} v_i\,\text{xFG}_i + \sum_{j \in \text{FTA}_T} \widehat{\text{FT\%}}_j,
$$

with $v_i \in \{2, 3\}$. The gap between the two teams' expected points is the shot-quality margin.

| Where you see it | Number | Model |
|---|---|---|
| Tonight, previews | Modeled winner, projected score | [Game prediction](/nba/models/game-prediction/) on the [team rating](/nba/models/power-ratings/) |
| Game pages | How it swung, win % added | [In-game win probability](/nba/models/in-game-win-probability/) |
| Game pages | Shot chart, points against expected | [Shot quality](/nba/models/shot-quality/) |
| Game pages | The four factors | [Four factors](/nba/models/four-factors/) |
| Game pages | Game Score | [Game Score](/nba/models/game-score/) |
| Game pages | How rare was it | [Swing rarity](/nba/models/swing-rarity/) |
| Standings, team pages | Projected record and range | [Season simulation](/nba/models/season-simulation/) |
| Team pages, standings | House rating and rank | [Team rating](/nba/models/power-ratings/) |

## Notation

| Symbol | Meaning |
|---|---|
| $r_T$ | team rating, points per 100 possessions better than average |
| $h$ | home-court edge |
| $\mu$ | expected home margin |
| $p_h$ | pregame home win chance |
| $W_t$ | in-game home win chance at elapsed minute $t$ |
| $\text{xFG}_i$ | expected make rate of shot $i$ |
| $\text{eFG\%}$ | $(\text{FGM} + 0.5\,\text{3PM}) / \text{FGA}$ |
| $\text{TOV\%}$ | turnovers per possession |
| $\text{ORB\%}$ | offensive rebounds over available offensive rebounds |
| $\text{FTr}$ | free throws made per field-goal attempt |
| $\text{Poss}$ | the average of both teams' $\text{FGA} - \text{ORB} + \text{TOV} + 0.44\,\text{FTA}$ |
| Net rating | $100\,(\text{PTS} - \text{OPP})/\text{Poss}$ |

## How we test a model

Every forecast is scored on seasons or games the fit never saw, walk-forward for anything that runs during a season.
The scores are log loss and Brier,

$$
\text{Log loss} = -\frac{1}{n}\sum_g \Big[y_g \log \hat p_g + (1-y_g)\log(1-\hat p_g)\Big], \qquad
\text{Brier} = \frac{1}{n}\sum_g (\hat p_g - y_g)^2,
$$

with paired bootstrap intervals (95%) for every comparison between versions. Projections are scored by mean absolute
error in rest-of-season wins and by how often the stated 80% range contains the real result.

## Results at a glance

Each number comes from the model's paper, where the script that produced it is named.

| Model | Test | Result | Comparison |
|---|---|---|---|
| Team rating | walk-forward, 4,923 games, 2022-23 to 2025-26 | Brier 0.2136 | old recap rating 0.2174 (paired $-0.0038$, interval $-0.0052$ to $-0.0024$); market about 0.194 |
| Game prediction v3 | 5,278 test games | log loss gain $-0.0056$ (interval $-0.0084$ to $-0.0029$) | version 2 card |
| In-game win probability | scored each game minute, 2025-26 | Brier 0.1458 | score and time only 0.1633 |
| Shot quality (xFG) | 210,790 shots of 2025-26 | log loss 0.6416 | distance bands alone 0.6526 |
| Season simulation | 480 team-cuts in four held-out seasons | rest-of-season wins off by 4.98 on average; 80% range covers 85.6% | previous simulation 5.12 |
| Four factors | this season | explain 94.8% of the variance in net rating | |
| Game Score | this season | odd-game and even-game averages correlate 0.823 | |

## Measures computed for these pages

Computed by `site/scripts/export/nba_season.py`:

- **League rank** sorts all 30 teams on the season value. **Last 10 and the trend arrow** compare the last 10 games
  with the season: flat within 1 point (ratings, pace, shot-quality margin) or 1 percentage point (the four factors).
- **The shot chart** groups a team's tries into hexagons about 4.5 feet across. Size grows with the number of tries;
  color is points per shot minus expected points per shot, $\frac{1}{n}\sum (v_i y_i - v_i\,\text{xFG}_i)$, in the
  team's color when hot and gray when cold.
- **Points against expected** runs the real points and $\text{xPts}$ through the game, shot by shot.
- **The rotation** draws each stint on the floor from the play-by-play substitutions, colored by the score while that
  player was on.
- **How rare was it** gives, for each swing measure, the share of this season's games that were at least as extreme
  (a smaller share is a rarer game).
- **Four factors** on a game page are in points of the final margin: the season-fit weight times the gap between
  the teams times possessions over 100.
- **Projected record** is the average simulated win total, rounded, with the 10th to 90th percentile range of wins.
