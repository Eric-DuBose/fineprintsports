# NHL model review: findings

Statistician review of NHL house models 1 to 11, December 9, 2026. Data: NHL play-by-play and standings in the repo,
2021-22 to December 8, 2026. The review itself changed no code; the fixes that followed are listed in the next section. Every number below comes from a script in
`nhl/review/`; run them all with

```
python nhl/review/validate_all.py          # about two hours single-threaded; outputs in /tmp/nhl-review/*.md
```

The model papers are `docs/whitepapers/nhl-*.md`.

## Status after fixes (Dec 9)

Fixed in the working tree on December 9 unless marked held. Numbers are after the fix, from the checks named.

- E1 fixed: `pregame.fit` uses `C=1e6`; production slope 1.96 to 6.65 (n = 358); today's home chances span 20% to 81% across all pairings (was 41% to 61%).
- E2 fixed: `xg.window` (three completed seasons plus the game's season to date) used by `xg.py`, `gamedata.py` and `live.py`; methods page updated.
- E3 fixed: blocked-shot zone flipped unless `teammate-blocked` (same rule as `labels_review.py` C).
- E4 fixed: recap tags 664 PP, 2 PS, 67 SH, 179 EN on 2026-27 (matches section A); tonight card counts 665 PP goals league-wide (664 plus one empty-net goal scored with the man advantage, which the NHL counts).
- E5 fixed: methods page shows the NHL replay calibration and split-half checks; NFL table under its own heading.
- E6 fixed: 66 wins per goal (75 to 69 from the boundary alone, 69 to 66 from the C1 retrain); recap and methods pages read 66.
- E7 fixed: `build.official_key` and `build.key_321`, shared by `scenarios.py`; `standings_review.py` 0 wrong days (was 4); scenarios back-test 344 of 344, rank agreement 9,600 of 9,600.
- E8 fixed: `gamedata.deserve` is exact (identical to `common.dtw_exact`).
- E9 fixed: live win probability v1 (`v1_eff`); `validate.py` per-season log loss equals `wp_review.py` v1_eff; tied home power play at minute 58 +3.1 points (was +8.1).
- E10 fixed: card stops if its team stats cannot be built; a failed win-chance fit prints a WARNING and the card reads "win chance unavailable" (no stand-in number); `gotn.py` warns.
- E11 fixed: recap start times use America/New_York.
- E12 fixed: goalie pool uses the game's season (from the game id); `pregame.SEASON` comes from the data.
- C1 fixed and retrained (2026-27 log loss 0.2248 against 0.2247). C2 fixed (`XG_REPORT.md` regenerated). C3, C4, C5, C6, C8, C9, C10 fixed. C11 fixed (methods text; `validate.py` DTW tests replaced). C12 fixed.
- C7 held: pregame ratings still use the production xG model (in sample for the current season).
- Held for Eric: LightGBM xG, averaging xG seeds, shift charts.

## Upgrades shipped 2026-12-09 (section C, items 6 and 7)

Eric approved the tested upgrades on condition that each beats the December 9 models on games they never saw.
Acceptance test: `python nhl/review/upgrade_review.py` (writes `/tmp/nhl-review/upgrade.md`; it calls the production
functions). Rule: a part ships only if it is better with a 95% interval that excludes zero on every game both versions
publish a number for.

- Pregame (model 2 v2.0): xG rating shrunk toward last season's share, shipped (C0 vs v1.1 -0.0027, -0.0047 to
  -0.0008). Train on all earlier games, shipped (-0.0035, -0.0058 to -0.0011 over 6,559 games; on mid-season games
  alone -0.0010, -0.0023 to +0.0002, the gain is in each season's first weeks). Points %, left out (-0.0013, -0.0024 to
  -0.0002 from mid-November, but +0.0103, +0.0032 to +0.0171 before it; +0.0008, -0.0007 to +0.0023 over all games).
  v2.0 against v1.1: -0.0038 (-0.0063 to -0.0012) on 5,615 games, -0.0282 (-0.0515 to -0.0053) on the 528 early games
  where v1.1 has a number.
