# NFL season simulation: ratings, playoff odds, seeds and likely scores

Version 1.5 (December 12, 2026: player availability built and tested; after the Model Reviewer's verdict it runs in
shadow only, and posted numbers keep the flat 3.3-point quarterback rule; the posted pick record is frozen). Registry entry 27. Code: `nfl/sim.py` (ratings,
simulation, seeding, playoffs, `expected_margins`), `nfl/availability.py` (regulars, injury report, quarterback values),
`nfl/weekly.py` (seed badges, graphics, score pick, leverage and flags), `nfl/pick_record.py` (walk-forward record of
the published line). Review scripts: `nfl/review/sim_review.py`, `nfl/review/sim_seeding.py`,
`nfl/review/nfl_tiebreak.py`, `nfl/review/upgrades.py`, `nfl/review/injuries.py`, `nfl/review/wed_listings.py`. Full
test record of the availability work: `docs/whitepapers/review/nfl-injuries.md` (with the reviewer's verdict in
`nfl-injuries-reviewer.md` and the response).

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

Update, December 9: the errors are fixed. `sim.py` now carries the league's full tiebreaking procedure (ported from
`nfl_tiebreak.py`), `weekly.seed` is a thin wrapper over the same code, and win percentage uses each team's own number
of games. Replayed on final results, both now get all 84 seeds of 2020 to 2025 right. The fix moves today's published
odds: Kansas City's #1 seed chance goes from 18.6% to 7.8%, Denver's division chance from 38.1% to 49.9%, and the
Tuesday seed badges now show Denver and Pittsburgh as division leaders (common games break their ties), where Kansas
City and Cincinnati were shown before. Details are under "Errors" below.

Update, December 9 (second pass, with Eric's OK, each change shipped only if it was no worse on seasons it never saw
with a 95% interval that excludes a loss): a team whose listed starting quarterback is not its usual starter now loses
3.3 points of expected margin (walk-forward 2016 to 2026: game log loss 0.6378 to 0.6321, interval of the paired
difference −0.0096 to −0.0020), and simulated totals now spread with sd 13.5 instead of 9.5 (log score better by 0.17
per game, −0.20 to −0.14). Raising the rating shock sd from 2 to 4 improved playoff Brier by 0.0010 on 2021 to 2025
but its interval (−0.0026 to +0.0007) includes a loss, and it made game win chances slightly worse, so it was not
shipped. No team's playoff, division or #1 seed odds today move by more than 2 points.

Update, December 12 (player availability; Eric asked how much the models count injuries and each missing player).
The flat 3.3-point quarterback rule is replaced, for the coming week's games, by a value for each quarterback: a fixed
2.1 points for any change of starter plus 29.4 points per point of EPA per play between the usual starter and the
listed one, each shrunk toward a replacement level. Ratings are refit on margins with each past game's quarterback
loss added back, so a rating describes the team with its usual starter and the loss is counted once. On 1,803 games of
2020 to 2026 that the tuning never saw, log loss improves from 0.6365 to 0.6333 (paired difference −0.0032, 95%
interval −0.0065 to −0.0002) and margin RMSE from 13.01 to 12.95. Values for offensive line, receivers, backs, front
seven, secondary and kicker, from the official injury report and snap counts, did not help with the information a
Tuesday or Wednesday run has and failed on the development seasons; carrying known absences past the next week did
not pass either. Neither ships. Details are under "Player availability" below.

Update, December 12 (evening, after the Model Reviewer's verdict). The quarterback value does not ship. The first fit
defined each team's usual starter over the whole season, later games included, which production cannot do. Refit with
every input from earlier games only, and replayed with the starters games.csv listed at 10 AM ET on Wednesday (what a
post actually sees), the best version chosen on 2017 to 2019 improves log loss from 0.6391 to 0.6355, paired
difference −0.0036 with a 95% interval of −0.0074 to +0.0002, which includes a loss. The flat 3.3-point rule stays on
every posted number (`sim.AVAIL = False`); the new code prices each coming week in shadow and the lines are stored in
each posted preview's JSON. The Wednesday listing turned out to be wrong for 8% of listed team-games and to miss 29% of
real starter changes (2021 to 2026), which costs any model about 0.003 of log loss against the backtests that use the
starter who played. Also fixed: a failed data download no longer deletes good files and every fallback is labeled;
win chances print as whole percents; the preview's season record is graded from the picks as posted, with the weeks
before launch labeled as a replay of the launch model.

## What it feeds

| Graphic and line | Code | Quantity |
|---|---|---|
| Tuesday standings: projected record | `sim.run` | rounded mean simulated wins |
| Tuesday standings: playoff, division, #1 seed, conference, Super Bowl odds | `sim.run` | share of simulated seasons |
| Tuesday standings and Wednesday preview: seed badges | `weekly.seed` | current seeds from today's standings |
| Wednesday preview: modeled winner and win chance | `sim.run` (`p_home`) | share of simulated wins, whole percent |
| Wednesday preview: Fine Print line | `sim.run` (`margin_med`) | median simulated margin, to the half point |
| Wednesday preview: score prediction | `weekly.score_pick` | a real-looking final score near the median simulated margin and total (below) |
| Wednesday preview: Game of the Week, pills and flags ("NEAR-LOCK", "LONG SHOT") | `weekly.leverage`, `weekly.pill`, `weekly.team_flags` | win-versus-loss swing in each team's odds |
| Wednesday preview: season record | `pick_record.posted_record` | frozen picks: Weeks 1-13 a replay of the launch model, later weeks as posted |
| Posted preview JSON only: `shadow` | `sim.shadow_margins` | the availability model's coming-week lines, never printed |

## Data

The nflverse schedule file (`nfl/raw/games.csv`, from `nflverse/nfldata`): scores, home and away rest days, site,
roof, temperature, wind, closing spread, total and moneylines, and starting quarterbacks. The closing lines are used
only as baselines in this review; the house ratings never read them.

Player availability (since December 12) adds four nflverse release files per season (CC-BY-4.0): `injuries` (the
official weekly report: game status Out, Doubtful or Questionable and practice participation), `snap_counts` (each
player's share of his unit's snaps in each game), `weekly_rosters` (roster status, including reserve lists) and
`stats_player` (quarterback passing and rushing EPA by game). `sim.run` pulls this season's files when they are missing
or more than 6 hours old (`availability.ensure`), last season's snap counts, reports and rosters once.

## The model

### Ratings

For regular-season game $g$ with home team $H(g)$, away team $A(g)$, home margin $y_g$ and $n_g = 1$ unless the site is
neutral, the power ratings $r$ and home edge $h$ solve

$$\min_{r,h}\ \sum_g \big(y_g - h\,n_g - r_{H(g)} + r_{A(g)}\big)^2 + \lambda \sum_i \big(r_i - c\,r_i^{\text{prev}}\big)^2 + \lambda_h (h - 1.5)^2,$$

with $\lambda = 8$, $\lambda_h = 20$ and $c = 0.5$. In matrix form, $\hat\beta = (X^\top X + \Lambda)^{-1}(X^\top y + \Lambda \beta_0)$.
The ratings are then centered to mean zero. Last season's ratings $r^{\text{prev}}$ come from the same regression with
$\lambda = 3$ toward zero. Scoring ratings for the total use $\text{points} = \mu + o_{\text{team}} + d_{\text{opp}} + h_p\,[\text{home}]$,
penalty 25 toward 0.2 times last season's scoring ratings (penalty 15 toward zero for those), with $\mu$ the season's mean
points per team-game.

Why: least squares on margins with a home term is the oldest rating method for the NFL with a published record (Harville
1980). The ridge penalty (Hoerl and Kennard 1970) is the same as a normal prior on each rating; $\lambda = 8$ means the
prior weighs about as much as eight games. Carrying a shrunk share of last season's rating follows the state-space view
of team strength that persists but decays between seasons (Glickman and Stern 1998).

### One game

$$m_g = h\,n_g + r_{H} - r_{A} + 0.35\,\mathrm{clip}(\text{rest}_H - \text{rest}_A, -3, 3) - (L_H - L_A),$$
$$t_g = \mathrm{clip}\big(2\mu^* + 0.34 + 1.14\,(o_H + d_A + o_A + d_H) + 2.06\,\text{roof}_g - 1.50\,(q_H + q_A) - w_g,\ 34,\ 60\big),$$

where $\mu^*$ is the league's points per team-game with last season counted as 20 more games, and $\text{roof}_g = 1$ in a dome
or a retractable-roof stadium (since December 28; see Expected totals and score picks below).

where $w_g$ removes up to 5 points for wind above 12 mph and up to 3 for cold below 40 degrees outdoors.

$q_i = 1$ when the schedule file names a starting quarterback for team $i$ in game $g$ who is not the team's usual
starter, and the usual starter has at least three starts; otherwise 0 (`sim.usual_qb`, `sim.qb_change`). The usual
starter is the one with the most starts in the team's finished games this season (on equal starts, the one who started
first). A missing name never counts. nflverse's `games.csv` lists the coming week's starters before kickoff (on
Wednesday, December 9 every Week 14 game had both names) and leaves later weeks blank, so only the next week's games
can carry the adjustment. The 3.3 points (`QB_PTS`) is the slope of walk-forward margin residuals on $q_A - q_H$ over
2013 to 2025; refit each season on the seasons before it, it ranged from 2.9 to 4.1.

