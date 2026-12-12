# Model Reviewer verdict: NBA model 14 v3 (injuries and availability)

Reviewer: Model Reviewer (independent). Date: Dec 12, 2026. Branch claude/project-thread-h2juh8, uncommitted working tree
under nba/. Graded against the definition of done in docs/models/REFINEMENT.md as written. Sections 1 to 3 were written
before I opened the builder's write-up (docs/whitepapers/review/nba-injuries.md) or the whitepapers; section 4 was added
after reading them.

## Verdict: BLOCK

Three items fail (2 calibration, 6 production matches the test, 9 open caveats) and item 4 cannot be graded yet. The
model itself is an improvement on what it replaces (item 1 passes on the pooled test, 10 of 10 simulated-report draws),
and I found no leakage. The block is about what gets posted: the standings projection that runs every morning never
sees the injury report, so the "one identical number per game" requirement fails in production, and when it does see
the report it reads return dates that slide a day later every day. The two multipliers were also fitted with hindsight
inputs and run about 20% hot for the inputs production has.

To lift the block (my expectation after these: PASS WITH CONDITIONS, with item 2 going to Eric as an inherited failure):
1. F1: fetch and save the report before standings.py runs; anchor report durations to the date the comment first
   appeared. Test: workflow-order replay with sim equal to card on every game; unchanged comments keep their end date.
2. F2: refit K_R and K_T on the development seasons with production-like inputs (draw-averaged simulated report);
   rerun items 1 and 3 with them.
3. Correct the docs (section 4): the sim/card identity claim, the cap as the bound on item 3, and the missing caveats.

Conditions after that (not blockers): F5 (Out chance for returning players, or a 4 PM re-render), F7 roster hygiene,
the pre-registered forward test the builder proposes (its option B), and F6 (Game Score alone ties the blend) as Eric's
call.

How I worked: a copy of the repo in /tmp/rev/fps (nothing in the checkout was touched; nothing written outside /tmp; no
git command that changes state). I rebuilt every walk-forward table from the raw play-by-play and box scores
(/tmp/nba-review/hist) into my own cache (/tmp/rev/inj) and reproduced the builder's games_*.pkl to 0.0 difference on
every column of every season. Every number below is from my reruns; scripts are in /tmp/review/nba-injuries-scripts/.
"reportsim" = the builder's simulated morning report; I added 8 more draws (10 in all) because two draws disagreed.

## 1. Own findings, ranked by how much they can change a posted number

### F1. The posted standings projection never sees the injury report, and when it does, its return dates roll forward every day
Plain English: the season simulation runs at 6:30 AM before the tonight card downloads ESPN's report, so the posted
projected records use only missed-game streaks. The "out until his return date" logic never runs in production. When it
does run (any rerun after the card), it counts "out four weeks" from the day of the report, not from the day of the news,
so an unchanged comment pushes the return date one day later every day.

- Order in .github/workflows/nba-daily.yml: standings.py (season_sim.run, asof = today, `fetch_injuries(asof,
  fetch=False)`) runs before tonight.py, which is the only step that fetches and saves nba/data/injuries_<date>.json.
  Commit 114d979 (Dec 12 run) added injuries_2026-12-12.json in the same run, so it did not exist when standings ran.
- Dec 12 replay, 4,000 seasons: with the report vs as run at 6:30 AM, MEM 47.6 vs 49.6 wins, OKC 44.3 vs 46.2, DET 52.9 vs
  53.9, WAS 29.7 vs 30.6; 13 of 30 posted projected records differ by at least one win. The sim's chance for tonight's
  games also differs from the card (ATL at POR: term -3.10 with the report, -2.34 without; 0.8 points, about 2.7 win
  points), so "recap, card and sim print one identical number" fails in production even though upgrades_check passes
  (it reads the cached file for every step).
- Rolling dates: 16 players have the identical comment on the Dec 8 and Dec 12 reports; each one's "sure out" end date
  moved 4 days later (Prince: "surgery Nov. 18 ... re-evaluated in four weeks" ends Jan 5 on the Dec 8 run and Jan 9 on
  the Dec 12 run, against about Dec 16 from the news date; Boozer, McCollum, Holmgren, Traore, Krejci the same). Stale
  comments also survive a return: Markkanen's "sidelined for at least one month" was on the Dec 8 report and he played
  Dec 10. Return-date parsing alone moves MEM by 1.8 projected wins and OKC by 1.7 (Dec 12, with the report).
