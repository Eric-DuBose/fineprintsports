# NHL season simulation: Model Reviewer verdict (Dec 23, 2026)

Scope: the season simulation shipped in PR 221 (`nhl/game/season_sim.py`, `site/scripts/export/nhl_deep.py`,
`site/public/app/nhl-sim.js`), the six Fine Print metrics (`docs/whitepapers/nhl-fine-print-metrics.md`), and open
PR 223 (playoff series data and backtest, `PO_SCALE` kept at 1, `placeholders()`, `tests/test_nhl_season_sim.py`).
Graded against the definition of done in `docs/models/REFINEMENT.md` as written. Every number below comes from my own
reruns on Dec 23 (scripts in the "How to rerun" section). I read the whitepaper only after I had written my findings,
to check its claims and disclosures.

## Verdict

- **PR 221, season simulation: SIGN OFF WITH FIXES.** The mechanics are right: tiebreakers, wild cards, bracket,
  3-point games, and Python and browser agree. The backtest is honest, and it reproduces to the last digit. Fixes 1 to 3
  below come before any number from it goes outside the website.
- **PR 223: SIGN OFF WITH FIXES.** The playoff file is correct (I checked all 60 series). The series backtest
  reproduces (log loss 0.6155 against 0.6931 for 50/50). Keeping `PO_SCALE` at 1 follows the house rule. Two of the
  Statistician's statements go further than the data: a 36% Cup chance in December is not shown to be calibrated, and
  the outside base rate the paper quotes was wrong. I pushed the base-rate correction to this branch.
- **Fine Print metrics: PASS.** The code computes what the paper says, and both calibration claims reproduce
  exactly.

## Definition of done (season simulation)

| # | Check | Result | Number |
|---|---|---|---|
| 1 | Beats what it replaces | PASS | Playoff-spot Brier 0.0988 vs 0.1201 for the standings-aware coin-flip schedule, paired -0.0213 [-0.0319, -0.0112] over 16 mornings. Series log loss 0.6155 vs 0.6931, paired -0.0777 [season interval -0.140, -0.015]. Rounds and Cup vs 50/50 series: -0.0219 [-0.0388, -0.0051 over seasons] |
| 2 | Calibrated in every test season | FAIL (inherited) | Playoff spot, each season: slopes 1.21 [0.76, 1.66], 1.22 [0.77, 1.66], 0.83 [0.56, 1.11], 0.94 [0.60, 1.29], intercepts 0.00 (pass). Rest-of-season game chances that feed it: 2024-25 slope 0.72 [0.55, 0.88], 2025-26 0.72 [0.53, 0.91] (fail; Nov 15 morning alone, with each game counted once: 0.75 [0.49, 1.00] and 0.62 [0.32, 0.92]). Round odds pooled: the 35-50% bin (127 team-rounds) predicted 42.2% and 48.8% happened, 6.6 points off. Cup chances above 25% were never tested |
| 3 | No input runs away | PASS, barely | Special teams 1st/99th percentile this season: -0.335 / +0.379 logit (-8.3 / +9.4 points), under the 0.40 cap. Back-to-back ±0.32, lineup -0.22/+0.20, goalie -0.17/+0.15 |
| 4 | Sharpness against the market | NOT GRADED | No Cup or series futures are pulled. Benchmark only in any case |
| 5 | Survives a real slate | CONDITIONAL | Carolina 36% and Edmonton 1.3% (finding 1, finding 5) |
| 6 | Production matches the test | PASS | The backtest and the morning run both use the model's projected starters and lineups (no confirmed starters in either). Minor: the 30 history mornings reuse today's xG fit (finding 9) |
| 7 | No leakage | PASS with note | The masking holds (later games, shots and lineups are dropped before any input is built). The backtest's xG was fit on shots from 2023-24 to 2025-26. Rerun with out-of-sample xG: playoff-spot Brier 0.1008 (vs 0.0988), series log loss 0.6113 (vs 0.6155), TAU still 0.2. Immaterial. TAU and the v3 shrinkage settings were picked on the same seasons the backtest scores |
| 8 | Honest precision | CONDITIONAL | Whole percents are fine for most teams. Carolina's 36% moves between 22% and 36% across defensible modeling choices (finding 1), so the page should say it is rough |
| 9 | Open caveats listed | FIXES | The paper discloses the extrapolation and the xG leak. It did not disclose the special-teams instability, the next-game goalie in playoff strength, or the correct base rate (fixed) |

