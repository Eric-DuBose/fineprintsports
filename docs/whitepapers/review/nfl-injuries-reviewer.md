# Model Reviewer verdict: NFL player availability (per-quarterback value), Dec 12, 2026

**Verdict: PASS WITH CONDITIONS.** Four of nine items fail as written: 2, 6, 8 and 9.

The new quarterback pricing beats the flat 3.3-point rule on unseen games. It still beats it when I replay each week with
the starters games.csv actually listed at 10 AM Wednesday, rather than the starters who played. The outside evidence
supports its size: closing spreads move 0.90 points per point of our quarterback loss.

I am not blocking because the model it replaces fails items 2 and 8 by the same or larger margins. Blocking would keep
the worse model on the graphic.

These conditions must be met before merge:
- **C1.** Fix the download fallback (finding 1).
- **C2.** Disclose the measured listed-starter gap (finding 3).
- **C3.** Print whole percents (finding 5).
- **C4.** Freeze the posted record (finding 6).
- **C5.** Eric rules on item 2: either an explicit exception, or revised thresholds logged in CHANGELOG. I did not move
  the thresholds.

## How this review was done

I wrote my findings (/tmp/review/own_findings_before_reading_builder.md) before reading
docs/whitepapers/review/nfl-injuries.md or the whitepaper diff. Every number below is my own rerun, from scripts in
/tmp/review/scripts/ with outputs in /tmp/review/work/. I rebuilt the panels and the fit panel in /tmp/review/inj and did
not use the builder's /tmp/nfl-inj cache.

To get the starters as listed at post time, I cloned the full history of nflverse/nfldata (55,817 commits to games.csv)
and saved games.csv as it stood at 15:00 UTC (10 AM ET) on the Wednesday of every game week, 2020 to 2026
(/tmp/review/snap/).

I ran neither sim.run nor pick_record's main. Both rewrite nfl/raw/avail.

## Definition of done

| # | Item | Result | Number (mine) |
|---|---|---|---|
| 1 | Beats what it replaces | PASS (fragile) | Paired log-loss difference, new minus flat, 2020-2026 (1,803 games), ×1e-3, 95% interval. Starters who played: −3.18 [−6.34, −0.15] resampling games, [−6.78, +0.19] resampling weeks. Starters listed Wednesday 10 AM: −3.02 [−5.96, −0.06] by game, [−6.09, −0.19] by week. Refit with a production-consistent "usual starter": −2.90 [−6.44, +0.42], which fails (finding 4). |
| 2 | Calibrated in every test season | FAIL as written | All slope intervals contain 1. Intercepts are −0.110 (2020) and −0.107 (2025); with Wednesday listings, −0.130 and −0.114. The 30-40% bin (223 games) predicts 35.5% and wins 29.6%, off by 5.9 points. The flat rule fails the same item: intercept −0.116 in 2020, and two bins off by 7.2 and 7.3. |
| 3 | No input runs away | PASS, reason accepted | The 2026 quarterback input at its 1st and 99th percentile moves the margin −6.2 / +5.3 points, which is −18.0 / +15.5 points of win chance (cap 10). Reason accepted: the closing spread moves 0.90 [0.81, 0.98] per point of our quarterback loss, and results move 0.99 [0.67, 1.30]. The flat rule's figures were 0.81 and 0.81. The ratings refit is within the cap: at most 4.7 points of win chance. |
| 4 | Sharpness vs market | PASS | SD of logit, ours vs no-vig moneylines, over the 58 games since Nov 12: new 0.872, flat 0.855, market 1.028. Ratio 0.85, inside the ±20% band. The builder did not measure this. |
| 5 | Survives a real slate | PASS, with finding 2 | I replayed the Week 14 slate (posted Dec 9) with the Wednesday listing, plus the 10 most lopsided 2026 calls (largest TEN at JAX 14.9 points, 86.8%; all within 4 points of the closing spread). Each is explained by rating gap, home edge, rest and quarterback loss. No posted number reads as silly. The explanation "Las Vegas loses 5.4, Kirk Cousins gone" would read oddly in print while Cousins starts for Minnesota; the net LV number (23%) is reasonable. |
| 6 | Production matches the test | FAIL | The backtest uses the starter who played. Production uses the 10 AM Wednesday listing, which is wrong for 7-8% of team-games and misses about 22% of real starter changes. That costs 0.0027 of log loss (0.6334 to 0.6361). The builder wrote "not measurable"; it is measurable. The download fallback is not visible in the post (finding 1). |
| 7 | No leakage | PASS, with finding 4 | Quarterback EPA uses earlier weeks only (hand-checked for Maye, Cousins and Murray; 0 of 438 stat rows misaligned with games.csv). The usual starter at prediction time uses earlier games only. Tuning was done on 2017-2019 only. The 2020 QB columns in games.csv were backfilled later: the columns did not exist in 2020 snapshots. The fit panel defines "usual starter" over the whole season, including later games. This causes no leakage into test seasons, but it is a train/serve skew. |
| 8 | Honest precision | FAIL | The Wednesday preview prints win chances to 0.1% (weekly.py line 695; the Dec 9 graphic shows "50.5%" and "53.3%"). The builder's write-up says "whole percents, unchanged", which is wrong. With 10,000 simulations, simulation noise alone is about ±0.5 points. The quarterback coefficient's standard error alone is about ±3 points on games with a starter change. |
| 9 | Open caveats listed | FAIL (incomplete) | Missing from the caveats: the measured listing error, the fallback that deletes data, the remaining bias on settled replacements, the skew in the fit's usual-starter definition, and the precision misstatement. |