$L_i$ is team $i$'s availability loss in points. Posted numbers use the flat rule, $L_i = 3.3\,q_i$, for every game
(`sim.AVAIL = False` since the December 12 retest). With player availability on, the coming week's games (the earliest week still to play) use the
quarterback loss of the next section on ratings refit with past losses added back; later weeks and the playoffs keep
the flat rule on raw ratings, as before, because carrying absences further did not pass its test.
`sim.expected_margins` builds $m_g$ for both `sim.run` and `pick_record.py`.

### Player availability

*Status: shadow only. Nothing below changes a posted number. With `sim.AVAIL` off, `sim.run` computes these lines for
the coming week and returns them under `shadow`; `weekly.py` stores them in the posted preview's JSON. The shadow
parameters are the production-faithful refit described at the end of this section; the numbers in the next paragraphs
are the first (December 12, afternoon) fit, kept for the record.*

**Quarterback loss.** For team $i$ with usual starter $u$ (most starts this season, at least three) and listed starter
$s \ne u$ for game $g$,

$$L_i = \beta_0 + \beta_1\,\big(v_u - v_s\big), \qquad v_q = \frac{E_q + n_0\,\mu_0}{N_q + n_0},$$

where $E_q$ and $N_q$ are quarterback $q$'s EPA and plays (passes, sacks and runs, nflverse player stats) in this
season's games before week $w$, $\mu_0 = -0.10$ EPA per play is the replacement level a quarterback is shrunk toward and
$n_0 = 300$ plays the weight of that prior. $L_i = 0$ when $s = u$ or either is unknown. The fit (least squares on every
2013 to 2025 game, with one rating per team-season so that only changes within a season identify the terms) gives
$\beta_0 = 2.12$ points (standard error 0.54) and $\beta_1 = 29.4$ points per EPA per play (7.2). The fixed part says a
change of starter costs about 2 points beyond the measured quality gap; the slope turns a gap of 0.1 EPA per play into
about 3 points of margin. Before $n_0$, $\mu_0$ and the weight on earlier seasons were picked, 36 settings were scored on
the development seasons 2017 to 2019 only (below); the best used this season's plays alone.

Why EPA per play and shrinkage: expected points added is the standard per-play value measure in public NFL analysis
(Yurko, Ventura and Horowitz 2019). A backup's few plays are noisy, so each value is pulled toward a replacement level
with a fixed number of pseudo plays, the empirical Bayes form of Efron and Morris (1975).

**No double counting.** Ratings are fit on margins with each past game's loss added back,
$y_g^{*} = y_g + L_{H,g} - L_{A,g}$, where $L$ for a past game uses the starter who actually played and the values as of
now. A rating then means "this team with its usual starter", and the coming game's $L$ is measured against that.

**Coming week only.** $s$ comes from the listed starters in `games.csv`. When a coming game has no listed starter, the
usual starter's chance of missing it comes from the latest final injury report ($\pi_c$ below) and the loss is
$\pi\,(\beta_0 + \beta_1(v_u - v_a))$ with $a$ the team's most recent other starter (or the replacement level).

**Report categories.** For each regular, the chance of missing the game by his status before it, fit on 2016 to 2025
(weekly roster statuses before 2016 are not week by week): on a reserve list or no longer with the team, 1.00; Out,
1.00; Doubtful, 0.99; Questionable with no practice, 0.52, limited, 0.25, full, 0.13; listed without a status, 0.02;
not listed, 0.03. A week's report counts only once it carries game designations (Friday) or the team's game that week
is over; a Wednesday report with practice lines only is ignored and the previous week's state is carried one week
with the historical share still missing a week later (0.61 for a regular who missed the last game while not on the
report, 0.64 for one who was Out, 0.93 for one on a reserve list; a player who played is not carried).