- Live win probability v2: pregame prior with the start pinned to the pregame chance. -0.0113 (-0.0143 to -0.0080)
  against v1 over 412,998 held-out states, better in all six seasons; calibration slope 1.007. The recap computes the
  pregame chance from games before the recapped one (`pregame.chance_before`), the chart's puck-drop row equals it, and
  the facts file carries it (`pregame_win_chance_pct`). Nothing new is fetched: the recap builds it from the event files
  and `data/live/` games that `live.py fetch` already writes.
- E9 revisited: with team strength in the model, late power plays in tied games come out larger than v1 had them
  (+7.0 points at minute 58 against +3.1) and closer to the data split by minute (last two minutes: home power play won
  60.6%, even 53.9%, away power play 30.7%). The review's 4-point figure averaged minutes 50 to 59. Expect more late
  penalties to clear the 4-point "big moment" bar.
- Recap copy: the loser's peak win chance is taken from the first goal on (before it the chart carries only the
  pregame chance). Tonight card footer: "Win chance is our model: 5v5 FP-xG share this season, leaning on last
  season's early on, plus home ice."

## A. Errors

Severity: "wrong number published" means a number that has already gone out is wrong; "could publish wrong" means the
code can produce a wrong number under conditions that occur or will occur; "cosmetic" covers dead code, slow code and
text that misdescribes without changing a number. Ordered by severity, then by reach.

### Wrong number published

#### E1. Pregame win chances are squeezed toward 50%

Code: `nhl/game/pregame.py:67`.

`LogisticRegression(C=1.0)` puts the default L2 penalty on an unscaled rating gap (SD about 0.06), which shrinks the
slope from 6.58 to 1.86 on the latest refit (n = 343). Walk-forward over 5,646 games: log loss 0.6795 as shipped
against 0.6738 for a points-percentage logistic baseline, so the shipped model is worse than the baseline; calibration
slope 2.24. This season's shipped chances run from 42.5% to 63.7%. Measured in `pregame_review.py`.
Changes what posts say: yes (tonight card win chance and "Modeled winner" when the pick flips, Game of the Night
closeness, the under-35% upset rule in `RUNBOOK.md`).

```diff
--- a/nhl/game/pregame.py
+++ b/nhl/game/pregame.py
@@ -64,5 +64,5 @@ def fit(t, min_games=8):
         if h_ok(r, g.h, min_games) and h_ok(r, g.a, min_games):
             X.append([r[g.h][0] - r[g.a][0]]); y.append(g.hw)
-    lr = LogisticRegression(C=1.0).fit(np.array(X), y)
+    lr = LogisticRegression(C=1e6).fit(np.array(X), y)   # no shrinkage: the default penalty on an unscaled gap flattened the slope about 3.5 times
     return lr, len(y)
```
Effect: log loss 0.6684 (paired difference -0.0111, 95% interval -0.0143 to -0.0079), calibration slope 1.08, now
0.0054 better than the points-percentage baseline.

#### E2. The recap xG model ignores the documented training window

Code: `nhl/game/gamedata.py:86`, `nhl/game/live.py:117`.

The methods page and `xg.py:129` say three completed seasons plus the current season;
production fits on everything since 2021-22. On 2026-27 an all-prior-seasons window scores log loss 0.2271 against
0.2247 for the documented window (`xg_review.py`). Against the documented model, per team-game xG moves by 0.119 on
average (largest 0.753), the team with more xG flips in 22 of 495 games, home Deserve to Win moves 2.55 points on
average (largest 13.48) and the Deserve to Win verdict line changes in 88 of 495 games (`dtw_review.py`; for scale, two random seeds of
the documented model alone change it in 45 of 495, `dtw_seed_review.py`), and goalie league percentiles move 2.2 points on
average (largest 15) (`goalie_review.py`). Changes what posts say: yes (team xG, shot maps, Deserve to Win, GSAx and
percentiles, faceoff story).