- Fix: (a) fetch and save the report before standings.py (a `predict.fetch_injuries(D)` step first in "Render
  graphics", or fetch=True in season_sim.availability_terms on the publish date only); (b) anchor each duration to the
  first date the exact (player, comment) pair appeared, kept in a small committed ledger, or to a date parsed from the
  comment, and cap it at the date the player next appears in a box score.
- Test: run the workflow steps in order on a fresh checkout and assert season_sim.run(...)["_games"] equals the card's
  p_home for every game on the date; replay the Dec 8 and Dec 12 reports and assert the sure-out end date of every
  unchanged comment is identical on both runs; assert no player is "sure out" on a date after he has a box-score row.

### F2. The two multipliers were fitted with perfect hindsight about who played, then fed morning-report guesses
Plain English: K_R 1.3 and K_T 0.9 (and the 12-point cap) were chosen on 2017-18 to 2021-22 with "oracle" availability,
i.e. who actually played. Production feeds expected availability (report plus streak chances). Fitted on the same
development seasons with production-like inputs, the best values are smaller, and they score better on the pooled test
with either simulated report (level on streaks alone).

- Dev-season refit at the production scale 11.5: reportsim1 K_R 1.1 / K_T 0.75, reportsim2 1.0 / 0.70, streaks only 1.0 /
  0.75 (shipped: 1.3 / 0.9). With a free scale the dev optimum is 12.0, not 11.5, in all three.
- Test 2022-23 to now, K 1.0/0.75 minus shipped, paired log loss: reportsim1 -0.0011 [-0.0018, -0.0002], reportsim2
  -0.0010 [-0.0018, -0.0002], streaks only -0.0005 [-0.0012, +0.0002]. Clearly better in 2022-23 and 2024-25 (-0.0024 and
  -0.0020, intervals below 0), +0.0007 [-0.0008, +0.0022] in 2023-24, level elsewhere.
- Realized coefficients (OLS of the final margin on rating, refit term and tonight term), test seasons pooled: tonight
  0.73 (reportsim1) / 0.84 (streaks), refit 0.93 / 0.96, against 0.9 and 1.3 shipped. The refit coefficient swings by
  season: 0.75, 1.29, 0.25, 1.42, 1.53 (2022-23 to now, reportsim1).
- Effect on posted numbers this season: mean 0.19 points, 95th percentile 0.48, max 0.96 points (2.9 win points).
- Fix: refit K_R, K_T on the development seasons with the draw-averaged report simulation (or streaks only as the
  floor), scale held at 11.5 or freed; keep oracle fits as a reported upper bound only.
- Test: the paired comparison above, draw-averaged over 10 report draws, on 2022-23 to now.

### F3. The 12-point cap never binds; the real swing is set by K_T and needs the market argument, not the cap
- This season, production path, all 363 games (355 finals plus the Dec 12 slate): the tonight term is -5.55 / +5.12
  points at the 1st / 99th percentile (-18.5 / +17.2 win points on an even game); the full-strength refit moves the
  margin -4.00 / +3.84 (-13.6 / +13.1 win points); the two together -3.60 / +3.54 (about +-12 win points). The largest
  team-pair gap is 7.0 points before K_T; the cap (12) was never reached. 18.7% of games carry a tonight term above 2.91
  points, the size that moves an even game 10 win points.
- Dev fits: cap 12 and no cap give the same log loss (0.61607); test no-cap minus cap is +0.0001 or less pooled in
  every scenario (at most +0.0006 in a single season). The cap is decorative.
- Written reason I can accept for item 3: the term tracks the market. ESPN's closing spread moves 0.82 (se 0.017) points
  per point of our term on 10,740 prior-season games (streak inputs), and 1.15 (se 0.27) on the 23 games with posted
  lines since Dec 8. Star absences move NBA lines by 5 to 10 points; a 5.5-point term for Anthony Edwards plus LaMelo
  Ball (MIN at PHX, Dec 12) is in that range. The 0.82 slope says our term is about 20% larger than the market's
  response, which matches F2: with K_T 0.75 the slope would be about 1.
- Fix: refit K (F2); say in the whitepaper that the cap does not bind and that the bound on the term is the market slope;
  have the card or the model watch flag any game whose availability term exceeds 4 points for a human look.
- Test: the swing table above recomputed after the refit; market slope rerun on the posted lines at each monthly run.

### F4. 2024-25 got worse, in every simulated-report draw, because the full-strength refit misfired that season
- New minus old, draw-averaged (10 draws): 2024-25 +0.0042 [-0.0023, +0.0107]; each of the 10 draws is worse (+0.0014 to
  +0.0078). Also worse without the report (+0.0046) and only level with hindsight (oracle -0.0006).
- Ablation (reportsim1, relative to the old model): refit only +0.0237, tonight only +0.0042, both +0.0056, no injuries
  at all +0.0075. The realized refit coefficient in 2024-25 was 0.25 (se 0.33) against 1.3 used. Losses cluster in
  December (+0.024 per game) and February (+0.025, the trade-deadline month) and on a handful of teams (CHA, NYK, LAC, BKN; Charlotte alone +3.9 nats, its absences mostly LaMelo Ball and Brandon Miller).
- The production-like K (F2) recovers 0.0020 [0.0004, 0.0037] of it. The rest is a real weakness: when a team's absences
  are deliberate or permanent (tanking, a star traded at the deadline), "rate them at full strength" credits a team for
  players it will not use.
- Fix: refit K (F2); test a shrunk refit (rating margin corrected by K_R x absence only for absences that ended, or a
  decay on the correction for absences older than N games); report 2024-25 as an open caveat.
- Test: per-season paired log loss, 2024-25 in particular, draw-averaged.

### F5. Stale morning reports: "Out" means 100% in the model and 90% in reality, and the misses are returning starters
- Dec 8 and Dec 10 reports against who played (all rostered players, 504 player-games, 15 finals): Out 51, sat 46 (90.2%);
  Day-To-Day 18, sat 7 (39%, model 0.55 mean incl. streak floor); not listed and missed recent games 115, sat 74.8%
  (model 78.9%); not listed and played last game 320, sat 12.2% (model 0).
- The five "Out but played" were Evan Mobley (missed 11), RJ Barrett (8), Lauri Markkanen (15), Scotty Pippen Jr. (19),
  Norchad Omier (5): starters coming back. Setting those five to "played" moves the posted availability term by 2.16
  points in CLE at MIA, 1.86 in UTAH at LAL and 1.43 in TOR at MIL (Dec 10): up to about 7 win points on a posted card.
- Across the 15 games the posted term is 1.08 points RMS from the hindsight term.
- Fix: Q_OUT 0.9 for a listed-Out player with a streak of 5+ (returns are where reports go stale), or re-fetch the
  report at about 4 PM ET and re-render before the 5 PM post; keep the morning file for the recap only if the card is
  not re-rendered. 0.9 is from 51 listings; recheck monthly.
- Test: the same table on every saved report through the Jan 2 run; log loss of Q_OUT 1.0 vs 0.9 on those games.

### F6. A simpler player value does as well: the plus-minus half does not earn its keep on test
- Blend (half RAPM, half Game Score) minus Game Score only, same framework, each with its own dev-fitted K: pooled test
  +0.0005 [-0.0006, +0.0016] (reportsim1), +0.0002 (reportsim2), +0.0004 [-0.0005, +0.0013] (streaks). By season the sign
  flips (2025-26 favors Game Score, +0.0027 [0.0005, 0.0051]; 2026-27 favors the blend). Blend minus RAPM only: -0.0007
  [-0.0019, +0.0005].
- The RAPM half needs the play-by-play lineup parser, the season chain, the 1,435-row prior file and a 6.5-second rebuild
  on every recap run. It was chosen on dev (0.5 was best there, 0.61607 vs 0.61668 for Game Score only), so no rule was
  broken, but on unseen games it adds nothing measurable.
- Fix (Eric's call): keep the blend with this disclosed, or ship Game Score only. Not a blocker.
- Test: keep scoring both in the monthly run.

### F7. Players the model thinks are missing who are not on the team, and absences that make a team stronger
- Summer-departure class, still open in a smaller form: the roster rule ("a box-score row this season") admits players
  whose only rows are DNPs. They carry last season's minutes and count as missing every night at 0.97: Cormac Ryan (MIL,
  19.1 typical minutes, 0 minutes this season), Kam Jones (MIL 12.4), Blake Hinson (UTAH 11.8, last row Oct 28), Jalen
  Wilson (ATL 10.9); 12 such players on Dec 12. Removing them changes posted margins by 0.09 points on average, 1.29 at
  most (4 win points, GS-MEM Oct 23); season log loss 0.6239 vs 0.6253, i.e. no measurable gain. Players who vanish
  mid-season without a listing (Jerami Grant, MEM, last row Nov 19, streak 9, not on any saved report; Reece Beekman,
  WSH, last row Oct 24) and traded players before their first game for the new team stay on the old team at 0.89 to 0.97.
- Depth-chart artifact: 119 of 726 team-nights this season have expected strength above full strength (42 above +0.5,
  max +1.87): a low-value rotation player sits and his minutes go to bench players the value model rates higher
  (Denver +0.9 on Dec 12 with Spencer Jones out). Within-team rank correlation of minutes and value is 0.79.
- Fix: typical minutes for the roster from this season's minutes only (no carried minutes for a player with 0 minutes
  this season); drop a player not listed and absent from 15+ straight team box scores; floor each player's own effect at
  zero (an absence never helps) or shrink value toward a minutes-based prior.
