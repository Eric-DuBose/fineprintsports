# NHL pregame v3: injuries, lineups and goalie availability

Statistician, December 12, 2026, for Eric's question of the same day: how much do our prediction models count current
injuries and each missing player's own contribution? Every number below comes from
`OMP_NUM_THREADS=1 python3 nhl/review/injuries_review.py values | build | wf | report | push | accuracy | examples | slate_demo`
(about 15 minutes on 4 cores; outputs in `/tmp/nhl-review/injuries/`). Out-of-sample xG, walk-forward refit every game
date on all earlier dates, development seasons 2022-23 to 2024-25 choose, test seasons 2025-26 and 2026-27 (1,825
games through December 11). Log-loss changes are in thousandths, new minus old, negative is better; intervals are 95%
bootstraps over game dates.

## Answer in short

- **What v3 counts today.** One lineup input (`lu_gap`): the summed value of the 18 skaters expected to dress, minus the
  team's usual lineup, valued on offense only (individual xG plus half the assists per game). Its weight is 0.315
  logit per unit, so a one-SD lineup gap moves an even game about 2.3 points and the 1st/99th percentile gaps move it
  5.5 to 5.7 points. Connor McDavid ruled out against Ottawa tonight would move that game 5.8 points. Goalies count
  through the starter's GSAx (1st/99th percentile push 4.5 points).
- **What production actually sees.** Tonight's lineup is the team's last lineup, so a player hurt last night still counts
  as playing and a star coming back counts as absent until he has played once. Goalies are projected (right 63 to 66% of
  the time). The model was trained on who actually dressed and started.
- **How much that costs.** Almost nothing measurable. Posting from the last lineup and projected goalies instead of the
  real ones changes test-season log loss by -0.64 [-3.07, +1.84]. A simulated midday injury report closes about an
  eighth of the lineup misses and moves the number 0.43 points on average (more than 2 points in 8% of games, at most
  6.8), with no measurable change in accuracy: +0.47 [-0.49, +1.49] on the test seasons, -0.14 [-0.69, +0.44] on the
  development seasons.
- **Defense.** The public data has no shift charts, so nobody's on-ice defense can be measured directly. Ice time, which
  coaches hand out on the whole player, predicts how a lineup change moves a team's 5v5 xG differential better than
  v3's offense value does (+1.74 [+0.76, +2.66] thousandths of R squared). None of the skater stats, ice time included,
  predicts the change in xG *against*. In the win model the ice-time value is no better than v3's.