```diff
--- a/nhl/game/gamedata.py
+++ b/nhl/game/gamedata.py
@@ -83,7 +83,9 @@
         import pickle
         model = pickle.load(open(cached, "rb"))
     else:
-        model = xg.fit(shots_all[shots_all.game_id != game_id])
+        seasons = sorted(shots_all.season.unique())   # documented window: last xg.WINDOW completed seasons + current to date
+        model = xg.fit(shots_all[shots_all.season.isin(seasons[-xg.WINDOW - 1:]) & (shots_all.game_id != game_id)])
     shots_all["xg"] = xg.predict(model, shots_all)  # season context (goalie percentiles); this game is scored out-of-sample below
--- a/nhl/game/live.py
+++ b/nhl/game/live.py
@@ -114,5 +114,6 @@ def publish(ids):
     sh = xg.features(xg.load())
     model_f = pathlib.Path(tempfile.gettempdir()) / "nhl_xg_live.pkl"
-    pickle.dump(xg.fit(sh[~sh.game_id.isin([int(i) for i in ids])]), open(model_f, "wb"))
+    seasons = sorted(sh.season.unique())   # same window as xg.py and the methods page
+    pickle.dump(xg.fit(sh[sh.season.isin(seasons[-xg.WINDOW - 1:]) & ~sh.game_id.isin([int(i) for i in ids])]), open(model_f, "wb"))
     env = {"NHL_XG_MODEL": str(model_f)}
```

#### E3. Offensive-zone time credits blocked shots to the wrong team

Code: `nhl/game/gamedata.py:277-282`.

For a blocked
shot the NHL writes `zoneCode` from the blocking team's view while the event owner is the shooting team (zone code
agrees with the owner's view on 5.7% of blocked shots, against 98% to 100% for every other event type;
`labels_review.py` section F). Blocked shots are 12.2% of the events that carry zone time. Fixing it moves a team's
share by 3.2 points on average (largest 13.0), changes which team is shown with more zone time in 18.2% of this season's
495 games, and raises the estimate's correlation with shot-attempt share from 0.59 to 0.77. Since 2023-24 the NHL also
logs `reason: teammate-blocked` blocks, which are in the shooter's view (99.8% carry zone O) and must not be flipped.
Changes what posts say: yes (zone-time row and call-out).

```diff
--- a/nhl/game/gamedata.py
+++ b/nhl/game/gamedata.py
@@ -277,6 +277,8 @@
         d = p.get("details", {}); z, own = d.get("zoneCode"), d.get("eventOwnerTeamId")
         if z is None or own is None: continue
+        if p["typeDescKey"] == "blocked-shot" and d.get("reason") != "teammate-blocked":
+            z = {"O": "D", "D": "O"}.get(z, z)   # NHL codes a block from the blocker's view; the owner is the shooter
         dt = (minute(q) - minute(p)) * 60
         if dt <= 0 or dt > 60: continue
```

#### E4. Extra-attacker goals and penalty shots are tagged as power play

Code: `nhl/game/gamedata.py:118-121` (recap goal list), `nhl/game/pregame.py:107-111` (tonight card PP% and PK%).

Both compare raw skater counts, so a trailing team that has
pulled its goalie (6 on 5) scores a "power-play goal", and a penalty shot (1 skater against 0) does too. This season
the recap rule tags 743 goals as power play and 79 of them are wrong (77 extra-attacker, 2 penalty shots); one more
even-strength tag becomes shorthanded under the corrected rule (a shorthanded team scoring with its goalie pulled; the
official call for that case is not in our data). The tonight card counts 743 power-play goals league-wide against 664 correct, 0 to 6 too many per team
(median 3), which inflates PP% and deflates the opponents' PK% (`labels_review.py` sections A and B). Changes what
posts say: yes.

