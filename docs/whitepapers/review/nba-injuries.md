# NBA pregame number: injuries and availability (model 14, version 3)

Statistician, December 12, 2026, for Eric's question of the same day: how much do our prediction models count current
injuries and each missing player's own contribution? This note covers the NBA. It describes what was built, every test
with its numbers, what ships and what was dropped, and the open caveats. A proposed CHANGELOG entry is at the end.

The Model Reviewer graded the first pass BLOCK the same day (`docs/whitepapers/review/nba-injuries-reviewer.md`).
Sections 1 to 11 are the first pass as reviewed and are kept as the record. **The section "Response to the reviewer
(Dec 12)" supersedes them wherever they differ**: the shipped value, the multipliers, the Out rule, the roster rule,
the workflow order and every headline number changed. The Model Reviewer re-reviewed that revision the same day
(`nba-injuries-rereview.md`, PASS WITH CONDITIONS C1 to C4); **"Response to the re-review (Dec 12, C1 to C4)"** near
the end says how each condition was closed and supersedes the response section where they differ (the daily check's
failure path, the Out rule for dated listings, calibration under Eric's amended item 2, and the headline table rebuilt
with the dated rule).

Every number comes from the scripts in `nba/review/` named below, with `OMP_NUM_THREADS=1`. Walk-forward throughout:
before each game date every value, rating and streak is rebuilt from earlier dates only. Development seasons 2017-18 to
2021-22 choose every free number; test seasons 2022-23 to 2025-26 and this season through December 10 (5,278 games) are
scored once. Differences are new minus old, negative is better, with 95% paired bootstrap intervals over games.
"Current" means the merged model as of this morning: the shared rating (model 13) plus the Dec 9 Game Score injury
cost at scale 11.5.

## Answer in short (after the reviewer's block)

- **What the card counted until today.** One injury term: each player ESPN lists as out costs 0.22 x (his Game Score
  above 5) x min(1, minutes / 32), day-to-day counts half, 6-point cap per team. The team rating already contains every
  game a player missed, so a long absence was charged twice: once in the rating and again on the card.
- **What changes.** The rating is now a full-strength rating: each past game's margin is corrected for who was missing
  that night (K_R 0.95). Tonight's number then charges each absence once (K_T 0.7), valued by the player's Game Score
  per 48 minutes, with his minutes handed down the depth chart. The season simulation carries long absences forward
  with return dates counted from the day the news appeared, and it now reads the same morning report as the card.
- **Does it help.** Yes. With production-like inputs (ten simulated morning reports per game, averaged), log loss
  -0.0056 [-0.0084, -0.0029] against the current model on all 5,278 test games, and each of the ten draws alone
  excludes a loss (rebuilt after the re-review with the dated-Out rule; unchanged to four decimals). With no report at
  all (streaks only) -0.0038 [-0.0071, -0.0006], which now also clears the rule. 2024-25 is still worse (+0.0027
  [-0.0027, +0.0086]): the full-strength correction misfires when teams sit players on purpose. This season the
  shipped simplifications are worse than the first pass refit the same way (+0.0035 [+0.0010, +0.0060]).
