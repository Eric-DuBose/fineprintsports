# NBA model review: findings

Review of registry models 12 to 21, December 9, 2026, by the Statistician. Data: every 2026-27 final through December 8
(342 games) from `nba/data/`, and nine prior regular seasons (2016-17 to 2025-26, about 10,700 games, plus 2025-26
play-by-play and player box scores) from the sportsdataverse-data GitHub releases, which republish ESPN's public box
scores and play-by-play. Every number below comes from a script in `nba/review/`; `python nba/review/validate_all.py`
reruns all of them (after `python -I nba/review/fetch_history.py`). No repo file was edited.

## Status after fixes (Dec 9)
Error corrections went into the code on December 9; method changes wait for Eric. Checks rerun on the fixed code:
`audit_checks.py`, `ordering_fix_test.py`, `ingame_check.py`, `ingame_tables.py`, `ingame_prescale.py`,
`injury_card_dec8.py`, `gotn_rarity_check.py`, `box_checks.py`. Line numbers below refer to the code before the fixes.

1. Glass chip: fixed. Names the team the rebounding factor favored ("Worth 4.7 points to the Hawks"); false lines 183 of 342 to 0.
2. Fine Print Margin chip sign: fixed. Prints the leader's margin with a plus sign; Celtics-Hawks "-9.9" now "+9.9 / Hawks"; 132 to 0.
3. Injuries: fixed. Card mentions injuries only when a player was priced; `parse_injuries` reads id, uid or player link; name matching and suspensions shipped with the upgrades (below).
4. Play-by-play scores: fixed. Rebuilt in `models.plays()`; finals off 13 to 1, backwards games 54 to 0; 401910021 held (recap exits with code 3, `live.py` records it as held).
5. One shared rating: shipped with the upgrades (below).
6. Probit sd 11.3 to 11.5: shipped (11.5, part of the shared rating).
7. Chart start: fixed. Gap to the header chance 2.06 mean (4.46 max) to 0; in-game Brier 0.1489 to 0.1476 (2025-26), 0.1607 to 0.1597 (this season, with item 4).
8. Back-to-back 2.5: shipped (part of the shared rating).
9. Card back-to-backs: fixed. Read from the previous day's finals in `games.csv`; 92 of 92 found (from 2 of 48 game days covered).
10. `W_SHOT` 0: shipped (the shared rating uses the real margin; `W_SHOT` removed).
11. Facts file: fixed. `fpm` replaced by `fine_print_margin: {team, points}`, the chip's number.
12. Rarity cache: fixed. Rebuilds when `SIGMA`, `SIGMA_LIVE`, `TAU_EXP`, `POSS_VAL` or the play-by-play cleaning version change.
13. Methods pages: fixed. Possession value 0.55; recap chance (power, sd 13.3) and card chance (`predict.py`, sd 13.5) described separately.
14. Smaller items: low-point chip now gives the quarter ("Down 2, Q1 11:41") and says "Up" or "Tied" when the winner led (3 games said "Down"); `win_probs` removed; card refreshes `xmargin.csv` before fitting; skipped games are logged. In-sample calibration on the Methods page is now labeled; `WINS_PER_POINT` and `HCA_PRIOR` unchanged.
15. Opening night: fixed for NaN and KeyError (last season's pace 102.5 and offense 112.8, teams without games at the league average, "opening night" note on the recap). Home-court ridge prior held for Eric.

## Upgrades applied (Dec 9, approved by Eric)
Eric approved the tested upgrades on the condition that each beat today's model on games it never saw. Rule used: on the
held-out seasons (2022-23 to 2025-26, walk-forward, 4,923 games) the new version is no worse and the 95% paired
bootstrap interval of the difference excludes a loss; this season (290 games from Oct 27) is reported alongside. Script:
`nba/review/upgrades_check.py` (also checks that production gives one number per game and day).

| Upgrade | Held-out result | This season | Decision |
|---|---|---|---|
| 1. One shared rating (`models.rating`: fading prior, real margin, home edge half fixed at 2.5 per 100, back-to-back 2.5, sd 11.5 refitted on 2017-18, 2018-19, 2021-22) for recap, card and sim | Brier 0.2136 vs recap 0.2174 (-0.0038, -0.0052 to -0.0024) and card 0.2166 (-0.0030, -0.0041 to -0.0019); log loss -0.0090 and -0.0073, intervals below zero; better in all four seasons | 0.2190 vs 0.2203 and 0.2211, intervals include zero; from Nov 10 behind (0.2288 vs 0.2242) | shipped |
| 1b. Season sim on the shared rating, game noise matched so each game's chance is Phi(margin / 11.5) | rest-of-season wins MAE 4.979 vs 5.115 (-0.136, -0.225 to -0.048); 10-90 coverage 85.6% (79.0% before) | wins MAE 1.37 vs 1.34 | shipped with 1 |
| 2. Injuries matched by team and name, suspensions out, INJ_K 0.22 (box-score absences as the report) | Brier 0.2136 to 0.2105 (-0.0031, -0.0050 to -0.0011); log loss -0.0073 (-0.0116 to -0.0027); fitted K 0.211 (se 0.017) | +0.0010 (-0.0058 to 0.0075) | shipped |
| 3. Season sim without recency decay | MAE 4.923 vs 4.979 (-0.058, -0.130 to +0.015); per game Brier +0.0004 (-0.0006 to +0.0013) | | dropped: interval does not exclude a loss, and it would split the sim from the shared rating |

Knock-on effects, all measured: in-game Brier (model 16, curve now starts at the shared chance via 16/11.5) 0.1476 to
0.1458 on 2025-26 and 0.1597 to 0.1552 this season; rarity cache key and data version bumped (v3), every game now uses
the recap's own pregame margin; the Dec 8 card would have read Spurs 63.8% and Celtics 57.2% (published 57.0% and
53.3%), and its Game of the Night would have been Celtics-Hawks rather than Spurs-Grizzlies. Not done: the xFG shooter
adjustment (keeps xFG a pure shot-quality measure). Open: the sim's 10-90 range is now a little wide (drift 0 gives
81.7% on the day 42 and 70 cuts); the docs registry `docs/whitepapers/README.md` was outside this change's file scope.