```diff
--- a/nhl/game/gamedata.py
+++ b/nhl/game/gamedata.py
@@ -118,6 +118,9 @@
             own = int(sc[2]) if team == hid else int(sc[1]); opp = int(sc[1]) if team == hid else int(sc[2])
             en = (int(sc[0]) if team == hid else int(sc[3])) == 0
-            tag = " (EN)" if en else " (PP)" if own > opp else " (SH)" if own < opp else ""
+            own_g = int(sc[3]) if team == hid else int(sc[0])
+            own_eff = own - (own_g == 0)                 # a pulled goalie's extra attacker is even strength
+            ps = own == 1 and opp == 0                   # penalty shot
+            tag = " (EN)" if en else " (PS)" if ps else " (PP)" if own_eff > opp else " (SH)" if own_eff < opp else ""
             hs += team == hid; as_ += team == aid
--- a/nhl/game/pregame.py
+++ b/nhl/game/pregame.py
@@ -107,6 +107,9 @@ def team_stats():
         sk = lambda s, home: (int(s) // 10 % 10) if home else (int(s) // 100 % 10)
+        gk = lambda s, home: (int(s) % 10) if home else (int(s) // 1000 % 10)
+        eff = lambda s, home: sk(s, home) - (gk(s, home) == 0)     # extra attacker counts as even strength
+        pp = lambda s, home: eff(s, home) > eff(s, not home) and gk(s, not home) == 1 and not (sk(s, home) == 1 and sk(s, not home) == 0)
         for tm, opp, home in ((h, a, True), (a, h, False)):
             mine, theirs = gl[gl.team_id == tm], gl[gl.team_id == opp]
-            ppg = sum(sk(s, home) > sk(s, not home) for s in mine.situation)
-            ppga = sum(sk(s, not home) > sk(s, home) for s in theirs.situation)
+            ppg = sum(pp(s, home) for s in mine.situation)
+            ppga = sum(pp(s, not home) for s in theirs.situation)
```
The `pregame.py` version also leaves out empty-net goals scored with more skaters (`gk(s, not home) == 1`), as the
review's corrected count of 664 does and as the recap's EN-first rule does. The official power-play goal count
includes them; if the card should match NHL.com exactly, drop that condition (the number of such goals was not
measured).

#### E5. The Deserve to Win methods page shows NFL numbers under the NHL heading

Page: `site/src/content/methods/deserve-to-win.md:45-55`.

The table under "Validation (NHL, 2026-27 to Dec 6, 481 games)"
has a four-column header and seven-column rows; its game counts sum to 284 and 192, the NFL 2025 and 2026 counts quoted
below it. Fix: replace the table with the NHL replay checks in `docs/whitepapers/nhl-deserve-to-win.md` (PIT deciles,
split-half prediction, and the winner table for reference) and move the NFL table under an NFL heading. Changes what
posts say: no (methods page only).

#### E6. The faceoff value on the methods page counts shots from before the draw

Code: `nhl/game/validate.py:97`.

The
window `ts >= t0` includes shots logged in the same clock second as the draw; those are mostly the shot that caused the
stoppage. Excluding them, as `gamedata.py:260` already does, moves this season from 75 to 69 wins per goal
(`faceoff_review.py`). The methods page quotes "about 73". Changes what posts say: the methods figure and any copy
that quotes it.

```diff
--- a/nhl/game/validate.py
+++ b/nhl/game/validate.py
@@ -95,5 +95,5 @@
     ft = fg.t.values; nxt = np.r_[ft[1:], 1e9]
     for t0, t1, w, z in zip(ft, nxt, fg.team_id.values, fg.zone.values):
-        msk = (ts >= t0) & (ts <= min(t0 + 20, t1))
+        msk = (ts > t0) & (ts <= min(t0 + 20, t1))   # same-second shots are the stoppage shot before the draw; matches gamedata.py:260
         recs.append((z, x[msk & (tm == w)].sum(), x[msk & (tm != w)].sum()))
```

### Could publish wrong

#### E7. Standings ties skip the NHL's ROW and total-wins tiebreakers

Code: `build.py:90-91`, `build.py:98-99`, `scenarios.py:17-18`.

Teams level on points, games played and regulation wins keep file order. In the season replay
75 division-days had such ties, 13 differed on ROW, and 4 were in the wrong order (Oct 13 and 14, Ottawa ahead of
Boston; Oct 24, the Islanders ahead of Washington and Minnesota ahead of Utah), all before the daily graphic started
(`standings_review.py`). Head-to-head points and goal differential would still be missing after this fix. Changes what
posts say: only on a tied day.