## Findings, ranked by how much they could move a number on the site

### 1. Carolina's 36% is a real output of the model, but nothing has validated it (high)

In plain words: the simulation does what it should with the ratings it is given, and Carolina's rating is further
ahead of the league than any team in the backtest. About a third of that lead comes from special teams. Over the rest
of a season, special teams has stopped predicting anything in the last two seasons. Across reasonable choices, the
Cup chance lands anywhere from 22% to 36%. For comparison, Presidents' Trophy winners won the Cup 2 times in 20 seasons.

Detail:
- The Statistician is right about where it comes from. Strength 0.908 = 5-on-5 xG 0.606 + special teams 0.291 +
  goalie 0.011 (centered logit). The next team is New Jersey at 0.567. On the 20 backtest mornings (2021-22 to
  2025-26) the best strength was never above 0.703 (Colorado, Dec 23, 2025) and never more than 0.225 clear of
  second (Edmonton, Dec 23, 2023). Carolina's average win chance in its 48 remaining games is 69.4%. The highest any
  past top team averaged on a backtest morning was 67.8% (Calgary, Mar 15, 2022).
- The model's own playoff record: the top Cup chance on the 16 backtest mornings averaged 17.7% and peaked at 24.8%.
  The 7 team-mornings at 20% or more produced no Cup. Above 25% the model has no record at all.
- Base rate: the Presidents' Trophy winner won the Cup in 2 of 20 seasons from 2005-06 to 2024-25 (2008 Detroit,
  2013 Chicago), 10% with a Wilson 95% interval of 2.8% to 30.1%. That base rate covers every PT winner, including
  teams that only barely finished first. Carolina is more dominant than that. It is still a reason not to read 36% as
  settled.
- Special teams over the rest of a season. I scored every remaining game from every backtest morning against what
  happened and refit the outcome on each input's contribution (1 means the model weights it right). Pooled, special
  teams scores 0.82 [0.56, 1.09]. By season: 0.90, 1.13, 1.98, -0.04 and -0.45 (SE about 0.3; games repeat across
  the four mornings, so the true SE is larger). In the 60 playoff series, special teams did help: log loss 0.6155 with
  it, 0.6316 at half weight, 0.6513 without.
- How the 36% moves (10,000 runs, same seed):

| Change | Carolina Cup | Carolina strength |
|---|---|---|
| As shipped | 35.7% | 0.908 |
| Special teams weight x0.5 (games and playoffs) | 28.7% | 0.763 |
| Special teams removed | 21.5% | 0.617 |
| TAU 0.26 (my estimate from rest-of-season residuals, below) | 33.4% | 0.908 |
| TAU 0.33 (upper end of that interval) | 30.3% | 0.908 |
| Playoff scale 0.8 | 30.0% | 0.908 |
| Playoff strength held to the backtest maximum, 0.70 | 22.9% | 0.70 |
| SEC_K 3 refit (heavier penalty on secondary inputs) | 33.1% | 0.845 |

- Where the Statistician and I differ: the claim that "series odds are calibrated on 60 series". They beat 50/50,
  and that much is clear. But the calibration slope on the 60 series is 1.54 [0.36, 2.73], an interval too wide to
  call anything calibrated. The binned favorites (won 25 of 31 at 60% or more, against 67% predicted) point to
  underconfidence, if anything. Both positions go to Eric. Mine: the number is defensible as a model output and is not
  validated as a probability.

Fix: (a) The site keeps the number but prints a line for any team whose Cup chance is above the backtested range (over
25%): "Further ahead than any team in our backtest; treat this as rough." Eric approves the copy. (b) No post, caption
or graphic uses a Cup chance above 25% until the 2025-26 playoffs are in the backtest. (c) At the Jan 2 refinement,
the special-teams shrinkage test already in the backlog (st_m 40/60/80) also gets graded on rest-of-season calibration
and on the series backtest, since the sim inherits whatever ships. Test: a test that runs the sim on Carolina's actual
Dec 23 inputs and checks that the page's caveat flag is set whenever a Cup chance passes 25%.

### 2. The paper's base rate for the best team's Cup chance was wrong (medium, fixed on this branch)

The paper and the test docstring said the best regular-season teams win the Cup "roughly 15 to 25% of the time" and
that "heavy series favorites rarely go past 70 to 75%". No source was given for either. The first is off: the
Presidents' Trophy record is 2 Cups in 20 seasons, 10%. I replaced both statements with the real count and the
model's own backtest range. The edits are in `docs/whitepapers/nhl-season-simulation.md` and in the
`test_top_team_cup_in_sane_band` docstring. The test's 10-30% band is unchanged.