- **Shipped:** the news pull (ESPN injury report and NHL rosters), the projection that uses it, and a news-aware number
  computed next to every posted one and logged in a shadow ledger. **The posted number is unchanged** (checked: identical
  to the Dec 12 code on tonight's 13 games). No model change passed the acceptance rule. Turning the news number on is
  a decision for Eric (below).

## 1. What was built

`nhl/game/availability.py` holds three pieces; `pregame_v3.features_v3` and `slate()` call them only when asked, and
`pregame_v3.P`'s defaults (`lu_kind="v3"`, `lu_ref="last10"`, no news) reproduce v3 exactly (checked: zero difference
in every input on every game since 2021-22, and on tonight's slate).

1. **Skater value with ice time** (`lu_kind="toi"`, and `"blend"`, the average of it and v3's offense value). value =
   beta_pos x ice time per game entering the game (this season plus last season at half weight, shrunk to 0.85 x the
   position's average with 10 games of prior, the same shrinkage v3 uses for offense). beta_pos comes from the
   within-team-season regression of a team's 5v5 xG differential per game on the summed ice-time rates of its dressed
   forwards and defensemen, fit only on seasons before the one being predicted. Fitted values for 2026-27: forwards
   0.0079 and defensemen 0.0056 xG differential per game per minute (earlier seasons 0.0072 to 0.0076 and 0.0025 to
   0.0043).
2. **Tonight's lineup** (`project_lineup`): last game's 18, minus players reported out, plus players reported back,
   refilled to last game's forward and defense counts by the most used dressers of the last 10 games who are not out (a
   replacement-level call-up when nobody is left). A goalie reported out is not projected to start while another goalie
   from the last 10 starts is available (`pregame_v3.projected_starters(gk_out=...)`).
3. **The lineup reference** (`lu_ref="season"`), the double-counting test. v3 compares tonight's lineup with the last 10
   games' regulars, but the xG rating it adds to is built from the whole season, including games a star missed.
   "season" compares tonight's lineup with the average lineup behind the rating instead (each season game's dressed
   skaters at today's values, plus the usual lineup for the prior's five games).

Considered and set aside before testing: a skater-level on-ice xG plus-minus needs on-ice players for each shot, which
our events file does not have (only the shooter and one other player per event). The lineup-level version below is
the closest the data allows.

## 2. Sources and terms

| Source | What it gives | Terms check | Status |
|---|---|---|---|
| ESPN injury report, site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries | each team's players listed out, injured reserve, day-to-day, suspended | ESPN's public feed, the same one the NBA card has read since Dec 9 (nba/predict.py); no key; we store only who is listed and the status, never ESPN's comment text or file; credit "Data: ESPN" | wired; parser written to the format the NBA desk parses every day; NHL sample not yet seen (sandbox can't reach ESPN) |
| NHL rosters, api-web.nhle.com/v1/roster/{team}/current | who is on the NHL roster today, so a player counts "back" only if he is | NHL public API, already our source for everything NHL | wired; documented format (Zmalski's NHL API reference) |
| NHL game center boxscore, /v1/gamecenter/{id}/boxscore | goalie rows with `starter` true, the same field our lineups file reads after games | NHL public API | code path behind `news.GOALIES_NHL = False`: unknown whether the flag is set before puck drop |
| ESPN scoreboard probables | a probable starting goalie per team, if ESPN posts one for the NHL | as ESPN above | code path behind `news.GOALIES_ESPN = False`: format not verified |
| Daily Faceoff starting goalies | confirmed and unconfirmed starters by afternoon | no terms page could be found on the site (Dec 12) | **not used**; fails the terms check until Rights and Compliance clears it |

To verify the unverified pieces, trigger **Model review -> nhl-news-sample** (`.github/workflows/model-review.yml`) once
around midday and once about an hour before the first puck drop. It prints the shape of each feed and what our parsers
read from it, to the job log only. If the boxscore shows one `starter: true` goalie per team before puck drop, set
`GOALIES_NHL = True`; confirmed starters then fill v3's existing STARTERS input, as the Dec 11 design intended.

Where it runs: the new `news` job in `.github/workflows/nhl-daily-data.yml` (11:30 AM and 5:30 PM ET) saves
`nhl/game/data/news/news_<date>.json` (players listed with their status; NHL roster ids) so the tonight card, which is
built where ESPN can't be reached, still sees the report. Preview threads (nhl-preview.yml) fetch live in Actions and
fall back to the saved file. When neither is there the card's log says "injury report unavailable: tonight's lineups
are last game's, goalies projected" and the number is v3's.

## 3. Tests

### 3a. Which skater stats predict a lineup change

For every team-game, the summed pre-game rates of the 18 dressed skaters, with the team-season mean removed (so only
lineup changes count), regressed on the team's 5v5 xG differential, for and against, also demeaned. Fit on earlier
seasons, scored on the next. R squared is tiny because one lineup change is a small part of one game; what matters is
the comparison.

| Skater value | Target | Out-of-sample R2 (x1000) | Correlation by season, 2022-23 to 2026-27 |
|---|---|---|---|
| v3 offense (ixG + .5 A) | xG differential | +1.39 | +0.058 / +0.056 / +0.029 / +0.058 / +0.018 |
| ice time, F and D | xG differential | +3.14 | +0.093 / +0.061 / +0.039 / +0.079 / +0.031 |
| offense + ice time | xG differential | +3.22 | +0.082 / +0.048 / +0.036 / +0.077 / +0.041 |
| + blocks, hits, plus-minus | xG differential | +4.14 | +0.072 / +0.056 / +0.047 / +0.084 / +0.083 |
| v3 offense | xG for | +3.16 | +0.091 / +0.072 / +0.014 / +0.067 / +0.059 |
| ice time | xG for | +4.88 | +0.113 / +0.059 / +0.048 / +0.069 / +0.064 |
| v3 offense | xG against | -0.43 | +0.008 / -0.007 / -0.027 / -0.017 / +0.032 |
| ice time | xG against | -1.23 | +0.030 / -0.044 / -0.006 / -0.036 / -0.006 |
| + blocks, hits, plus-minus | xG against | -1.12 | +0.037 / -0.017 / -0.031 / +0.022 / +0.079 |

- Ice time minus v3 offense on xG differential: +1.74 [+0.76, +2.66] (team-season bootstrap). Ice time is the better
  value at this level.
- Nothing predicts xG against. Who is missing shows up in a team's chance creation, not measurably in what it allows.
- A player-level with-or-without-you ridge on top of ice time adds +0.2 (penalty 300 or 1,000: +3.35 against +3.14).
  Not worth carrying.
- The blocks, hits and plus-minus row shrinks toward a same-season average, so it is slightly optimistic; it was not
  carried into the win model.

### 3b. The win model, every variant and input mode

Each variant is trained on actual lineups and starters (as production trains) and predicted with four kinds of input:
actual; **last** (last lineup, projected goalie: production through today); **news** (a simulated midday report: players
missing tonight who were not on the scratch list are known out, players back from such an absence are known back,
healthy scratches and day-to-day calls are unknown, goalies who don't dress are known out); **conf** (news plus the
real starting goalies). The simulation leans optimistic on long injuries (every injured-reserve absence is known) and
pessimistic on day-to-day ones (none are); a player sent to the minors also counts as "out".

Log loss:

| Variant | Inputs | Dev 2022-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| v3 (offense, last-10) | actual | 0.65559 | 0.68183 | 0.64893 |
| v3 | last (production today) | 0.65636 | 0.68078 | 0.64931 |
| v3 | news | 0.65622 | 0.68153 | 0.64908 |
| v3 | news + confirmed goalies | 0.65634 | 0.68213 | 0.64894 |
| ice time, last-10 | news | 0.65618 | 0.68124 | 0.64810 |
| v3 offense, season reference | news | 0.65452 | 0.68281 | 0.64871 |
| ice time, season reference | news | 0.65401 | 0.68274 | 0.64715 |
| no lineup input | last | 0.65690 | 0.68075 | 0.65017 |

Paired changes (thousandths):

| Comparison | Dev 2022-25 | 2025-26 | 2026-27 | Both test seasons |
|---|---|---|---|---|
| News instead of last lineup (v3) | -0.14 [-0.69, +0.44] | +0.75 [-0.41, +2.10] | -0.23 [-1.75, +1.16] | +0.47 [-0.49, +1.49] |
| News + confirmed goalies vs production today | -0.02 [-0.98, +1.06] | +1.35 [-0.49, +3.21] | -0.37 [-2.74, +1.86] | +0.86 [-0.50, +2.25] |
| Confirmed goalies, given news | +0.12 [-0.73, +1.04] | +0.60 [-0.65, +1.77] | -0.15 [-1.90, +1.65] | +0.39 [-0.60, +1.41] |
| Absence filled at replacement level vs by the most used spare | +0.10 [-0.16, +0.35] | -0.27 [-0.66, +0.11] | +0.29 [-0.39, +0.96] | -0.11 [-0.45, +0.23] |
| Production gap today: last vs actual | +0.77 [-0.68, +2.17] | -1.05 [-4.12, +1.98] | +0.38 [-2.76, +3.58] | -0.64 [-3.07, +1.84] |
| Production gap with news: news vs actual | +0.63 [-0.75, +2.02] | -0.30 [-2.87, +2.34] | +0.16 [-2.66, +2.86] | -0.17 [-2.24, +1.94] |
| Lineup input at all (actual inputs) | -1.38 [-2.58, -0.10] | +0.35 [-2.58, +3.47] | -1.27 [-5.09, +2.45] | -0.10 [-2.33, +2.28] |
| Lineup input at all (production today) | -0.54 [-1.57, +0.50] | +0.04 [-2.47, +2.67] | -0.86 [-4.04, +2.09] | -0.21 [-2.10, +1.81] |
| Ice-time value vs v3 offense (actual) | +0.50 [-0.29, +1.30] | +0.39 [-0.79, +1.56] | -0.45 [-2.22, +1.21] | +0.16 [-0.83, +1.11] |
| Blend vs v3 offense (actual) | +0.23 [-0.50, +0.98] | +0.67 [-0.17, +1.48] | -0.44 [-1.65, +0.68] | +0.36 [-0.33, +1.05] |
| Season reference vs last-10 (v3 offense, actual) | -1.87 [-2.96, -0.74] | +1.01 [-0.97, +3.18] | -0.22 [-2.42, +1.84] | +0.67 [-0.91, +2.29] |
| Season reference vs last-10 (ice time, actual) | -2.18 [-3.60, -0.73] | +1.60 [-0.80, +4.26] | -0.64 [-3.21, +1.70] | +0.97 [-0.90, +2.91] |
| Ice time, last-10, news + confirmed goalies vs v3 with the same inputs | -0.04 [-0.75, +0.70] | -0.29 [-1.43, +0.79] | -0.97 [-2.63, +0.60] | -0.48 [-1.40, +0.44] |
| Ice time, season reference, news vs production today | -2.36 [-4.08, -0.50] | +1.97 [-1.09, +5.13] | -2.12 [-5.66, +1.06] | +0.82 [-1.49, +3.29] |

Every variant and mode is in `report.md`; none beats v3 on both test seasons with an interval excluding a loss.

### 3c. Projection accuracy

| Season | Goalie right: last-10 rule | with the report | Lineup misses per team-game: last lineup | with the report |
|---|---|---|---|---|
| 2022-23 | 63.0% | 65.2% | 0.99 | 0.86 |
| 2023-24 | 63.0% | 64.0% | 1.02 | 0.89 |
| 2024-25 | 65.5% | 67.1% | 0.97 | 0.85 |
| 2025-26 | 62.8% | 65.2% | 1.06 | 0.93 |
| 2026-27 | 62.9% | 64.6% | 1.03 | 0.90 |

The last lineup is exactly right in 30 to 35% of team-games and the projection with a report in 34 to 39%. Most
changes are healthy scratches and day-to-day calls made at the morning skate, which no midday injury report carries.
The SD of the lineup-value error falls from 0.160 to 0.140 this season (a quarter of its variance).

### 3d. Input push and stability (definition of done, item 3)

Push on an even game at the 1st and 99th percentile gap this season, model fit on games before Dec 12 (logit; 0.40 is
the cap):

| Variant | Lineup coefficient | Lineup | Goalie | Special teams | Back-to-back |
|---|---|---|---|---|---|
| v3 (as posted) | 0.315 | -0.23 / +0.22 | -0.18 / +0.18 | -0.41 / +0.40 | +0.31 / -0.31 |
| v3, season reference | 0.394 | -0.39 / +0.38 | -0.17 / +0.17 | -0.39 / +0.39 | +0.31 / -0.31 |
| ice time, last-10 | 1.860 | -0.23 / +0.22 | -0.18 / +0.18 | -0.41 / +0.41 | +0.31 / -0.31 |
| ice time, season reference | 2.610 | -0.35 / +0.35 | -0.17 / +0.17 | -0.40 / +0.39 | +0.31 / -0.31 |
| blend, season reference | 3.573 | -0.43 / +0.41 | -0.18 / +0.17 | -0.40 / +0.39 | +0.31 / -0.31 |

The lineup term's weight (coefficient x one SD of this season's gap) has stayed between 0.075 and 0.105 logit for v3
across refits before each of the last four seasons, and 0.090 to 0.119 for ice time. The season-reference variants carry
more weight (0.13 to 0.34) and blend/season breaks the cap. Special teams stays at the cap in every variant (the open
item from the Dec 12 audit; untouched here).

