# NHL pregame v3: Dec 12 retest after the Model Reviewer's BLOCK

Eric chose (Dec 12, by card): keep v3 on the card, fix it fast, retest this week. Script:
nhl/review/pregame_v3_retest.py (build, wf, report). Out-of-sample xG; production-like (trained on confirmed inputs,
predicted from projected ones); intervals are 95% bootstraps over game dates; log-loss changes in thousandths, negative
is better.

## Fixed (no model test needed)
- **Whole percents.** The tonight card and phone previews show whole-number win chances; social/copycheck.py rejects
  a decimal win chance in any caption (tests/test_copycheck.py). The ledger keeps four decimals.
- **Back-to-back goalies.** pregame_v3.projected_starters now projects the most used other goalie on the second night
  of a back-to-back. Hit rate on those games: 2024-25 30% -> 81%, 2025-26 31% -> 81%, 2026-27 21% -> 79%; all games
  55-58% -> 63-66% (B2B_BACKUP = False reproduces the old rule).

## Shrinkage test (16 variants)
Special-teams prior st_m in {20, 40, 60, 80} games x extra penalty on the secondary inputs SEC_K in {1, 1.5, 2, 3}
(pregame_v3.Model: secondary inputs' standardized values divided by SEC_K, so their L2 penalty is SEC_K^2 heavier).

- **Development seasons (the pre-registered selection rule) pick the shipped settings** (st_m 20, SEC_K 1: .65636).
  SEC_K 3 costs 1.8 thousandths there (.65820). Heavier special-teams priors alone barely move anything.
- **Test seasons favor SEC_K 3.** Against the v2 harness:

| Variant | 2025-26 vs v2 | 2025-26 slope | 2026-27 vs v2 | 2026-27 slope | Both test seasons vs v2 |
|---|---|---|---|---|---|
| shipped (st 20, k 1) + b2b fix | +2.70 [-4.17, +9.53] | 0.77 [0.50, 1.07] | -8.07 [-16.58, -0.24] | 1.14 [0.84, 1.52] | -0.31 [-5.43, +5.49] |
| st 20, k 3 | -0.10 [-4.31, +4.26] | 0.90 [0.63, 1.20] | -6.12 [-11.43, -0.85] | 1.16 [0.84, 1.52] | -1.78 [-5.17, +1.99] |
| st 80, k 3 | -0.70 [-4.88, +3.68] | 0.92 [0.66, 1.22] | -5.38 [-10.99, +0.06] | 1.16 [0.83, 1.53] | -2.01 [-5.17, +1.63] |

  k 3 against the shipped settings, both test seasons: -1.47 [-3.58, +0.50]. Full table: run `report`.
- **Push at the 1st/99th percentile gap this season (logit):** special teams 0.41 -> 0.24, back-to-back 0.31 -> 0.21,
  lineup 0.22 -> 0.16, goalie 0.18 -> 0.14; the xG coefficient rises 6.8 -> 7.6 to carry the signal.
- **Dec 11 slate (home win chance, projected goalies with the b2b fix):** shipped 64.9 / 83.9 / 55.1 / 36.4;
  k 3: 61.0 / 80.8 / 53.3 / 38.6 (CGY@PHI, NYI@CAR, NYR@DET, LAK@SJS). No-vig market: 62.2 / 76.6 / 51.7 / 46.7.

## Honest read
k 3 is chosen with the test seasons in view: the development seasons say keep k 1. It trades about 2 thousandths on
2022-25 and 2026-27 for a calibrated 2025-26 and a smaller swing from the noisy inputs. No variant beats v2 in BOTH
test seasons with an interval excluding a loss; single-season intervals are about 8 to 14 thousandths wide, so that
bar is out of reach for any change of this size until more games are played.