**Tested and not shipped.** Position-group values (offensive line, receivers and tight ends, running backs, front
seven, secondary, kicker) for regulars (players in at least half of the team's games so far with at least half of the
unit's snaps when they play), fit the same way: 1.15, 0.43, 2.04, 0.38, 1.32 and 0.70 points per missing full-time
regular. In the shipped parameters (`nfl/data/availability_params.json`) they are 0. Also tested and not shipped:
carrying known absences into weeks after the next.

**Production-faithful refit (December 12, evening; the shadow parameters).** The first fit counted a team's usual
starter over the whole season, so a replacement who later took over was "not usual" in games where production, which
sees only earlier games, would already call him usual. The fitting panel now builds every term as
`availability.losses` sees it before a game: regulars, usual starter, the replacement's earlier starts and both values
from earlier weeks only (`injuries.fe_panel(walk=True)`). Chosen on 2017 to 2019 from eight usual-starter rules and a
36-setting grid (below): the same most-starts rule, $n_0 = 600$, $\mu_0 = -0.15$, fit without the group terms. Fit on
2013 to 2025: $\beta_0 = 0.13$ (0.64), $\beta_1 = 64.4$ per EPA per play (9.5). The fixed 2-point cost of the first fit
disappears: split by the replacement's earlier starts, it is 2.08 (0.93) on his first start, 0.91 (0.79) after one or
two and −0.06 (0.82) after three.

**Downloads.** `availability.fetch` writes each file to a temporary name and swaps it in only after a complete
download that passes `availability.check_download`: the header must hold the columns `Avail` reads, the last line must
be complete, every row must be from the season asked for, and the file must keep at least 90% of the rows of the copy
it replaces (the files only grow through a season). So a failed pull, an HTML error page served with status 200, a
cut-off file or last season's file keeps the earlier copy. Every pull has a time limit: 180 seconds and 3 tries a file
when availability prices the posted line, 45 seconds and one try for the shadow, so a host that hangs cannot hold up
the Wednesday post (a hung host otherwise cost about 8 minutes a file). `sim.load_availability` uses a copy up to 8 days old and labels the
status "stale" (with "time limit ... reached" when the limit cut the pull short); with no usable copy it returns the
reason, `sim.run` falls back to the flat rule and prints a warning,
and `weekly.py` writes the rule into the post's JSON (`model`) and, when availability is the posted method, adds a
footer line to the graphic.

### One simulated season

Each run draws one shock per team, $\varepsilon_i \sim N(0, 2^2)$, kept for all its games and its playoff games. Each
remaining game draws $M_g \sim N(m_g + \varepsilon_H - \varepsilon_A, 13^2)$ and $T_g \sim N(t_g, 13.5^2)$ floored at 20; the
home team wins when $M_g > 0$ and the points are $(T_g \pm M_g)/2$, rounded. Averaging over the shocks, the published win chance is

$$P(\text{home wins}) = \Phi\!\left(\frac{m_g}{\sqrt{13^2 + 2\cdot 2^2}}\right) = \Phi\!\left(\frac{m_g}{13.30}\right).$$

Why normal margins: Stern (1991) showed NFL margins around the point spread are close to normal with a standard
deviation near 14 points. The residual standard deviation of our own margins, 13.07 points over 2021 to 2026 (below),
supports 13 plus the shock. The total sd of 13.5 (9.5 before December 9) matches how far real totals land from
$t_g$: 13.5 points over 2019 to 2026.

### Score prediction

`weekly.score_pick` starts from the line we print, $\ell = |\tilde m|$ to the nearest half point (at least 0.5), and allows only
scores whose margin is within half a point of it: the whole number itself, or either neighbor of a half. Among those it
picks the (winner, loser) score, winner 10 to 59, that maximizes

$$\log f(w, l) - \frac{\big((w + l) - \tilde t\big)^2}{2 \cdot 1^2},$$

where $\tilde t$ is the median simulated total and $f$ is how often that final has happened since 2010, smoothed toward the
product of how often each team score happens. The favorite is always the winner, and the pick does not land on the other
side of a betting line from our own printed line (the one exception would be a printed Pick'em against a half-point line). The 1-point give on the total is the value with the lowest miss per
team on 2013 to 2018. That curve is shallow (7.483 at 1, 7.499 at 2, 7.571 at 10), so the exact value is not sharply known.

### Seeds and playoffs

Since December 9, `sim.seeds` ranks each division and then the conference by win percentage (wins plus half of ties,
over the games that team plays, so a canceled game is handled) and breaks ties with the league's procedure. Division
ties: head-to-head, division record, common games, conference record, strength of victory, strength of schedule,
combined conference rank and combined league rank in points scored and allowed, net points in common games, net
points. Wild-card and division-winner ties: first only the best tied team of each division stays in (by the division
steps), then head-to-head (with three or more teams, only a sweep counts), conference record, common games (at least
four), strength of victory, strength of schedule, the two point rankings, net points in conference games, net points.
When a step drops some teams but leaves two or more, the procedure starts again from its first step; after a team is
placed, the rest start over. Net touchdowns and the coin toss are replaced by team order. Simulated games carry
simulated points (margin rounded, at least 1 for the winner, total split around it), built only when a tie reaches
the points steps. Seeds 1 to 4 are division winners, 5 to 7 the next best. The playoff bracket reseeds, the higher
seed hosts and the Super Bowl is neutral. `weekly.seed` (the badges, seeds 1 to 16 and division ranks) calls the same
code on today's standings, so the badges and the simulation cannot disagree.

Before December 9 both used a short chain (record, head-to-head, division record, conference record, point
differential), and inside the simulation head-to-head never ran (S1).

## Assumptions

* A team's strength is one number for the season plus one shock per simulated season. A change of starting
  quarterback enters for the coming week's games, priced by the two quarterbacks' shrunk EPA per play; later weeks use
  the flat 3.3 points when a starter is listed. Injuries at other positions and late-season resting are not in the
  posted number.
* The listed starter in `games.csv` is right. In the backtest it is the starter who played.
* Margins and totals are independent normals. Ties are never simulated.
* Home edge is shared by all teams.

## Validation

The tables in this section up to "Upgrades tested December 9" describe the model before that pass (no quarterback
adjustment, total sd 9.5); the game-level win chance and margin numbers there do not include the adjustment.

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

The house total in this table is the one used before December 28. It ran 0.55 points low on average.

### Expected totals and score picks (December 28, 2026)

Eric noticed that the Week 16 score picks were nearly all alike. Two causes, measured by `python nfl/review/totals_review.py
nfl/raw/games.csv`. The old score rule let common finals pull the pick up to several points away from our own margin. And
the old total used only this season's scores, with no roof and no quarterback. The new total's settings were chosen on 2013 to
2018; each test season's coefficients come from earlier seasons only, scaled by the slope of real totals on the model's own
earlier unseen predictions (0.84 for the production fit). Weather is blank throughout, as it is on a Wednesday.

| 2019 to 2026, 2,096 unseen games | Old total | New total | Closing total |
|---|---|---|---|
| RMSE | 13.671 | 13.472 | 13.111 |
| Average miss | 10.84 | 10.70 | 10.36 |
| Standard deviation within a season | 2.06 | 2.93 | 4.23 |
| Calibration slope [95%] | 0.79 [0.59, 1.00] | 0.89 [0.73, 1.06] | 1.00 [0.88, 1.13] |

Paired squared-error gain 5.39, 95% interval 3.06 to 7.74 (weeks resampled), positive in all eight seasons; without the
quarterback input 4.66, 2.81 to 6.57. The slope interval contains 1 in every season. The average miss does not pass in
every season: in 2021 totals ran 2.01 points too high, and that interval (0.47 to 3.46) excludes zero. The other seven
include it.

The gain is probably a little flattering. The numeric settings came from 2013 to 2018 alone, but the choice of inputs (roof,
quarterback, weather) was explored with the test results in view. The conservative figure uses scoring ratings only, with
neither roof nor quarterback: 2.68, 1.18 to 4.30. On 2013 to 2018 alone the full version's gain over the old formula is 2.3,
with an interval that includes a small loss (Model Reviewer: -0.44 to 5.01). Games after December 24, 2026 are the first fully unseen test.

| Score picks, 2019 to 2026 | Old | New | Real finals |
|---|---|---|---|
| Most common score, share of a week's games | 42% | 17% | 10% |
| Margin of 3 or 4 | 53% | 24% | 19% |
| Lands on the closing line (no spread result) | 12.3% | 7.6% | |
| Opposite side of the closing line from our own line | 7.2% | 0% | |
| Miss per team, points | 7.553 | 7.474 | |
| Spread record | 50.1% | 49.9% | |

Miss per team improves by 0.079, 95% interval 0.030 to 0.127. Winners, win chances and playoff odds do not change.

Limits: totals ran 2.0 points too high in 2021 and 1.3 too low in 2024, because the league's scoring level moves between
seasons. The backtest uses actual starting quarterbacks, not the Wednesday listing; with
the starter of each team's last game standing in for that listing, the squared-error gain is 4.17, 1.90 to 6.59. The closing total is still clearly
better. The frequency table $f$ uses every season since 2010, test seasons included.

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
| Shipped December 9 (full procedure, games per team) | 0.1273 | 0.3859 | 0.1119 | 0.0382 |

The last row was run after the fixes (`python nfl/review/sim_review.py playoffs --current-only`). In the same harness
on the same day, the code before the fixes scores 0.1268 / 0.1136 / 0.0387 (playoffs / division / #1 seed Brier) and
the head-to-head fix alone 0.1257 / 0.1127 / 0.0381. The full procedure is better on division and #1 seed and 0.0016
worse on playoffs than the one-line fix. The difference comes from a handful of team-cuts where the two procedures
break a simulated tie differently (largest: San Francisco after Week 15 of 2021, 90% with the short chain, 78% with
the full one; Cincinnati 2022, where the 16-game percentage matters). The league's procedure decides the real seeds,
so it is the correct rule whatever these five seasons happen to score.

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

### Upgrades tested December 9

Each candidate was scored against the model it would replace on games or team-seasons it never saw. Differences are
new minus old on a loss (negative is better); 95% intervals come from 2,000 bootstrap draws resampling games, or
season-cuts for playoff odds (`python nfl/review/upgrades.py qb | total | shock`). Walk-forward game rows cover
2016 to 2026 (2,821 decided games, ratings from earlier weeks only, relocated teams mapped to their current code).

| Upgrade | Measure | Old | New | Paired difference (95% interval) | Verdict |
|---|---|---|---|---|---|
| Quarterback change, 3.3 points (refit each season on 2013 through the season before) | game log loss | 0.6378 | 0.6321 | −0.0057 (−0.0096 to −0.0020) | shipped |
| | game Brier | | | −0.0027 (−0.0043 to −0.0011) | |
| | margin squared error | | | −2.50 (−4.19 to −0.86) | |
| | log loss, the 24% of games with a flag | | | −0.024 (−0.039 to −0.008) | |
| Total sd 13.5 instead of 9.5 (2,832 games) | log score of the real total | | | −0.173 (−0.203 to −0.142) | shipped |
| | continuous ranked probability score | | | −0.194 (−0.230 to −0.158) | |
| | share of totals inside the 80% band | 63.5% | 79.8% | | |
| Rating shock sd 4 instead of 2 (2021 to 2025, cuts after Weeks 2, 4, 6, 8, 10, 12 and 15, 10,000 runs, 1,120 team-cuts) | playoff Brier | 0.1414 | 0.1404 | −0.0010 (−0.0026 to +0.0007) | not shipped: interval includes a loss |
| | division Brier | 0.1224 | 0.1213 | −0.0011 (−0.0032 to +0.0010) | |
| | #1 seed Brier | 0.0424 | 0.0418 | −0.0007 (−0.0013 to +0.0000) | |
| | game win chance log loss, 2016 to 2026 | 0.6378 | 0.6384 | +0.0006 (−0.0001 to +0.0012) | |

The quarterback adjustment lowers log loss in every one of the 11 test seasons. The test uses the starters the
schedule file lists after the games; the names it lists before kickoff can differ when a starter is ruled out late, so
the live gain may be a little smaller. The flag also counts a planned change (a rookie taking over keeps the flag
until he has more starts than the man he replaced).

Rating shock sd 4, playoff Brier by cut (sd 2 vs sd 4): after Week 2, 0.2015 vs 0.2006; Week 4, 0.1662 vs 0.1659; Week 6,
0.1405 vs 0.1416; Week 8, 0.1425 vs 0.1413; Week 10, 0.1385 vs 0.1353; Week 12, 0.1211 vs 0.1189; Week 15, 0.0797 vs
0.0790. With the full tiebreak code the gain is half what the review measured before the port (0.0018), and five
seasons cannot separate it from zero.

Pick record (`python nfl/pick_record.py`), the printed half-point line graded walk-forward:

| Seasons | Straight up, before | after | Against the spread, before | after |
|---|---|---|---|---|
| 2026 through Week 13 | 118-74 | 123-69 | 93-83-7 | 96-80-7 |
| 2021 to 2025 | 852-503 | 863-492 | 613-625-32 | 601-638-31 |

The adjustment picks more winners but did not help against the spread in 2021 to 2025: the market already prices
quarterback changes.

### Player availability, tested December 12

Script: `nfl/review/injuries.py`; full record in `docs/whitepapers/review/nfl-injuries.md`. Every game of week $w$ is
predicted with `sim.expected_margins` from games of earlier weeks; parameters for test season $T$ are fit on 2013 to
$T-1$ (report categories on 2016 to $T-1$); every setting and every keep-or-drop choice was made on the development
seasons 2017 to 2019 before a test season was scored. "Wednesday information" means the previous week's reports and
rosters plus the listed starters, what the Tuesday standings and Wednesday preview know. Intervals: 2,000 bootstrap
draws over games. Differences are new minus old in thousandths of log loss (negative is better).

Quarterback settings on the development seasons: a first grid of 27 (weight on each earlier season 0.4, 0.7 or 1.0;
150, 300 or 600 pseudo plays; replacement level −0.15, −0.10 or −0.05; value on raw ratings) scored 0.6188 to 0.6208,
best at the lightest weight and fewest plays, the edge of the grid. Nine more settings past that edge, in the shipped
form: weight 0.2 or 0.4 scored 0.6164 to 0.6170, this season alone 0.6157 to 0.6160 across 75 to 300 plays and −0.15
to −0.05. Chosen: this season alone, 300 plays, −0.10 (0.6157).

| Test season | Games | Flat rule log loss | New | Paired difference (95% interval) | Margin RMSE, flat to new | Calibration slope (95%), new | Intercept, new |
|---|---|---|---|---|---|---|---|
| 2020 | 255 | 0.6259 | 0.6261 | +0.2 (−9.1 to +9.7) | 12.96 to 12.96 | 1.11 (0.70 to 1.51) | −0.11 |
| 2021 | 271 | 0.6437 | 0.6420 | −1.7 (−9.4 to +5.0) | 14.07 to 14.07 | 0.93 (0.55 to 1.30) | +0.02 |
| 2022 | 269 | 0.6419 | 0.6372 | −4.7 (−12.9 to +3.6) | 11.98 to 11.89 | 1.10 (0.65 to 1.56) | +0.04 |
| 2023 | 272 | 0.6489 | 0.6427 | −6.1 (−14.0 to +1.7) | 13.55 to 13.43 | 0.96 (0.55 to 1.37) | +0.03 |
| 2024 | 272 | 0.6198 | 0.6162 | −3.6 (−13.0 to +4.9) | 12.94 to 12.89 | 1.31 (0.87 to 1.76) | −0.02 |
| 2025 | 271 | 0.6469 | 0.6421 | −4.8 (−12.8 to +2.7) | 12.98 to 12.88 | 0.93 (0.55 to 1.31) | −0.11 |
| 2026 (through Week 14 Thursday) | 193 | 0.6247 | 0.6235 | −1.2 (−10.0 to +7.6) | 12.22 to 12.21 | 1.20 (0.70 to 1.70) | 0.00 |
| All test seasons | 1,803 | 0.6365 | 0.6333 | −3.2 (−6.5 to −0.2) | 13.01 to 12.95 | | |
| Development 2017 to 2019 | 765 | 0.6217 | 0.6156 | −6.0 (−11.8 to −0.5) | 13.38 to 13.33 | | |

Pooled test Brier 0.2227 to 0.2214 (−0.0013, −0.0026 to +0.0000), squared margin error −1.42 (−2.77 to −0.02), picks
right 63.8% to 64.1%. On the 538 test games where either rule adjusted a quarterback, −13.4 (−23.5 to −3.3). The
closing spread, a benchmark only, scores 0.6095 on the same games (margin RMSE 12.57). The flat rule's intercepts were
−0.12 in 2020 and −0.08 in 2025; both models give home teams a little too much in those two seasons (2020 had almost no
crowds). Pooled reliability, new model: in the one bin of 100 or more games that misses by more than 5 points, home
teams given 30 to 40% (mean 35.5%, 222 games) won 30.2% (flat rule: 35.5% and 28.3%, 219 games).

| Component (test seasons unless noted) | Paired difference (95% interval) | Verdict |
|---|---|---|
| Quarterback value on raw ratings vs the flat rule | −3.5 (−6.5 to −0.5); development −4.9 (−10.2 to +0.5) | ships |
| Ratings refit on quarterback-adjusted margins vs not | +0.2 (−0.9 to +1.3); development −1.2 (−3.2 to +0.6) | ships with the quarterback value (chosen on development; no measurable cost on test) |
| Position groups, Wednesday information, vs quarterback only | −0.3 (−3.8 to +3.3); development +1.7 (−2.6 to +5.9) | not shipped |
| Position groups, Friday's final report, vs quarterback only | −5.3 (−10.2 to −0.5); development +5.3 (−1.0 to +11.7) | not shipped: failed on development, and no post uses Friday information |
| Carry known absences 1 week ahead (no listed starters) vs no availability | −4.1 (−7.4 to −0.8) | used only when a coming game has no listed starter |
| Carry 2, 3, 4 weeks ahead vs no availability | −1.0 (−4.1 to +2.1), +1.2 (−1.9 to +4.4), +1.4 (−1.3 to +4.0) | not shipped |
| Refit ratings without carrying the loss, 1 week ahead | +1.2 (+0.0 to +2.4) | the reason the refit ratings are used only where the loss is applied |

The carry rule (only absences already known: missed the last game, Out, or on a reserve list) was chosen on the
development seasons over carrying every player's chance of a new injury (−2.4, −4.2, −1.8, −3.5 at 1 to 4 weeks vs
−1.7, −2.7, +0.4, −0.9) and over carrying only reserve lists past the next week (−2.0, −1.7, −0.4, −1.7).

Each input's effect on an even game, 1st and 99th percentile over 2026 games (definition of done item 3):

| Input | Points | Win chance |
|---|---|---|
| Quarterback loss, coming week | −6.3 to +5.4 | −18.1 to +15.7 |
| Ratings refit on quarterback-adjusted margins | −1.1 to +0.9 | −3.3 to +2.7 |
| New total vs the flat rule | −4.7 to +3.2 | −13.7 to +9.4 |
| Flat rule (before) | −3.3 to +3.3 | −9.8 to +9.8 |

The quarterback input exceeds the 10-point cap. The evidence that its size is right: on the 1,809 test games, the
residual of the margin around everything else has a slope of 0.97 (standard error 0.16) on the quarterback loss (the
flat rule's slope is 0.77), and in the largest groups the loss predicted −5.6 points (58 games) and +5.8 (62 games)
where the results came in at −5.3 (±1.8) and +5.8 (±1.5).

Pick record (`python nfl/pick_record.py`, Wednesday information):

| Seasons | Straight up: none, flat, new | Against the spread: none, flat, new | Margin RMSE: flat, new |
|---|---|---|---|
| 2026 through Week 14 Thursday | 118-75, 123-70, 124-69 | 94-83-7, 97-80-7, 87-83-7 | 12.22, 12.21 |
| 2021 to 2025 | 852-503, 863-492, 861-494 | 613-625-32, 601-638-31, 588-630-33 | 13.12, 13.05 |

The new line moves toward the market on quarterback changes the market already prices, so it disagrees with the
spread less often and its record against the spread is worse this season (87-83-7 against 97-80-7). The posted season
record was recomputed from the current model; since the December 12 response it is graded from frozen picks (below).

### Player availability, retested December 12 (Model Reviewer's verdict)

The independent Model Reviewer passed the work with conditions and found that the result depended on two things
production does not do: the starter who played (posts see the listing on Wednesday morning) and a usual starter
defined over the whole season. Both are fixed in the test. The Wednesday listings come from the nfldata git history
(games.csv as it stood at 15:00 UTC on the Wednesday of each game week; `nfl/review/wed_listings.csv`, built by
`nfl/review/wed_listings.py`). 2020 has none: the starter columns did not exist yet.

How often the Wednesday listing is wrong (decided games, team-games):

| Season | Listed | Wrong | Real starter changes | Missed by the listing | False flags |
|---|---|---|---|---|---|
| 2021 | 544 | 53 (9.7%) | 68 | 33 | 10 |
| 2022 | 542 | 43 (7.9%) | 109 | 28 | 6 |
| 2023 | 514 (30 not listed) | 47 (9.1%) | 108 | 32 | 7 |
| 2024 | 512 (32 not listed) | 40 (7.8%) | 96 | 29 | 8 |
| 2025 | 544 | 44 (8.1%) | 102 | 24 | 6 |
| 2026 through Week 14 Thursday | 388 | 27 (7.0%) | 55 | 12 | 4 |

From the starter who played to the Wednesday listing, test log loss rises 0.0026 for the flat rule, 0.0027 for the
first fit and 0.0034 for the refit: every backtest that uses the starter who played is about 0.003 too optimistic for
what we post. The Wednesday listing is now the headline input of the backtest.

| 2020 to 2026, 1,803 games (fit on 2013 to $T-1$, settings from 2017 to 2019) | Wednesday listing: log loss, difference vs flat (95%: games; weeks) | Starter who played |
|---|---|---|
| Flat rule (posted) | 0.6391 | 0.6365 |
| First fit (usual starter over the whole season) | 0.6361; −3.02 (−5.94 to −0.11; −6.09 to −0.16) | 0.6334; −3.18 (−6.25 to −0.11; −7.02 to +0.40) |
| Same rule refit production-faithfully | 0.6360; −3.08 (−6.63 to +0.49; −6.58 to +0.27) | 0.6333; −3.25 (−7.14 to +0.28; −7.53 to +0.62) |
| Refit, chosen on development (shadow) | 0.6355; −3.60 (−7.40 to +0.19; −7.46 to +0.35) | 0.6321; −4.43 (−8.69 to −0.25; −9.60 to +0.25) |

Development seasons 2017 to 2019 (starters who played, flat rule 0.6217): shipped rule refit 0.6166; fixed cost split by
the replacement's earlier starts 0.6165; usual starter from decayed starts (0.7, 0.5 per game) 0.6186, 0.6219; the
replacement's own value as the baseline after 150 or 300 plays 0.6181, 0.6169; no loss after three starts 0.6169;
decay with the split 0.6188. Grid over the two best rules, 150/300/600 plays, −0.15/−0.10/−0.05 and with or without
group terms: 0.6163 to 0.6172; chosen the lowest (0.61628).

Calibration per test season, refit (flat rule in brackets), Wednesday listing: slope intervals contain 1 in every
season; intercepts −0.128 (−0.125) in 2020 and −0.127 (−0.087) in 2025 sit outside ±0.10, and every intercept interval
contains 0. The 30 to 40% bin misses by 7.0 points (flat 6.3), against two standard errors of 6.5.

Settled replacements (listed starter not the usual one but started 3 of the team's last 4), result minus our margin
on that side, 156 side-games: flat rule +2.26 (+0.19 to +4.38), first fit +1.09 (−0.98 to +3.04), refit +0.40
(−1.58 to +2.58). Input size, refit, 2026: −5.2 to +5.0 points (−15.1 to +14.7 of win chance), largest 12.1. The
closing spread moves 0.63 (0.54 to 0.72) per point of the refit's quarterback loss and results 0.83 (0.47 to 1.19).

Verdict: not shipped. The refit runs in shadow, logged next to every posted line, and is proposed again only if it
passes the Wednesday-listing test with 2026-27 games added.

### The posted pick record (since December 12)

The preview's record is graded from frozen picks (`pick_record.ledger`, which reads `nfl/data/pick_ledger_2026.csv`
and nothing else). The file holds Weeks 1 to 13 as a backtest of the model as it stood at launch (ratings only; it
reproduces the 118-74 and 93-83-7 printed on December 9) and Week 14 as posted (read off the final December 9 graphic).
Straight up grades the team named; against the spread grades the printed half-point line against the printed market
line. The footer says which weeks are a replay.

The file is write-once by week (re-review finding 1). Each preview stores the lines it printed in its JSON
(`posted_picks`). A week is locked the first time a preview of it goes out live: `social/post.py` writes
`graphics/posted/<date>-nfl-schedule.json` only in live mode and only with a post URL, and the posting workflow commits
the marker together with the JSON it posted. `pick_record.lock_posted` reads that JSON as of the first commit whose
marker holds a URL (from the working tree only when the marker is not committed yet or the clone has no history) and
appends the week's rows; a week already in the file is never touched. The "NFL pick ledger" workflow
(`.github/workflows/nfl-ledger.yml`) runs the lock after every run of the posting workflow and commits the file;
`weekly.py` counts a posted week the workflow has not locked yet from the same first-posted JSON, without writing.
A dry run or a local render writes no marker, so it locks nothing. A repost, a re-render of a posted date, a repost
after Thursday's game (one game fewer) and a run with `sim.AVAIL` on change the JSON, not the ledger. Tests in
`nfl/test_availability.py` cover each of those cases in a throwaway git repository. To correct a locked week, the file
is edited by hand with Eric's OK.

## Sanity checks

* Seeding replay (`python nfl/review/sim_seeding.py`). The final regular-season results of 2020 to 2025 were run
  through `sim.seeds_for` and `weekly.seed` and compared with the real bracket (the bye team is the #1 seed and each
  wild-card pairing fixes two seeds).

| Season | sim.seeds_for as shipped | with the head-to-head fix (and weekly.seed) | full NFL procedure (`nfl_tiebreak.py`) | `sim.seeds` and `weekly.seed` after December 9 |
|---|---|---|---|---|
| 2020 | wrong field and seeds | NFC 7th seed wrong (Arizona instead of Chicago) | all 14 right | all 14 right |
| 2021 | seeds wrong | AFC 5 and 6 swapped | all 14 right | all 14 right |
| 2022 | Seattle left out | all 14 right | all 14 right | all 14 right |
| 2023 | AFC 2 and 3 swapped | all 14 right | all 14 right | all 14 right |
| 2024 | Rams left out | Rams left out (Seattle given the NFC West) | all 14 right | all 14 right |
| 2025 | #1 seed, field and seeds wrong | AFC #1 and #2 swapped (New England over Denver), NFC 5 and 6 swapped | all 14 right | all 14 right |

  Two more checks of the port: `sim.run` on the completed 2021 to 2025 seasons gives the real field, division winners
  and #1 seeds with probability 1, and on 1,500 random full seasons (2025 schedule, a third of them with coarse scores
  to force deep ties) `sim.seeds` and the reference `nfl_tiebreak.seeds` agree on every seed. With win percentage over
  each team's own games, `sim.run` projects 2022 Buffalo 13-3 and Cincinnati 12-4 (13-4 and 12-5 before).
* Speed: 10,000 simulated seasons from today's standings take 4.4 seconds (2.7 before the fixes). Division and
  conference records are computed once per simulated season as vectors, and points are built only when a tie needs them.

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
| S1 | wrong number published | `sim.py` 97 (before the fix) | `grp.sort(key=key)` with a key that reads `grp`. CPython shows an empty list to the key while sorting, so head-to-head is always 0.5 and never breaks a tie. Today's effect: Kansas City #1 seed 18.3% to 8.9%, Buffalo #1 seed 59.3% to 67.9%, Cleveland playoffs 36.4% to 43.5%, Houston playoffs 10.0% to 5.8%. | fixed Dec 9, inside the S2 port (the old function is gone; `weekly.py` never had the bug) |
| S2 | wrong number published | `sim.py` 84 to 114, `weekly.py` 182 to 218 (before the fix) | Tiebreak chain leaves out common games, strength of victory and schedule, the sweep rule for three-team wild-card ties, and (in `sim.py`) the one-team-per-division rule. Replays miss seeds in 2020, 2021, 2024 and 2025 even with S1 fixed. It also put the wrong division leaders on the December 8 standings: Kansas City over Denver and Cincinnati over Pittsburgh, both ties that common games decide. | fixed Dec 9: `Standings`, `order`, `conference_order`, `seeds` in `sim.py`; `weekly.seed` wraps them. 84 of 84 seeds. Today's odds that move more than 2 points (before, after): Kansas City #1 seed 18.6% to 7.8%, division 61.8% to 50.1%; Denver #1 seed 10.8% to 18.7%, division 38.1% to 49.9%; Buffalo #1 seed 58.9% to 64.7%; Jacksonville #1 seed 8.8% to 5.8%; Cincinnati division 52.6% to 44.4%, playoffs 89.0% to 86.5%; Pittsburgh division 36.2% to 43.6%; Cleveland playoffs 36.4% to 43.2%; Houston playoffs 10.6% to 6.4%; Chicago #1 seed 9.8% to 13.3%, division 48.5% to 51.1%; Detroit division 25.0% to 22.1%; San Francisco #1 seed 84.4% to 81.3%; Carolina playoffs and division 76.1% to 80.1%; Tampa Bay playoffs 17.6% to 14.6%, division 17.5% to 14.4%; Green Bay playoffs 12.5% to 19.9%; Rams playoffs 48.4% to 40.6% |
| S3 | could publish wrong | `sim.py` 33 | `SD_TOTAL = 9.5`, but totals miss the house expectation by 13.6 points (sd) and the closing total by 13.1. The simulated scores are too tightly packed. | fixed Dec 9 with Eric's OK: 13.5. The Wednesday score pick reads the median total, so it barely moves (no Week 14 pick changed) |
| S4 | cosmetic | `sim.py` 234 to 236, `weekly.py` 620 to 621 | The Fine Print line and win chance are read from simulated draws, so they move with the random seed. The expected margin $m_g$ and $\Phi(m_g/13.30)$ give the same numbers without noise. | held for Eric (changes how the published line is defined) |
| S5 | could publish wrong (rare) | `sim.py` 103 | Win percentage divides by 17 for every team; a canceled game (Buffalo at Cincinnati, 2022) understates those teams. | fixed Dec 9: win percentage over each team's own games, and the projected losses use the same count. No 2026 number changes (every team has 17 games) |
| S6 | cosmetic | `sim.py` 225 | The modal `score` in `sim.run` ignores every simulated loser score under 3, so 7-0 or 10-2 can never be predicted. | moot for posts: since PR 98 the preview uses `weekly.score_pick`, which allows any loser score; `score` is only printed by the command line |

## Limitations

* The closing spread beats the house line in every season tested. The house line is an opinion from results alone;
  it should never be presented as a better forecast than the market.
* Late-season playoff odds are overconfident (see the calibration table and the records-only comparison).
* Injuries at positions other than quarterback do not move the posted number. They were tested (Player availability):
  with Friday's final report they helped on 2020 to 2026 but hurt on the development seasons, and with what a Tuesday
  or Wednesday run knows they added nothing.
* The quarterback adjustment (flat rule posted, per-player value in shadow) trusts the starter listed on Wednesday
  morning. That listing is wrong for about 8% of team-games and misses about 29% of real starter changes (2021 to
  2026; 22% to 24% in 2025 and 2026), worth about 0.003 of log loss against backtests that use the starter who played.
  The posted number is not refreshed when a listing changes later in the week.
* The per-player quarterback value did not pass with production-like inputs and runs in shadow. Its fixed cost of a
  change fades as a replacement settles in (2.1 points on a first start, about 0 after three), which the shipped
  single cost cannot show; the flat rule overcharges settled replacements by about 2.3 points (+0.2 to +4.4).
* The market moves only 0.63 points per point of the shadow model's quarterback loss.
* A failed, rejected or timed-out availability download falls back to the earlier copy (up to 8 days old) or to the
  flat rule, and says so. The download check guards against a wrong or cut-off file, not against a well-formed file
  with wrong values.
* The quarterback EPA comes from nflfastR's expected points model, trained on past seasons; last season's quarterback
  losses are not added back in the carryover prior.
* A quarterback's value uses only this season's plays. A veteran backup with a long record is treated like any backup
  until he plays.
* Absences are not carried past the next week, and playoff games use raw ratings: a team whose starter is out for the
  season is simulated with its raw rating from Week 16 on.
* No rest of starters, no weather forecasts before game day.
* Exact-score predictions are weak by nature: the modal score is one cell among hundreds.

## Improvements

Tested walk-forward, fit on 2021 to 2023 and scored on 2024 to 2026 (735 games), unless noted.

| Idea | Result on held-out games | Verdict |
|---|---|---|
| Fix the head-to-head sort (S1) | playoff Brier 0.1271 to 0.1258, log loss 0.3867 to 0.3833 | shipped Dec 9 inside S2 |
| Rating shock sd 4 instead of 2 (with S1 fixed) | playoff Brier 0.1258 to 0.1240, log loss 0.3833 to 0.3755; #1 seed Brier 0.0383 to 0.0380 | retested Dec 9 with the full tiebreak code: interval includes a loss, not shipped |
| Quarterback change flag (starter is not the team's most frequent starter so far, at least three starts), fit −1.63 points per backup start | log loss 0.6347 to 0.6317, Brier 0.2222 to 0.2208, margin RMSE 12.93 to 12.83 | shipped Dec 9 at 3.3 points (the first test let a missing name count as a change and fit on 2021 to 2023 only) |
| Blend the closing spread into the line | best weight on the spread is 1.0; log loss 0.6050 vs 0.6047 for the spread alone | the market makes the house line redundant; keep them separate and say so |
| Margin sd fit for log loss (14.0) | log loss 0.6352 vs 0.6347 | no gain |
| Margin sd rising with the closing total (variance fit on 2011 to 2020) | log loss 0.611631 vs 0.611643 on 2021 to 2025 | no gain; margin sd is flat across totals (12.7, 13.2, 13.2, 13.0 by quartile) |
| Opponent-adjusted EPA margin as a second rating, blended | weight 0 chosen on 2021 to 2023 | no gain in this form |
| Full NFL tiebreakers (S2) | seeds right in 6 of 6 replayed seasons instead of 2 of 6 | shipped Dec 9 |
| Rest: the walk-forward residual implies 0.54 points per day of rest edge (0.35 shipped) | fit in sample on 2021 to 2026 | test before changing |

Home edge fitted at season's end was 1.45, 1.97, 2.53, 1.48 and 1.84 points for 2021 to 2025 and is 0.33 so far in
2026; the raw home margin in non-neutral games was 1.57, 2.12, 2.71, 1.72, 2.18 and 1.01. The prior of 1.5 is in range.

## Reproduce

```
python nfl/review/sim_review.py games        # game-level walk-forward and improvements
python nfl/review/sim_review.py playoffs     # playoff-odds calibration at cut weeks
python nfl/review/sim_review.py playoffs --current-only   # the shipped code only (about 30 s)
python nfl/review/sim_review.py stability    # seeds, number of simulations, tuning, today's effect of the S1 fix
python nfl/review/sim_seeding.py             # replay 2020-2025 seeds through sim.seeds and weekly.seed (84 of 84 since Dec 9)
python nfl/review/nfl_tiebreak.py            # the same replay through the full NFL procedure
python nfl/review/upgrades.py qb             # quarterback change, walk-forward 2016 to 2026
python nfl/review/upgrades.py total          # total sd
python nfl/review/upgrades.py shock          # rating shock sd 2 vs 4, playoff odds at seven cut weeks (about 7 min)
python nfl/pick_record.py [--flat-qb|--no-qb] # walk-forward record: the posted rule (default), the flat rule, or neither
python nfl/pick_record.py --ledger           # the posted record from the frozen picks
python nfl/pick_record.py --lock [--dry]     # lock live-posted weeks not yet in the ledger (write-once)
python -m pytest nfl/test_availability.py    # download fallback, checks and time limit, labels, write-once ledger
python nfl/review/injuries.py panels         # player availability: regulars, report categories, absences 2013-2026 (~3 min)
python nfl/review/injuries.py tune           # quarterback value settings and group shrinkage, 2017-2019 only
python nfl/review/injuries.py dev prior      # development seasons, Wednesday information (dev final: Friday)
python nfl/review/injuries.py test prior     # test seasons 2020-2026, Wednesday information (test final: Friday)
python nfl/review/injuries.py ahead-dev      # carry rules for later weeks, development seasons
python nfl/review/injuries.py ahead          # games 1 to 4 weeks ahead, test seasons
python nfl/review/injuries.py swing prior    # each input's 1st and 99th percentile effect on an even game, 2026
python nfl/review/injuries.py reliability prior
python nfl/review/wed_listings.py --repo DIR # Wednesday 10 AM listings from a full nfldata clone
python nfl/review/injuries.py faithful dev   # usual-starter rules on 2017-2019, production-faithful refit
python nfl/review/injuries.py grid walk      # settings grid on 2017-2019 (also: grid split_k)
python nfl/review/injuries.py response       # Dec 12 retest: Wednesday listing and starters who played, 2020-2026
python nfl/review/injuries.py fit            # shadow parameters -> nfl/data/availability_params.json
python nfl/review/injuries.py today          # today's playoff odds and Week 14 and 15 win chances, flat rule vs new
```

## Version history

* 1.0 (December 8, 2026): simulation and methods page.
* 1.1 (December 9, 2026): PR 91, half of last season's rating carried into the new season.
* 1.2 (December 9, 2026): full review; S1 to S6 logged; PR 91 validated independently.
* 1.3 (December 9, 2026): S1, S2 and S5 fixed (full NFL tiebreakers shared by the simulation and the badges, win
  percentage over games played); S3, S4 and S6 held for Eric.
* 1.4 (December 9, 2026): with Eric's OK, quarterback-change adjustment (3.3 points, coming week only) and total sd
  13.5 (S3) shipped after walk-forward tests; rating shock sd 4 tested with the full tiebreak code and not shipped.
  Today's odds move by at most 1.8 points (Cincinnati division 44.4% to 46.2%, Cleveland playoffs 43.2% to 41.5%).
  The score-prediction row and S6 now describe `weekly.score_pick`.
* 1.5 (December 12, 2026): player availability (`nfl/availability.py`, `sim.expected_margins`). The coming week's
  quarterback loss is priced per player and the ratings are refit on margins with past losses added back; pick_record
  uses the same function. Position-group values and carrying absences past the next week were tested and not shipped.
  After the Model Reviewer's verdict: refit with every input from earlier games and retested with the Wednesday
  listings, the quarterback value does not pass (−3.6e-3, −7.4 to +0.2) and runs in shadow (`sim.AVAIL = False`);
  downloads swap files only on success and fallbacks are labeled; preview win chances and standings Super Bowl odds
  print as whole percents; the preview's record is graded from frozen picks. After the re-review: the ledger is
  write-once (a week locks when first posted live), downloads are checked before they replace a file, and every pull
  has a time limit (45 seconds for the shadow).

## References

* Glickman, M. E. and Stern, H. S. (1998). A state-space model for National Football League scores. Journal of the
  American Statistical Association 93, 25 to 35.
* Harville, D. (1980). Predictions for National Football League games via linear-model methodology. Journal of the
  American Statistical Association 75, 516 to 524.
* Efron, B. and Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. Journal of the
  American Statistical Association 70, 311 to 319.
* Hoerl, A. E. and Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. Technometrics 12, 55 to 67.
* Stern, H. (1991). On the probability of winning a football game. The American Statistician 45, 179 to 183.
* National Football League. Tie-breaking procedures (league rule book).
* nflverse. nfldata schedule file (Lee Sharpe).
* nflverse. nflverse-data releases: injuries, snap_counts, weekly_rosters, stats_player (CC-BY-4.0).
* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. Journal of Quantitative Analysis in Sports 15, 163 to 183.