### 3. Playoff strength uses whoever starts the next game in goal, not the team's goalie mix (medium)

In plain words: if a team's backup starts its next game, the simulation plays all of that team's playoff games with
the backup's rating.

`inputs()` reads each team's strength at its next game, and that includes `gk_` for that night's projected starter.
`far_inputs()` already uses the 20-start mix for every later regular-season game, so the playoffs are the one place
left on the one-night projection. Gap on Dec 23 (logit, next-night goalie minus mix): TOR -0.074, STL +0.056, NYR
-0.043, CBJ +0.043, COL -0.042, OTT +0.034. Carolina -0.002. So the gaps come and go with the goalie rotation, and
every team's playoff odds wobble from one morning to the next for no reason.

Fix: in `inputs()`, build the strength's goalie term from the same mix `far_inputs()` computes (have `far_inputs`
return the mix). It changes site numbers, so it needs Eric's OK and a separate PR. Test: a synthetic team whose next
start goes to its backup must get the same playoff strength as when the starter goes. On real data, the day-to-day
change in Cup odds on non-game days should fall.

### 4. The game chances the simulation runs on are overconfident in the two latest seasons (medium, inherited)

This is the known pregame v3 caveat (2025-26 next-game slope 0.74 [0.49, 1.00], Dec 12 audit), and it carries
through to the season sim. Rest-of-season chances, pooled over the four mornings: 2021-22 1.40 [1.17, 1.64] (a model
fit on one season only), 2022-23 1.10 [0.95, 1.25], 2023-24 1.22 [1.05, 1.40], 2024-25 0.72 [0.55, 0.88], 2025-26
0.72 [0.53, 0.91]. Pooled over all seasons it is 1.01 [0.93, 1.08], with no drift by horizon (0-30 days 1.05,
100+ days 1.06). The playoff-spot odds still pass in every season, because the tiebreak and standings structure
absorbs a lot. Fix: none in the sim. The Jan 2 refinement grades v3's fix, and the sim inherits it. Test: rerun this
calibration (the far-horizon script below) after any v3 change.

### 5. Edmonton, first in points, gets a 1.3% Cup chance (medium, slate check)

Edmonton has 58 points in 39 games and a +36 goal differential, and the sim rates it an average team (strength
-0.015). Its 5-on-5 xG share is 48.3%, and it is outscoring its xG by 0.42 goals a game. Finishing is not a model
input (fin_gap was a candidate, not shipped). A sharp hockey fan will call "the league leader at 1%" silly. The model
may be right that Edmonton has been lucky, but that holds only if finishing does not persist for elite shooters, and
nobody has tested it here. Fix: add finishing (shrunk, `fin_m`) as a candidate playoff-strength term at the Jan 2
run, scored on the series backtest. Until then, the page's model note should say that shooting above expected is not
counted.

### 6. Rest-of-season uncertainty (TAU 0.2) is at the low end of what the residuals support (low)

Method of moments on team rest-of-season wins against expected (640 team-mornings): implied team-level sd 0.26,
95% interval 0.19 to 0.33 (bootstrap over mornings), no trend by date (Nov 15 0.28, Dec 23 0.25, Feb 1 0.20, Mar 15
0.27). Without 2021-22 it is about 0.22. TAU 0.2 sits inside the interval, and the backtest's log-loss pick agrees,
so I do not ask for a change. At 0.26, Carolina's Cup chance is 33.4%. The "extra playoff noise" variants were the
right test for the December-to-April case, and they did not help (sd 0.2: +0.0008 [-0.0003, +0.0020]).

### 7. Tiebreakers are a close approximation of the NHL rules (low)

The order is right: points, RW, ROW, wins, head-to-head, goal differential. The differences: head-to-head uses raw
points, while the NHL uses points percentage when three or more clubs tie. The odd-game rule and goals for are
skipped. Points percentage does not apply at season end. The evidence that this is enough: `playoff_truth()`
rebuilds all 32 first-round pairings of 2021-22 to 2024-25 from the game files with this code, and only 2.4% of runs
(10,000 on Dec 23, my rerun) have any tie that reaches head-to-head. Wild cards (the better division winner plays the second wild card), the
division bracket, and home ice to the better record all match the rules. Three-point games: OT and SO losses get a
point, SO wins count in W and not ROW, the SO winner gets +1 goal differential. Correct.