Not changed and flagged: three story decks quote low points from the old curve (Raptors-Hornets 41%, now 43%; Timberwolves 12%, now 13%; Nets 37%, now 36%). In 32 games the glass chip's named team has the better rate but fewer raw boards than the count beside it.

Severity: **published** = a wrong or misleading number or sentence has already gone out; **could publish** = the code can
put a wrong number in a post; **cosmetic** = wrong in a report, a comment or dead code, or a small inconsistency.
"Changes posts" says whether the fix changes what a post says.

## (a) Errors

### 1. Recap chip says the winner "won the glass" whether or not it did (published)
`nba/recap.py:337`. The chip text is always `f"{NICK[WIN]} won the glass, worth {sg(ff['orbr'])} points"`. The winner had
the same or fewer offensive rebounds in 183 of 342 games. Four of the eight recaps rendered so far carry the false line:
Pacers-Heat and Raptors-Hornets (Dec 7), Celtics-Hawks ("7-14 ... Celtics won the glass, worth -4.7 points") and
Spurs-Grizzlies (Dec 8). Source: `audit_checks.py` (`recap_glass_chip_false`). Changes posts: yes.

```diff
-         (f"{int(tw.loc[WIN,'orb'])}–{int(tw.loc[LOSE,'orb'])}", "OFFENSIVE REBOUNDS", f"{NICK[WIN]} won the glass, worth {sg(ff['orbr'])} points"),
+         (f"{int(tw.loc[WIN,'orb'])}–{int(tw.loc[LOSE,'orb'])}", "OFFENSIVE REBOUNDS",
+          f"{NICK[WIN if ff['orbr'] >= 0 else LOSE]} gained {abs(ff['orbr']):.1f} points on the offensive glass"),
```

### 2. Fine Print Margin chip prints the winner's sign next to the leader's name (published)
`nba/recap.py:339`. The number is the winner's expected margin (negative when the loser had the better shots) but the
caption names the team that led. Celtics-Hawks shows "-9.9 / Hawks", which reads as Hawks minus 9.9 when the Hawks were
plus 9.9. 132 of 342 games; three rendered recaps (Pacers-Heat, Raptors-Hornets, Celtics-Hawks). `audit_checks.py`.
Changes posts: yes (sign only).