## Findings, ranked by how much they could change a posted number

**1. A failed refresh deletes good data, and the post silently falls back to the flat rule. It can move a line by up to 6.6 points.**
`availability.ensure` deletes this season's files once they are more than 6 hours old (refresh.py: always), *then*
downloads them again. I reproduced this in /tmp/review/ens with an unreachable host: all four 2026 files were gone
afterwards. `sim.run` then uses the flat rule on raw ratings. The only signal is a printed WARNING and an
`availability` field that weekly.py never reads. The two methods differ by up to 6.6 points: Week 14 MIN at NE is −6.6
under the new method and +0.1 under the flat rule.
- Fix: download to a temporary file and rename it into place. Keep the stale file and warn about its age. Have
  weekly.py stop the post, or mark it, when `availability != "on"`.
- Test: the /tmp/review/ens replay leaves the files in place, and a unit test checks that weekly.py refuses a fallback
  run.

**2. About 2 points too harsh on a team whose replacement quarterback has settled in. This affects about 7 Week 15 teams.**
A replacement is "settled" when he has started at least 3 of the team's last 4 games but does not yet have more starts
than the original starter. On that side, the result beats our margin by 2.01 [−0.06, 4.09] points (Wednesday listing,
151 games, 2020-26) and 1.96 [−0.27, 4.20] (starters who played). The flat rule was worse at 3.21 [0.99, 5.43].

