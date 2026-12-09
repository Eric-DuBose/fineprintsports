# NFL model review: findings

Statistician review of NFL house models 22 to 28, December 9, 2026. Data: nflverse play-by-play 2012 to 2026 (through
Week 13), nflverse `games.csv` with closing spreads, totals and moneylines, `nfl/data/scores_1920_1998.csv`, and the
FiveThirtyEight NFL game file for the 1999 to 2020 cross-check. No existing file was changed and no git state was
touched; the review wrote only git-ignored caches (`nfl/raw/`, `nfl/data/pbp_2026_house.pkl`, the recap caches and
`nfl/raw/facts/*.json`) and its own scripts. Every number below comes from a script in `nfl/review/`, run from the repo
root. Outputs go to `/tmp/nfl-review/`.

```
python nfl/review/common.py                 # downloads nothing; builds the play-by-play cache from nfl/raw/
python nfl/review/ep_review.py              # model 22: EP, EPA, field goals
python nfl/review/ep_improve.py
python nfl/review/fg_review.py
python nfl/review/wp_review.py              # model 23: FP-WP
python nfl/review/wp_improve.py
python nfl/review/dtw_review.py             # model 24: deserve to win
python nfl/review/qc_sweep.py               # models 25 and 26: 192 recaps, NO_RENDER=1 (~12 min)
python nfl/review/credit_review.py          # model 25
python nfl/review/credit_extra.py
python nfl/review/qc_review.py              # model 26
python nfl/review/sim_review.py games       # model 27: game-level walk-forward
python nfl/review/sim_review.py playoffs    #   playoff odds (~25 min)
python nfl/review/sim_review.py stability
python nfl/review/sim_seeding.py            #   seeds replayed 2020 to 2025
python nfl/review/nfl_tiebreak.py           #   full tiebreak procedure, 84 of 84 seeds
python nfl/review/rarity_review.py /path/to/nfl_games_538.csv   # model 28
```

Set `OMP_NUM_THREADS=1` when other jobs share the machine. The papers are `docs/whitepapers/nfl-expected-points.md`,
`nfl-win-probability.md`, `nfl-deserve-to-win.md`, `nfl-player-credit.md`, `nfl-recap-qc.md`,
`nfl-season-simulation.md` and `nfl-rarity-upsets-scorigami.md`. Error ids (E, W, D, C, Q, S, R) match the papers.

## Status after fixes (Dec 9)

Fixed in code on December 9 (checks: `python nfl/validate.py` PASS, 190 of 192 recaps pass QC with the same two holds;
`nfl/review/sim_seeding.py` 84 of 84 seeds through `sim.seeds` and `weekly.seed`). Line numbers below are from before the fixes.

| Item | Status |
|---|---|
| S1 | fixed: inside the S2 port (the buggy function is gone) |
| S2 | fixed: full procedure in `sim.py` (`Standings`, `order`, `conference_order`, `seeds`); `weekly.seed` wraps it. Today's division leaders change to Denver and Pittsburgh (common games); KC #1 seed 18.6% to 7.8%; 10,000 runs 2.7 s to 4.4 s |
| S5 | fixed: win percentage and projected losses over each team's own games |
| R1, R4 | fixed: one `ordn` for every ordinal |
| R2 | fixed: scorigami count, upset rank, swing rank and the meter's reference set use games that kicked off no later than the recapped one |
| R3 | fixed: `game_table.pkl` rebuilt from house FP-WP (`build_game_table.py`); hero and meter upset lines now agree on 62 of 62 cards (5 of 62 before) |
| R5 | fixed: "(pick'em)" |
| R6 | fixed: methods page wording |
| W1 | fixed: missing spread raises (`NoSpread`); season scoring skips that game only, `recap.py` stops with HOLD, `run.py` and `live.py` log "HELD" and draft nothing |
| C1 | fixed: punt WPA conserved; reversed punts 222 to 0 |
| C2 | fixed: $b$ and percentiles through the recapped game; with C1 and C3, 3 of 192 picks change |
| E2, C3 | fixed: safety credited to the scoring team (`posteam_score_post`); no 2026 case; EP labels change at the next retrain |
| Q1 | fixed: last modeled snap must be in the last 120 s of regulation or in overtime; 0 false holds |
| Q2 | fixed: `validate.py` rescoring in-process, restores `game_table.pkl` on exit |
| Q3, W4 | partly fixed: FP-WP gate adds a "2026 to date, saved model" row every run; the DTW gate still reads its JSON |
| Q4 | fixed: `playwright` imported only when rendering |
| C5 | page fixed; `clutch_coef.json` kept (only `nfl/review/credit_extra.py` reads it) |
| E5, E6 | fixed in `models.py` (paths, docstring, game-order labels at the next retrain) |
| E1 (candidate B) | shipped Dec 9 with Eric's OK (see "Upgrades" below) |
| E3 | shipped Dec 9 in the form that held up: curve held flat past its lowest point; the linear curve lost held-out log loss |
| S3 | shipped Dec 9: `SD_TOTAL` 13.5 |
| QB-change flag | shipped Dec 9: 3.3 points, coming week only |
| Rating shock sd 4 | tested Dec 9 with the full tiebreak code, not shipped (interval includes a loss) |
| E4/C4, S4, S6 | held for Eric (settings or method changes); also held: SD_MARGIN, ratings. S6 no longer touches posts (the preview uses `weekly.score_pick`) |
| D1 | held for Eric (changes what the DTW gate tests) |
| D2 | not done: `site/src/content/methods/deserve-to-win.md` is shared with NHL and outside the NFL files this pass could edit |
| D3, W2, E7 | documented, unchanged |