```diff
-         (f"{'+' if fpm_w >= 0 else '−'}{abs(fpm_w):.1f}", "FINE PRINT MARGIN", f"{NICK[fpm_lead]}, from the shots both teams took")]
+         (f"+{abs(fpm_w):.1f}", "FINE PRINT MARGIN", f"{NICK[fpm_lead]}, from the shots both teams took")]
```

### 3. The injury adjustment never fires: the injury report has no player ids (published footer, could publish)
`nba/predict.py:144` looks players up by ESPN athlete id, but all 93 entries in `nba/data/injuries_2026-12-08.json`
have `id: ""` (`parse_injuries`, `nba/predict.py:118`, reads an id field the feed does not fill). Every team's injury
cost was 0 while the Dec 8 card footer (`nba/tonight.py:497`) said "players out cost their team points". Matched by name,
53 of 93 entries find a player; Memphis would have lost 3.7 points (Cameron Boozer out, two day-to-day) and the card's
Spurs chance would have been 67% instead of the published 57% (`injury_card_dec8.py`). A suspended player counts as
playing (`nba/predict.py:143`, share 0 for "Suspension"). Changes posts: yes.

```diff
 def injury_cost(team, inj, vals):
     """(points off the team's margin, [(name, status, points)]) for the team's reported players."""
     rows = []
+    by_name = {(t, n): pid for pid, n, t in zip(vals.index, vals.name, vals.team)}
     for i in inj:
         if i["team"] != team:
             continue
         st = i["status"].lower()
-        share = 1.0 if "out" in st else 0.5 if ("question" in st or "doubt" in st or "day" in st) else 0.0
-        v = vals.loc[i["id"]] if i["id"] in vals.index else None
+        share = 1.0 if ("out" in st or "suspen" in st) else 0.5 if ("question" in st or "doubt" in st or "day" in st) else 0.0
+        pid = i["id"] if i["id"] in vals.index else by_name.get((team, i["name"]))
+        v = vals.loc[pid] if pid else None
```
and in `nba/tonight.py:497` print the injury sentence only when at least one player was priced.

### 4. Play-by-play scores disagree with the official final in 13 games and run backwards in 54 (could publish)
Some rows of `plays.csv.gz` carry a wrong score (on free-throw rows the home score often repeats an earlier value). In 13
of 342 games the last play-by-play score differs from the final (for example 401909869, Cavaliers 127-125: the play-by-play
ends 124-125 and the house win probability ends at 0% for the winner); in 54 games the running score goes down at least
once, which creates false swings of 70 to 80 points credited to free-throw shooters (401909977). In-game WP, WPA, the
winner's low point, swings, runs, comeback and rarity all read these columns. None of the 13 games got a recap. Rebuilding
the running score from the scoring plays matches the final in 341 of 342 games and removes every backwards step
(`ordering_fix_test.py`). Re-ordering rows inside one clock reading does not help. Fix in `nba/models.py:92-98`
(`plays()`), so every reader gets clean scores, and hold a recap when the rebuilt final does not match:

```diff
 def plays():
     global _PL
     if _PL is None:
         _PL = pd.read_csv(DATA / "plays.csv.gz", dtype={"game_id": str, "p1": str, "p2": str})
         for c in ("p1", "p2"):
             _PL[c] = _PL[c].str.replace(r"\.0$", "", regex=True)
+        g = GAMES.set_index("game_id")
+        v = pd.to_numeric(_PL.value, errors="coerce").fillna(0) * _PL.scoring.astype(str).eq("True")
+        home = _PL.team.values == _PL.game_id.map(g.home).values
+        away = _PL.team.values == _PL.game_id.map(g.away).values
+        _PL["home_score"] = (v * home).groupby(_PL.game_id).cumsum().astype(int)
+        _PL["away_score"] = (v * away).groupby(_PL.game_id).cumsum().astype(int)
     return _PL
```
plus a check in `recap.py` that `P.home_score.iloc[-1] == HS and P.away_score.iloc[-1] == AS`, else exit before
rendering (game 401910021 still fails and must be held). Changes posts: only for affected games.

### 5. The recap and the tonight card give different pregame chances for the same game (published)
The recap uses `models.power` + `pregame_wp` with no back-to-back term and sd 13.3 (`nba/recap.py:36-37`); the card uses
`predict.ratings` (70/30 shot-quality target) + back-to-backs and sd 13.5 (`nba/tonight.py:321-329`); standings PROJ uses
`season_sim.ratings` (preseason prior). Walk-forward on 290 games this season, recap and card differ by 3.4 points on
average, by 5 or more in 24.5% of games, and name different favorites in 20 games (`ratings_compare.py`). On Dec 8 the
card said Spurs 57% and Celtics 53%; the recaps said Spurs 52.3% and Celtics 54.9%. Fix: one shared rating (section c).
Changes posts: yes.

