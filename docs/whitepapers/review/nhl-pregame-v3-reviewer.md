# NHL pregame v3: Model Reviewer verdict (Dec 12, 2026)

## Verdict: BLOCK

v3 does not beat v2 on the test seasons (item 1), is overconfident in 2025-26 (item 2), shows more precision than it
has (item 8), and its paper does not list its own caveats (item 9). On the development seasons it wins clearly, so the
inputs carry signal. The gain did not hold up in 2025-26.

Method: out-of-sample xG, walk-forward refit each game date. "Production-like" trains on confirmed starters and
lineups and predicts from projected ones, as slate() does. 95% intervals bootstrap game dates. Log-loss changes are
thousandths, v3 minus v2 (negative is better).

## Definition of done

1. **FAIL.** 2025-26 +3.75 [-3.18, +10.98]. 2026-27 -8.17 [-16.98, +0.58]. Both test seasons +0.42 [-5.26, +6.41].
   Production-like: 2025-26 +2.49, 2026-27 -8.10 [-16.45, -0.09], pooled -0.47 [-5.81, +5.08]. Development seasons
   -7.98 [-11.62, -4.37].
2. **FAIL.** The 2025-26 slope is 0.73 [0.48, 0.99] (v2: 0.87 [0.60, 1.15]). The 2026-27 slope is 1.15 [0.79, 1.51].
   Intercepts are -0.02 and -0.08, which pass. Two bins miss by more than 5 points. In 2025-26 the 50-60% bin (469
   games) predicted 54.9% and the home side won 49.7%. In 2026-27 the 40-50% bin (132 games) predicted 45.4% and the
   home side won 39.4%.
3. **PASS, barely.** Each input's push on an even game at its 1st/99th percentile, in logit: special teams
   -0.396/+0.387 (9.8 points), back-to-back ±0.307, lineup ±0.22, goalie ±0.17. Fit without the penalty, special
   teams reaches -0.402. In the posted NYI@CAR game it was +0.461 (11.3 points).
4. **NOT TESTABLE YET.** This needs 30 days of saved no-vig lines per game. The SD of logit this season is 0.55 for
   v3 and 0.555 for v2. On the four Dec 11 games it was 0.89 for v3 and 0.58 for the market.
5. **PASS WITH NOTE.** The replay comes within 0.5 points of every posted number (xG was refit Dec 12); see the table.
   The season's 10 most lopsided calls averaged 81% and the favorite won 7. All are driven mostly by xG (0.6-1.2
   logit), with Carolina's special teams adding up to 0.35. None reads as silly; closest is PHI 20% at home to CAR in
   game 6.
6. **PASS WITH CONDITION.** Every posted number used projected goalies and lineups: STARTERS was empty, and slate()
   never receives a lineup. I measured the gap. Production-like log loss is within 3.4 of confirmed in every season.
   Numbers move 1.6 points on average and 4-5 points at the 95th percentile. The projected starter is right 61% at
   home and 50% on the road, but only 18% and 24% on the second night of a back-to-back. On Dec 11, 4 of 8 were wrong.
   Condition: disclose it.
7. **PASS WITH NOTE.** Every input uses earlier dates only, and each fit uses only games before the game's date.
   Production xG is in-sample from 2023-24 on: the goalie gap's SD is 5% smaller, with correlation .99, which is
   immaterial. C and the five-input set were chosen with the test seasons in view. C does not matter (C = 0.01 vs no
   penalty: -0.18 [-0.80, +0.42]), and the five also win on development seasons alone.
8. **FAIL.** The card shows 65.7%. Fit uncertainty from 300 bootstrap refits: SD 1.0-1.5 points, with 95% ranges
   about 6 points wide. Projection adds 1.6 points on average. Whole percents at most.
9. **FAIL.** The paper discloses that 2025-26 is worse. It omits the 2025-26 slope, the per-season bin misses and the
   back-to-back starter problem. "Within 4 points in every decile" holds only when seasons are pooled. Limitations is
   still v2's section, and two of its lines are now wrong for v3: "no back-to-back terms" and "ignores power plays,
   goaltending".

## Dec 11 slate (logit contributions, home ice +0.115)

| Game | Posted | xG | Goalie | ST | Lineup | B2B | Real goalies | Market |
|---|---|---|---|---|---|---|---|---|
| CGY@PHI | 65.7 | +.02 | -.02 | +.22 | +.01 | +.31 | 64.9 | 62.2 |
| NYI@CAR | 83.0 | +.74 | -.05 | +.46 | +.02 | +.31 | 83.8 | 76.6 |
| NYR@DET | 55.6 | -.13 | +.04 | +.07 | +.11 | 0 | 55.1 | 51.7 |
| LAK@SJS | 36.6 | -.37 | -.07 | -.26 | +.02 | 0 | 37.0 | 46.7 |