## Upgrades (Dec 9, second pass)

Eric approved five upgrades on the condition that each beats today's model on data it never saw. Rule applied: ship
only if the paired difference (new minus old on a loss) has a 95% interval at or below zero, with bootstrap draws that
resample whole games (season-cuts for playoff odds). Script: `nfl/review/upgrades.py`; outputs in `/tmp/nfl-up/`.

| Upgrade | Held-out test | Paired difference (95% interval) | Result |
|---|---|---|---|
| EP candidate B | next-score log loss, 2020 to 2026, each season refit on the four before (275,777 snaps) | −0.0046 (−0.0058 to −0.0035); better in all 7 seasons | shipped; `models.py` retrained, `validate.py --retrain` PASS |
| FP-WP refit on B (consequence of the above) | Brier 2024 to 2026, EP and FP-WP both refit without the test season | −0.00004 (−0.00017 to +0.00008) | a tie, shipped with EP because FP-WP reads EP; the worst end of the interval is 0.0002 Brier, a tenth of the gap to nflverse |
| `SD_TOTAL` 13.5 | log score of the real total, 2016 to 2026 (2,832 games) | −0.173 (−0.203 to −0.142) | shipped |
| Rating shock sd 4 | playoff Brier 2021 to 2025, 7 cut weeks (1,120 team-cuts) | −0.0010 (−0.0026 to +0.0007); game log loss +0.0006 (−0.0001 to +0.0012) | not shipped |
| FG curve, linear (monotone) | log loss 2016 to 2026 (11,545 attempts) | +0.0008 (+0.0001 to +0.0015) | not shipped |
| FG curve, quadratic held flat past its low point | same | 0 (no attempt reached the low point) | shipped |
| QB-change flag, 3.3 points | game log loss 2016 to 2026 (2,821 games) | −0.0057 (−0.0096 to −0.0020); better in all 11 seasons | shipped; signal is in `games.csv` before kickoff for the coming week (checked Dec 9: all 15 Week 14 games had both starters) |

After shipping: season sweep 191 of 192 (Daniels clears; Williams +11.3 vs +4.8 stays held, now spread over many plays,
not an EP spike); today's playoff, division and #1 seed odds move by at most 1.8 points; pick record 2026 straight up
118-74 to 123-69, against the spread 93-83-7 to 96-80-7 (2021 to 2025: 852-503 to 863-492, 613-625-32 to
601-638-31); 37 of 192 Player of the Game picks differ on rebuild from the review's sweep (3 of them from C1 to C3);
`game_table.pkl` rebuilt on the new FP-WP. The git-ignored review caches in `/tmp/nfl-review/` and the recap caches in
`nfl/data/` had been written where pyarrow was installed and no longer loaded; `common.load` now rebuilds a review cache
it cannot read, and the recap caches rebuilt themselves after the rescoring.

Not in the list but seen while fixing: the special-teams role means (`data/st_means.json`, which center kicker, punter
and returner EPA) are still computed over the whole season, so special-teams numbers on a recap rendered again later
can move slightly. The "three phases" season ranks already use games through the recapped one.

## A. Errors

Severity: "wrong number published" means a number that has already gone out is wrong; "could publish wrong" means the
code can produce a wrong number under conditions that occur or will occur; "cosmetic" covers dead code, process and
text that misdescribes without changing a number. Ordered by severity, then by reach.

### Wrong number published

#### S1. Head-to-head never breaks a tie inside the season simulation

Code: `nfl/sim.py:97`.