### 3e. Calibration with news (test seasons)

| Variant and inputs | 2025-26 slope [95%], intercept | 2026-27 | Worst bin of 100+ games |
|---|---|---|---|
| v3, last (posted) | 0.77 [0.50, 1.07], -0.02 | 1.14 [0.88, 1.53], -0.07 | 4.1 points |
| v3, news | 0.75 [0.49, 1.05], -0.02 | 1.14 [0.88, 1.51], -0.07 | 4.5 points |
| v3, news + confirmed goalies | 0.73 [0.48, 1.03], -0.02 | 1.15 [0.89, 1.53], -0.07 | 4.9 points |
| ice time, last-10, news | 0.75 [0.49, 1.06], -0.02 | 1.15 [0.89, 1.52], -0.07 | 4.3 points |
| v3, season reference, news | 0.71 [0.45, 0.99], -0.02 | 1.17 [0.90, 1.55], -0.08 | 7.1 points |

Better inputs make 2025-26 slightly more overconfident: the projection noise was shrinking an overconfident model.

## 4. Shipped and dropped

**Shipped (posts nothing different):**
- `nhl/game/availability.py`, `nhl/game/news.py`, the `news` job in nhl-daily-data.yml, the nhl-news-sample job in
  model-review.yml, `nhl/game/test_news.py` (parsers and projection, 5 tests).
