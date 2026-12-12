# Model Reviewer re-review: NFL quarterback availability (v1.5, shadow), Dec 12, 2026

Branch claude/project-thread-h2juh8 at d532565, compared with origin/main at 4203802. Scripts are in
/tmp/review/nfl-injuries-rereview/scripts/ and outputs in /tmp/review/nfl-injuries-rereview/out/ and inj/. I wrote my
notes (own_findings_before_reading_response.md) before I read the builder's "Response to the reviewer (Dec 12)". No
tracked file was edited and nothing was posted. Every render went to scratch copies of the tree, and `git status` is
clean.

## Verdict: PASS WITH CONDITIONS

The thing that ships is the flat 3.3-point rule, with the quarterback value logged in shadow. With `sim.AVAIL = False`,
every posted number matches origin/main. The changes are whole percents and the record, which is the point of the
revision. The shadow model fails item 1, as the builder says, but only just.

One requested guarantee does not hold. A future model change can rewrite past posted picks. The ledger reads the lines
from `graphics/nfl/weekly/nfl_schedule_<date>.json`, and any re-render of a posted date overwrites that file.

Conditions, before the Week 15 preview posts on Dec 16:
- **R1 (must).** Make posted picks write-once (finding 1).
- **R2 (must).** Add a CHANGELOG entry for NFL v1.5. It must cover the whole-percent display, the record moving to the
  ledger (main would print 123-70 / 97-80-7 today; the branch prints 118-75 / 94-83-7), the new footer text, and Eric's
  Dec 12 change to item 2. REFINEMENT.md changed in this diff, but the rule requires a CHANGELOG line, and there is none.
  Get Eric's OK for the posted-format changes.
- **R3 (should).** Put a time budget on the shadow's download in the posting job (finding 2).
- **R4 (should).** Check a download's header before swapping it in (finding 3).

## The five requested checks

1. **AVAIL off means posted numbers equal main: PASS.**
   - I ran `sim.run` (S=10000, seed 7) from both trees on two inputs. The first was today's games.csv, where the coming
     week is the rest of Week 14. The second was a copy with Week 14 filled in, to emulate the Week 15 run.
   - Every field main returns is identical: p_home, fav, score pick, total, swing, and every team's playoffs, division,
     #1 seed, conference and Super Bowl odds. The one exception is margin_med, which differs at 1e-15 because the
     operations run in a different order. Every printed half-point line is the same.
   - I rendered the Week 15 schedule and standings from both trees, with Chrome replaced by an HTML dump. The text
     differs only in the whole percents, the record cells and the footer note.
   - The shadow ran ("on", 14 and 16 games logged) and did not change any output.
   - post.py reads only text, alt, facts, plain and png, so the shadow cannot reach a caption. Every shadow failure is
     caught and comes back as `{"status": ...}`. The JSON contains no NaN.
2. **Download fallback: PASS, with two gaps.**
   - A 404, a dead proxy and a truncated body each left all four good files byte-identical, with no .part files left
     behind. The ages are reported.
   - Stale copies are labeled "on (stale: ...; using the copy from 72 hours ago)". This shows in the log and the JSON,
     not on the graphic. Copies older than 8 days, and a fresh checkout with no network, fall back to the flat rule with
     the reason given.
   - Gap: a 200 response with an HTML body of 1,000 bytes or more replaced all four good files (finding 3).
3. **Frozen ledger: reproduces, but is not frozen against re-renders.**
   - Weeks 1-13 match the Dec 9 code (152d0c8) on 193 of 193 rows. That holds both on my 10 AM Dec 9 snapshot of
     games.csv and on today's file (118-74, 93-83-7; Week 13 7-7, 5-8-0).
   - Week 14 matches the final Dec 9 post (8aa121c, 17:26 UTC) on 15 of 15 games, checked against both images: pick,
     win chance, our line and the market line. The 17:05 post (cffadf2), also live, printed decimal lines and 100-85-7
     against the spread; the ledger uses the final version.
   - The record today is 118-75 / 94-83-7. Minnesota won 10-9; New England, our pick, lost but covered +4.5.
   - The re-render break is finding 1.
4. **Whole percents: PASS.** The preview win chance and the standings' Super Bowl column now use `pc()`. All other NFL
   preview and standings percents were already whole, and the recap win chances are whole. Pre-existing: `pc` prints
   "100%" from 99.5 to 99.95 even when a team has not clinched.