Real starters move no game more than 1 point (goalie coefficient 0.46 logit per goal per game). CGY@PHI is even on xG and gets to 66% from special teams and a back-to-back. LAK@SJS sits 10.1 points from the
market, past the 8-point watch flag, and special teams accounts for about 6 of those points. Slate log loss: v3 0.606,
market 0.558.

## Findings, ranked by effect on a posted number

1. **Extra spread that 2025-26 did not reward.** v3 averages 3.6-4.1 points away from v2 and is more than 5 points
   away in 27-31% of games. Fix: a separate, heavier penalty on the secondary inputs, chosen on 2022-25. Post v2
   until that passes. Test: a paired gate in each test season, with each slope interval containing 1.
2. **Special teams.** Added to xG plus goalie, it changes log loss by +3.52 [-0.01, +7.12] in 2025-26 and -4.27 in
   2026-27. Fix: st_m 40-80, chosen on development seasons, or split penalty-drawing from PP/PK efficiency. Test: the
   same gate, with the 1st/99th percentile push under 0.30 logit.
3. **Starters.** Fill STARTERS from the NHL's confirmed starters, and project the backup on back-to-backs. Test: a
   back-to-back hit rate above 50%, then a production-like paired check.
4. **Precision.** Use whole percents everywhere except the ledger. Test: a copycheck rule.
5. **In-sample production xG** (under 0.5 points). Score the current season with the forward-chained model.
6. **Minor.** preview.py names its "likely starter" from the last 5 games, while the number prices the last 10. The
   docstring says older goalie seasons are down-weighted, but gk_decay is 1.0.

Attacks that found nothing: date order, same-night games, the refit cutoff, standardization, sklearn 1.10's switch
from C to alpha (identical fits), and the projected-lineup path. Written before reading the builder's note, which agrees in
direction (2025-26 +4.1) but headlines a gain that pools in the development seasons.

## Dec 12 follow-up: retest of commit f3b7c4a

### Verdict
- **(A) SEC_K 1 plus the fixes: BLOCK.** Fails item 1 (no paired gain on unseen games) and item 9 (whitepaper caveats
  not updated). Of the two, this is the one to keep posting if v3 stays on the card.
- **(B) SEC_K 3 plus the fixes: BLOCK.** Fails items 1, 2 (a 2025-26 bin misses by 5.8 points), 7 (chosen on the test
  seasons) and 9.

Method: I reran build and wf into a fresh folder (/tmp/rev2out). The predictions match the builder's cache exactly
(max difference 0 across all 17 columns). v2 is pregame.py's own walk-forward; the builder's "v2 harness" sits within
0.2 thousandths of it in every season. Production-like = trained on confirmed inputs, predicted from projected ones
(with the new back-to-back rule). Intervals bootstrap game dates (2,000 draws for log loss); slope intervals are Wald.
I wrote this before reading the builder's retest note.

### Definition-of-done rows that changed

| # | A (k 1) | B (k 3) |
|---|---|---|
| 1 | FAIL. vs v2: 2025-26 +2.70 [-3.97, +9.48]; 2026-27 -8.06 [-16.42, -0.16]; both -0.31 [-5.94, +5.59]; dev -7.22 [-10.96, -3.50] | FAIL. 2025-26 -0.10 [-4.27, +4.27]; 2026-27 -6.11 [-11.71, -0.92]; both -1.78 [-5.43, +2.03]; dev -5.38 [-7.47, -3.17] |
| 2 | PASS, marginal. 2025-26 slope 0.77 [0.50, 1.03], 2026-27 1.14 [0.78, 1.50]; intercepts -0.03, -0.07; worst 100+ bin +4.1 (2025-26 50-60%, 467 games). With confirmed starters it still fails (0.73 [0.48, 0.99], that bin +5.2), so the pass comes from grading the projected-input number that actually posts, not from the fix | FAIL. Slopes 0.90 [0.61, 1.19] and 1.16 [0.79, 1.52] pass, but the 2025-26 50-60% bin (499 games) predicted 55.1% and the home side won 49.3% |
| 3 | PASS, near the cap. Special teams -0.33/+0.33 logit (production xG, fit before Dec 11); -0.34/+0.37 on out-of-sample xG; back-to-back 0.31 | PASS. Special teams 0.19, back-to-back 0.21, lineup 0.15, goalie 0.13 |
| 5 | PASS WITH NOTE. Dec 11: 64.9 / 83.9 / 55.1 / 36.4 (market 62.2 / 76.6 / 51.7 / 46.7). LAK@SJS is 10.3 from the market | PASS WITH NOTE. 61.0 / 80.8 / 53.3 / 38.6; LAK@SJS 8.1 from the market |
| 6 | PASS WITH CONDITION. STARTERS is still empty. The back-to-back hit rate rose from 21-33% to 71-81% per season (test seasons 29% to 80%); posted numbers move 0.25 points on average; production-like log loss +0.16 [-0.53, +0.95], no measurable change. New gap: see finding 1 | same |
| 7 | PASS | FAIL. Development seasons pick k 1; B is worse there by +1.84 [+0.03, +3.77] |
| 8 | PASS WITH CONDITION. See finding 3 | same |
| 9 | FAIL. The whitepaper is unchanged: Limitations still says "no back-to-back terms" | same |