- `pregame_v3.slate()` fetches the report (`NEWS = True`), computes the news-aware number for every game and returns it
  in `details["news"]` with a status line. `USE_NEWS = False`: the posted number does not use it. `tonight.py` prints the
  status and writes `data/models/nhl_pregame_news_shadow.csv` (posted and news numbers, players out and back by name);
  the previews print it to the build log. The pre-registered forward test (v3 SEC_K 1, SEC_K 3, v2 from Dec 13) reads
  the unchanged ledger and is not disturbed.
- Confirmed starters from news fill v3's existing STARTERS input, the Dec 11 design, but only once a goalie source is
  verified and its flag turned on. Both flags are off.

**Dropped:**

| Candidate | Why |
|---|---|
| Ice-time skater value (with or without the offense blend) | better at predicting xG differential, no better at predicting wins: +0.50 dev, +0.16 test |
| Season reference (double counting) | clear gain on the development seasons (-1.9 to -2.2, intervals exclude zero) but worse in 2025-26 and on both test seasons pooled; lineup push 0.35 to 0.43, at or past the cap |
| Player-level with-or-without-you ridge | +0.2 thousandths of R2 over ice time; noise |
| Refill a reported absence at replacement level | -0.11 [-0.45, +0.23] on test, +0.10 on dev: no difference, dev picks the most used spare |
| News-aware number as the posted number | no measurable gain: +0.47 [-0.49, +1.49] test, -0.14 [-0.69, +0.44] dev; Eric's call (below) |
| Daily Faceoff starters | terms not found |

