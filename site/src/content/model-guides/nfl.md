---
title: "NFL models"
dek: "How every NFL number on the site is made, from the value of one snap up to the playoff odds, with the math and the tests behind each."
updated: 2026-12-20
---

## How the numbers fit together

The base layer is **expected points**. For a snap in state $s$ (down, distance, field position, clock, timeouts), the
model gives a probability for each of seven next-score outcomes $k$ with point values $v_k$
($+7, +3, +2, 0, -2, -3, -7$ from the offense's side), and

$$
\text{EP}(s) = \sum_{k} v_k\, P(k \mid s), \qquad \text{EPA}_{\text{play}} = \text{EP}(s_{\text{after}}) - \text{EP}(s_{\text{before}}).
$$

Every EPA on the site, for a play, a player, a unit or a team, is a sum or an average of these. **FP-WP** then turns
the score, the clock, the snap's EP and the closing spread into the offense's chance to win, and win probability added
is $\text{WPA} = W_{\text{after}} - W_{\text{before}}$. **Deserve to Win** deals each team its own
plays again, 20,000 times, with field goal and fumble luck evened out. **The team ratings** (a ridge regression on margins) drive every pick and line and the
**season simulation**, which plays the rest of the year 10,000 times.

| Where you see it | Number | Model |
|---|---|---|
| This week, previews | Modeled winner, Fine Print line, total | [Ratings and the season simulation](/nfl/models/season-simulation/) |
| Previews | 10,000 simulated finals, what's on the line | Same paper; score grid below |
| Previews, team pages | EPA, success rate, ranks, last 4 | [Expected points](/nfl/models/expected-points/) |
| Game pages | How it swung, swing plays | [FP-WP](/nfl/models/win-probability/) |
| Game pages | Who won it, Player of the Game | [Player credit](/nfl/models/player-credit/) |
| Game pages, team pages | Deserve to win, the squares, The Verdict | [Deserve to Win](/nfl/models/deserve-to-win/) |
| Game pages | Rarity meter, scorigami line | [Rarity](/nfl/models/rarity-upsets-scorigami/) |
| Every game page | Held unless it passes | [Recap QC](/nfl/models/recap-qc/) |

## Notation

| Symbol | Meaning |
|---|---|
| $s$ | the state before a snap: down, distance, yard line, quarter, clock, timeouts, score |
| $\text{EP}(s)$ | expected points of the next score in the half, from the offense's side |
| $\text{EPA}$ | expected points added by a play |
| $W(s)$ | FP-WP, the offense's chance to win from state $s$ |
| $\text{WPA}$ | win probability added by a play |
| $r_T$ | team rating: points better than an average team on a neutral field |
| $h$ | home-field edge in points |
| $\mu_g = r_H - r_A + h$ | expected home margin for game $g$ |
| $\sigma$ | standard deviation of the margin around $\mu_g$ (13.19 when the spread is turned into a win chance) |

The pregame win chance from a margin is the normal curve,

$$
p_h = \Phi\!\left(\frac{\mu_g}{\sigma}\right).
$$

## How we test a model

Forecasts are scored walk-forward (each week predicted from earlier weeks only) or with each test season left out of
the fit, using log loss and Brier,

$$
\text{Log loss} = -\frac{1}{n}\sum_g \Big[y_g \log \hat p_g + (1-y_g)\log(1-\hat p_g)\Big], \qquad
\text{Brier} = \frac{1}{n}\sum_g (\hat p_g - y_g)^2,
$$

and new versions are compared game by game with a paired bootstrap (2,000 resamples, 95% interval). A change ships
only if the whole interval shows a gain. Season odds are scored with Brier on each yes-or-no outcome (made the
playoffs, won the division, got the top seed).

## Results at a glance

Each number comes from the model's paper, where the script that produced it is named.

| Model | Test | Result | Comparison |
|---|---|---|---|
| Expected points (v2) | 2026, never seen in the fit | next-score log loss 1.2547 | nflverse 1.2609 |
| FP-WP | 2026, refit without it | Brier 0.1579 | nflverse without the market 0.1713; score and clock 0.1729 |
| Game picks (ratings) | 1,547 games, 2021 to Week 13 of 2026 | Brier 0.2259, log loss 0.6429, 62.7% right | closing spread 0.2121, 0.6119, 66.8% |
| Deserve to Win | 2,784 team-season cuts, 2019 to 2026 | rest-of-season margin RMSE 6.565 with the real margin | real margin alone 6.581, about even |
| Player of the Game | every decided 2026 game | rebuilt pick matched the published one in 192 of 192 | |
| Recap QC | all 192 decided 2026 games | 191 pass after the December 9 fixes | the gate needs 98% |

The closing spread is better than our picks in every season tested, and the paper says so. We show the market line
next to ours for comparison and never present ours as a betting edge.

## Measures computed for these pages

Computed by `site/scripts/export/nfl_season.py` from the house play-by-play:

- **Team EPA per play** averages EPA over a team's offensive snaps (or its opponents' for defense, where lower is
  better). **Success rate** is the share of plays with $\text{EPA} > 0$. **Explosive plays** are runs of 10 or more
  yards and passes of 20 or more.
- **Third-down rate** is conversions over attempts from nflverse's third-down flags, so a first down by penalty
  counts as a conversion.
- **Last 4 and the trend arrow**: the same stat over the team's last four games, with its rank among all 32 teams'
  last four. The arrow is flat within $0.02\,|v| + 0.01$ (EPA) or $0.02\,|v| + 0.3$ (counts and points).
  Sparklines show the last six games.
- **Special teams rank** uses field goals made over expected, $3\sum (\text{made} - \hat p_{\text{make}})$ per game,
  from the house field-goal model. It is a narrow stand-in for the whole unit.
- **The preview score grid**. Every real NFL final since 2000 is a candidate score $(a, b)$, with margin $m$ and total
  $t$. Each gets weight
  $$
  w \propto n_{ab}^{1/2} \exp\!\left(-\frac{(m - \mu)^2}{2 \cdot 13.5^2} - \frac{(t - \tau)^2}{2 \cdot 13.0^2}\right),
  $$
  where $n_{ab}$ counts how often that final happened. $\mu$ and $\tau$ are adjusted until the weighted share of home
  wins equals our win chance and the weighted mean total equals our total; then 10,000 finals are drawn. Real finals
  keep the 3s and 7s of football scoring in the grid.
- **What's on the line** reruns the season simulation with this game set to a win and to a loss.
- **Injuries** list the official report with each player's share of his side's snaps this season. No win-chance value
  is attached to a single injury on the site.