```diff
--- a/build.py
+++ b/build.py
@@ -90,2 +90,2 @@
-        team.sort(key=lambda t: (-t["pts"], t["gp"], -t["rw"]))
-        alt = sorted(team, key=lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"]))
+        team.sort(key=lambda t: (-t["pts"], t["gp"], -t["rw"], -(t["rw"] + t["ot_w"]), -t["w"]))
+        alt = sorted(team, key=lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"], -(t["rw"] + t["ot_w"]), -t["w"]))
@@ -98,2 +98,2 @@
-    seed_playoffs(divs, "pts", lambda t: (-t["pts"], t["gp"], -t["rw"]), "in_off")
-    seed_playoffs(divs, "p321", lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"]), "in_321")
+    seed_playoffs(divs, "pts", lambda t: (-t["pts"], t["gp"], -t["rw"], -(t["rw"] + t["ot_w"]), -t["w"]), "in_off")
+    seed_playoffs(divs, "p321", lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"], -(t["rw"] + t["ot_w"]), -t["w"]), "in_321")
--- a/scenarios.py
+++ b/scenarios.py
@@ -17,2 +17,2 @@ def rank(teams, metric):
-    key = (lambda t: (-t["pts"], t["gp"], -t["rw"])) if metric == "pts" else \
-          (lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"]))
+    key = (lambda t: (-t["pts"], t["gp"], -t["rw"], -(t["rw"] + t["ot_w"]), -t["w"])) if metric == "pts" else \
+          (lambda t: (-t["p321"], t["gp"], -t["rw"], -t["pts"], -(t["rw"] + t["ot_w"]), -t["w"]))
```
`scenarios.run` (`scenarios.py:33-42`) updates `rw` and points for a simulated result but not `w` or `ot_w`, so it
needs two more lines. Its outcomes are regulation or "OT", with shootouts folded into "OT", so the ROW key there has
to assume an overtime win; on a night when the OT-or-shootout split decides a tie, the scenario set can still miss
the official order.

```diff
--- a/scenarios.py
+++ b/scenarios.py
@@ -36,2 +36,4 @@ def run(base, results):
         w["gp"] += 1; l["gp"] += 1; w["pts"] += 2
+        w["w"] += 1
+        if dec != "REG": w["ot_w"] += 1   # scenarios do not separate overtime from shootout wins
         if dec == "REG":
```
Also confirm with Eric that the 3-2-1 table should use the same extra tiebreakers.

#### E8. Deserve to Win and faceoff impact use a 10,000-replay simulation where an exact value is cheap

Code: `nhl/game/gamedata.py:169-173` (used again at `:268-269`).

Against the exact value: SD 0.378 points, largest 1.33,
verdict line different in 8 of 495 games (`dtw_review.py`); faceoff impact SD 0.51, largest 1.74, headline category
different in 52 of 495 games (`faceoff_review.py`). With a fixed seed every game shares the same random numbers, which
fits the small common offset seen (-0.106 points). Changes what posts say: occasionally (verdict and faceoff
category).

```diff
--- a/nhl/game/gamedata.py
+++ b/nhl/game/gamedata.py
@@ -168,6 +168,13 @@
     # deserve to win: replay unblocked non-empty-net shots
-    def replay(sh_h, sh_a, n=10000):
-        rng = np.random.default_rng(7)
-        ph = np.array([s[3] for s in sh_h if s[4] != "EN"]); pa = np.array([s[3] for s in sh_a if s[4] != "EN"])
-        gh = (rng.random((n, len(ph))) < ph).sum(1); ga = (rng.random((n, len(pa))) < pa).sum(1)
-        return float(((gh > ga).sum() + (gh == ga).sum() * ot_home) / n)
+    def _pmf(p):   # Poisson-binomial pmf by convolution
+        f = np.array([1.0])
+        for q in p: f = np.convolve(f, [1 - q, q])
+        return f
+    def replay(sh_h, sh_a):   # exact: P(home goals > away goals) + ot_home * P(equal)
+        fh = _pmf([s[3] for s in sh_h if s[4] != "EN"]); fa = _pmf([s[3] for s in sh_a if s[4] != "EN"])
+        j = np.outer(fh, fa); i, k = np.indices(j.shape)
+        return float(j[i > k].sum() + ot_home * j[i == k].sum())
     dtw_home = replay(SH, SA)
```
If the recap charts need simulated replays, draw them separately; the published percentage should be the exact one.

#### E9. Live win probability treats a pulled goalie as a power play

