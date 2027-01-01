# Monthly deep model refinement

Runs on the 2nd of each month at 1:35 PM ET (scheduled task "Monthly model refinement", Claude Opus 5.6; first run Jan 2, 2027). Eric's brief (Dec 12):
nothing is off the table, including new datasets and ideas copied from others or invented here, every revision gets
patch notes, and every run ends with decisions for Eric.

## Steps

1. **Scorecard.** Re-score every model in the registry (docs/whitepapers/README.md) on the games since the last run
   and season to date: log loss, Brier, calibration by decile, and the best free benchmark (closing line where we have
   it, MoneyPuck for NHL). Flag any model that got worse or drifted out of calibration.
2. **Sources.** Re-check the terms and free tiers in docs/data/SOURCES.md. Look for new free sources (public repos,
   league endpoints, papers with data). Add one to the pull only after its terms check.
3. **Ideas.** At least three candidates a run, mixing:
   - borrowed: published methods from MoneyPuck, Evolving-Hockey, nflfastR, Basketball-Reference, FiveThirtyEight's
     archived methods, academic papers (cite the source in the whitepaper);
   - original: features or structures nobody we know of uses;
   - the standing backlog below.
4. **Test.** Walk-forward only, inputs from earlier dates only. A candidate ships only if it beats the current model
   on unseen games with a 95% paired interval excluding a loss (Eric, Dec 9). Report the losers too.
5. **Independent review.** The Model Reviewer (.claude/agents/model-reviewer.md) grades every candidate and every
   model the scorecard flagged against the definition of done below, without reading the Statistician's write-up
   first. PASS or PASS WITH CONDITIONS goes forward; BLOCK stops it. Disagreements go to Eric with both sides.
6. **Ship.** One pull request per revision, with the model code, its whitepaper, the registry and a CHANGELOG entry
   (docs/models/CHANGELOG.md). Merge on its own only if nothing posted changes; otherwise hold for Eric.
7. **Decisions.** End with a short list for Eric: each one a question, the options, a recommendation and the numbers
   behind it. Always at least one, even if it is "keep everything as is".

## Definition of done (Eric, Dec 12)

A model is "good" only when every item passes. The Model Reviewer grades these; the builder does not. Thresholds are
fixed before a review starts and change only with Eric's OK (log the change in CHANGELOG.md). Starting values:

| # | Check | Pass when |
|---|---|---|
| 1 | Beats what it replaces | Paired log-loss gain on unseen games, 95% interval excludes a loss (Eric, Dec 9) |
| 2 | Calibrated in every test season | Calibration slope 95% interval contains 1 and calibration intercept 95% interval contains 0, in EACH test season, not only pooled; no reliability bin with 100+ games off by more than 5 points. Report the intercept and its interval every time; an intercept beyond ±0.10 logit is listed as a caveat even when the interval passes (Eric, Dec 12: noise-aware test replaces the fixed ±0.10 rule) |
| 3 | No input runs away | Each input other than the core rating moves an even game by at most 10 points (0.40 logit) at its 1st and 99th percentile gap this season; anything larger needs a written reason the reviewer accepts |
| 4 | Sharpness in line with the market | Spread of our win chances (SD of logit) within ±20% of the no-vig market's over the trailing 30 days, once we have 30 days of lines. Benchmark only: lines never enter a posted number |
| 5 | Survives a real slate | Reviewer replays the last posted slate and the season's 10 most lopsided calls; every one is explained by its input contributions and none reads as silly to a sharp fan |
| 6 | Production matches the test | Every input the posted number uses is filled the way it was in the backtest (confirmed starters, lineups), or the gap is measured (projected-input backtest) and disclosed |
| 7 | No leakage | Reviewer's own audit: inputs from earlier dates only, out-of-sample xG, tuning on development seasons only |
| 8 | Honest precision | Displayed precision is no finer than the model's real uncertainty supports |
| 9 | Open caveats listed | Every known weakness is written in plain words in the whitepaper and the verdict |

**Daily model watch.** scripts/model_watch.py (.github/workflows/model-watch.yml, 7:15 AM ET, no model calls) grades
every posted NHL, NBA and NFL win chance against results and the market, each sport on its own, and writes
logs/model-watch/. Only posted numbers count (Eric, Dec 24): the NHL backtest prints as context and never enters a rolling
number, because mixing the two hid the Dec 11 to 22 slump. Flags show up in the morning note and call in the Model
Reviewer: any NHL game 8+ points away from the no-vig market, or NFL or NBA game 15+ (Eric, Dec 28 and Dec 30); and, once a sport has 60 posted games in the last 30 days,
a calibration slope interval excluding 1 or log loss worse than a coin flip. The report also says how often a gap between
favorites expected and favorites won happens by luck. A flag asks for a look; it does not mean the model changes.
Market checks need the ODDS_API_KEY secret.

## Cost