- Test: the phantom on/off comparison above; count of positive team gaps after the fix.

### F8. One posted-slate game is 8 points from the market; it is explained, not silly
- Dec 12 slate, new model vs the posted line (slate CSV): DEN at UTAH, Utah +2.5 (59%) against DEN -5.5. The old model
  had Utah +1.6 (55%), already 7 points away. The new number: plain rating Utah +1.6, full-strength refit +3.1 (Utah has
  been missing 3.4 points a night on average, mostly Markkanen for 15 games and Jaren Jackson Jr. for 21; Markkanen is
  back), tonight -2.1 (Jackson Jr. out 2.0, Nurkic day-to-day 0.6; Denver near full strength). The model watch would
  flag it (8+ points). Every other Dec 12 game is within 4 points of the line; the new model is 2.78 points RMS from the
  23 posted lines since Dec 8, the old 3.02.
- The season's 10 most lopsided calls (89% to 93%) are driven by the base rating; the availability terms in them are
  2.9 points or less and each is explained by named absences. None reads as silly.

### F9. Calibration fails in four of five test seasons, mostly inherited from the base rating
- New model, reportsim1 (draw ranges in brackets where they matter): 2022-23 slope 0.74 [0.57, 0.90] (excludes 1; all 10
  draws 0.74 to 0.79); 2023-24 intercept -0.131 [-0.26, -0.00]; 2024-25 intercept -0.096 (draws -0.082 to -0.101);
  2025-26 passes slope and intercept; 2026-27 intercept -0.215 [-0.45, +0.02] (355 games). Worst reliability bin with
  100+ games: -8.6 (2022-23), -7.2 (2023-24), -7.1 (2024-25), +8.0 (2025-26) points.