- **Biggest effects tonight (Dec 12).** Memphis 73% to 81% against Milwaukee; Orlando at Philadelphia 49% to 55%
  (Jaylen Brown out, and Philadelphia has played much of the season without him); Denver at Utah 55% to 59%; Atlanta at
  Portland 50% to 53% (52% before the re-review's dated-Out rule); Charlotte at Washington 60% to 57%.
- **Decision for Eric.** This changes posted numbers, so it waits for your OK. Recommendation at the end of the
  response section.

## 1. What was built

Code (all new modules are in `nba/`):

| File | What it does |
|---|---|
| `players.py` | Lineup stretches from play-by-play substitutions; the lineup normal equations; the box-score prior; the season chain (`Chain`) that carries values, typical minutes, team and last box-score date from game day to game day; the minutes rule (`allocate`). Shared by production and the review. |
| `availability.py` | Production: value tables before every date (cached in `nba/raw/player_values.pkl`), the past-game adjustment for the rating, tonight's expected availability gap, the gap for every remaining game (season sim), and the report's return-date reader. |
| `ref/player_prior_2026_27.csv` | Each player's state before opening night (value at the end of 2025-26, box totals carried at half weight per season back, typical minutes, last team), built by `review/inj_rapm.py` from 2017-18 to 2025-26. |
| `models.py` | `AVAILABILITY = True`: `rating()` subtracts K_R x (home missing value minus away missing value) x 100 / possessions from each past game's margin. False gives the rating exactly as before. |
| `predict.py`, `tonight.py`, `season_sim.py` | The card and recap add K_T x the two teams' gap (capped); the card's notes and footer describe it; the sim adds the same term per future game. |
| `review/inj_*.py`, `review/fetch_pbp_history.py` | Data, values, walk-forward game tables, acceptance tests, streak table, report check, season-sim check. |

### 1.1 Player value

For each player $i$, a value $v_i$ in points per 48 minutes on the floor:

$$v_i = 0.5\,\beta_i + 0.5 \times 0.393\,\mathrm{GS48}_i .$$

$\beta_i$ is a ridge-regularized adjusted plus-minus (RAPM). Each lineup stretch $s$ (rebuilt from substitutions;
starters of each period inferred from who appears without subbing in) gives a row with +1 for the five home players, -1
for the five away players and 1 for home court, response the stretch's margin per 48 minutes, weight minutes / 48. The
estimate solves

$$
\big(X^\top W X + \Lambda\big)\beta = X^\top W y + \Lambda \mu, \qquad \Lambda_{ii} = 50 + 50\,\mathbb 1[\text{has last season}],\quad
\mu_i = \frac{50\,b_i + 50\,\beta_i^{\text{last}}}{\Lambda_{ii}},
$$

where $b_i$ is a box-score prior (a per-36 regression on points, shots, threes, assists, turnovers, rebounds, steals,
blocks, fouls and minutes, fitted on development-season lineup stretches, each player's rates shrunk with 250 minutes of
league average) and $\beta_i^{\text{last}}$ his value at the end of last season. The normal equations add up game by
game, so values before any date use earlier games only. $\mathrm{GS48}_i$ is Game Score per 48 minutes with 300
minutes of shrinkage, this season plus earlier seasons at half weight per season back; 0.393 turns it into points per 48
(fitted on the development seasons' stretches).

Data quality of the stretches: minutes per player-game from the stretches against box-score minutes correlate 0.97 to
0.98 in 2017-18 to 2019-20 (88 to 91% within 3 minutes) and 0.99 since (97 to 98% within 3 minutes).

### 1.2 Roster, typical minutes and the minutes rule

A team's roster is every player whose latest box-score row (played or DNP) is with that team and falls in this season.
Typical minutes are an exponentially weighted average over his box-score rows (half-life 10 rows, a DNP counts 0).
Players hurt and inactive are not in ESPN's box score, so their typical minutes stay at their healthy level.

Full strength fills 240 minutes down the depth chart (highest typical minutes first, 42 at most each). With
availability $a_i \in [0,1]$, each player keeps $a_i$ of his minutes and the missing minutes go down the depth chart to
the players with room; minutes nobody covers go to a bench value (the average value of players under 12 typical
minutes). Team strength is $S(a) = \sum_i m_i(a)\, v_i / 48$ and the gap is $D = S(a) - S(\mathbf 1)$ in points per
game.

### 1.3 The rating, at full strength

For every past game $g$ and team $t$, $z_{gt} = S_t(\text{who played in } g) - S_t(\mathbf 1)$, all valued as of the
rating date. Model 13's ridge then runs on $\text{net}_g - K_R (z_{g,h} - z_{g,a}) \times 100/\text{poss}_g$ in place of
$\text{net}_g$, with $K_R = 1.3$. $K_R$ above 1 is expected: the ridge pulls the rating toward last season's prior and
toward average, so it takes up only part of each game's correction.

### 1.4 Tonight

Chance each rostered player sits tonight:

| Source | Chance he sits |
|---|---|
| ESPN "Out" or a suspension | 1 |
| ESPN "Day-To-Day" | 0.45 (7 of 16 sat on Dec 8 and 10), or the streak chance if higher |
| Not listed, missed his team's last k games | q(k): 0.54, 0.69, 0.76, 0.83 (k = 4-5), 0.89 (6-10), 0.946 (11-20), 0.966 (21+) |
| Not listed, played last game | 0 |

ESPN's feed only uses Out, Day-To-Day and Suspension. The q(k) table comes from the development seasons
(`inj_streaks.py`, rostered players with 8+ typical minutes; test seasons 0.494, 0.672, 0.744, 0.826, 0.898, 0.94,
0.965). The home margin gains $K_T \cdot \mathrm{clip}(D_h - D_a, \pm 12)$ with $K_T = 0.9$. The card names each player
whose own absence is worth 0.5 points or more after $K_T$.

### 1.5 Season simulation

Each remaining game gets the same term with a per-game availability. A player listed out whose report comment gives a
time ("re-evaluated in two weeks", "out for the season") is out for sure until that date, counted from the report's
date. After it, and for every player with a streak and no date, his chance of still being out at his team's j-th game
ahead is $q(k)\,q(k+1)\cdots q(k+j-1)$. Everyone else plays. On tonight's report 22 of 71 "Out" entries carry a time,
2 of them season-ending.

## 2. Value choice: lineup test (development tuning, test seasons scored once)

`inj_rapm.py tune` and `lineup_test`. Score: out-of-sample squared error of each game's stretches predicted from values
before the date (relative units, lower is better).

| Value | Development seasons | Test seasons pooled | 2026-27 |
|---|---|---|---|
| RAPM with box prior and last season (shipped half) | -63.7 | -87.6 | -79.2 |
| Box prior alone | -54.2 | -70.6 | -60.7 |
| Game Score per 48 | -47.6 | -61.2 | -48.3 |

RAPM wins in every test season. Time decay inside a season (half-lives 90 and 180 days) did not help (-63.2, -63.6)
and was dropped. No bootstrap intervals were computed for this test.

## 3. Game-level fits on the development seasons

`inj_eval.py`, availability known (who sat), scale held at production's 11.5.

| Choice | Log loss |
|---|---|
| Value: RAPM weight 0 / 0.25 / **0.5** / 0.75 / 1 | 0.61668 / 0.61617 / **0.61607** / 0.61647 / 0.61729 |
| Cap on the gap: 4 / 6 / 8 / 10 / **12** / none | 0.61703 / 0.61633 / 0.61626 / 0.61616 / **0.61607** / 0.61607 |
| Minutes rule, share of missing minutes to the rotation: **0** / 0.5 / 1 (first pass) | **0.61699** / 0.61752 / 0.61802 |
| Current model (report simulation 1) / no injuries | 0.62619 / 0.62886 |

Chosen: K_R 1.3, K_T 0.9, cap 12. Leaving one development season out at a time gives K_R 1.1 to 1.4 and K_T 0.85 to
0.95. A free scale fits 11.9; holding 11.5 costs under 0.0001.

## 4. Test seasons

Availability scenarios, all fed to both models alike:

- **oracle**: who actually sat. An upper bound; only known after the game.
- **reportsim1, reportsim2**: two independent simulated morning reports. There is no archive of past reports, so each
  rostered player is listed Out, Day-To-Day or not at the rates measured on the Dec 8 and Dec 10 reports against who
  then played (363 player-games, 30 team-games, `inj_report_check.py`), given whether he missed the last game and
  whether he sat. Production rules are then applied to the simulated listing (current model: Out 1, Day-To-Day half).
- **proxyq**: no report, only who missed recent games, at the q(k) chances. The production floor on a day the report
  cannot be fetched.
- **proxy**: everyone who missed the last game is out, nobody else.

Log loss, new minus current (Brier difference in the next column):

| Scenario | 2022-23 | 2023-24 | 2024-25 | 2025-26 | 2026-27 (355) | All test (5,278) | Brier, all |
|---|---|---|---|---|---|---|---|
| oracle | -0.0100 [-0.0193, -0.0002] | -0.0162 [-0.0247, -0.0077] | -0.0006 [-0.0100, +0.0084] | -0.0025 [-0.0104, +0.0053] | -0.0130 [-0.0264, +0.0001] | **-0.0077 [-0.0121, -0.0036]** | -0.0032 [-0.0050, -0.0014] |
| reportsim1 | -0.0019 [-0.0102, +0.0068] | -0.0144 [-0.0220, -0.0070] | +0.0056 [-0.0016, +0.0133] | -0.0045 [-0.0124, +0.0037] | -0.0141 [-0.0252, -0.0036] | **-0.0045 [-0.0083, -0.0008]** | -0.0019 [-0.0036, -0.0003] |
| reportsim2 | -0.0101 [-0.0180, -0.0017] | -0.0088 [-0.0165, -0.0013] | +0.0039 [-0.0034, +0.0112] | -0.0047 [-0.0127, +0.0035] | -0.0097 [-0.0207, +0.0013] | **-0.0052 [-0.0090, -0.0016]** | -0.0021 [-0.0037, -0.0005] |
| proxyq | -0.0070 [-0.0150, +0.0013] | -0.0095 [-0.0172, -0.0020] | +0.0046 [-0.0029, +0.0124] | +0.0004 [-0.0066, +0.0072] | -0.0075 [-0.0167, +0.0011] | -0.0032 [-0.0068, +0.0004] | -0.0011 [-0.0027, +0.0004] |
| proxy | -0.0049 [-0.0138, +0.0045] | -0.0101 [-0.0183, -0.0020] | +0.0075 [-0.0008, +0.0162] | +0.0048 [-0.0033, +0.0134] | -0.0082 [-0.0211, +0.0040] | -0.0012 [-0.0053, +0.0029] | -0.0002 [-0.0020, +0.0015] |

Pooled over 2022-23 to 2025-26 only (the four full seasons): reportsim1 -0.0038 [-0.0077, +0.0001], reportsim2 -0.0049
[-0.0090, -0.0010], oracle -0.0073 [-0.0118, -0.0030].

Margin RMSE, all test games: 13.71 against 13.81 (oracle), 13.86 against 13.93 (reportsim1), 13.87 against 13.90
(proxyq).

Against no injury term at all, the new model gains -0.0044 [-0.0087, -0.0001] (reportsim1) and -0.0047 [-0.0083,
-0.0012] (proxyq); the current injury cost against none is +0.0002 [-0.0036, +0.0038] (reportsim1), so in
production-like conditions the Dec 9 cost added nothing measurable.

### 4.1 Ablations and value comparisons (all test games, reportsim1, against current unless noted)

| Variant | Log loss difference |
|---|---|
| Full-strength rating only, no tonight term | +0.0051 [-0.0005, +0.0108] |
| Tonight term only, old rating | +0.0024 [-0.0011, +0.0060] |
| Both (shipped) | -0.0045 [-0.0083, -0.0008] |
| Shipped without the cap, against shipped | +0.0001 [-0.0001, +0.0004] |
| Game Score only in the same framework | -0.0050 [-0.0088, -0.0015] |
| RAPM only in the same framework | -0.0038 [-0.0075, -0.0001] |
| Blend against Game Score only | +0.0005 [-0.0006, +0.0016] |
| Blend against RAPM only | -0.0007 [-0.0019, +0.0005] |

The two halves only work together: a full-strength rating with no tonight term overrates teams that keep missing
players, and a tonight term on the old rating double counts. At the game level the value inside the framework matters
much less than the framework: the blend, RAPM alone and Game Score alone are within 0.001 of each other on the test
seasons. The blend was chosen on the development seasons before the test was run and is kept; RAPM's own advantage
shows up clearly only in the lineup test (section 2).

### 4.2 Calibration (reportsim1; logistic recalibration of the predicted logit)

| Season | Slope [95%] new | Intercept [95%] new | Slope old | Intercept old | Worst bin with 100+ games, new |
|---|---|---|---|---|---|
| 2022-23 | 0.737 [0.574, 0.900] | +0.080 [-0.047, +0.208] | 0.751 | +0.049 | 8.6 points |
| 2023-24 | 1.035 [0.878, 1.192] | -0.131 [-0.260, -0.001] | 0.921 | -0.116 | 7.2 |
| 2024-25 | 0.976 [0.828, 1.124] | -0.096 [-0.224, +0.032] | 0.993 | -0.097 | 7.1 |
| 2025-26 | 0.989 [0.845, 1.133] | -0.028 [-0.156, +0.099] | 1.001 | -0.049 | 8.0 |
| 2026-27 | 0.936 [0.655, 1.216] | -0.215 [-0.452, +0.022] | 0.818 | -0.176 | no bin reaches 100 |
| All test | 0.945 [0.872, 1.018] | -0.060 [-0.121, +0.002] | 0.923 | -0.069 | 4.0 |

Definition-of-done item 2 fails in 2022-23 (slope), 2023-24 and 2026-27 (intercept beyond ±0.10) and on the 5-point
bin rule in every full season. The old model fails the same seasons the same way: the 2022-23 slope and the negative
intercept (home edge slightly too large) belong to model 13 and are not caused by this change.

### 4.3 Market benchmark (ESPN's closing spread, history only; benchmark, never an input)

- Log loss against the spread at scale 12, 2022-23 to 2025-26: the new model is +0.0218 [+0.0156, +0.0283] worse
  (reportsim1) and +0.0127 [+0.0074, +0.0180] worse even with oracle availability. The current model is +0.0256.
- Sharpness: SD of the predicted logit 0.944 against the market's 1.045 (ratio 0.90, inside item 4's ±20%).
- Does the market price absences like we do? Regressing the spread on our rating and our availability term (all
  10,740 games): 0.818 (se 0.010) points of spread per point of our term with oracle availability, 0.820 (se 0.017)
  with proxyq. For the Dec 9 Game Score cost: 0.733 and 0.544. The market moves almost one for one with the new term.
  The sandbox cannot reach ESPN, so this season's lines are not in the comparison.

### 4.4 How far each input moves an even game this season (item 3)

| Input (2026-27, all games) | 1st / 99th percentile, points | Win-chance points |
|---|---|---|
| Tonight's availability, reportsim1 | -5.8 / +6.1 | -19.4 / +20.1 |
| Tonight's availability, proxyq (what production had on most days) | -5.6 / +5.0 | -18.6 / +16.8 |
| Full-strength rating minus plain rating | -4.0 / +3.9 | -13.6 / +13.2 |
| Both together, reportsim1 | -4.6 / +4.5 | -15.6 / +15.2 |
| Dec 9 injury cost (oracle), for comparison | -4.9 / +5.3 | -16.3 / +17.8 |

Every one exceeds 10 points. The written reason: a missing star is a large effect in basketball, the market moves 0.82
points per point of this term (section 4.3), the cap at 12 points (10.8 after K_T) bounds it, and the combined swing is
smaller than the current cost's. (Corrected in the response, F3: the cap never binds; the bound is the market.) The production replay of every game this season (`/tmp/nba-inj/season_calls.csv`
from the replay in section 6) gives the same range, -5.6 to +5.0 points, largest 6.3.

