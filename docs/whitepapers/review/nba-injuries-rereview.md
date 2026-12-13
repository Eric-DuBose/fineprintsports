# Model Reviewer re-review: NBA model 14 v3 (injuries and availability), after the Dec 12 BLOCK

Reviewer: Model Reviewer (independent). Date: Dec 12, 2026. Code: branch claude/project-thread-h2juh8 at HEAD (d532565,
clean tree). Graded against docs/models/REFINEMENT.md, with item 2 as Eric amended it today: the intercept's 95% interval
must contain 0 in each test season (the slope interval and the 5-point rule for 100+ game bins are unchanged).

How I worked: a fresh copy of the repo in /tmp/rr/fps. I rebuilt the _v2 and _v2s walk-forward tables (10 seasons, ten
simulated reports each) into my own cache, /tmp/rr/inj. All 20 tables are byte-identical to the builder's. I scored them
with my own code (myeval.py), not with inj_retest.py, and then also ran the builder's report script on my tables. The
workflow replays use my own harness, which runs the workflow's bash block verbatim. Scripts are in
/tmp/review/nba-injuries-rereview/. I wrote sections 1 to 3 before reading the builder's "Response to the reviewer".
Nothing in the checkout was touched, and nothing posted.

## Verdict: PASS WITH CONDITIONS

The blockers are fixed. The season sim now reads the day's report and prints the card's number. Return dates no longer
roll forward. K is fitted on development seasons with production-like inputs. Production computes exactly what the
backtest scored. Item 1 reproduces: -0.0056 [-0.0083, -0.0029], 10 of 10 draws. Item 2 still fails, as I expected in
the first verdict. The failure is inherited from the base rating's home edge, and the new model fails fewer seasons than
the current one (3 of 5 pass against 1 of 5), so it goes to Eric as an inherited failure, not a blocker for this change.
Four conditions before merge (C1 to C4 below). The first concerns operations: as written, the new daily check can
silently cost us both NBA posts on a day with a schedule mismatch.

## 1. Definition of done

| # | Check | Result | Number |
|---|---|---|---|
| 1 | Beats what it replaces | PASS | Draw-averaged, all test (5,278): -0.0056 [-0.0083, -0.0029]; date-clustered bootstrap is the same. Per draw: -0.0071 to -0.0041, all 10 exclude a loss. Streaks only (ESPN down): -0.0038 [-0.0070, -0.0007]. Hindsight: -0.0077. 2024-25: +0.0028 [-0.0029, +0.0087]. |
| 2 | Calibrated in every test season | FAIL (inherited) | Per draw, 10 draws each. 2022-23: slope 0.82 to 0.88, passes. 2023-24: intercept -0.145 to -0.135, interval excludes 0 in 0 of 10 draws; bin -4.8 to -8.0. 2024-25: worst 100+ bin -5.5 to -10.8 (0 of 10 within 5 points). 2025-26: passes in 7 of 10 draws. 2026-27: passes (intercept -0.215 [-0.452, +0.022], no 100+ bin). Caveats for intercepts beyond ±0.10: -0.15, -0.11, -0.22. Current model under the same rule: 1 of 5. |
| 3 | No input runs away | PASS on a written reason | Production path, this season. Tonight's term: p1/p99 -4.19/+3.96 points (-14.2/+13.5 win points). Refit: -3.37/+3.11. Both: -2.82/+2.69. Max team-pair gap 7.9, so the cap never binds. Reason accepted: ESPN's closing spread moves 0.95 (se 0.018) points per point of the term, 0.98 with streaks only, 10,740 games. |
| 4 | Sharpness vs market | NOT YET GRADABLE | Under 30 days of posted lines. Indicator, 2022-23 to 2025-26: SD of logit 0.87 of the market's (draws 1 and 5). |
| 5 | Survives a real slate | PASS | Dec 12 slate and the 10 most lopsided calls (88 to 93%, driven by the base rating; availability terms 2.5 points or less) are all explained by their parts. DEN at UTA (Utah 59% against DEN -5.5): plain +1.6, refit +2.5, tonight -1.6. It is the one game the watch would flag. |
| 6 | Production matches the test | PASS | predict.pregame against the backtest formula on 340 no-report games: max 1.1e-9 points. Sim = card on the Dec 12 replay (8 of 8). Leftover gap: the backtest's report is simulated from Dec 8 and 10. |
| 7 | No leakage | PASS | Truncation at Dec 1 and Dec 10 (games, boxes, plays and saved reports cut): card margins and 20-day sim availability terms differ by 0.0. K is fitted on dev: my continuous fit gives 0.953/0.686, shipped 0.95/0.70 (the test optimum would be 0.92/0.64; it was not used). Q_DTD, Q_OUT_LONG and the listing simulation come from 15 test-season games; this is disclosed. |
| 8 | Honest precision | PASS (minor note) | Card, recap and odds show whole percents, card notes whole points, projections whole wins. The facts file still carries the pregame margin to 0.1 point (see C4). |
| 9 | Open caveats listed | PASS, conditional on C3 | The whitepaper and the response list most caveats honestly. Missing: the items in C3. |