5. **Shadow failure reproduces, not tuned on test: PASS.**
   - From fresh caches built by my own runs, I get −3.60 (Wednesday listing), −4.43 (starters who played) and −3.67
     (2021 on), and log loss 0.63553 against 0.63913. The production params refit matches the JSON exactly.
   - The 18-setting development grid reproduces the choice: 600 plays, −0.15, quarterback-only fit, 0.61628.
   - The call is a knife edge. With B=50,000 the game-resampled interval is [−7.30, +0.10]; resampling weeks it is
     [−7.55, +0.22]. With B=2,000, 23% of seeds put the game interval below 0 (my first draw gave −0.01). The builder's
     +0.19 was one draw.
   - Weeks are the right cluster, because games in the same week share ratings and listings. The model fails either
     way, and Eric should know it missed by about 0.1e-3.

## Definition of done (shadow candidate; the posted rule is unchanged v1.4)

| # | Result | Number (mine) |
|---|---|---|
| 1 | FAIL | −3.60e-3, games [−7.30, +0.10], weeks [−7.55, +0.22] |
| 2 | FAIL on the bin rule | The new intercept rule passes in every season, and every slope interval contains 1. Caveats: intercept 2020 −0.128 [−0.395, +0.138], 2025 −0.127 [−0.400, +0.145]. Bins: 30-40% off 7.0 points (216 games). The posted flat rule also fails: 30-40% off 6.3, 20-30% off −7.8 (105 games). |
| 3 | Not re-graded | Nothing posts from it. |
| 4 | Posted rule unchanged | Flat-rule SD of logit ratio 0.83 to market (first review). |
| 5 | PASS (posted) | Week 15 replay matches main. In the shadow, DET at MIN moves 7.6 points (MIN +5.4 with Cousins). |
| 6 | PASS | Wednesday listings match my own snapshots on 1,823 of 1,823 games; backtest and production share `expected_margins`. |
| 7 | PASS | Fit on 2013 to T−1; settings chosen on 2017-19. The candidate rules were prompted by finding 2, which was measured on test seasons; the chosen rule is the original one. |
| 8 | PASS | Whole percents. |
| 9 | PASS in whitepaper | Missing: CHANGELOG entry and registry row 27. |

## Findings, ranked by effect on a posted number

**1. Re-rendering a posted preview rewrites its "frozen" picks.**
- The ledger replaces seed rows with whatever `posted_picks` the date's JSON holds. That JSON is regenerated by any run
  of weekly.py for that date: a repost, a catch-up after a one-platform failure, or a local re-render. The workflow
  then commits `graphics/nfl/weekly`.
- Re-rendering Dec 9 today replaced 14 of the 15 Week 14 rows with flat-rule lines. Nine lines moved, by up to 3.5
  points, and three ATS sides flipped (NO-CAR, LAC-LV, PIT-JAX).
- A repost after Thursday's game is final dropped that game from the ledger (16 rows to 15).
- Re-rendering with AVAIL on rewrote all 16 Week 15 picks.
- Fix: append rows to a tracked CSV at post time, inside post.py after a successful live post, keyed by date and game,
  and never overwrite them. Or have weekly.py refuse to overwrite a JSON that has a posted marker.
- Test: replay scripts/ledger_attack.py; the ledger must be unchanged.

**2. The shadow can delay a post.** On a fresh CI checkout the shadow downloads 7 files with
`curl --retry 3 --max-time 120`. Against a hanging host, one attempt cycle took 19 s at --max-time 3. At the real
settings that is about 8 minutes a file, roughly 57 minutes in total, for a number nobody sees. Eric's Dec 11 rule
(from memory) is that posts must be timely. Fix: in shadow mode use one try and a total budget, or log the shadow from
a separate job.

**3. A 200 response with junk replaces good files.** The only check is size of 1,000 bytes or more. Today the shadow
would just report an error; once AVAIL is on, the post would fall back to the flat rule, with a label. Fix: check the
expected CSV header before `os.replace`.

**4. The posted flat rule still overcharges settled replacements (disclosed).** In Week 15, 12 sides take 3.3 points,
6 of them settled replacements: PHI, MIA, PIT, BAL, LV, MIN. The bias is about 2.3 points by the builder's figure and
3.2 by my first review's. This is unchanged from main, and it is the strongest argument for retesting the value.

## Memory used
I used Eric's Dec 11 rule that posts must be timely and fail loudly (finding 2), and his Dec 9 rule that lines are
whole or half points.