## 5. Season simulation

`inj_sim_check.py`: from days 21, 42, 70 and 100 of 2022-23 to 2025-26, expected wins over the games each team then
played (13,055 game predictions, 480 team-cuts). No report exists for these seasons, so only streaks drive the rule.

| Variant | Wins MAE | Game log loss |
|---|---|---|
| Current sim | 4.986 | 0.63312 |
| Full-strength rating, absences fade (shipped) | 4.973 | 0.63324 |
| Full-strength rating, tonight's absences held all season | 4.984 | 0.63464 |
| Full-strength rating, everyone back at once | 5.084 | 0.63615 |

Shipped minus current: wins MAE -0.013 [-0.159, +0.133], game log loss +0.0001 [-0.0016, +0.0019]. Everyone-back minus
current: +0.0030 [+0.0010, +0.0050]. The sim gains nothing measurable; the fade rule is what keeps it level once the
rating means full strength. By cut day the shipped rule is slightly worse at day 21 (6.64 against 6.59) and better at
day 100 (3.40 against 3.53). This season's in-repo check (`python nba/season_sim.py --validate`, 3 cuts, 90 team-cuts):
wins MAE 1.44 against 1.38, Brier 0.2437 against 0.2432. Return dates from report comments are untested on past seasons.

## 6. Production against the test (item 6)

- The production code reproduces the backtest exactly: on all 340 games of this season on dates with no saved report
  (everything before Dec 8, and Dec 9), `predict.pregame` equals the review's proxyq margin to 1.6e-9 points.
  `availability.tables()` equals the review chain to 1.2e-8.
- One number per game: on all 355 games of this season, the recap (`predict.pregame`) and the card (`predict.predict`
  as `tonight.prepare` calls it) agree exactly, the season sim's per-game chance equals the card's to 1e-16 (true only
  when the day's report is already saved; in the daily workflow the sim ran before the report existed: corrected in
  the response, F1), and the
  production rating equals the review's parametric copy to 4e-15 (`upgrades_check.same_game_check`,
  `common.check_against_repo`, both now run with availability on and off).
- The gap. Production uses the morning report plus streaks. The backtest's report is simulated from two days of real
  reports, so reportsim1 and reportsim2 are the production-like estimate and proxyq (streaks only) is the floor. The
  report is stale by tip-off: on Dec 10, Evan Mobley, RJ Barrett and Lauri Markkanen were listed Out and played. On
  the two days, Out players sat 39 of 43 times, Day-To-Day 7 of 16, unlisted players with a streak 18 of 26, everyone
  else 20 of 278.
- This season in production form (`python nba/predict.py`, 267 games from the 13th game day, streaks only on almost
  every date): log loss 0.6257 against 0.6328, winner right 65.2% against 63.3%, margin RMSE 14.13 against 14.16.
- The ten most lopsided calls this season (Houston 93% over Utah on Nov 13 down to Dallas 87% over Sacramento on Nov
  2) are all driven by the team rating (10.7 to 14.7 points); availability adds between -2.5 and +2.9 points in those
  games. Three of the ten favorites lost (Minnesota to Chicago, Boston at Sacramento, Dallas to Sacramento).

## 7. Example effects

Tonight, Dec 12 (card replay, nothing posted; chance for the home team, old then new):

| Game | Old | New | What moved |
|---|---|---|---|
| Minnesota at Phoenix | 39.0% | 45.1% | Anthony Edwards (2.6 points) and LaMelo Ball (2.2) out, Minnesota 5.9 points short in all; Minnesota's full-strength rating is 1.6 per 100 higher |
| Milwaukee at Memphis | 73.4% | 79.7% | Memphis short 3.2 (Ty Jerome 1.4, Cameron Boozer out); Milwaukee short 1.1 (Myles Turner); Milwaukee's rating falls once its past games are corrected |
| Orlando at Philadelphia | 49.4% | 53.7% | Jaylen Brown out (2.1); Philadelphia has played much of the season without him, so its rating rises more than tonight's charge |
| Denver at Utah | 55.4% | 58.7% | Jaren Jackson Jr. out (1.8) now counted; Utah's rating rises by more |
| New York at Miami | 61.9% | 59.8% | OG Anunoby day-to-day (1.4), Miles McBride out (0.7) |
| Atlanta at Portland | 50.0% | 50.1% | Jrue Holiday (2.6) and Damian Lillard (2.0) out, CJ McCollum (1.5) out for Atlanta; Portland's rating rises to match |

Dec 10 (all games final), the largest moves: Toronto at Milwaukee, Milwaukee 44.7% to 32.5% (Toronto's rating rises
3.4 per 100 for the games it played without Kawhi Leonard, who was out again; RJ Barrett, listed out, played);
Detroit at Philadelphia 55.3% to 63.2% (Cade Cunningham, Jalen Duren and Paul Reed out, Detroit 7.1 points short);
Cleveland at Miami 62.4% to 53.7%; Indiana at Washington 43.7% to 36.2%; Minnesota at Sacramento 15.5% to 20.9%.

Which teams' ratings move most when rated by who played (Dec 12, points per 100): Toronto +3.4, Oklahoma City +3.3,
Detroit +2.3, Charlotte +1.4, Minnesota +1.6; Brooklyn -2.1, Sacramento -1.9, Denver -1.7, Miami -1.5, Milwaukee -1.5.

## 8. Findings during the work

- **R1. Summer departures counted as permanent absences (fixed before the final test).** The first pass kept any
  player seen in a box score within 400 days on his last team, so players gone since last spring (Memphis carried four
  two-way and end-of-bench players from April at 16 to 26 typical minutes) sat in "full strength" with a 0.99 chance
  of missing every game. That moved Memphis's rating by -5.5 per 100 and its tonight term by +2.3 points. The roster
  is now this season's box-score rows only. Test results before and after the fix are within 0.001 of each other
  (first pass reportsim1 -0.0039 [-0.0078, -0.0002]); the season-sim gain of the first pass (-0.072 wins) went away.
- **R2. A team's first game under the new roster priced 240 bench minutes** (gaps near ±50 points before the cap).
  Fixed: no roster yet means no gap.
- **R3.** Python's per-process hash randomization made the simulated reports irreproducible; seeds now use CRC32.
- **R4.** The season sim's own validation priced games with the bare rating; it now scores the chance `run()` prints
  (with back-to-backs and availability), which also changes the old model's in-repo Brier from 0.2418 to 0.2432.

## 9. Shipped and dropped

Shipped (in this branch, behind `models.AVAILABILITY`, which waits for Eric):

1. Full-strength team rating (K_R 1.3) together with tonight's availability term (K_T 0.9, cap 12). Passes item 1 in
   both report simulations and with oracle availability; does not pass on streaks alone.
2. Player value: half RAPM, half Game Score. Chosen on the development seasons; on the test seasons it ties either
   half alone at the game level and beats both in the lineup test.
3. Availability from the report (Out 1, Day-To-Day 0.45) and from streaks (q(k)); minutes down the depth chart.
4. Season sim: same term per future game, report return dates held, streaks fading. Neutral against the current sim;
   needed so the sim keeps using the card's rating.