## 2. Earlier findings: status

- **F1, workflow order: fixed.** predict.py --injuries now runs before standings.py, and the sim records the report it
  read. Replays: (A) ESPN up: one number, 8 of 8, exit 0. (C) ESPN down all day: exit 0, all three paths on streaks
  only, ::warning:: lines. (D) ESPN down for the three pre-sim tries, up when the card renders: the check fails, the
  standings re-run, the check passes, exit 0. (E) a 200 response with a garbage body, and (G) timeouts: exit 0, streaks
  only. Each outage adds about 68 seconds.
- **F1, return dates: fixed.** 28 (player, comment) pairs give a time; 23 of them appear on 2 or more reports, and 0
  changed end date. A comment is void once the player has played since it (Markkanen, Mobley, Barrett).
  test_availability.py passes. Prince now ends Dec 16. What is left: the ledger begins Dec 8, so older news is anchored
  no earlier than Dec 8 (Jaren Jackson Jr.'s injury is weeks old, but he is held out until Jan 19). ESPN's entry date
  ("since") is saved by the code, but no saved file has it yet, and I could not reach ESPN from here to confirm the feed
  carries it.
- **F2, K fitted on production-like inputs: fixed.** See item 7. Leaving one dev season out gives K_R 0.80 to 1.15 and
  K_T 0.60 to 0.80.
- **F3:** the cap is described as a guard, and the bound is now the market (slope about 1, against 0.82 before). The
  card prints a notice when a term exceeds 4 points.
- **F4, 2024-25: still worse and disclosed.** +0.0028 [-0.0029, +0.0087].
- **F5, Out staleness:** Out after 5+ missed games now counts 0.86. Against Out 1 with each version's own K the
  difference is +0.0001 [-0.0001, +0.0004]: the measured rate, not a measured gain (disclosed). See the new finding N2.
- **F6, Game Score only:** ships. Pooled against the blend: tie. See N3 for the cost this season.
- **F7, DNP-only players: fixed.** On Dec 12, 0 rostered players have zero minutes this season. Above full strength:
  79 of 710 team-nights this season (11.1%), 29 above +0.5, max +2.0 before K_T; disclosed. Flooring each team's gap
  at 0 ties on dev (+0.0001 [-0.0002, +0.0003]) and is slightly better on test (shipped minus floor +0.0003
  [+0.0001, +0.0006]). Revisit at the Jan 2 run.
- **F11:** fixed. Correction to my own first verdict: the "missing" Dec 11 SAS at BOS final is the NBA Cup final, which
  cup.py excludes by design. It is not a data gap. The builder's response repeats my error and says the next refresh
  will pick the game up. It will not.

## 3. New findings, ranked by effect on what gets posted

**N1. The one-number check can stop every NBA post for the day, for a reason unrelated to injuries.** If a game on the
slate is missing from schedule.csv, one_number.py fails, re-runs the standings and fails again. Causes include a
postponement, ESPN's schedule and scoreboard disagreeing, and Cup reslotting (trim_cup_overlap drops the earliest
December game, which can be today's). On that second failure the workflow exits 1 before the commit, so the standings
PNG, the tonight PNG and the day's data are all lost. That means both the 11 AM and the 5 PM NBA posts. Replay F
(DEN at UTA removed from schedule.csv): exit 1, and the log wrongly says the two "read different injury reports". Any
crash inside one_number.py ends the same way. The check never posts a wrong number. Its risk is an outage.

**N2. Out 0.86 also applies to players with a future return date.** The 0.86 is meant for stale listings of players
who are about to return. As coded, it also covers players whose comment gives a return date still in the future, and
holds them at 0.86 until that date. On Dec 12 that is 10 players: Holmgren until Jan 29, Cunningham until Dec 25,
Champagnie until Mar 8, and others. Each counts as 14% present in every game until his date. Effect with Out-long set
to 1: up to 0.62 projected wins (OKC), 3 projected records change, and Dec 12 card chances move up to 2.4 win points
(upper bound).

**N3. The revised package is worse than the K-refit-only first pass this season.** Pooled over 2022-23 to now the two
tie: +0.0002 [-0.0006, +0.0010]. On 2026-27 the revised package is worse: +0.0037 [+0.0013, +0.0062]. Breaking that
down, Game Score only against the blend costs +0.0021 [-0.0001, +0.0043], and the minutes-this-season roster rule
costs +0.0013 [+0.0002, +0.0025]. The blend also had the better dev log loss (0.62345 against 0.62374). Dropping it was
a "simpler wins" call made on a pooled test tie. It is defensible, but the docs call it "level" and say nothing of this
season. One season of 355 games is a small sample, and several comparisons were run, so this is a caveat to watch, not
a reversal.

**N4. An ESPN-down day posts on streaks only, and the only signal is an Actions warning.** The Dec 12 replay shows the
cost on a typical day is small: up to 1.5 win points (ATL at POR). A star ruled out the same day, with no missed games
yet, would be missed entirely, and only a 6:30 AM to 6:31 AM fetch window exists.

**N5. The docs grade item 2 under a rule that drops the bin test.** The builder's "noise-aware" rule replaces the
5-point bin test with a binomial band and gets 4 of 5 seasons passing. Eric changed only the intercept part. Under the
rule as written, 2024-25 fails on its bins (-6.3 on the averaged probabilities, -5.5 to -10.8 per draw). The result is
3 of 5 seasons passing, not 4. The calibration tables also use draw-averaged probabilities. For v3 this barely matters
(2022-23 slope 0.867 averaged against 0.86 for the median draw). For the current model it matters: 0.84 averaged
against 0.75 per draw.

## 4. Conditions before merge

- **C1 (N1).** Treat "game not in the sim" as a warning that names the games. On a second numeric mismatch, hold only
  the tonight card, and still commit the data and the standings. Make the self-heal message say what actually differed.
  Test: replay scenario F exits 0, the standings are committed, and the card is held or flagged.
- **C2 (N2).** Count Out as 1 while the comment's return date is still in the future, or the news is season-ending.
  Keep 0.86 for open-ended Out after 5+ missed games. Test: rerun outlong.py; the 10 players are held at 1 until their
  dates.
- **C3 (N3, N4, N5, F11).** Add to the whitepaper and the response:
  - the this-season cost of the simplifications, and add the blend to the shadow log or the Jan 2 scoring;
  - item 2 graded under the amended rule (3 of 5), with the intercept caveats;
  - ESPN-down behaviour;
  - "since" not yet verified, and the Dec 8 ledger floor;
  - the Cup final correction.
- **C4.** Round pregame_margin_home in the recap facts to whole points.

Eric's calls, carried over: a 4 PM re-fetch and re-render; a separate fix to the home edge and scale (item 2); the
pre-registered forward test from Dec 13.

## 5. Top risks

1. **N1:** a schedule mismatch costs both NBA posts for the day.
2. **Calibration:** home teams are over-predicted (intercept -0.15 in 2023-24, -0.22 this season).
3. **The headline rests on a report simulator built from 30 team-games** (Dec 8 and 10). The forward test is the only
   real check, and it will be too wide to confirm a 0.006 gain by Jan 2.
4. **This season is weaker than the first pass (+0.004), and 2024-25 is worse than the current model.** The
   full-strength refit credits teams that sit players on purpose.
5. **Gaps with the market:** DEN at UTA, 8 points against the line, is the kind of number that will draw notice.

## 6. Notes for the main session (memory candidates, from this re-review)

- Dec 12 re-review of NBA model 14 v3: PASS WITH CONDITIONS (C1 to C4). Item 2 fails as an inherited failure (3 of 5
  seasons pass); item 4 cannot be graded yet. Source: /tmp/review/nba-injuries-rereview.md.
- NBA Cup final games are excluded from nba/data/games.csv by design (nba/cup.py). Source: nba/cup.py.