**A against B.** "The test seasons favor B" is really 2025-26 alone. B minus A, by season: 2022-23 +1.32, 2023-24 +3.11,
2024-25 +1.10, 2025-26 -2.80 [-5.37, -0.16], 2026-27 +1.95 [-0.94, +4.83]. Pooled over the test seasons: -1.47
[-3.65, +0.65]. B loses in four of five seasons. Its 2025-26 slope gain fails the bin rule, and it was chosen while
looking at the test seasons. B does give the secondary inputs less weight (B averages 1.5 points from A, and 11% of
games move more than 3 points), but the xG coefficient rises from 6.8 to 7.6, so the extremes barely change (largest
|logit| this season: 1.65 against A's 1.70). Neither option beats v2 on unseen games. v2 is within noise of both, so by
the definition of done the added inputs have not yet paid for themselves on unseen games.

### Findings, ranked by effect on a posted number
1. **The back-to-back fix turns itself off when data is stale, and nothing says so.** The rule needs last night's
   starter in lineups_*.csv.gz. If the 4:30 AM pull is late or fails, the projection quietly falls back to the
   regular starter, while b2b_gap still fires from the schedule. In this checkout, DET and LAK are on the second night
   of a back-to-back tonight, and the projection names Tarasov and Kuemper. That is worth about 1 point per affected
   game (Dec 11: CGY@PHI 1.0, NYI@CAR 0.8). Fix: slate() raises, or prints a warning on the card, when a team's game
   on the previous date is not final or has no starter row. Test: a unit test with the previous day's lineup removed.
2. **A postponed game can create a back-to-back that never happened (this predates the fix).** team_inputs computes
   days of rest over every scheduled row, played or not, and load_games keeps no postponement flag. A game postponed
   from yesterday that is still listed on yesterday's date gives tonight's opponent a ±0.31 logit (7.6 points) shift
   under A and ±0.21 under B. The goalie rule handles this case correctly, because it never fires without a starter
   row. Fix: before computing rest, drop rows dated before today that are not final. Test: a synthetic schedule with
   a stale FUT game.
3. **Whole percents are not used everywhere yet.** visual/phone/nhl_tonight.py:119 (the phone tonight card, rendered
   by visual/loop.py) and visual/phone/nhl_preview_charts.py:147 still show one decimal. tonight.py rounds to 0.1
   before it formats the whole number (MODEL line 70), while the previews round the raw value. As a result, the card
   and the preview show different whole numbers for 4.3% of games (for example, 61.462 shows as 62 on the card and 61
   on the preview). Fix: keep full precision in MODEL and round once, in a shared helper. The copycheck regex also
   misses "a 65.7% favorite", "(83.4%)" and "wins 83.4% of the time". It is a backstop, but a test should cover these.
4. **Season boundary.** The last-10 history carries over the summer. In each team's first game, 33% of projected
   goalies never dress for that team that season, and the hit rate is 50% (15% and 56% for games 2-3). This does not
   matter now, but it should be fixed before October by limiting candidates to goalies on the current roster.
5. **A team with only one goalie in its last 10 starts.** On those back-to-backs the rule keeps the regular starter,
   who started only 24% of the time (34 games across five seasons). This is minor.
6. **Builder's note.** Its numbers reproduce. Two claims overstate: "test seasons favor SEC_K 3" (only 2025-26 does)
   and "a calibrated 2025-26" (it fails the bin rule). Its special-teams push for k 1 (0.41) is higher than mine
   (0.33-0.37). The cap needs one fixed measurement: which season's games, and fit as of which date.

Recommendation: keep A (k 1) if v3 stays on the card. Fix findings 1-3 and the whitepaper caveats. Before more games
come in, register now, in writing, that A, B and v2 will be compared on games after Dec 12, so that B can get a
test that was not used to choose it. Only 128 games are scheduled between Dec 13 and Jan 1, so that interval will still be wide on Jan 2.
Expect item 1 to stay unresolved, not to pass, until more of the season has been played.