Modeling, design of experiments and the write-up run on Claude Opus 5.6 (Eric's rule: top model for modeling). Data pulls and the
scorecard's number crunching are plain scripts with no model calls.

## Standing backlog (add to it every run)

- NHL pregame v3 special teams (Eric chose Dec 12 to test at the Jan 2 run): coefficient 0.90 logit per net xG per game
  with only a 20-game prior; Carolina's 2.8-SD gap was worth about 11 points on Dec 11. Test heavier shrinkage
  (st_m 40, 60, 80) and a cap, under the acceptance rule, and grade v3 against the definition of done. Also open from
  the Dec 12 audit: 2025-26 calibration slope 0.74 [0.49, 1.00]; tonight.py posted on projected goalies (STARTERS empty).
  First Model Reviewer verdict on v3 (Dec 12): BLOCK, 4 of 9 checks failed; docs/whitepapers/review/nhl-pregame-v3-reviewer.md.
  Dec 12 follow-up (Eric: keep v3, fix fast): whole percents, back-to-back backup goalie, stale-data guard, postponed
  games dropped, caveats in the whitepaper; retest docs/whitepapers/review/nhl-pregame-v3-retest.md. Reviewer: keep
  SEC_K 1. PRE-REGISTERED forward test (written Dec 12, before the games): compare v3 SEC_K 1, v3 SEC_K 3 and v2 on
  every game from Dec 13 on, production-like, log loss and calibration slope; report at each monthly run (about 128
  games by Jan 2, so expect wide intervals). Before October 2027: reset goalie history at the season boundary and handle
  one-goalie teams on back-to-backs.
- NHL: MoneyPuck xG as a pregame input or benchmark (first test Dec 12, PR 108); longer xG history (pre-2021-22 seasons
  from the NHL API); MoneyPuck shot-level xG as a paired benchmark for house xG on the same shots.
- NHL/NBA/NFL: closing lines from the odds pull as the accuracy benchmark in every scorecard. Eric decided Dec 12:
  benchmark only. Lines never go inside a posted win chance; big gaps between our number and the market can be story
  angles. (NHL needs about a month of history before the first comparison.)
- NFL: nflverse injuries, depth charts and snap counts for the season sim's quarterback and injury adjustments; Next
  Gen Stats for expected points.
- NFL expected totals v2 (Dec 28): grade it every month on games after Dec 24, 2026, the first fully unseen ones, against the
  old formula (nfl/review/totals_review.py; the preview JSON's `expected_totals` holds what we posted). Also test a larger
  roof effect (2019-26 roofed games beat our total by 1.8 more than outdoor ones, SE 0.6) and a real weather forecast.
- NBA: player on/off from ESPN play-by-play for injury adjustments.
- College basketball: only if Eric opens a desk (hoopR, SportsDataverse NCAA MBB, CollegeBasketballData).

- NFL win probability (model 23, open after v3, Dec 27): catch nflverse over the whole game first. Train the full-game model from
  2006 (first look: gap .0067 -> .0055 log loss), anchor the opening number to the spread, add home field and random input
  subsets per tree. Then the rest of the third-down fault for a leader by 1 to 5 (still about 1 point too high after
  v3.2; test: the average step on those snaps has an interval containing 0), the second late fit for tied teams, touchdowns that lower the scorer's chance, penalty snaps before a try, a smooth
  make curve near 60 yards, tied games inside 2:00, 6-point leads, fourth
  downs near the goal line, and a plain average of the full-game and late models. Untested ideas nflverse does not use: a
  quarterback leaving hurt, how the teams are playing that day, weather. Whole-game calibration still misses item 2.
  Added Jan 1 2027 by the v3.3 review: the run-down-and-kick plan before 2:00, where the two-minute warning stops the clock once (the number
  can jump up to 14 points on average at 2:00 when down 2 in range); the cliff between down 2 and down 3 (96% against 49% at the 10 with 0:40
  left); tries of 60 yards or more in the last 10 seconds (made about 20%, we say about 43%); kickoffs with 1 to 5 seconds left give the trailing
  team too much; keep kneels, spikes and penalty rows out of the recap's headline swing.

## Running shadow tests (check at every monthly refinement)

- NFL win probability v3 against v2.3 and nflverse, PRE-REGISTERED Dec 27 on games from Dec 28 2026 on: log loss in the last 10:00
  (primary) and the last 5:00 of one-score games, paired by game. AMENDED Dec 29: games from Dec 28 on post on v3.1, which prices
  field goal tries differently. Score v3 against v2.3 without those snaps, and v3.1 against v3 on those snaps alone. house_wp.pkl still holds the v2.3 model as "wp".

- NFL win probability v3.3 against v3.2, PRE-REGISTERED Jan 1 2027 on games from Jan 2 2027 on: log loss on the snaps `can_run_down()` covers,
  paired by game. Score v3.2 by leaving the floor out. Expect several seasons before it settles.

- NFL win probability v3.2 against v3.1, PRE-REGISTERED Dec 29 on games from Dec 31 2026 on: log loss in the last 10:00 with the
  offense in the lead, paired by game. Expect seasons, not weeks, before it settles. house_wp.pkl holds v3.1's fit as "late" and v3.2's as "late2".

- NHL player on-ice ratings, from Dec 25 2026: `python3 nhl/shadow/grade.py` (log `data/models/nhl_pregame_rapm_shadow.csv`,
  plan and frozen settings in `nhl/shadow/README.md`). Report it to Eric; a switch needs his yes, the Statistician and the
  Model Reviewer.