`grp.sort(key=key)` sorts the list that `key` reads. CPython empties a list while sorting it in place, so inside `key`
the loop `for j in grp` sees nothing, every team's head-to-head is 0.5, and ties fall through to division, conference
and point differential. On today's data the fix moves Kansas City's chance of the AFC #1 seed from 18.3% to 8.9%,
Buffalo's from 59.3% to 67.9%, Cleveland's playoff chance from 36.4% to 43.5% and Houston's from 10.0% to 5.8%.
Walk-forward 2021 to 2025: playoff Brier 0.1271 to 0.1258. Measured in `sim_review.py playoffs` and `stability`.
Changes what posts say: yes (Tuesday standings odds, Wednesday preview swings and flags).

```diff
--- a/nfl/sim.py
+++ b/nfl/sim.py
@@ -94,6 +94,6 @@ def tiebreak_order(idx, pct, W, dw, dl, cw, cl, pd_, same_div):
                 dp = dw[i] / (dw[i] + dl[i]) if (dw[i] + dl[i]) else .5
                 cp = cw[i] / (cw[i] + cl[i]) if (cw[i] + cl[i]) else .5
                 return (-h2h, -(dp if same_div else 0), -cp, -pd_[i], i)
-            grp.sort(key=key)
+            grp = sorted(grp, key=key)   # key reads grp; list.sort() empties it while sorting
         out += grp
     return out
```

`weekly.py:188` sorts `tied` with a key that reads a separate list `grp`, so the published current seeds are not
affected by this bug.

#### R1. Wrong ordinal suffix on the scorigami line

Code: `nfl/recap.py:889`.

The rule gives "th" to every count whose last two digits are not 1, 2, 3, 21, 22 or 23, so 31, 33, 51, 82, 182 and
so on print "31TH", "33TH", "51TH", "82TH", "182TH". With today's counts 17 of the 192 decided 2026 recaps carry a
wrong suffix; over counts 2 to 399 the rule is wrong 21% of the time. Measured in `rarity_review.py`.
Changes what posts say: yes (recap hero line "NO SCORIGAMI · Nth ...").

```diff
--- a/nfl/recap.py
+++ b/nfl/recap.py
@@ -886,4 +886,5 @@
 allg = pd.concat([pd.read_csv(ROOT / "data/scores_1920_1998.csv")[["home_score", "away_score"]], GAMES[GAMES.home_score.notna()][["home_score", "away_score"]]])
 hi = allg[["home_score", "away_score"]].max(axis=1); lo = allg[["home_score", "away_score"]].min(axis=1)
 nscore = int(((hi == max(HS, AS)) & (lo == min(HS, AS))).sum())
-sgm = f"★ SCORIGAMI · FIRST {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920" if nscore <= 1 else f"NO SCORIGAMI · {nscore}{'th' if nscore%100 not in (1,2,3,21,22,23) else {1:'st',2:'nd',3:'rd'}[nscore%10]} {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920".upper()
+ordn = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
+sgm = f"★ SCORIGAMI · FIRST {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920" if nscore <= 1 else f"NO SCORIGAMI · {ordn(nscore)} {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920".upper()
```

Use the same `ordn` at `recap.py:173` (R4 below).

### Could publish wrong

#### E1. EP spikes put wrong EPA on player lines

Code: `nfl/models.py:54-56`.

The 7-class gradient-boosted next-score model is not monotone in field position (all 84 grid curves have rises; 1,114
steps rise by more than 0.05; the largest is 0.69 points) and gives a defensive safety large probability in places it
cannot be likely (50 snaps in 2026 above 10%; fourth and 1 at the opponent's 24 with no timeouts gets EP 0.04 and a
0.59 safety chance). Both 2026 QC holds sit on such snaps: Jayden Daniels (house −11.6 vs nflverse −5.5) and Caleb
Williams (+12.3 vs +4.8). Candidate B (more regularization) fixes most of it: on 2026, log loss 1.2590 to 1.2547,
RMSE 4.4169 to 4.4132, rising steps 2,453 to 1,370, largest rise 1.34 to 0.37, snaps with an implausible safety
chance 13 to 0, EPA correlation with nflverse 0.953 to 0.968; FP-WP rebuilt on it is neutral (Brier 0.15793 vs
0.15794). Measured in `ep_review.py`, `ep_improve.py`, `wp_improve.py`.
Changes what posts say: yes (every EPA number; FP-WP slightly). This is a change of model settings, so it waits for
Eric's OK, then `python nfl/validate.py --retrain` and a full sweep.

```diff
--- a/nfl/models.py
+++ b/nfl/models.py
@@ -54,3 +54,3 @@
 train = pbp[STATE & (pbp.season < 2026)]
-ep_m = HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200,
-                                      categorical_features=None, random_state=0)
+ep_m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000,
+                                      l2_regularization=10.0, early_stopping=False, categorical_features=None, random_state=0)
```