### 6. Win chances are too close to 50%: the probit sd is set to the residual sd (could publish; published)
`nba/models.py:87` (13.3), `nba/predict.py:27` and `nba/season_sim.py:256` (13.5). The comment calls sigma "the sd of
final margin around the rating forecast", but the forecast margins are shrunk by the ridge (real margins move 1.15 to
1.19 points per forecast point, `hist_tune.py`), so the scale that fits the probabilities is smaller: 11.3 for both the
recap and sim settings, fitted on 2017-18, 2018-19 and 2021-22 and tested on 2022-23 to 2025-26. As published, games
the sim system called 26% were won 16% of the time on the held-out seasons (`hist_tune.py`, calibration table).
Changes posts: yes (chances move away from 50%).

### 7. The swing chart does not start at the pregame chance printed above it (published)
`nba/models.py:221-227`. The in-game curve starts at $\Phi(\mu_0/16)$ while the headline uses $\Phi(\mu_0/13.3)$; they
differ by 2.1 points on average and up to 4.5 (`ingame_check.py`, `wpa_bookkeeping_2027`). Scaling the pregame margin by
16/13.3 inside `ingame` makes them equal and also improves in-game accuracy (Brier 0.1489 to 0.1476 on 2025-26, 0.1607 to
0.1600 this season; `ingame_prescale.py`):
```diff
-    mu = p.margin.values + p.ftx.values + p.poss.values * pv + pre_margin * tau
+    mu = p.margin.values + p.ftx.values + p.poss.values * pv + pre_margin * (SIGMA_LIVE / SIGMA) * tau
@@
-    p["dwp"] = np.diff(np.r_[0.5 * (1 + math.erf(pre_margin / (SIGMA_LIVE * math.sqrt(2)))), hw])
+    p["dwp"] = np.diff(np.r_[0.5 * (1 + math.erf(pre_margin / (SIGMA * math.sqrt(2)))), hw])
```
Changes posts: yes (small changes to curves, WPA and low points).

### 8. Back-to-back penalty is about half the measured effect (could publish)
`nba/predict.py:29`, `nba/models.py:161`, `nba/season_sim.py:257` use 1.5 points. On 6,770 held-out games the
forecast residual is -2.77 points (se 0.47) for a home team on the second night and +2.68 (se 0.43) when the away team
is (`hist_ratings.py`, `b2b_effect_points`). Use 2.5. Changes posts: yes.

### 9. The tonight card misses most back-to-backs (could publish)
`nba/tonight.py:317-320` reads back-to-backs only from `nba/data/games_<yesterday>.csv`; that file exists for 2 of the
season's 48 game days, while 92 of 342 games had a team on the second night (`audit_checks.py`). When the file is
missing the card silently assumes no back-to-back. Use the finals already loaded:
```diff
-    gl = ROOT / "data" / f"games_{last}.csv"
-    if gl.exists():
-        played = {t for g in csv.DictReader(open(gl)) for t in (g["away"], g["home"])}
+    from teams import abbr
+    y = M.GAMES[M.GAMES.date_et == last.isoformat()]
+    played = {abbr(t) for t in set(y.home) | set(y.away)}
```
Changes posts: yes, on back-to-back nights.

### 10. The 30% shot-quality share in the rating target is not supported out of sample (could publish)
`nba/predict.py:26` (`W_SHOT = 0.30`), also used by `season_sim.ratings`. The docstring's "cut error about 1%" came from
this season with `xmargin.csv`, whose values were priced with shot tables that include later games (mean 0.58 points
from the as-of value, max 4.65; `xfg_check.py`). With as-of tables, on all of 2025-26 (1,128 games) the 30% share made
margin forecasts worse: RMSE 14.68 to 14.79, paired difference +3.1 squared points (95% interval 1.0 to 5.3). This
season it is a wash (14.11 to 14.03, interval includes zero). Set `W_SHOT = 0`. Changes posts: slightly.