## 5. Production gap (definition of done, item 6)

| Input | Backtest (trained on) | Production through Dec 12 | Production with this change | Measured gap |
|---|---|---|---|---|
| Lineup | who dressed | last game's lineup | same posted; news number logged | last vs actual -0.64 [-3.07, +1.84] test; numbers move 0.43 points on average with news |
| Starting goalie | who started | last-10 rule with back-to-back backup (right 63-66%) | same, plus goalies reported out skipped in the news number; confirmed starters once a source is verified | conf vs news +0.39 [-0.60, +1.41] |

The model is trained on inputs production never has. On these seasons that has not cost accuracy, and in 2025-26 the
noisier projected inputs scored better than the real ones.

## 6. How tonight's chances would change (Dec 12 slate)

The report can't be fetched from here, so tonight's numbers can't show the real one. Two views instead.

**Already priced in.** Regulars (half the team's games or more) missing from each team's last lineup are already out of
tonight's projected lineup: Boston without David Pastrnak and Elias Lindholm, Tampa Bay without Nikita Kucherov and
Brandon Hagel, Colorado without Nathan MacKinnon, Vancouver without Elias Pettersson, Chicago without Patrick Kane
(the list also catches players traded or sent down). Each costs the team his offense value relative to the usual
lineup, with a lag of one game.

**A star newly ruled out** (a stand-in report naming each team's most valuable skater in its last lineup):

| Game | Posted (home) | Away star out | Home star out |
|---|---|---|---|
| NJD@BOS | 36% | Jack Hughes: 39% (+3.5) | Morgan Geekie: 34% (-1.8) |
| MTL@CBJ | 45% | Nick Suzuki: 48% (+3.0) | Zach Werenski: 42% (-3.2) |
| PIT@TBL | 59% | Evgeni Malkin: 62% (+2.6) | Jake Guentzel: 56% (-3.1) |
| WPG@MIN | 68% | Mark Scheifele: 71% (+2.8) | Kirill Kaprizov: 65% (-3.3) |
| ANA@BUF | 50% | Beckett Sennecke: 51% (+0.8) | Tage Thompson: 48% (-2.1) |
| UTA@CHI | 27% | Clayton Keller: 30% (+3.1) | Tyler Bertuzzi: 26% (-1.2) |
| EDM@OTT | 61% | Connor McDavid: 67% (+5.8) | Tim Stützle: 59% (-2.3) |
| VGK@TOR | 36% | Jack Eichel: 40% (+3.7) | Auston Matthews: 34% (-2.2) |
| FLA@DET | 46% | Matthew Tkachuk: 49% (+3.3) | Alex DeBrincat: 43% (-2.9) |
| STL@DAL | 61% | Robert Thomas: 62% (+1.4) | Jason Robertson: 57% (-3.9) |
| WSH@COL | 59% | Alex Tuch: 61% (+1.7) | Martin Necas: 56% (-3.2) |
| NSH@SEA | 38% | Ryan O'Reilly: 41% (+2.6) | Jordan Eberle: 37% (-0.5) |
| VAN@LAK | 71% | Brock Boeser: 71% (+0.1) | Artemi Panarin: 69% (-1.2) |

**This season's biggest news moves** (simulated report, v3):

| Game | Date | Posted way | With report | Report + real goalies | Actual inputs | Home won | What the report changes |
|---|---|---|---|---|---|---|---|
| BOS@TBL | Dec 10 | 61% | 67% | 68% | 64% | no | Pastrnak out; Tampa Bay gets Cernak and Harkins back |
| OTT@VGK | Oct 27 | 57% | 63% | 61% | 61% | yes | Ottawa goalie Linus Ullmark out |
| DET@BOS | Dec 5 | 51% | 56% | 54% | 54% | yes | Pastrnak back |
| FLA@PIT | Oct 22 | 55% | 51% | 51% | 50% | yes | Florida goalie Jacob Markstrom out; Bryan Rust out |
| TBL@OTT | Dec 5 | 53% | 49% | 49% | 52% | yes | Nick Abruzzese out (the refill brought in a regular who did not play) |
| UTA@PIT | Oct 29 | 37% | 41% | 43% | 43% | no | Pittsburgh: Girard and Kindel back |
| MIN@LAK | Dec 3 | 51% | 48% | 48% | 48% | no | Quinn Hughes back |

Of the 12 biggest moves this season, 9 brought the number closer to the actual-inputs number. Over all 774 games
since 2022-23 where the report moved the number by more than a point, 65% moved it closer (2026-27: 52 of 77).

## 7. Open caveats

- No shift data, so no skater's defense is measured. Ice time is a proxy for the coach's view; it did not help the win
  model. The NHL's shift charts (api.nhle.com/stats/rest/en/shiftcharts) would allow a real on-ice xG plus-minus; that
  is a new source for Rights and Compliance and the top item below.
- The report simulation is an approximation (section 3b). The first honest test is the shadow ledger on real reports.
- Day-to-day players and healthy scratches stay unknown until the morning skate; lineup misses fall only from 1.03 to
  0.90 per team-game.
- The refill picks the most used spare, which can be a day-to-day regular who then sits (TBL@OTT, Dec 5).
- Starting goalies remain projected; both confirmed-starter paths are unverified and off.
- `news.match` matches report names to NHL ids on the team; a name it can't match is listed under `unmatched` in the
  details and ignored.
- The ESPN feed's NHL statuses were taken from the NBA feed and ESPN's site; the sample job confirms them.
- 2025-26 still fails calibration (slope 0.75 with news); nothing here fixes that.

## 8. Improvements, ranked by expected gain per hour

1. Shift charts for an on-ice xG plus-minus (needs a terms check; a day of work; the only route to measured defense).
2. Run the sample job, turn on `GOALIES_NHL` if the boxscore carries starters before puck drop (an hour; aligns
   production with training for goalies).
3. Grade the shadow ledger at the Jan 2 and Feb 2 runs (about 130 and 350 games).
4. A goal-based on-ice plus-minus as a skater input (in the box score already; +1.0 thousandths of R2 in 3a with an
   optimistic prior; untested in the win model).

## Decisions for Eric

1. **Post the news-aware number?** Options: (a) keep it in the shadow ledger and decide at the Feb 2 run on real reports;
   (b) post it now under your Dec 11 rule that the win chance always counts injuries. Numbers: no measurable gain or loss
   in the backtest (+0.47 [-0.49, +1.49] test, -0.14 dev), moves the posted number 0.4 points on average and up to about
   6 when a star is newly out or back. Recommendation: (a), because it does not pass the acceptance rule and the
   simulation is not the real report.
2. **Confirmed goalies.** Trigger the nhl-news-sample job near puck drop. If the NHL boxscore carries starters, may I turn
   on `GOALIES_NHL`? It fills the STARTERS input you approved Dec 11 (posted numbers move about 1 point when it changes
   the goalie). Recommendation: yes, after the sample.
3. **Shift charts** as a new NHL source for a defensive skater value (Rights and Compliance first). Recommendation: yes,
   for the Jan 2 run.

## Proposed CHANGELOG entry

    ## 2026-12-12 · NHL pregame v3.1: injury report and lineup availability (shadow) · PR #
    - Change: no posted number changes. New nhl/game/news.py (ESPN injury report, NHL rosters; goalie sources behind
      flags, off) and nhl/game/availability.py (ice-time skater value, tonight's projected lineup, season lineup
      reference). pregame_v3.slate() computes a news-aware number next to the posted one; tonight.py logs it to
      data/models/nhl_pregame_news_shadow.csv. News job added to nhl-daily-data.yml (11:30 AM and 5:30 PM ET).
    - Why: Eric (Dec 12): how much do the models count injuries and each missing player? Production used last game's
      lineup and projected goalies while the backtest used the real ones (definition of done, item 6).
    - Evidence: news vs last lineup, test seasons +0.47e-3 [-0.49, +1.49], dev -0.14 [-0.69, +0.44]; production gap
      (last vs actual) -0.64 [-3.07, +1.84]; ice-time value vs offense +0.16 [-0.83, +1.11] test; season reference
      -1.87 [-2.96, -0.74] dev but +1.01 2025-26 and +0.67 test, dropped. Script: nhl/review/injuries_review.py.
    - Posts affected: none (pregame_v3.USE_NEWS False). Eric OK: not needed; posting the news number waits for Eric.
    - Rolled back if: the news pull fails three days running, or the shadow ledger shows the news number worse than the
      posted one with an interval excluding zero.

Data: NHL; injury report: ESPN.