- The old model fails the same way (2022-23 slope 0.75; intercepts -0.116, -0.097, -0.176; worst bins -10.4, -7.6, -11.2,
  -3.9). Negative intercepts = home teams win less often than predicted: the home edge (half fitted, half 2.5 per 100) is
  too large. Not caused by this change, not fixed by it.
- Best test-season scale for the new model: 12.1 (streaks) to 12.4 (reportsim1), against 11.5 in production.
- Fix: separate change: lower the fixed home edge and refit the scale on dev with production-like inputs.
- Test: per-season slope and intercept with intervals, all items of check 2.

### F10. Leakage: none that moves a number
- Truncation test: a copy of nba/data cut before Dec 1 and before Dec 10 gives the same posted chance for every game on
  those dates to within 1.1e-5 (Dec 1) and 0.0 (Dec 10). The 1e-5 comes from the season chain listing every player who
  appears all season, so future players' carried box totals enter the league per-36 averages from opening night.
- Production margin equals the backtest formula exactly (difference 0.000 on all 340 no-report games this season, every
  component).
- Player values, minutes, streaks, the full-strength roster and the refit use games before the date only; the refit
  values past games with players valued as of the predicted date, which is allowed (no game on or after the date).
- Tuning: beta, the ridge weights (50/50, chosen on 2018-19 to 2021-22 tune logs), the blend weight, K and the cap on
  2017-18 to 2021-22. Two constants come from this season, a test season: Q_DTD 0.45 (7 of 16, Dec 8 and 10) and the
  report-simulation table (30 team-games, Dec 8 and 10), which also generates the test inputs for those same games.
  Small, but it should be said.