5. INJ_CAP and the questionable share: the old 6-point cap and half share go with the old cost (kept only as the
   `AVAILABILITY = False` path). The new cap (12, on the two teams' gap) was fitted; removing it changes test log loss
   by +0.0001.

Dropped or not adopted:

- In-season time decay of the plus-minus (half-life 90 or 180 days): no gain on development seasons.
- Box prior alone or Game Score alone as the value: worse in the lineup test; no better at the game level.
- Rotation-first minutes rule (shares 0.5 and 1): worse on development seasons.
- Caps 4 to 10: worse on development seasons.
- Holding tonight's absences all season in the sim: +0.0015 log loss.
- The ESPN spread as an input: benchmark only, by Eric's Dec 12 rule.

## 10. Open caveats

1. The production-like pass rests on a report simulated from 30 team-games of real reports (Dec 8 and Dec 10). With
   streaks alone the gain is -0.0032 [-0.0068, +0.0004] and does not clear the rule. If the report fails to load, the
   card runs on streaks.
2. 2024-25 is worse in every scenario (+0.0056 [-0.0016, +0.0133] in reportsim1); 2025-26 is level. The gain comes
   mostly from 2022-23 (reportsim2), 2023-24 and this season.
3. Calibration fails item 2 in three of five test seasons, as the current model does (section 4.2).
4. Every swing exceeds 10 points (section 4.4); the reason offered is the market's 0.82 response.
5. The model is still 0.013 to 0.022 log loss behind the closing spread.
6. Q_DTD (0.45) and the report-listing rates come from this season's Dec 8 and Dec 10 games, which are also test games.
7. The morning report goes stale; players listed Out sometimes play. The card cannot see late scratches.
8. Return dates are read from free-text comments, counted from the report date rather than the news date, and are
   untested on past seasons.
9. Players hurt since before opening night are not on the roster until they first appear; their return lifts the
   team's full-strength rating at once.
10. K_R is above 1 because the ridge shrinks; a team that misses the same player every game ends close to neutral, but
    the two constants are fitted separately (leave-one-season-out ranges 1.1 to 1.4 and 0.85 to 0.95).
11. The card shows each player's points to one decimal; a single player's value is uncertain to about a point, so
    whole points would be more honest (item 8). Not changed here because it changes the post.
12. Data: lineup stretches and history from the sportsdataverse-data GitHub releases (ESPN play-by-play), this season and
    the injury report from ESPN's public endpoints; both are already listed in `docs/data/SOURCES.md`.

## 11. Decision for Eric

Turn on the new availability layer (`models.AVAILABILITY = True`, already the branch default) or keep the Dec 9 cost
(`False`). Options:

- **A. Ship now** (recommended). It beats the current model in both report simulations (-0.0045 and -0.0052 log loss,
  intervals excluding a loss), is not significantly worse than the old model in any test season with a report,
  removes the double count, and the market moves with it almost one for one. Risk: on report-less days it is a coin
  flip against the old model.
- **B. Ship with a pre-registered forward test.** Same as A, and from Dec 13 log both numbers for every game and score
  them at the Jan 2 monthly run (about 150 games: expect intervals near ±0.015).
- **C. Hold** until a historical injury report archive (the NBA's official daily report PDFs, which would need a Rights
  and Compliance review) lets the production-like test run on real reports.

Recommendation: B. It ships the gain the report simulations show and checks it on real reports.

## Response to the reviewer (Dec 12)

The Model Reviewer's verdict (`nba-injuries-reviewer.md`) blocked the first pass on items 2, 6 and 9 and found nothing
leaking. Every finding and condition is answered below with what changed and the new numbers. Scripts:
`nba/review/inj_games.py` (now ten simulated reports per game and the variants below), `inj_retest.py` (fits and
scoring), `inj_retest_report.py` (every table here), `inj_prod_check.py` (production identity, returning players,
swings), `nba/test_availability.py` (return dates), `nba/one_number.py` (the daily check) and
`nba/review/workflow_replay.py` (the workflow replayed on a fresh copy).

### What ships now, against the first pass

| | First pass (reviewed) | Now |
|---|---|---|
| Player value | half lineup plus-minus, half Game Score per 48 | Game Score per 48 only (F6, simpler wins) |
| K_R, K_T | 1.3, 0.9, fitted with who actually played | 0.95, 0.7, fitted with simulated morning reports (F2) |
| Out | 1 | 1, or 0.86 after his team's last 5+ games (F5); since the re-review (C2) the 0.86 only for open-ended Out, 1 while a return date is ahead |
| Roster | a box-score row this season (minutes could be last season's) | minutes this season (F7) |
| Return dates (sim) | counted from each day's report | counted from the day the news first appeared; void once he has played (F1) |
| Workflow | sim at 6:30 AM before the report existed | report fetched first; daily one-number check (F1) |
| Card notes | one decimal per player ("-2.1") | whole points ("-2") (F11) |
| Recap header | "63.8% (1:1.8, -176)" | whole percents, odds worked from the rounded percent (item 8) |
| Cap on the gap | 12, offered as the bound | 12 kept as a guard; it never binds; the bound is the market (F3) |

### The simulated morning report, ten draws (F2, F4, F5)

There is still no archive of past reports. The simulation now draws each player's listing from the Dec 8 and Dec 10
reports given his streak bucket (0, 1 to 4, 5+ missed games) and whether he sat, each cell plus 0.5 (first pass: only
"missed last game" and whether he sat). That puts "Out but played" on returning players, as on the real days (4 of 4
such cases among 10+ minute players had missed 5+ games). Ten independent draws per game; every model, the current one
included, gets the same ten. A game's loss is the average over the draws; intervals are over games. With the first
pass's own settings this simulation gives -0.0052 [-0.0085, -0.0020] for the reviewed model against the current one
(the reviewer's 10-draw figure on the old simulation: -0.0046 [-0.0080, -0.0015]).

### F1. Workflow order and return dates

What changed:
- `.github/workflows/nba-daily.yml` now runs `python nba/predict.py --injuries $D` (three tries) before `standings.py`,
  so the season sim reads the day's report. The sim records the file it read and its per-game chances for the day
  (`nba/data/sim_<date>.json`); after the card renders, `python nba/one_number.py --date $D` recomputes the card and
  recap number for every game on the slate and fails if the sim read a different report or any chance differs. On a
  failure the workflow re-runs the projection once on the report now on disk; ~~a second failure stops the run before
  anything is committed~~ (changed after the re-review, C1: a second failure holds only the tonight card; a slate game
  missing from the schedule is a warning). If ESPN is down all morning every step says so (`::warning::`) and all three
  use streaks.
- Return dates: `availability.news_date` takes the earliest of the first saved report carrying the same comment for
  the same player (the committed `nba/data/injuries_<date>.json` files are the ledger), the entry date ESPN gives (now
  saved as `since` when the feed has it), and a date written in the comment ("surgery Nov. 18", or a weekday resolved
  to the latest such day), never after the run date. A comment is ignored once the player has played since the news.
  Before the date the sim holds tonight's chance, so the sim's first game always equals the card. After the re-review
  (C2) that chance is 1 for every Out with a date still ahead; it was 0.86 for a returning player until then.

Tests:
- Replay of the Render graphics step on a fresh copy with ESPN served from the saved Dec 12 report: new order, 8 of 8
  games one number, check passes; old order (sim first), the check fails and lists the eight differing chances (up to
  1.5 win points: Atlanta at Portland 54.0% in the sim against 52.5% on the card) and passes after the self-heal
  re-run; ESPN down all morning, the check passes and labels the day as streaks only.
- `nba/test_availability.py`: every comment on both the Dec 8 and Dec 12 reports gives the same end date on both runs;
  nobody is held out for sure after a game played since the news (Markkanen's Dec 8 comment is void; he played Dec 10);
  Prince ("surgery Nov. 18 ... re-evaluated in four weeks") ends Dec 16, not Jan 9.
- On the Dec 12 report, 22 entries carry a time; anchoring moves 19 of their end dates earlier, by 1 to 24 days. The Dec 12
  projection moves by 0.17 wins at most (Oklahoma City) because the archive is four days old; without the fix the error
  grows a day per day.
- `upgrades_check.same_game_check` (all 355 games): recap and card identical, sim against card 1.1e-16, rating against
  the parametric copy 3.6e-15. `predict.pregame` against the backtest formula on all 340 no-report games: 1.1e-9 points.

### F2. Multipliers fitted on production-like inputs

Fitted on 2017-18 to 2021-22 only, scale 11.5, log loss averaged over the ten draws (grid 0.05):

| Value | Roster | Out rule | K_R | K_T | Development log loss |
|---|---|---|---|---|---|
| Blend (first pass) | as reviewed | Out 1 | 1.10 | 0.75 | 0.62345 |
| Blend | minutes this season | Out 0.86 after 5+ | 1.00 | 0.75 | 0.62346 |
| **Game Score only (ships)** | minutes this season | Out 0.86 after 5+ | **0.95** | **0.70** | 0.62374 |
| Plus-minus only | minutes this season | Out 0.86 after 5+ | 0.85 | 0.70 | 0.62397 |

Leaving one development season out: K_R 0.80 to 1.15, K_T 0.60 to 0.80. A free scale fits 12.0 on development; 11.5 is
kept because it is shared with every NBA number (a separate change, see F9). On test, the refit alone (first-pass
value and roster) against the reviewed K: -0.0006 [-0.0012, 0.0000]. Realized coefficients on test (OLS of the margin
left after the plain rating on the two terms, draw 1): refit 0.80, 1.11, 0.13, 1.49, 1.00 and tonight 0.57, 1.03,
0.63, 0.91, 0.55 (2022-23 to now), against 0.95 and 0.7 used.

### F3. The bound on the term is the market, not the cap

The cap stays as a guard against a data fault (the first pass's R2 bug produced gaps near 50 points), but it has never
bound: the largest gap between two teams this season is 7.9 points before K_T; removing it changes test log loss by
+0.00002 [-0.00002, +0.00008]. ESPN's closing spread now moves 0.95 (se 0.018) points per point of our availability
term (refit plus tonight, 10,740 games, draw 1) and 0.98 (se 0.020) with streaks only, against 0.82 for the first
pass: the market and the new term move one for one. The card run prints a notice for any game whose term exceeds 4
points (`tonight.py`), so a person looks before the 5 PM post.

Swings this season in the production path (355 finals and the Dec 12 slate), on an even game:

| Input | 1st / 99th percentile, points | Win-chance points |
|---|---|---|
| Tonight's availability | -4.18 / +3.94 | -14.2 / +13.4 |
| Full-strength refit | -3.35 / +3.11 | -11.4 / +10.7 |
| Both together | -3.05 / +2.87 | -10.5 / +9.9 |

13% of games carry a tonight term above 2.91 points (first pass 19%). Each input alone still exceeds 10 points; the
written reason is the market's one-for-one response.

### F4. 2024-25

Still worse: +0.0028 [-0.0027, +0.0087], no draw excludes a loss (per draw -0.0009 to +0.0050). The cause is the
full-strength correction: in 2024-25 against the current model, refit alone +0.0178 [+0.0087, +0.0267], tonight alone
-0.0007, both +0.0028, and the plain rating with no injury term at all +0.0066 [+0.0011, +0.0121] (the Dec 9 cost did
unusually well that season). The realized refit coefficient was 0.13 (se 0.31) against about 1 in other seasons; the
only other season that low is 2019-20 (0.51, se 0.40, the bubble). By team, the refit lifted Philadelphia (+1.34 points
a game), Charlotte (+0.89) and Toronto (+0.70), teams that sat stars for long stretches (Joel Embiid and Paul George;
LaMelo Ball and Brandon Miller) and then finished 3.0, 4.0 and 0.8 points a game below even their plain rating;
across teams the refit and the plain rating's error correlate -0.43. "Rate them at full strength" credits a team for
players it chooses not to use.

Tried and not adopted (development seasons decide): dropping a player from the roster after 10 or 25 straight missed
games, -0.0001 [-0.0006, +0.0005] and 0.0000 [-0.0003, +0.0003] on development, and on 2024-25 +0.0007 and -0.0001.
The production-like K recovers part of the gap (against the reviewed model in 2024-25: -0.0007 [-0.0031, +0.0017]).
Open caveat; a correction for deliberate absences (a losing team past the deadline, a star "managed" for weeks) is on
the backlog and needs more than one season to fit.

### F5. Out listings for returning players

On the Dec 8 and Dec 10 reports (all rostered players), Out with 5+ missed games: 31 of 36 sat; Out with a shorter
streak: 14 of 14. Out after 5+ missed games now counts 0.86 (31 of 36), shorter streaks 1. Effect on the posted term on
those 15 games: up to 0.62 points (Toronto at Milwaukee: 3.94 to 3.32 points, hindsight 2.29), RMS against the hindsight
term 1.19 against 1.16 with Out 1, log loss 0.7559 against 0.7553. On the ten-draw backtest, 0.86 against 1 with the
same K: +0.00002 [-0.0003, +0.0004]. So the change is the measured rate, not a measured gain: it trims 14% off the
charge for every Out player back from a long absence, whether he returns that night or not. The fix that would actually catch the misses is to
re-fetch the report about 4 PM and re-render before the 5 PM post (a schedule change, Eric's call). The rate comes from
test-season games (as do Q_DTD and the listing simulation) and will be refit monthly on every saved report. Re-review
N2/C2: as first coded the 0.86 also covered players whose comment gives a return date still ahead; it now applies to
open-ended Out only (see the re-review response).

### F6. Game Score alone ties the blend: Game Score ships

Each with its own development-fitted K, production-like inputs: blend minus Game Score only on development -0.0003
[-0.0009, +0.0004], on test +0.0001 [-0.0006, +0.0009] (2025-26 favors Game Score, 2023-24 and this season the blend).
The plus-minus half does not earn its keep on the pooled test, so under "simpler wins" the value is Game Score per 48 only
(`availability.W_RAPM = 0`). Game Score only against plus-minus only on test: -0.0010 [-0.0025, +0.0004]. The lineup
parser and the plus-minus fit no longer run in production (table rebuild 1.7 s against 6.5 s); `W_RAPM` brings them
back. The lineup test of section 2 still favors the plus-minus for predicting lineup stretches; at the game level it
adds nothing measurable pooled. "Level" was too strong for this season: see the re-review response (C3), where the
blend is ahead on 2026-27 and the dev log loss also favors it slightly (0.62345 against 0.62374).

### F7. Roster hygiene and teams above full strength

- The first pass's "minutes this season" (`min_season`) included carried earlier-season totals, so players whose only
  rows this season were DNPs kept last season's minutes. The table now carries `min_now` (this season only) and the
  roster needs it above 0 (12 players leave the Dec 12 rosters, among them Cormac Ryan and Kam Jones of Milwaukee).
  Development log loss 0.62374 against 0.62378; kept as a correctness fix.
- Teams rated above full strength: with the Game Score value 80 of 726 team-nights this season (11%), 30 above +0.5
  points, largest +2.0 (first pass 119, 42, +1.9). Flooring each team's gap at 0 (tonight only, or tonight and past
  games) was worse or level on development (tonight -0.0001 [-0.0003, +0.0002], both +0.0002), so it is not adopted;
  disclosed. Denver at Utah on Dec 12 is the visible case: Denver rated 0.8 points above full strength with Spencer
  Jones out.
- Players who vanish mid-season without a listing (Jerami Grant) and traded players before their first game for the
  new team: the drop rule above was the candidate; not adopted. Disclosed.

### F8. Dec 12 slate against the line

Denver at Utah now reads Utah 59% (old 55%) against Denver -5.5: about 8 points from the line, so the model watch would
flag it. Utah's rating rises for the games it played without Lauri Markkanen and Jaren Jackson Jr.; Jackson Jr. is out
tonight (1 point), Denver is slightly above full strength. Every other Dec 12 game is within 4 points of its line.

### F9. Calibration, both versions of item 2

Shipped model, ten-draw average probability; the current model on the same inputs for comparison. "Current rule":
slope interval contains 1, intercept within +-0.10, no 100+ game bin off by more than 5 points. "Noise-aware": slope
interval contains 1 and intercept interval contains 0 (each 100+ game bin within its own 95% binomial band is reported
in the last column).

| Season | Slope [95%] | Intercept [95%] | Worst 100+ bin | Current rule | Noise-aware | Bins in band | Current model: current rule / noise-aware |
|---|---|---|---|---|---|---|---|
| 2022-23 | 0.867 [0.686, 1.048] | +0.026 [-0.105, +0.157] | -2.1 | pass | pass | yes | fail (bin -6.2) / pass |
| 2023-24 | 1.074 [0.911, 1.237] | -0.146 [-0.277, -0.015] | -6.6 | fail | fail | no | fail / fail |
| 2024-25 | 1.041 [0.885, 1.197] | -0.110 [-0.239, +0.019] | -6.3 | fail | pass | yes | fail / pass |
| 2025-26 | 1.061 [0.908, 1.214] | -0.049 [-0.178, +0.079] | -1.7 | pass | pass | yes | fail (bin -8.3) / pass |
| 2026-27 (355) | 0.925 [0.646, 1.205] | -0.215 [-0.452, +0.022] | no 100+ bin | fail | pass | yes | fail / pass |

Under the current rule the shipped model passes 2 of 5 seasons (the current model 0 of 5); under the noise-aware rule 4
of 5 (the current model 4 of 5). 2023-24 fails both ways for both models: home teams won less often than predicted
(the half-fixed home edge in model 13). The fix is a separate change to the home edge and the scale. **Superseded:**
Eric amended only the intercept part of item 2 (the 5-point bin test stays), and under that rule the model passes 3 of 5
seasons, not 4 (re-review response, C3).

### F10. Leakage

Nothing new enters from the future. The ledger reads only reports dated on or before the run date. Three constants come
from this season's Dec 8 and Dec 10 games, which are also test games: Q_DTD 0.45, the listing simulation and now
Q_OUT_LONG 0.86. They feed both models alike in the backtest; disclosed.

### F11 and item 8. Precision

Card win chances were whole percents already. The recap header printed one decimal ("Spurs 63.8% (1:1.8, -176)"); it
now prints whole percents and works the odds and moneyline from the rounded percent, and the facts file the caption
writer reads carries the chance to two decimals (whole percents) and, since the re-review (C4), the pregame margin in
whole points. Card notes print whole points per player. ~~The Dec 11 San Antonio at Boston final was still missing from
`nba/data/games.csv` ... the next daily refresh should pick it up.~~ **Correction (re-review F11):** that game is the
NBA Cup final, which `nba/cup.py` leaves out of `games.csv` by design (it does not count in the standings). It is not a
data gap, and no refresh will add it.

### Acceptance test (item 1), headline on production-like inputs

Shipped model against the current merged model, log loss averaged over the ten simulated reports. Rebuilt after the
re-review with the dated-Out rule (C2; tables `_v2sd`, K_R 0.95 and K_T 0.7 as shipped); the first build's numbers,
where they differ, follow in brackets:

| Season | Games | New | Current | Difference [95%] | Draws excluding a loss |
|---|---|---|---|---|---|
| 2022-23 | 1,230 | 0.6413 | 0.6492 | -0.0079 [-0.0135, -0.0018] | 5 of 10 |
| 2023-24 | 1,231 | 0.6049 | 0.6145 | -0.0096 [-0.0153, -0.0041] (-0.0095) | 8 of 10 |
| 2024-25 | 1,231 | 0.6017 | 0.5989 | +0.0027 [-0.0027, +0.0086] (+0.0028) | 0 of 10 |
| 2025-26 | 1,231 | 0.5873 | 0.5948 | -0.0075 [-0.0132, -0.0018] (-0.0076) | 5 of 10 |
| 2026-27 | 355 | 0.6283 | 0.6340 | -0.0057 [-0.0139, +0.0024] (-0.0055) | 2 of 10 |
| 2022-23 to 2025-26 | 4,923 | 0.6088 | 0.6143 | -0.0056 [-0.0084, -0.0028] | 10 of 10 |
| **All test** | **5,278** | **0.6101** | **0.6157** | **-0.0056 [-0.0084, -0.0029]** | **10 of 10** |

Per draw, all test: -0.0071 to -0.0041. Other inputs: streaks only -0.0038 [-0.0071, -0.0006]; who actually sat
-0.0077 [-0.0114, -0.0041]. Brier -0.0023 [-0.0035, -0.0011] (0.21085 against 0.21195); margin RMSE 13.85 against 13.92.
Against the reviewed first pass on the same ten draws: -0.0005 [-0.0016, +0.0007] (level pooled, but worse this season,
see C3: the changes above are fixes
and simplifications, not a further gain). Baselines, all test: coin flip 0.6931, home team 0.6878, plain rating 0.6165,
current 0.6157, new 0.6101. ESPN's closing spread (2022-23 to 2025-26, scale 12): 0.5894, so the model is still 0.0194
[0.0135, 0.0254] behind it; sharpness, SD of the logit 0.897 against the market's 1.045 (ratio 0.86, inside item 4's
+-20%). This season in production form (`python nba/predict.py`, 267 games, streaks except on report days): log loss
0.6281 against 0.6328, winner right 64.4% against 63.3%, margin RMSE 14.15 against 14.16. Season sim
(`--validate`, 3 cuts): wins MAE 1.42 against 1.38, Brier 0.2432 against 0.2432. Season sim on past seasons
(`inj_sim_check.py`, 480 team-cuts, streaks only): wins MAE 4.936 against 4.986, -0.049 [-0.161, +0.061]; game log
loss -0.0013 [-0.0026, 0.0000].

The revision passes item 1 with production-like inputs as the headline, and now also on streaks alone. `AVAILABILITY`
stays True on the branch pending Eric; `False` keeps the current model exactly.

### Pre-registered forward test (condition; written Dec 12, before the games)

From Dec 13 the card run logs, for every game, the posted chance and the other path's chance from the same report
(`nba/data/availability_shadow.csv`, `tonight.shadow_log`; never posted). At each monthly run (first Jan 2, about 150
games): paired log loss of v3 against v2 with a 95% bootstrap interval, calibration slope and intercept, and the Out,
Day-To-Day and streak listing rates refit on every saved report. No threshold or constant is changed on those games
before Jan 2. Expect intervals near +-0.015 at that size: the forward test can catch a large failure, not confirm the
0.006 gain. Added after the re-review (C3, written before any of those games): the Jan 2 run also rebuilds the
2026-27 walk-forward table through Jan 1 (`inj_games.py 2027`, ten simulated reports, dated-Out rule) and reports the
plus-minus blend (K 1.00 and 0.75, its development fit) minus the shipped Game Score value on the Dec 13 to Jan 1
games, and the open-ended Out rate (now 20 of 25 on Dec 8 and 10) refit on every saved report.

### Open caveats (replace section 10)

1. The production-like test still rests on a report simulated from 30 team-games of real reports (Dec 8 and Dec 10),
   now with ten draws; the forward test above is the check on real reports.
2. 2024-25 is worse (+0.0027 [-0.0027, +0.0086]); the full-strength refit misfires when teams sit players on purpose
   (F4). Not fixed.
3. Calibration: under item 2 as Eric amended it (intercept interval contains 0; slope interval and the 5-point bin
   test unchanged) 3 of 5 test seasons pass (2022-23, 2025-26, 2026-27); 2023-24 fails on the intercept, 2024-25 on a
   bin. The current model passes 1 of 5. Intercepts beyond +-0.10: -0.15, -0.11, -0.22 (home edge too large;
   inherited from model 13, a separate fix).
4. Each input alone moves an even game more than 10 points at its 1st or 99th percentile (tonight -14.2 / +13.4); the
   reason given is the market's 0.95 to 0.98 response. The cap never binds.
5. The model is 0.019 log loss behind the closing spread.
6. Q_DTD, the listing simulation and Q_OUT_LONG come from this season's Dec 8 and Dec 10 games (test games).
7. The morning report goes stale; Out 0.86 for open-ended returning players is the measured rate, not a measured
   gain (with dated listings at 1, the open-ended rate on Dec 8 and 10 is 20 of 25; kept at 0.86 until the
   pre-registered Jan 2 refit). A 4 PM re-fetch and re-render would catch late changes (Eric's call: it changes when
   the card is built).
8. Return dates are read from free text; the ledger starts Dec 8, so news already on that report is anchored no
   earlier than Dec 8 unless the comment gives a date. ESPN's entry date (`since`) is saved by the code, but none of
   the four saved reports has one, and the feed could not be reached from the sandbox, so whether ESPN carries it is
   unverified.
12. ESPN down all morning: the card, the recap and the sim all use missed-game streaks only, and the only signal is a
    `::warning::` in the Actions log (C3).
13. This season the shipped simplifications are worse than the first pass refit the same way: +0.0035 [+0.0010,
    +0.0060] on 355 games (pooled level, +0.0002 [-0.0006, +0.0010]). Watch, not a reversal (C3).
9. 11% of team-nights rate a team above full strength (a low-value player out, his minutes to bench players the value
   rates higher); flooring was no better on development.
10. Players hurt since before opening night join the roster when they first get minutes; players who vanish without a
    listing, and traded players before their first game for the new team, stay where they were.
11. The lineup plus-minus is computed only if `W_RAPM` is raised again; the prior file still supplies carried box totals
    and minutes.

### Decision for Eric (replaces section 11)

Turn on the availability layer as revised (`models.AVAILABILITY = True`, the branch default) or keep the Dec 9 cost
(`False`).

- **A. Ship with the forward test** (recommended). It beats the current model on production-like inputs by -0.0056
  [-0.0084, -0.0029] (10 of 10 draws, dated-Out rule included), and on streaks alone, the sim and the card now print
  one number, a schedule gap or a failed check can no longer cost the standings post, and the forward test logs both
  numbers from Dec 13.
- **B. Ship and add the 4 PM report re-fetch and re-render** of the tonight card (changes when the card is built).
- **C. Hold** until a real report archive exists (the NBA's official daily report PDFs; Rights and Compliance review).

Also for Eric: item 2 under your amended rule is 3 of 5 seasons (an inherited failure; the home-edge fix is a separate
change); a footer line on ESPN-down days (the card's footer still names "ESPN report" when it ran on streaks only; a
wording change to the graphic, so it waits for you).

## Response to the re-review (Dec 12, C1 to C4)

The Model Reviewer's re-review (`nba-injuries-rereview.md`) passed the revision with four conditions. Each is closed
below. Scripts: `nba/one_number.py`, `.github/workflows/nba-daily.yml`, `nba/review/workflow_replay.py` (now runs the
workflow step verbatim), `nba/availability.py`, `nba/test_availability.py`, `nba/review/inj_games.py` (`INJ_DATED=1`),
`nba/review/inj_retest_report.py _v2sd 0.0`, `nba/review/inj_retest.py` (`pass_amended`), `nba/recap.py`.

### C1. A schedule gap or a failed check no longer costs the standings post (N1)

What changed:
- `one_number.py`: a slate game the sim did not model (missing from `schedule.csv`: a postponement, ESPN's schedule and
  scoreboard out of step, a Cup reslot) is a `::warning::` that names the games, exit 0. A real mismatch (the sim read
  a different report, or a chance differs) exits 1 and lists what differed: the two report files and entry counts, or
  each game's two chances. A crash of the check exits 2 with the exception, so it no longer reads as an injury mismatch.
- `nba-daily.yml`: on exit 1 or 2 the warning now says "the lines above say what differed" and the projection re-runs
  once (if that re-run itself fails, the first standings graphic stands). A second failure moves only the tonight card
  to `graphics/nba/held/`, prints an `::error::`, and the Commit step still commits the standings graphic, the held card
  and the day's data; a last step then ends the job red with how to release the card. `nba/caption.py` and
  `social/post.py` skip a missing tonight graphic ("nothing to post"), so a held card cannot post.
- `standings.py` writes `sim_<date>.json` with `models.AVAILABILITY` off too (report null), so the check cannot fail
  for want of it.

Tests: the Render graphics step's bash block, read from the workflow file and run verbatim with `bash -eo pipefail` on
a fresh copy, ESPN served from the saved Dec 12 report or failed (`nba/review/workflow_replay.py`):

| Scenario | Step exit | Tonight card | What the Commit step would add |
|---|---|---|---|
| A. ESPN up | 0 | posted path; 8 of 8 one number | standings, card, report, sim file, shadow log |
| C. ESPN down all day | 0 | posted path; streaks only, `::warning::` lines | standings, card, sim file, shadow log |
| D. ESPN late (down for the three pre-sim tries, up for the card) | 0 | first check fails (sim read no report; chances differ by up to 1.4 win points, Golden State at Cleveland), one re-run, passes | standings, card, report, sim file |
| F. DEN at UTA missing from schedule.csv | 0 | posted path; warning names the game; 7 of 7 one number | standings, card, report, sim file |
| F with ESPN down | 0 | posted path | standings, card, sim file |
| G. mismatch that survives the re-run (harness adds 0.3 points to the sim's term) | 0, job red after the commit | held | standings, held card, report, sim file |
| H. the check crashes (harness) | 0, job red after the commit | held | standings, held card, report, sim file |

Before the fix, scenario F exited 1 before the commit (the reviewer's replay), losing both NBA posts.

### C2. Out with a return date still ahead counts 1 (N2)

`availability._chance_out` takes a `dated` flag: an Out listing whose comment gives a return date still ahead of
tonight, or season-ending news (`sure_out_until`), counts 1; Q_OUT_LONG (0.86) now applies only to open-ended Out after
5+ missed games. The card (`tonight`) and the season sim (`future`, every game before the date) use the same rule, so
the sim's first game still equals the card. After the date the sim fades the player with the streak chances as before.

On Dec 12 this covers 10 players, now held at 1 until their dates: Asa Newell (Apr 7) and CJ McCollum (Jan 5),
Atlanta; Nolan Traore (Feb 2), Brooklyn; Cade Cunningham (Dec 25) and Taurean Prince (Dec 16), Detroit; Cameron Boozer
(Jan 5), Memphis; Chet Holmgren (Jan 29), Oklahoma City; Vit Krejci (Jan 27), Portland; Zach LaVine (Dec 22),
Sacramento; Justin Champagnie (Mar 8), Washington. 21 open-ended Out-after-5+ listings stay at 0.86.
`test_availability.py` checks both groups and that a dated player's gap before his date does not depend on Q_OUT_LONG.

Dec 12 effect (card home win chance, before and after; projected wins from 10,000 seasons, seed 7):
- Cards: Atlanta at Portland 52.5% to 53.0% (52% to 53% as printed); Milwaukee at Memphis 81.0% to 80.9% and Charlotte
  at Washington 57.5% to 57.4%; the other five unchanged to 0.1 point. No other printed percent changes.
- Projected wins: Oklahoma City -0.38, Detroit -0.25, Washington -0.15, Atlanta -0.13, no other team more than 0.1.
  Projected records that change: Detroit 53 to 52, Oklahoma City 44 to 43, and Philadelphia 48 to 49 (its mean moved
  less than 0.1 win across a rounding edge). The reviewer's upper bound (every Out-after-5+ at 1) was 0.62 wins and 2.4
  win points.

Observed rates, Dec 8 and Dec 10 reports, Out after 5+ missed games (all rostered players): dated 11 of 11 sat,
open-ended 20 of 25 (0.80). The condition keeps 0.86 for open-ended listings and the forward test froze the constants,
so 0.86 stays until the Jan 2 refit on every saved report.

Acceptance test rerun: the simulated report has no comments, so `inj_games.py` with `INJ_DATED=1` draws whether each
simulated Out listing after 5+ missed games is dated, from the same two days (10+ typical minutes: sat 8 dated of 28,
played 0 of 4; each cell plus 0.5), on its own random stream so the listings are the same draws. Only the Out-rule
columns change. Results with the shipped K_R 0.95 and K_T 0.7:

- **Headline, all 5,278 test games: -0.0056 [-0.0084, -0.0029]**, 10 of 10 draws exclude a loss, per draw -0.0071 to
  -0.0041 (table in "Acceptance test" above, updated). Streaks only -0.0038 [-0.0071, -0.0006]. Brier -0.0023 [-0.0035,
  -0.0011].
- Dated rule against the same model without it: 0.0000 [-0.0001, +0.0001] (this season -0.0002 [-0.0006, +0.0002]).
- Development fit with the dated rule: the grid optimum moves one step, to K_R 1.00 and K_T 0.70 (log loss 0.623773
  against 0.623777 at the shipped 0.95 and 0.70, a difference of 0.000004); leaving one development season out gives
  K_R 0.80 to 1.15 and K_T 0.60 to 0.80. K stays 0.95 and 0.70. With K_R 1.00 the headline is -0.0056 [-0.0084,
  -0.0028].
- Production identity and the one-number checks still hold: `predict.pregame` against the backtest formula on 340
  no-report games 1.1e-9 points; all 355 games, recap against card 0 and sim against card 1.1e-16
  (`upgrades_check.same_game_check`); replay A 8 of 8. Swings in the production path are unchanged (tonight's term
  -4.18 / +3.94 points at the 1st and 99th percentile).

### C3. Documentation (N3, N4, N5, F11)

- **This season's cost of the simplifications (N3).** On the dated-rule tables, the shipped package minus the first
  pass refit the same way (plus-minus blend, first roster rule, K 1.10 and 0.75): this season **+0.0035 [+0.0010,
  +0.0060]** (355 games), pooled +0.0002 [-0.0006, +0.0010]; minus the reviewed first pass (K 1.3 and 0.9): this
  season +0.0043 [+0.0011, +0.0076], pooled -0.0005 [-0.0016, +0.0007]. The reviewer's breakdown before the dated rule:
  Game Score only against the blend +0.0021 [-0.0001, +0.0043], the minutes-this-season roster +0.0013 [+0.0002,
  +0.0025]. Shipped minus the blend with its own development K (1.00 and 0.75) on the dated-rule tables: this season
  +0.0019 [-0.0004, +0.0040], pooled -0.0001 [-0.0008, +0.0006]. The blend also has the better development log loss
  (0.62345 against 0.62374). "Level" in F6 holds for the pooled test only. One season of 355 games and several
  comparisons make this a caveat to watch, not a reversal; the blend is added to the Jan 2 scoring (pre-registered
  forward test, above).
- **Item 2 under Eric's amended rule (N5).** Slope interval contains 1, intercept interval contains 0, and no 100+ game
  bin off by more than 5 points. Shipped model, dated-rule tables, draw-averaged probability; per-draw passes in the
  last column:

| Season | Slope [95%] | Intercept [95%] | Worst 100+ bin | Amended rule | Draws passing | Current model |
|---|---|---|---|---|---|---|
| 2022-23 | 0.865 [0.685, 1.046] | +0.027 [-0.104, +0.158] | -2.1 (285 games) | pass | 7 of 10 | fail (bin -6.2) |
| 2023-24 | 1.071 [0.908, 1.233] | -0.145 [-0.275, -0.014] | -7.1 | fail (intercept, bin) | 0 of 10 | fail |
| 2024-25 | 1.038 [0.883, 1.194] | -0.109 [-0.238, +0.019] | -6.6 (118 games) | fail (bin) | 0 of 10 | fail |
| 2025-26 | 1.057 [0.905, 1.210] | -0.049 [-0.177, +0.080] | -1.7 | pass | 6 of 10 | fail (bin -8.3) |
| 2026-27 (355) | 0.927 [0.647, 1.207] | -0.216 [-0.452, +0.021] | no 100+ bin | pass | 10 of 10 | pass |

  **3 of 5 seasons pass** (the current model 1 of 5, or 2 of 5 counting a season that passes in most draws). Intercepts
  beyond +-0.10 (-0.15, -0.11, -0.22) all lean the same way: home teams win less often than predicted, from model 13's
  home edge. This is an inherited failure, a separate fix to the home edge and scale (Eric's call). F9's "4 of 5" used
  a binomial band in place of the bin test and is superseded. Per-draw ranges: 2023-24 intercept -0.144 to -0.134;
  2024-25 worst bin -10.9 to -5.6; 2025-26 worst bin -5.5 to +7.8.
- **What an ESPN-down day posts (N4).** `predict.py --injuries` tries three times about 6:30 AM; `tonight.py` tries
  once more when the card renders a minute later. If all fail, the season sim, the card and later the recap all use
  missed-game streaks only, and the one-number check passes (they agree). The 11 AM standings and the 5 PM card post as
  usual; the only signal is `::warning::` lines in the Actions log. The card still names players by their missed-game
  run ("missed last 6"), and its footer still says "ESPN report at the time of publishing and recent games missed"
  (a wording fix for that day changes the graphic's text, so it waits for Eric). Cost on the Dec 12 slate: up to 1.4
  win points (Golden State at Cleveland, replay D); a star ruled out that morning who has not yet missed a game is not
  counted at all. Nothing re-fetches later in the day unless Eric adds the 4 PM re-fetch.
- **ESPN's entry date and the ledger floor.** `parse_injuries` saves the feed's entry date as `since` when present.
  None of the four saved reports (Dec 8, 10, 11, 12) has one, and ESPN cannot be reached from the sandbox, so whether
  the feed carries an entry date is unverified. Until it does, news already on the Dec 8 report is anchored no earlier
  than Dec 8 unless the comment gives a date ("surgery Nov. 18"), so an older injury's return date can come out late.
- **Cup final correction (F11).** The Dec 11 San Antonio at Boston game is the NBA Cup final, which `nba/cup.py` leaves
  out of `games.csv` by design. The earlier statement that the next refresh would add it was wrong (corrected in F11
  above).

### C4. Whole points in the recap facts

`nba/recap.py` writes `pregame_margin_home` to `nba/raw/facts/<game>.json` as a whole number of points (was one
decimal). The win chance stays at two decimals (whole percents). Facts files already written are not rewritten.

## How to reproduce

```
python -I nba/review/fetch_history.py                 # once, earlier review
python -I nba/review/fetch_pbp_history.py 2018 ... 2026   # play-by-play reduced to /tmp/nba-review/hist
python nba/review/inj_rapm.py run                      # values per date, prior file for 2026-27
python nba/review/inj_games.py 2018 ... 2027           # first pass tables (two simulated reports)
python nba/review/inj_streaks.py                       # q(k)
python nba/review/inj_report_check.py                  # report against who played
python nba/review/inj_eval.py                          # first pass acceptance tests -> /tmp/nba-inj/eval.json
python nba/review/inj_sim_check.py                     # season sim -> /tmp/nba-inj/sim_check.json
# Dec 12 response (about 10 minutes a table set on 4 cores):
INJ_LISTING=v2 INJ_DRAWS=10 INJ_SUFFIX=_v2 python nba/review/inj_games.py 2018 ... 2027
INJ_LISTING=v2 INJ_DRAWS=10 INJ_MINUTES=season INJ_SUFFIX=_v2s python nba/review/inj_games.py 2018 ... 2027
INJ_LISTING=v2 INJ_DRAWS=10 INJ_MINUTES=season INJ_DROP=10 INJ_SUFFIX=_v2s_d10 python nba/review/inj_games.py ...  # and 25
python nba/review/inj_retest.py _v2 _v2s               # development fits for every variant
python nba/review/inj_retest_report.py _v2s 0.0        # every response table -> /tmp/nba-inj/retest_report_v2s_w0.0.json
python nba/review/inj_prod_check.py                    # production identity, returning players, swings
python nba/test_availability.py                        # return dates
python nba/review/workflow_replay.py                   # nba-daily's render step, run verbatim on a fresh copy:
                                                       # ESPN up, down, late; schedule gap; held card; crashed check
# Re-review (C2): dated-Out tables and the headline with the shipped K
INJ_LISTING=v2 INJ_DRAWS=10 INJ_MINUTES=season INJ_DATED=1 INJ_SUFFIX=_v2sd python nba/review/inj_games.py 2018 ... 2027
python nba/review/inj_retest_report.py _v2sd 0.0      # -> /tmp/nba-inj/retest_report_v2sd_w0.0.json (refits K on dev)
python nba/review/upgrades_check.py                    # same game, same day: recap, card, sim
python nba/predict.py && python nba/season_sim.py --validate
```

## Proposed CHANGELOG entry

```
## 2026-12-12 NBA model 14 v3: injuries and availability (Statistician; waits for Eric's OK)
- Team rating is now a full-strength rating: each past game's margin is corrected for the players each team was
  missing (models.AVAILABILITY, K_R 0.95). Tonight's absences are charged once, in predict.py (K_T 0.7; gap cap 12
  kept as a guard, never reached). Both fitted on 2017-18 to 2021-22 with ten simulated morning reports per game.
- Player value: Game Score per 48 minutes, this season plus earlier seasons at half weight (nba/availability.py,
  nba/players.py, nba/ref/player_prior_2026_27.csv). The lineup plus-minus half tied Game Score alone on the pooled
  test and was dropped (W_RAPM 0); this season the simpler package is worse than the first pass (+0.0035 [+0.0010,
  +0.0060], 355 games), so the blend is scored again at the Jan 2 run.
- Chance a player sits: ESPN Out or suspended 1 (an open-ended Out after missing his team's last 5+ games 0.86; an
  Out whose comment gives a return date still ahead, or season-ending news, 1 until the date), Day-To-Day 0.45,
  unlisted after k missed games 0.54 to 0.966; roster = players with minutes this season; minutes go down the depth
  chart.
- Season sim: same term per future game; return dates in report comments counted from the day the news first
  appeared and void once the player has played; other absences fade with the streak chances.
- nba-daily fetches the injury report before the season sim. nba/one_number.py checks that the sim and the card print
  one number: a slate game missing from the schedule is a warning; a mismatch re-runs the projection once, and a
  second failure (or a crash of the check) holds only the tonight card in graphics/nba/held/ while the standings and
  the day's data commit and the job ends red. tonight.py logs the other path's chance for every game
  (nba/data/availability_shadow.csv) for the pre-registered forward test.
- Recap header: whole percents; recap facts: pregame margin in whole points. Card notes: whole points per player.
- Replaces the Dec 9 Game Score cost (0.22, 0.5-point floor, 6-point cap, questionable half), kept as the
  AVAILABILITY = False path.
- Tests (2022-23 to Dec 10 2026, 5,278 games, walk-forward, log loss averaged over ten simulated reports):
  -0.0056 [-0.0084, -0.0029] against the current model (each draw excludes a loss); streaks only -0.0038 [-0.0071,
  -0.0006]; 2024-25 worse (+0.0027 [-0.0027, +0.0086]). Calibration item 2 as amended Dec 12 (intercept interval
  contains 0, 5-point bin test kept): 3 of 5 test seasons (current model 1 of 5), an inherited home-edge failure.
  Season sim level with the old one. Workflow replayed verbatim: ESPN up, down and late, a schedule gap, a held card
  and a crashed check all end as designed.
  Review: docs/whitepapers/review/nba-injuries.md (first pass BLOCK; re-review PASS WITH CONDITIONS, all four met).
```