### 8. The 2025-26 playoffs are missing from the backtest (low)

That adds 15 series, and Colorado was the top-rated team (0.70) going in. Run `nhl/game/fetch_playoffs.py` and then
`--check` where the NHL API is reachable, then rerun `--backtest`. This is the cheapest way to get evidence on
extreme favorites.

### 9. History mornings reuse today's xG fit (cosmetic)

The 30 rerun mornings on the site use `xg_model.pkl` as fit today, which includes this season's later shots. Given
finding 7's leak rerun (no material effect), I would only note it in the paper.

### 10. The page claim "pulling them closer to 50% made them worse" is a little strong (cosmetic)

It holds for 0.5 (season interval +0.00015 to +0.01497). For 0.7 to 0.9 the season intervals include zero.
Suggested copy: "pulling them closer to 50% did not help." Eric approves site copy.

## The checks the brief asked for

- **Hand-entered playoff series (60 rows).** I checked every winner, loser and game count for 2021-22 to 2024-25
  against my own knowledge of the results: all 60 match (for example: 2022 COL over TBL 4-2, 2023 VGK over FLA 4-1,
  SEA over COL 4-3, 2024 FLA over EDM 4-3, EDM over VAN 4-3, 2025 FLA over EDM 4-2, WPG over STL 4-3). On top of that,
  `playoff_truth()` confirms every first-round pairing against the standings rebuilt from the game files. The game
  counts have no such check, and nothing reads them except a column in the series table. `fetch_playoffs.py --check`
  should still be run once where the API is reachable.
- **Leakage.** `masked()` hides results, shots and lineups from D on before `features_v3` runs. Shrinkage priors use
  only the previous season's final numbers. `fit(before=D)` and `walk_forward` train on earlier dates only. The series
  backtest scores each series from the morning after the regular season, using strengths from regular-season games
  only (the game files hold no playoff games). The xG leak is real and measured as immaterial (definition-of-done
  row 7).
- **Baseline.** The "coin flip" baseline is a standings-aware sim: real points so far, then every remaining game a
  coin flip with home ice. It scores Brier 0.1201 (reproduced). A flat 50% for every team is 0.25 by identity. The
  backtest report describes it correctly.
- **Python against the browser.** On the real Dec 23 export, 40,000 browser runs against 40,000 Python runs (other
  seeds): the largest gap over 32 teams and 7 outputs was 0.73 points (largest z 2.4 over 224 comparisons), and the
  mean gap was 0.05 to 0.18 points. They agree. Carolina's Cup chance: 35.7% in Python, 36.0% in the browser.
- **PR 223 tests.** 9 of 9 pass (`OMP_NUM_THREADS=1 python3 -m pytest -q tests/test_nhl_season_sim.py`, 21 s).
- **`placeholders()`.** Correct. An odd count of teams is padded with a team that still has games, and that team's
  strength is still read at its real next game, because `inputs()` reads the schedule before the placeholders.

## Fine Print metrics

Every definition matches the code. Reproduced from `nhl_deep.py /tmp/out 2026-12-23 --skip-history`: escapes 18.77%
won against 18.58% expected, leads after two held 85.68% against 85.31% expected (600 games), and the 2026-27
split-half column (-0.36, -0.14, 0.05, 0.22, 0.33, 0.08) exactly. The icing owner logic is right (the faceoff zone is
recorded from the winner's side). The short-handed time and shot states match. One small gap: the Answer Back window
does not end at an empty-net goal, though the paper says "the next goal". It affects a handful of windows. Escapes
and Lead Holds carry almost nothing forward (split-half -0.36 and -0.14), and the paper says so plainly. I agree they
should stay descriptive and never feed a prediction.

## How to rerun

All from the repo root with `OMP_NUM_THREADS=1`:
- Backtest reproduction: `python3 nhl/game/season_sim.py --backtest` (identical to the committed report).
- Out-of-sample xG backtest: build with `pregame_v3.build(sh=nhl/review/common.oos_shots())`, then
  `season_sim.backtest()` and `season_sim.series_backtest()`.
- Rest-of-season calibration and input multipliers: for each backtest morning, `masked` → `placeholders` →
  `features_v3` → `fit(before=D)` → `far_inputs`, then a logistic refit of the results on the logit and on each input's
  contribution.
- Carolina sensitivity: `simulate()` on the Dec 23 `inputs()`, with the special-teams contribution scaled in both the
  game chances and the strengths, or with `tau`/`po_scale` changed.