- Streak rules use only earlier box scores; nothing a morning report would not know. Fit on dev, stable on test (q 0.538
  vs 0.494 at k = 1, 0.966 vs 0.965 at 21+).

### F11. Smaller items
- Precision: card win chances are whole percents (fine). Per-player notes print one decimal ("-2.1") and are each
  computed alone, so they do not add to the game's term (POR on Dec 12: listed 2.6 + 2.0 + 0.4 after K_T, team total 4.0);
  say "about 2" or show only the team total.
- Data gap: the Dec 11 SAS at BOS final was not in games.csv at the Dec 12 run (games_2026-12-11.csv is header only), so
  SAS and BOS streaks are a game stale, and if a later live run ingests it the recap's inputs differ from the card's.
- Opening-night and early-season numbers lean on last season's minutes for everyone with only DNP rows (F7).

## 2. Definition of done

| # | Check | Result | Number |
|---|---|---|---|
| 1 | Beats what it replaces | PASS (narrow) | Draw-averaged over 10 simulated reports, 2022-23 to now (5,278 games): -0.0046 [-0.0080, -0.0015]; 2022-23 to 2025-26: -0.0042 [-0.0077, -0.0008]; 10 of 10 draws exclude a loss on the full pool. Without the report (streaks only) -0.0032 [-0.0071, +0.0004] does not. 2024-25 worse in all draws. |
| 2 | Calibrated in every test season | FAIL | 2022-23 slope 0.74 [0.57, 0.90]; intercepts -0.13 (2023-24), -0.22 (2026-27); 100+ bins off 7 to 9 points in 2022-23 to 2025-26. Inherited (old model the same). |
| 3 | No input runs away | PASS on a written reason, conditional on F2 | Tonight term p1/p99 -5.55/+5.12 pts (-18.5/+17.2 win pts); refit -4.0/+3.8 (+-13); combined +-12. Reason accepted: market moves 0.82 to 1.15 points per point of the term. Cap 12 never binds. |
| 4 | Sharpness vs market | NOT YET GRADABLE | 6 days of lines (23 games). Indicators: SD of logit 0.80 of the market's this season (old 0.82), 0.90 on 2022-23 to 2025-26 ESPN spreads. |
| 5 | Survives a real slate | PASS | Dec 12 slate and the 10 most lopsided calls explained by contributions; one game 8.0 points from the market (DEN at UTAH), explained (F8). |
| 6 | Production matches the test | FAIL | Card and recap equal the backtest formula exactly; the season sim does not get the report (13 posted projections off by 1+ win, MEM 2.0); K fitted on hindsight inputs (F2). |
| 7 | No leakage | PASS | Truncation test max 1.1e-5; two constants from 15 test-season games disclosed. |
| 8 | Honest precision | PASS with a note | Whole percents; per-player one-decimal notes do not add up (F11). |
| 9 | Open caveats listed | FAIL | Most caveats are written (review section 10, whitepaper). Missing or wrong: the sim runs without the report in production while the docs say sim = card (1e-16); the cap is offered as the bound on item 3 but never binds; K fitted on hindsight inputs; DNP-only roster players; absences that raise a team's strength. See section 4. |