Code: `nhl/game/gamedata.py:52-56` (training) and `:30-32` (features).

The skater edge is raw skaters, so 6 on 5 with an empty net is fitted as a power play, and the
$1/\sqrt{r}$ scaling makes a late power play in a tied game worth about twice what a model with the two separated
finds (+8.1 against +3.1 points at minute 58; empirical tied minutes 50 to 59: home power play wins 0.571, even 0.529).
The term adds nothing to accuracy overall (log loss 0.4934 with or without it, `wp_review.py`), so the risk is in
swings that clear the 4-point "big moment" bar. Changes what posts say: the size of late power-play swings.

Fix (code, needs a retrain and a rerun of `wp_review.py` before merging):
```python
# gamedata.py fit_wp, replacing the line that defines sk:
a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
sk = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)        # effective skater edge
X = _wp_X((reg.hg - reg.ag).values, rem.values, sk.values, (h_g == 0).values, (a_g == 0).values)

# _wp_X: add the two pulled-goalie indicators
def _wp_X(diff, rem, sk, en_h=0, en_a=0):
    r = np.sqrt(rem + 0.01)
    return np.column_stack([diff / r, sk / r * 0.1, diff, rem, sk, np.broadcast_to(en_h, np.shape(diff)), np.broadcast_to(en_a, np.shape(diff))])
```
with `sk_edge` (`gamedata.py:104-106`) returning the effective edge and the goalie flags, and `wp_home` passing them
through. This is the `v1_eff` variant measured in `wp_review.py`.

#### E10. A missing pregame model fails silently

Code: `tonight.py:51-59`, `gotn.py:86`.

Any exception (for example a fresh
checkout without the git-ignored `nhl/game/data/xg_model.pkl`) is printed and swallowed; the card then has no win
chances and Game of the Night gives every game a closeness of 5 of 10, which can change the pick. The card's
`modeled()` would then fail on a missing chance. Changes what posts say: the pick, on close nights.

```diff
--- a/tonight.py
+++ b/tonight.py
@@ -57,3 +57,3 @@
-except Exception as e:  # keep the card renderable if the data is missing
-    print("model unavailable:", e); MODEL = {}
+except Exception as e:  # the card and Game of the Night both depend on these chances: stop rather than publish without them
+    raise SystemExit(f"pregame model unavailable ({e}); run nhl/game/xg.py to rebuild data/xg_model.pkl")
```

#### E11. Recap start times assume Eastern Standard Time all year

Code: `nhl/game/recap.py:40`.

`- timedelta(hours=5)` is
right until daylight saving time starts on March 14, 2027; from then every start time on the recap reads an hour
early, and the dateline can show the wrong day for starts after 11 p.m. Eastern. Changes what posts say: from March 14.

```diff
--- a/nhl/game/recap.py
+++ b/nhl/game/recap.py
@@ -39,2 +39,3 @@
 import datetime as _dt, brand  # noqa: E402
-_start = _dt.datetime.fromisoformat(F["start_utc"].replace("Z", "+00:00")) - _dt.timedelta(hours=5)
+from zoneinfo import ZoneInfo  # noqa: E402
+_start = _dt.datetime.fromisoformat(F["start_utc"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York"))
```

#### E12. The goalie percentile pool is hard-coded to 2026-27

Code: `nhl/game/gamedata.py:189`.

Next October the league and
own-season percentiles will silently rank tonight's goalie against last season's starts. Changes what posts say:
from the first game of 2027-28.

```diff
--- a/nhl/game/gamedata.py
+++ b/nhl/game/gamedata.py
@@ -189 +189 @@
-    season = shots_all[(shots_all.season == 20262027) & (~shots_all.empty_net) & shots_all.goalie_id.notna()]
+    season = shots_all[(shots_all.season == shots_all.loc[shots_all.game_id == game_id, "season"].iloc[0]) & (~shots_all.empty_net) & shots_all.goalie_id.notna()]
```

### Cosmetic