#### C1. Punt win probability credited with the wrong sign

Code: `nfl/credit.py:140-141`.

Punter and returner WPA is $|w|$ split by the size of each man's EPA, each with the sign of his own EPA, so it ignores
which way the play moved win probability. Of 1,462 punts in 2026, 920 moved WP by more than a point; on 222 of them
the net credit to the punting team (punter minus returner) has the opposite sign to the play. Season total: the plays
gave punting teams +0.11 WPA, the credit gave them −0.97. Measured in `credit_extra.py`.
Changes what posts say: yes (punter and returner WPA on recap player tables; 3 punters and some returners enter the
Player of the Game pool).

```diff
--- a/nfl/credit.py
+++ b/nfl/credit.py
@@ -139,3 +139,4 @@
             tot = abs(kick) + abs(ret or 0) or 1.0
-            add(r, r.punter_player_id, r.posteam, "P", kick, abs(wpa) * np.sign(kick) * abs(kick) / tot)
-            if ret is not None: add(r, r.punt_returner_player_id, recv, "PR", ret, abs(wpa) * np.sign(ret) * abs(ret) / tot)
+            # split the play's WPA (punting team's view) by EPA size; punter minus returner then equals the play
+            add(r, r.punter_player_id, r.posteam, "P", kick, wpa * abs(kick) / tot)
+            if ret is not None: add(r, r.punt_returner_player_id, recv, "PR", ret, -wpa * abs(ret) / tot)
```

#### S2. Simplified tiebreakers seed past seasons wrongly

Code: `nfl/sim.py:84-114`, `nfl/weekly.py:180-218`.

