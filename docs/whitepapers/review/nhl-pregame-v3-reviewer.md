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