| # | Issue | Where | Fix | Changes posts |
|---|---|---|---|---|
| C1 | Rush flag reads the previous event's zone from that event owner's view: 43,110 of 54,043 coded rushes follow an event in the shooter's offensive zone, 4,712 real rushes missed. Fixing it does not change accuracy (log loss +0.00002, interval -0.00011 to +0.00015). | `nhl/game/xg.py:109` | flip O and D when `prev_team_id != team_id`, and for the previous blocked shot apply the E3 rule; then retrain | no |
| C2 | `XG_REPORT.md` by-state table counts extra-attacker shots as power play. | `nhl/game/xg.py:172-173` | use the effective skater count from E4 | no |
| C3 | The live win probability is fit on all games including the one being recapped. One game in about 7,000. | `nhl/game/gamedata.py:90` | pass `ev_all[ev_all.game_id != game_id]` | no |
| C4 | Dead code: `_states`, unused `ot` in `fit_wp`; the `len(by) < len(OUTCOMES)` test in scenarios can never be true. | `gamedata.py:18-27`, `:59`; `scenarios.py:77` | delete | no |
| C5 | A goalie's own-season percentile counts tonight's start in its own denominator, so a season-best start shows below 100. | `nhl/game/gamedata.py:206` | compute over `mine` without tonight's `game_id` | the "own" percentile |
| C6 | Goalie appearances under 15 shots (30 this season) are ranked against the 15+ distribution. | `nhl/game/gamedata.py:191-195` | show no league percentile under 15 shots | the percentile on those nights |
| C7 | Pregame ratings use the production xG model, which has seen the current season's shots. | `nhl/game/pregame.py:25-26` | accept, or score each night with a model fit before it | no |
| C8 | `pregame.fit` recomputes every team's ratings for every training game (quadratic time). | `nhl/game/pregame.py:62-66` | one pass with running sums | no |
| C9 | Game of the Night league ranks break points-percentage ties by dictionary order. | `gotn.py:101` | tie-break by points, then games played | rarely, the Marquee part |
| C10 | Exact Game Score ties (1 of 15 target games, for first star) go to whoever comes first in the box score, home team first. | `nhl/game/gamedata.py:240` | add a written tie-break | the star order on a tie |
| C11 | Methods text: Game Score says the dropped attempt term "is usually under 0.3" (no data supports it; the team-level bound has a median of 0.55); Deserve to Win quotes $\pi_{OT} = 0.524$ (now 0.528, recomputed each run); `VALIDATION.md` and the methods page quote Deserve to Win AUC 0.70 against the winner, the best of six seasons (others 0.60 to 0.66), and that test is the wrong one for this measure. | `site/src/content/methods/nhl-game-score.md`, `deserve-to-win.md:26`, `nhl/game/validate.py` DTW section | edit text; replace the test with the replay-calibration and split-half checks | no |
| C12 | The xG methods page says production adds the current season to a three-season window (it does not, E2) and describes the rush flag as "an event outside the offensive zone" (it is not, C1). | `site/src/content/methods/nhl-expected-goals.md` | update after E2 and C1 | no |

## B. Validation summary

Headline out-of-sample metric for each model against its best simple baseline. Lower is better for log loss and
Brier.