The cause is that the past add-back passes through the ridge (LAM 8 plus last season's prior), so only part of it
reaches the rating, while the coming game's penalty applies in full. Week 15 teams in this state: PHI (Milton), MIA
(McCord), LV (Mendoza), BAL (Brissett), NO (Rattler), CLE (Sanders), PIT (Rudolph).

- My quick fix, "usual = most starts in the last 4 games" with the shipped coefficients, made log loss worse (0.6380
  vs 0.6361, Wednesday listing). The fix needs a refit, not a patch.
- Fix candidates: refit the fit panel and production with a recency-based usual starter, or scale the penalty by how
  much of the add-back the rating absorbed.
- Test: the settled-side residual interval contains 0, and the paired log loss vs shipped is not worse.

**3. The listed starter at post time is often wrong, and the backtest ignores it.**
Wednesday 10 AM listing vs the starter who played, team-games:

| Season | Wrong | Real changes the listing missed | False flags |
|---|---|---|---|
| 2022 | 43 / 542 | 28 / 109 | 6 |
| 2023 | 47 / 544 (plus 30 not listed) | 32 / 108 | 7 |
| 2024 | 40 / 544 (plus 32 not listed) | 29 / 96 | 8 |
| 2025 | 44 / 544 | 24 / 102 | 6 |
| 2026 | 27 / 388 | 12 / 55 | 4 |

In 10 to 32 games a season, the new line moves 3 or more points once the real starter is known (maximum 8.8; the flat
rule had 16 to 38 such games). The gain over the flat rule survives (item 1), but every log-loss number in the write-up
is about 0.0027 too optimistic for what we post.

The one-week carry for "no listed starter" almost never runs in production: the listing was never empty in 2022, 2025
or 2026.

- Fix: make Wednesday snapshots the standard backtest input (my snap script). Disclose the gap. Consider a
  Saturday/Sunday refresh of the line when the listed starter changes.
- Test: walk_wed reproduces −3.02 [−5.96, −0.06].

**4. Train/serve skew in the fitted coefficients, and item 1's pass depends on it.**
`injuries.fe_panel` defines the usual starter with `AV.usual_qbs(g)` over the whole season, including later games.
Production uses earlier games only. Refit with the production definition, the fixed cost drops from 2.11 to 0.85-0.92
and the slope rises from 29.0 to 35-43 points per EPA per play. The test gain becomes −2.90 [−6.44, +0.42], so the
interval no longer excludes a loss. The test seasons are not leaked, but the shipped coefficients describe a definition
production does not use.
- Fix: refit consistently and re-grade, or keep the shipped fit with a written reason and disclose it.
- Test: /tmp/review/scripts/usual_fit.py and walkU.py.

**5. Win chances printed to 0.1% with no basis (item 8).** Print whole percents in weekly.py line 695, as NHL now does.
Correct the write-up's claim.

**6. Pick record (ATS 97-80-7 to 87-83-7) is reproduced, but the explanation is incomplete.**
- **Where the 10 lost wins come from.** 7 of the 10 come from games where the new half-point line equals the market
  line, which counts as no pick. The new line has 17 no-pick games against the flat rule's 10. On the 9 games where
  the two picks differ, the flat rule went 6-3.
- **The record is recomputed, not what was posted.** `weekly.season_record` recomputes every past week with today's
  model. The Dec 9 graphic showed 93-83-7, which is the old no-quarterback line. The record also grades lines built
  from the starters who played. With Wednesday listings it is 86-86-7 (new) and 96-82-7 (flat).
- **Fix: freeze posted weeks in a ledger.** The builder's write-up recommends this too. Disclose the ATS change in the
  CHANGELOG with this breakdown.
- **Test:** the ledger reproduces 118-74 and 93-83-7 through Week 13.

**7. Item 2's thresholds are tighter than the noise (for Eric, not moved by me).**
Each season's intercept has a 95% half-width of about 0.27, but the limit is a point estimate within ±0.10. A bin of
223 games has a standard error of about 3.2 points, but the limit is 5 points. Both old and new fail on noise.
Proposal: require the intercept interval to contain 0, and set the bin limit at 2 standard errors.

**8. Simpler is within noise.** The ratings refit adds nothing measurable. Quarterback value on raw ratings scores
0.6331 vs 0.6334 (starters who played) and 0.6360 vs 0.6361 (Wednesday listing). Keeping it for coherence is fine, but
say so.

**9. Low risk.** The quarterback EPA comes from nflfastR's EP model, which was trained on past seasons. Last season's
QB losses are not added back in the carryover prior.

## Where my numbers differ from the builder's write-up
- **Confirmed:** the item 1 result (−3.2), the input sizes, the pick records, and the Week 15 table.
- **Item 4:** I measured it (ratio 0.85). The builder did not.
- **Item 8:** the builder's claim of whole percents is wrong; the graphic prints one decimal.
- **Listing gap:** the builder wrote "not measurable"; I measured it (finding 3).
- **The 30-40% bin:** I get 5.9 points off; the builder reports 5.3.