The chain is record, head-to-head, division record (same division only), conference record, point differential. It
leaves out common games, strength of victory and of schedule, the three-team wild-card sweep rule and, in `sim.py`,
the one-team-per-division step before wild-card ties. Replayed on final results with S1 fixed, `sim.seeds_for` and
`weekly.seed` miss seeds in 2020, 2021, 2024 and 2025 (2025: AFC #1 and #2 swapped, New England over Denver; NFC 5 and
6 swapped). `nfl/review/nfl_tiebreak.py` implements the full NFL procedure and matches all 84 seeds of 2020 to 2025.
Measured in `sim_seeding.py`, `nfl_tiebreak.py`.
Changes what posts say: yes, when real ties go deep (seed badges, #1 seed and division odds).
Fix: port `Season`, `order` and `seeds` from `nfl/review/nfl_tiebreak.py` into `sim.py`, keep `weekly.seed` as a thin
wrapper over it, and vectorize the per-simulation calls if 10,000 runs become slow.

#### R2. Scorigami count includes games played after the recapped one

Code: `nfl/recap.py:886`.

Every scored game in `games.csv` is counted, so a recap re-rendered later (model change, sweep, rebuild) can lose
its scorigami star or print a larger count. 43 of 193 scored 2026 games would print a different count if rendered
today. The upset rank (`recap.py:101-106`) has the same property for the "BIGGEST UPSET" callout. Measured in
`rarity_review.py`.
Changes what posts say: on re-render only.

```diff
--- a/nfl/recap.py
+++ b/nfl/recap.py
@@ -886 +886,2 @@
-allg = pd.concat([pd.read_csv(ROOT / "data/scores_1920_1998.csv")[["home_score", "away_score"]], GAMES[GAMES.home_score.notna()][["home_score", "away_score"]]])
+_asof = GAMES.home_score.notna() & (pd.to_datetime(GAMES.gameday) <= pd.to_datetime(gm.gameday))
+allg = pd.concat([pd.read_csv(ROOT / "data/scores_1920_1998.csv")[["home_score", "away_score"]], GAMES[_asof][["home_score", "away_score"]]])
```

For the upset rank, filter `SH` to games with `gameday` on or before this game's before ranking.

#### R3. Two win-probability models on one card

Code: `nfl/recap.py:104-107` (hero upset callout, house FP-WP) vs `nfl/recap.py:829-831` and `835-837` (meter upset and
comeback lines, nflverse `vegas_home_wp` from `nfl/data/game_table.pkl`, built by `nfl/build_game_table.py`).

In 57 of the 62 2026 games where both upset lines are eligible, the two printed pregame chances differ. The comeback
line compares the house low point with a distribution of nflverse low points and gates on the nflverse pregame
chance. Measured in `rarity_review.py`.
Changes what posts say: yes (one of the two numbers moves).
Fix: in `build_game_table.py`, run `wp_model.apply(p)` on each season's play-by-play and build `winner_pre`,
`winner_low_ingame` and the flips from `home_wp_h` instead of `vegas_home_wp`; then `python nfl/refresh.py
--no-download` to rebuild the table. The house WP is available from 2016 on.

#### S3. Simulated totals are packed too tightly

Code: `nfl/sim.py:33`.

`SD_TOTAL = 9.5`, but the house total misses the real total with a standard deviation of 13.6 points (closing total:
13.1). The modal-score prediction is drawn from those totals. Measured in `sim_review.py games`.
Changes what posts say: yes (Wednesday score predictions).

```diff
--- a/nfl/sim.py
+++ b/nfl/sim.py
@@ -33 +33 @@
-SD_MARGIN, SD_TOTAL, RATING_SD, HFA_PRIOR = 13.0, 9.5, 2.0, 1.5
+SD_MARGIN, SD_TOTAL, RATING_SD, HFA_PRIOR = 13.0, 13.5, 2.0, 1.5
```

#### W1. A missing spread silently becomes a pick'em

Code: `nfl/wp_model.py:49`, `89-91`.

`spread_line.fillna(0)`. `apply` first fills from `raw/games.csv`, but if the line is missing there too, the chart
runs on a 0 spread with no warning. Over 2026 games, dropping the spread moves the opening WP by 16.8 points on
average and 39.9 at most. Measured in `wp_review.py`.
Changes what posts say: only when a line is missing.

```diff
--- a/nfl/wp_model.py
+++ b/nfl/wp_model.py
@@ -91,2 +91,4 @@
         p["spread_line"] = p.spread_line.fillna(p.game_id.map(gl))
+    if p.spread_line.isna().any():   # fail loudly: recap.py stops, no facts file, the post is held
+        raise ValueError(f"FP-WP: no pregame spread for {sorted(p.loc[p.spread_line.isna(), 'game_id'].unique())}")
     s = state_rows(p)
```

#### C2. The exchange rate and scatter percentiles look ahead

Code: `nfl/recap.py:374-377`, scatter from `nfl/recap.py:529`.

$b$ and the "Who won it" percentiles are fit on every 2026 player-game in the cache, later games included. Fitting
$b$ only on earlier games changes 1 Player of the Game of 192. Measured in `credit_review.py`.
Changes what posts say: on re-render only, rarely.

```diff
--- a/nfl/recap.py
+++ b/nfl/recap.py
@@ -377 +377,2 @@
-CB = CR.exchange_rate(LG)  # league win prob added per expected point
+_prior = GAMES.loc[pd.to_datetime(GAMES.gameday) <= pd.to_datetime(gm.gameday), "game_id"]
+CB = CR.exchange_rate(LG[LG.game_id.isin(_prior)])  # league WP added per expected point, games through this one
```

(`gm`, this game's row of `games.csv`, is set at `recap.py:34`.)

#### Q1. The "chart ends at the result" check cannot fail

Code: `nfl/qc.py:58-59`, `nfl/recap.py:205` and `1101`.

`recap.py:205` appends the exact result to `ser`, and QC compares `ser[-1]` with the result. A feed cut off in the
fourth quarter passes if it has 60 points. In 2026 every regulation game's last model state is within 47 seconds of
the end (12 games went to overtime), so a 120-second test passes all 192 games. Measured in `qc_review.py`.
Changes what posts say: no (it adds a hold for truncated feeds).

```diff
--- a/nfl/qc.py
+++ b/nfl/qc.py
@@ -58,2 +58,4 @@
     want = 1.0 if HS > AS else 0.0 if HS < AS else .5
     if abs(final_home_wp - want) > 1e-6: F("win probability chart does not end at the final result")
+    lastm = g[g.home_wp_h.notna()].iloc[-1]
+    if lastm.qtr <= 4 and lastm.game_seconds_remaining > 120: F(f"win probability stops with {lastm.game_seconds_remaining:.0f}s left (feed cut off?)")
```

#### E2 and C3. Safeties on punts are charged to the wrong team

Code: `nfl/refresh.py:62`, `nfl/models.py:37` and `73`, `nfl/credit.py:114`.

All four treat a safety as scored by the defense of the play. On a punt the defense is the receiving team; a muffed
punt downed in its own end zone scores for the punting team. 12 punt-play safeties in 2016 to 2026, 5 of them scored
by the punting team. Measured in `ep_review.py`.
Changes what posts say: rarely (EPA of that play, punter and returner credit).
Fix: add `"posteam_score", "posteam_score_post"` to `COLS` in `models.py`, then:

```diff
--- a/nfl/refresh.py
+++ b/nfl/refresh.py
@@ -62 +62 @@
-        elif r.safety == 1: end = -2
+        elif r.safety == 1: end = 2 if r.posteam_score_post - r.posteam_score == 2 else -2
--- a/nfl/models.py
+++ b/nfl/models.py
@@ -37 +37 @@
-        elif sf[k] == 1 and isinstance(dt[k], str): nxt = (dt[k], 2)
+        elif sf[k] == 1 and isinstance(dt[k], str): nxt = (pos[k] if g.posteam_score_post.values[k] - g.posteam_score.values[k] == 2 else dt[k], 2)
@@ -73 +73 @@
-        elif r.safety == 1: end = -2
+        elif r.safety == 1: end = 2 if r.posteam_score_post - r.posteam_score == 2 else -2
--- a/nfl/credit.py
+++ b/nfl/credit.py
@@ -114 +114,3 @@
-        if r.safety == 1: return -2.0 if r.posteam == team else 2.0
+        if r.safety == 1:
+            off_scored = r.get("posteam_score_post", np.nan) - r.get("posteam_score", np.nan) == 2
+            return (2.0 if off_scored else -2.0) * (1 if r.posteam == team else -1)
```

#### E3. Field-goal make curve turns up at long range

Code: `nfl/models.py:91-92`, `nfl/refresh.py:89`.

The quadratic logit flattens and rises past 79 yards and predicts 0.548 at 61 to 70 yards, where 1 of 9 was made in
2026, so a long miss costs the kicker too much. A linear logit is monotone and scores the same (Brier 0.1124 vs
0.1126, log loss 0.3620 vs 0.3616) and predicts 0.442 at 61 to 70 yards. Neither fits the long end, which has 10
attempts. Measured in `fg_review.py`.
Changes what posts say: yes, for kickers on 60-plus-yard tries.

```diff
--- a/nfl/models.py
+++ b/nfl/models.py
@@ -92 +92 @@
-fg_m = LogisticRegression().fit(np.c_[fg.kick_distance, fg.kick_distance**2], (fg.field_goal_result == "made").astype(int))
+fg_m = LogisticRegression().fit(np.c_[fg.kick_distance], (fg.field_goal_result == "made").astype(int))
```

with the matching one-column input in `models.py:95` and `refresh.py:89` (`np.c_[kd]`).

#### S5. Win percentage divides by 17 for every team

Code: `nfl/sim.py:103` (and `213`).

A canceled game (Buffalo at Cincinnati, 2022) leaves two teams with 16 games, and their percentage is understated.
No 2026 game is affected today.
Changes what posts say: only after a cancellation.
Fix: in `run`, `GP = np.bincount([IX[t] for t in pd.concat([g.home_team, g.away_team])], minlength=32)`; pass `GP` to
`seeds_for` and use `/ GP[i]` in place of `/ GAMES_PER` at lines 103 and 213.

### Cosmetic

| # | Code | What | Proposed fix | Changes a post |
|---|---|---|---|---|
| S4 | `nfl/sim.py:176-178`, `234-236` | The Fine Print line and win chance are read from simulated draws and move with the random seed (line changes across seeds in 60 of 79 games, score in 79 of 79). | Keep `m0 = (0 if neutral else hfa) + r0[h] - r0[a] + REST_PTS * rest` per game before adding shocks; publish `margin_med = m0` and `p_home = Φ(m0 / 13.30)` (13.30 = $\sqrt{13^2 + 2 \cdot 2^2}$). | yes: across seeds 1 to 5 the line changes in 60 of 79 games and win chance by up to 2.4 points |
| S6 | `nfl/sim.py:225` | Score prediction drops every simulated loser score under 3, so 7 to 0 or 10 to 2 can never be predicted. | `ok = (wpts > lpts) & (lpts >= 0) & (lpts != 1) & (wpts != 1)` | rarely |
| R4 | `nfl/recap.py:173` | Upset rank suffix "111ST", "112ND", "113RD". | use `ordn(upset_rank)` from R1 | late-season only |
| R5 | `nfl/recap.py:911-915` | Spread of exactly 0 makes the away team the favorite, so a home win in a pick'em prints "(upset)". No 2026 game closed at 0. | `su_ = "pick'em" if sp_ == 0 else ("upset" if SC[dog_] > SC[fav_] else "favorite won")` | no 2026 case |
| E4, C4 | `nfl/credit.py:98` | Extra-point rate 0.945; observed 0.955 to 0.959 each season since 2023. Kicker role is centered, so only the split between PATs and field goals moves. | `xp_rate=.957` or the trailing two-season rate | kicker EPA, slightly |
| C5 | `nfl/data/clutch_coef.json`; `site/src/content/methods/nfl-win-probability-clutch.md` | No code reads the file (b = 0.01879). The page says $b \approx 0.019$; today's fit is 0.0203. | delete the file; page: "about 0.02, refit each recap" | no |
| D1 | `nfl/validate.py:50-56` | The DTW gate rewards agreement with the result; a model that copied the score would pass best. The 2022 walk-forward would fail its 25% rule (25.9%). | gate on predictive value: season-to-date deserved margin must not lose to a constant on rest-of-season margin (`dtw_review.py` part 3) | no |
| W4, Q3 | `nfl/validate.py:37-56` | The FP-WP and DTW gates read saved JSON and recompute only with `--retrain`. | score the current season's decided games with the saved models every run | no |
| Q2 | `nfl/validate.py:62`, `nfl/refresh.py:99-104` | The weekly sweep runs `refresh.py`, which rewrites the tracked `nfl/data/game_table.pkl`. | `import refresh; refresh.score()` in place of the subprocess, as `nfl/review/qc_sweep.py` does | no |
| Q4 | `nfl/recap.py:1056` | `playwright` is imported even with `NO_RENDER=1`; the sweep fails on a machine without it. | move the import inside `shot()` | no |
| W2 | `nfl/wp_model.py:124-134` | The 2025 validation uses an EP model trained on 2022 to 2025 (leak); measured effect 0.0002 Brier. | refit EP without 2025 for that row | no |
| D2 | `site/src/content/methods/deserve-to-win.md` | NFL 2025 and 2026 tables sit under the "Validation (NHL ...)" heading. | move under an NFL heading | no |
| D3 | `nfl/dtw_model.py:70-71` | `xpts` in the facts file leaves out residual points, so it does not add to the final score. | rename to `xpts_possessions` or add $R$ | no |
| R6 | `site/src/content/methods/rarity-upsets-scorigami.md` | Page says "comeback" needs $\rho \le 0.10$; code shows the cell whenever the low point is 5 points under the pregame chance and it ranks among the four rarest; mean $\rho$ of 2026 comeback lines is 0.38. | fix the wording | no |
| E5 | `nfl/models.py:21`, `111-112` | Relative paths (runs only from `nfl/`); docstring names a `.parquet` it does not write. | `ROOT = pathlib.Path(__file__).parent` | no |
| E6 | `nfl/models.py:25` | Labels built in feed order, not game order (6 of 165,790 labels). | `refresh.chrono(pbp)` before labeling | no |
| E7 | `nfl/refresh.py:90-92` | Leverage index uses nflverse WP and nothing reads it. | drop or move to FP-WP | no |

## B. Validation summary

Out of sample throughout. "Best baseline" is the strongest public or market benchmark available; where we lose, the
row says so.

| # | Model | Test | House | Best baseline | Result |
|---|---|---|---|---|---|
| 22 | EP and EPA | 2026 snaps (28,186), next-score log loss / RMSE | 1.2587 / 4.417 (1.2547 / 4.413 after the Dec 9 retrain) | nflverse EP 1.2609 / 4.402 | split on 2026 (we win log loss, lose RMSE); nflverse won every walk-forward season 2020 to 2025 before the retrain, and four of six on log loss go to the house model after it; both far ahead of field position alone (1.4142 / 4.428) |
| 22 | FG make | 2026 attempts (814), Brier | 0.1126 | league rate 0.1274 | win; long end (60+ yards) badly calibrated |
| 23 | FP-WP | Brier by held-out season 2023 / 2024 / 2025 / 2026 | 0.1529 / 0.1387 / 0.1600 / 0.1579 | nflverse `vegas_wp` 0.1499 / 0.1364 / 0.1581 / 0.1552 | lose by 0.002 to 0.003 every season (inside the 0.005 gate); beat nflverse's no-market WP (0.1713 in 2026) and score-and-clock (0.1729) |
| 24 | Deserve to win | rest-of-season margin RMSE from season-to-date margins, 2,370 team cuts 2020 to 2026 | 7.06 | actual margin 6.97 | lose; adds a little in a blend (6.94); constant 8.00 |
| 25 | Player credit | split-half reliability, odd vs even weeks 2026 | QB 0.54, receivers 0.26 | QB nflverse EPA 0.57; receiver yards per target 0.38 | no truth to predict; credit is about as repeatable as yards for QBs and less for receivers; Player of the Game replicated 192 of 192 |
| 26 | Recap QC | 192 decided 2026 games | 190 pass (99.0%) | gate 98% | pass; both holds trace to E1 |
| 27 | Season sim, games | 1,547 games 2021 to 2026, Brier / log loss / picks | 0.2259 / 0.6429 / 62.7% | closing moneyline 0.2118 / 0.6111 / 66.8% | lose to the market every season and every block of weeks; beat home team (0.2489) and pre-PR 91 house (0.2325) |
| 27 | Season sim, margins | RMSE | 13.08 | closing spread 12.54 | lose |
| 27 | Season sim, totals | RMSE | 13.64 | closing total 13.10 | lose |
| 27 | Playoff odds | 640 team cuts 2021 to 2025, Brier | 0.1271 (0.1240 with S1 fix and shock sd 4; with the full tiebreak code shock sd 4 gains only 0.0010, interval includes a loss) | records only 0.1272 | tie overall; records only is better after Week 12 (0.1136 vs 0.1198) and Week 15 (0.0667 vs 0.0776) |
| 27 | Seeding | seeds replayed 2020 to 2025 | wrong in 4 of 6 seasons | full procedure (`nfl_tiebreak.py`) 84 of 84 | lose; fix ready |
| 28 | Rarity and scorigami | 1999 to 2020 scores vs FiveThirtyEight file | 0 differences | | pass; 1,095 unique final scores through 2025, 1,102 now, 7 scorigamis in 2026 |

## C. Improvements, ranked by measured gain per hour

Gains are measured in the scripts named. Hours are my estimates for code plus a validation rerun.

| Rank | Change | Hours | Measured gain | Script |
|---|---|---|---|---|
| 1 | S1 head-to-head fix (`sim.py:97`, one line) | 0.25 | playoff Brier 0.1271 to 0.1258, log loss 0.3867 to 0.3833; corrects today's published odds | `sim_review.py playoffs`, `stability` |
| 2 | Rating shock sd 2 to 4 (`sim.py:33`, one constant; with S1) | 0.25 | playoff Brier 0.1258 to 0.1240, log loss 0.3833 to 0.3755; #1 seed Brier 0.0383 to 0.0380 | `sim_review.py playoffs` |
| 3 | R1 ordinal suffix (`recap.py:889`) | 0.25 | 17 of 192 recap lines corrected | `rarity_review.py` |
| 4 | C1 punt WPA that adds up (`credit.py:140-141`) | 0.5 | 222 of 920 sign reversals to 0 | `credit_extra.py` |
| 5 | R2 scorigami as of the game date | 0.5 | 43 of 193 re-render differences to 0 | `rarity_review.py` |
| 6 | Q1 last-state QC test | 0.25 | closes a check that cannot fail; 0 false holds in 2026 | `qc_review.py` |
| 7 | EP candidate B (`models.py:55-56`), needs Eric's OK | 1 plus sweep | log loss 1.2590 to 1.2547; implausible-safety snaps 13 to 0; EPA correlation with nflverse 0.953 to 0.968; FP-WP neutral; one of the two QC holds clears in the refit | `ep_improve.py`, `wp_improve.py` |
| 8 | Quarterback-change flag in the sim (−1.63 points per backup start) | 3 | game log loss 0.6347 to 0.6317, Brier 0.2222 to 0.2208, margin RMSE 12.93 to 12.83 (2024 to 2026) | `sim_review.py games` |
| 9 | Port the full tiebreak procedure (S2) | 4 | seeds right in 6 of 6 replayed seasons instead of 2 of 6 | `sim_seeding.py`, `nfl_tiebreak.py` |
| 10 | Freeze $b$ to earlier games (C2) | 0.5 | 1 of 192 picks stable on re-render | `credit_review.py` |
| 11 | Linear FG make curve (E3) | 0.25 | Brier 0.1126 to 0.1124, log loss 0.3616 to 0.3620; removes the turn-up | `fg_review.py` |
| 12 | DTW blend of actual and deserved margin | 1 | RMSE 6.97 to 6.94 | `dtw_review.py` |

Tested and rejected: isotonic recalibration of FP-WP (worse in all four seasons; 2026 Brier 0.1583 vs 0.1579);
dropping the spread from FP-WP (2026 Brier 0.1694); blending the house line with the closing spread (best weight on
the spread is 1.0); a margin sd that rises with the total (log loss 0.611631 vs 0.611643); an opponent-adjusted EPA
rating in the sim (weight 0 chosen); removing the garbage-time weight from Player of the Game (changes 18 picks with
nothing to say the new picks are better); an absolute-only QC EPA rule (12 holds instead of 2 with no evidence the
extra 10 are errors).

Where we lose: the closing line beats the season simulation's game picks, margins and totals in every season tested;
nflverse's market-informed WP beats FP-WP by 0.002 to 0.003 Brier every season; nflverse EP beats house EP on RMSE in
2026 and on both measures in every earlier walk-forward season; and the actual margin forecasts a team's rest of
season better than its deserved margin.