| # | Model | Test | Model | Best baseline | Verdict |
|---|---|---|---|---|---|
| 1 | FP-xG | 2026-27 shots, trained on the 3 prior seasons: AUC / log loss | 0.7876 / 0.2247 | distance-angle logistic 0.6875 / 0.2537 | beats baseline; calibrated overall (xG over goals 1.009); runs high on tips (goals over xG 0.82), wraparounds (0.69), shots within 10 feet (0.91) |
| 2 | Pregame win chance | walk-forward 2021-22 to date, 5,646 games: log loss | 0.6795 | points-% logistic 0.6738 | does not beat the baseline as shipped; 0.6684 with E1 fixed; 0.6625 with improvements |
| 3 | Live win probability | leave one season out, 422,590 game-minutes: log loss | 0.4934 | score and time only 0.4935 | equal to the score-and-time baseline (the skater term adds nothing); calibration slope 1.013 |
| 4 | Deserve to Win | replay calibration, 7,055 games: SD of standardized goal difference; split-half r with other half's points % | 1.009; 0.678 | 1.000 ideal; points % 0.588 (xG share 0.678) | spread is right; equal to xG share, ahead of points % on odd and even games (difference +0.089, interval -0.002 to +0.184) |
| 5 | Goalie GSAx | 2026-27 starts: SD of GSAx against chance alone; split-half r of GSAx per shot | 1.493 against 1.563; 0.187 | save % split-half 0.223 | a single start is indistinguishable from chance; weakly repeatable over a season |
| 6 | Game Score and stars | reconciliation with the box score, 15 games | 0 goal and 0 assist mismatches | none (published weights) | arithmetic right; weights not testable with our data |
| 7 | Faceoff value | wins per goal by season, 2021-22 to 2026-27 | 54 to 75 (this season 75, interval 64 to 91; 69 without pre-draw shots) | none | the methods figure (73) sits near the top of the six-season range |
| 8 | Offensive-zone time | correlation with shot-attempt share, 495 games | 0.59 as shipped, 0.77 with E3 | none (no ground truth) | wrong team credited on blocked shots |
| 9 | 3-2-1 standings | replay against official finals and the NHL standings API | `history.py` prints "Validated"; 495 of 495 finals; 320 of 320 division ranks and playoff flags on 10 API snapshots | official table | correct; ROW tiebreak missing (E7) |
| 10 | Tonight scenarios | next-morning outcomes inside the predicted set, 23 nights | 344 of 344; `scenarios.rank` agrees with `build` on 9,600 of 9,600 | official result | correct |
| 11 | Game of the Night | reproduce logged scores, Nov 25 to Dec 7 | 13 of 13 nights exact; 166 scores within bounds | none (editorial) | reproducible; closeness rides on the pregame model (E1, E10) |

## C. Improvements, ranked by measured gain per hour

| Rank | Change | Model | Measured gain | Interval | Work |
|---|---|---|---|---|---|
| 1 | Remove the L2 penalty (E1) | pregame | log loss -0.0111 | -0.0143 to -0.0079 | 5 minutes |
| 2 | Flip blocked-shot zones (E3) | zone time | correlation with attempt share 0.59 to 0.77; leader corrected in 18.2% of games | | 15 minutes |
| 3 | Strength tags (E4) | recap, tonight card | 79 wrong power-play tags removed this season (of 743); tonight-card league total 743 to 664 | | 30 minutes |
| 4 | Documented xG window (E2) | xG and everything downstream | log loss 0.2271 to 0.2247 on 2026-27 (five-season window as the proxy) | | under an hour |
| 5 | Exact Deserve to Win and faceoff impact (E8) | 4, 7 | simulation error SD 0.38 and 0.51 points removed | | an hour |
| 6 | Pregame prior in live win probability | 3 | log loss 0.4934 to 0.4829 (largest live-model gain) | lower in each of the 6 held-out seasons (by 0.0058 to 0.0138) | half a day (needs the pregame number at recap time); shipped 2026-12-09 |
| 7 | Pregame: train on all earlier games, shrink xG share toward last season, add points % | 2 | further -0.0016, -0.0022 and -0.0012 (0.6684 to 0.6634) | first two clear of zero | about two hours together; first two shipped 2026-12-09, points % left out (see status) |
| 8 | LightGBM for FP-xG | 1 | log loss -0.00029 | -0.00046 to -0.00011 | about two hours plus a dependency |
| 9 | Exclude same-second shots from faceoff value (E6) | 7 | estimate 75 to 69 wins per goal this season | | 5 minutes |
| 10 | ROW and wins tiebreak (E7) | 9, 10 | 4 tie orders corrected in the replay | | 30 minutes |

Tested and not worth doing now: rush-flag fix for accuracy (+0.00002 log loss), dropping score state from xG
(+0.00010, slightly worse), power-play time remaining in live win probability (-0.0001), the effective-skater variant
of live win probability for accuracy (no change; do it for E9's swing sizes), rebound-aware replay (0.45 points mean
absolute change, near the simulation noise), starting-goalie edge in pregame (-0.0009, interval crosses zero), and a
shooter finishing adjustment in xG (-0.0002 to -0.0003, but it changes what xG means).

Not tested: NHL shift charts for Game Score's on-ice terms (removes both substitutions; about a day), averaging
several xG seeds (seed alone moves the Deserve to Win verdict in 45 of 495 games), rest and travel in pregame.