### 11. The facts file hands the writer a different "Fine Print Margin" (could publish)
`nba/recap.py:468` writes `"fpm": FPM`, which is `models.fine_print_margin` (threes at the league rate, free throws at
the shooter's rate), while the graphic's Fine Print Margin chip is expected points from every shot (`expected_points`).
The two differ by 7.8 points per game on average and up to 27.6 (`audit_checks.py`). A story written from the facts
could print the wrong number. Replace with `"fine_print_margin": {"team": fpm_lead, "points": round(abs(xm), 1)}` and
drop `fpm`. Changes posts: possibly.

### 12. Rarity cache never refreshes (could publish)
`nba/models.py:425-428` returns `nba/raw/swings.csv` whenever it covers every game id, so a change to the WP model, a
corrected play-by-play file or fix 4 or 7 leaves old swing values in the "How rare" table. Store the constants
(`SIGMA`, `SIGMA_LIVE`, `TAU_EXP`, `POSS_VAL`) in a column and rebuild when they differ. Changes posts: after fixes 4 and 7.

### 13. Public Methods pages describe the wrong model (published, cosmetic)
`site/src/content/methods/nba-in-game.md:21,28` gives the possession value as 1.1 points; the code uses 0.55
(`nba/models.py:172`). `nba-ratings.md:62-71` says the tonight chance is the power rating with sd 13.3; the card uses
`predict.py` with sd 13.5 and the 70/30 target. Update both with the fixes.

### 14. Smaller items (cosmetic)
- `nba/recap.py:336`: the low-point chip says "Down 2, 11:41 left" without the quarter; use `clock(LOW)`.
- `nba/models.py:460-467`: the printed in-game calibration uses full-season ratings (`power()` with no date), so it is
  in-sample. The public table on `nba-in-game.md` is in-sample for the same reason and says so.
- `nba/tonight.py:30-53`: `win_probs` is never called and hides failures behind `except Exception`.
- `nba/tonight.py:163-168`: `xmargins` skips any game that raises, silently. `nba/tonight.py:321` reads `xmargin.csv`
  before `stat_tables` (line 331) refreshes it, so last night's games enter the card's rating with the real margin only.
- `nba/model.py:21`: `WINS_PER_POINT = 0.033`; 240 team-seasons give 0.0284 (`model_check.py`). Only the old PROJ
  formula uses it.
- `nba/models.py:89` `HCA_PRIOR = 2.0` is unused; `season_sim.py` uses 2.5 per 100 and `model.py` 2.5 points.
- Date handling is correct: `date_et` matches the true Eastern date for all 342 games, and every rating, profile and
  head-to-head uses games strictly before the date (`audit_checks.py`, code read).

### 15. Home court is nearly unpenalized early in the season, and opening night has no numbers (could publish)
All three rating fits give the home-court column a ridge weight of 0.1 (`nba/models.py:87`, `nba/predict.py:53`,
`nba/season_sim.py:112`), so in the first nights it takes whatever the few home results say. For model 13 the fitted edge
was -3.0 points after the 3 games of October 20, +9.4 after the 14 games of the first two nights, and between 0.4 and
2.1 after that (1.25 on December 8) (`hca_path.py`). On opening night there are no earlier games: league pace is the mean
of an empty table, `models.pregame_wp` returns NaN, and the recap would print "nan%". `predict.predict` raises a KeyError
for the first game on October 21 because no team has a profile yet, so the card cannot be built from it.

Fix (all three fits; shown for `nba/models.py`):
```diff
-    P = np.eye(n + 1) * lam; P[n, n] = 0.1
-    beta = np.linalg.solve(X.T @ (X * w[:, None]) + P, X.T @ (w * y) + P[:, n] * 0)
+    P = np.eye(n + 1) * lam; P[n, n] = 30.0                     # about 30 games of weight on the prior
+    prior = np.zeros(n + 1); prior[n] = 2.0                      # home edge prior, points per 100
+    beta = np.linalg.solve(X.T @ (X * w[:, None]) + P, X.T @ (w * y) + P @ prior)
```
and, when no game of the season has been played, use last season's mean possessions per game for pace. The shared rating
(section c) already uses a half-fitted, half-fixed home edge, which limits the early swing. Changes posts: only the first
week or two of each season, and opening night.

## (b) Validation summary

Brier score unless noted (lower is better). "This season" is walk-forward over 2026-27 games from Oct 27 (290 games);
"held out" is 2022-23 to 2025-26, walk-forward inside each season (4,923 games).

| # | Model | Headline metric | Best baseline | Verdict |
|---|---|---|---|---|
| 12 | FPR fallback win chance | 0.2233 this season | Pythagorean log5 0.2216 | does not beat Pythagorean |
| 12 | xW Pythagorean exponent 14 | 2.97 wins RMSE per team-season | best exponent 13.8, 2.96 | fine |
| 13 | Recap pregame (power) | 0.2203 this season; 0.2174 held out | Pythagorean 0.2216 this season | beats baselines, worst of the three systems held out |
| 14 | Tonight card (predict) | 0.2211 this season; 0.2166 held out (no shot data) | Pythagorean 0.2216 | ties baseline this season |
| 15 | Season sim, wins rest of season | MAE 5.45 wins at day 42; 10-90 range covers 82.5% | old PROJ formula 5.28 | does not beat the simple formula |
| 15 | Season sim per-game chance | 0.2144 held out | recap 0.2174 | best of the three published systems |
| 16 | In-game WP (per game minute) | 0.1489 (2025-26), 0.1607 (this season) | score and time logistic 0.1633, 0.1723 | beats baseline |
| 17 | xFG per shot (log loss) | 0.6416 (2025-26), 0.6423 (this season) | distance band 0.6526, 0.6528 | beats baseline |
| 18 | Four Factors (R^2 of net rating) | 0.948 | stable across six seasons | fine |
| 19 | Game Score | exact match to Hollinger, 7,561 lines | | fine |
| 20 | Swing rarity | low-point distribution differs from 2025-26 (KS p 0.02) | | percentiles noisy early season |
| 21 | Game of the Night | Spearman with final closeness -0.002 | random pick | picks no closer games than random |
| | Market (ESPN posted spread, 2025-26) | 0.1942 | our best 0.2034 | market far ahead |

## (c) Improvements, ranked by measured gain per hour

| Rank | Change | Measured gain | Work |
|---|---|---|---|
| 1 | Match injuries by name (fix 3), keep INJ_K 0.22 | On 2025-26 the box-score value of missing regulars cuts Brier 0.2048 to 0.2000 and margin RMSE 14.65 to 14.31; fitted slope 0.232 (se 0.031) against INJ_K 0.22 (`injury_check.py`). Upper bound: absences there are known after the fact. | 1 hour |
| 2 | Refit the probit sd to 11.3 to 11.5 | Held-out Brier, sim settings 0.2144 to 0.2136; recap 0.2174 to 0.2169 (`hist_tune.py`) | 15 minutes |
| 3 | One shared rating: `season_sim.ratings` with the real-margin target, back-to-back 2.5, sd 11.5, used by recap, card and sim | Held out: 0.2136 against recap 0.2174 (difference -0.0038, 95% interval -0.0052 to -0.0024) and card 0.2166 (-0.0030, -0.0041 to -0.0019); this season 0.2190 against 0.2203 and 0.2211, intervals include zero (`shared_rating.py`) | 3 hours |
| 4 | Start the in-game curve at the pregame chance (fix 7) | In-game Brier 0.1489 to 0.1476 (2025-26) | 30 minutes |
| 5 | Rebuild play-by-play scores (fix 4) | 13 wrong finals and 54 backwards games to 1 held game | 1 hour |
| 6 | Season sim ratings without recency decay | Rest-of-season wins MAE 5.12 to 4.99 across 480 team-cuts; old formula 5.01 (`season_sim_check.py`, `half_life`) | 15 minutes |
| 7 | Shooter adjustment on xFG (300 shots of prior) | Log loss 0.6416 to 0.6406 (2025-26) | 2 hours |
| 8 | Home court fixed at 2.0 per 100 | Best held out (0.2121) but this season's home edge is 1.2 points and it lost (0.2196) | not recommended yet |
| 9 | Platt recalibration on top of the refit sd | 0.2122 against 0.2121: no gain | not recommended |
| 10 | In-game sigma and possession value refit on the other season | log loss 0.4727 against 0.4726: no gain | not recommended |

The betting market is not in the repo. ESPN's posted spread for 2025-26 sits in the third-party play-by-play file used
here, and it beats every house system (Brier 0.1942 against 0.2034). Using it in production would be a new data source
and needs Rights and Compliance review first.