## 3. Attacks tried and what each showed
Leakage by truncation (none); production vs backtest identity (exact); seed sensitivity of the simulated report (two
draws disagreed in 2022-23, -0.0019 vs -0.0101, so I ran 10); production-like refit of K (better); cap ablation (inert);
market slope of the term (0.82, 1.15); per-season calibration of new and old (both fail); ablations (refit only, tonight
only, plain); simpler value (Game Score only, within noise); phantom roster players (small); positive gaps (16% of
team-nights); report accuracy on saved reports (Out 90%); workflow step order (sim before report); return-date parsing on
every saved comment (rolling dates); Dec 12 slate against posted lines; 10 most lopsided calls; cold rebuild time of the
player tables (6.5 s, reproducible to 0.0 against the builder's cache).

## 4. After reading the builder's write-up (docs/whitepapers/review/nba-injuries.md and the whitepapers)

Where we agree: I reproduced the builder's walk-forward tables exactly, and its headline numbers match mine (item 1
-0.0045 and -0.0052 per draw; streaks only -0.0032 [-0.0068, +0.0004]; calibration table; swing table; market slope
0.82; blend vs Game Score +0.0005). The write-up states openly that 2024-25 is worse, that calibration fails as in v2,
that the report simulation rests on two days, that Q_DTD comes from test-season games, and that reports go stale. Its
summer-departure fix (R1) holds for players with no row this season.

Where I disagree (for Eric, with numbers; I do not negotiate a middle):
1. "Card, recap and sim print one number per game" (review section 6, CHANGELOG entry, whitepapers, and the site
   methods page: "the preview, the recap and the projection all charge the same expected absences"). True only when the
   day's report is already cached. In the daily workflow the sim runs first, without it: on the Dec 12 replay 13 posted
   projected records differ by a win or more (MEM 2.0, OKC 1.8) and the sim's term for tonight's games differs from
   the card's by up to 0.8 points. The builder's check (upgrades_check.same_game_check) reads the cached file in every
   step, so it cannot see this. (F1)
2. "The cap at 12 points bounds it" (item 3 reason). The cap never binds this season (largest gap 7.0) and is
   indistinguishable from no cap on development and test seasons. I accept the item 3 reason on the market response,
   not on the cap. (F3)
3. "The market moves almost one for one with the new term." 0.82 points of spread per point of our term means our term
   is about 20% larger than the market's response; the production-like refit (K_T 0.75) closes most of that and scores
   better on test (-0.0010 [-0.0018, -0.0002]). The builder fitted K with hindsight availability; I would fit it with
   the inputs production has. (F2)
4. Return dates: the builder discloses "counted from the report date rather than the news date" as a caveat. Its
   consequence is larger than a caveat: unchanged comments slide the end date a day per day (16 players between Dec 8
   and Dec 12), and in production today the logic is dormant only because of finding 1. Fixing 1 without this switches
   the bias on. (F1)
5. Recommendation: the builder recommends option B (ship now with a forward test). I recommend fixing F1 and F2 first,
   then B. Neither fix needs new data.

Not in the builder's write-up at all: the sim/report ordering; the production-like K refit; the 10-draw seed spread
(per-draw 2022-23 results range -0.0019 to -0.0101); DNP-only roster players carrying last season's minutes (F7);
absences that make a team stronger (16% of team-nights, F7); Out listings 90% accurate with all misses being returning
starters (F5, the builder gives the counts but no posted-number effect); the 8-point DEN at UTAH gap on the Dec 12
slate (F8); the 1e-5 future-player-list effect (F10); the Dec 11 SAS at BOS final missing from the tables (F11). The
site methods page also says the report "has no player ids, so players are matched by team and name"; since the Dec 10
report the feed has ids and the code matches by id first.

## 5. Notes for the main session (memory candidates, from this review)
- Dec 12 Model Reviewer verdict on NBA model 14 v3 (availability): BLOCK; items 2, 6, 9 fail, 4 not gradable;
  /tmp/review/nba-injuries-reviewer.md. Source: this review.
- nba-daily runs standings.py (season sim) before tonight.py fetches the injury report, so the sim never sees the day's
  report. Source: .github/workflows/nba-daily.yml and commit 114d979.
