# Model changelog (patch notes)

Every change to a house model gets an entry here in the same pull request, newest first. One entry per revision:
what changed, why, the out-of-sample evidence (log loss or Brier, paired 95% interval against the model it replaces),
and whether it changes anything we post. Model numbers match the registry in docs/whitepapers/README.md.

Acceptance rule (Eric, Dec 9): a change ships only if it beats the current model on unseen games with a 95% paired
interval that excludes a loss. Anything that changes what gets posted, or when, needs Eric's OK before merge.

Format:

    ## YYYY-MM-DD · <sport> <model> vX -> vY · PR #
    - Change: ...
    - Why: ...
    - Evidence: <metric> old -> new on <seasons>, paired gain [95% interval]; script: <path>
    - Posts affected: none | <what changes on which graphic>; Eric OK: <date / card> or "not needed"
    - Rolled back if: <the check that would undo it>

---

## 2026-12-12 · NHL pregame v3.0 -> v3.1 (fast fixes after the Model Reviewer's BLOCK) · PR 111
- Change: projected starter on the second night of a back-to-back is the most used goalie other than last night's;
  slate() refuses when last night's starter is missing (card falls back to v2); past games that never finished are
  dropped before rest is counted; win chances shown as whole percents on every card, preview and caption (copycheck
  rounds or blocks decimals). New option pregame_v3.SEC_K (extra penalty on secondary inputs), left at 1.0.
- Why: Model Reviewer findings, docs/whitepapers/review/nhl-pregame-v3-reviewer.md. Eric chose "keep v3, fix fast".
- Evidence: back-to-back starter hit rate 21-33% -> 71-81%; production-like log loss +0.16 [-0.53, +0.95] thousandths
  (no measurable change). SEC_K 3 rejected: development seasons +1.84 [+0.03, +3.77] worse; tracked forward from Dec 13.
  Script: nhl/review/pregame_v3_retest.py.
- Posts affected: tonight card and previews show whole percents; posted numbers move about 1 point on back-to-back
  games. Eric OK: Dec 12, by card.
- Rolled back if: the forward test shows the backup projection or v3 worse than v2 with an interval excluding zero.

## 2026-12-12 · Review process: definition of done, Model Reviewer, daily model watch · PR (this one)
- Change: no model changed. Adds a fixed definition of done (docs/models/REFINEMENT.md), an independent Model Reviewer
  role (.claude/agents/model-reviewer.md) that grades every model change against it, and a daily model watch
  (scripts/model_watch.py, .github/workflows/model-watch.yml) that grades posted NHL win chances against results and
  the market and flags problems in the morning content check. tonight.py now logs what it posts to
  data/models/nhl_pregame_ledger.csv.
- Why: Eric (Dec 12) kept finding issues after "polished" reviews because the builder checked its own work against
  an average-only gate. Audit of the Dec 11 slate: v3 was 3 to 10 points more confident than the no-vig market on all
  four games (special teams and back-to-back stacking); season calibration fine (test-season slope 0.88 [0.68, 1.10]).
- Posts affected: none. Eric OK: Dec 12 in chat (the flag and the reviewer); special-teams test held for the Jan 2 run.

## 2026-12-12 · Data sources review · PR 108 (draft)
- Change: new data pull (pull/moneypuck.py, pull/odds.py, .github/workflows/data-pull.yml) and a terms review of the
  ten free sources in docs/data/SOURCES.md. No model changed.
- Why: Eric asked to add the free sources from Rusty Bill's list where they can improve accuracy.
- Evidence: MoneyPuck xG tested in NHL pregame v3 (nhl/review/moneypuck_review.py, docs/whitepapers/review/nhl-moneypuck.md).
  Swap house xG for MoneyPuck's: pooled test log loss +3.0e-3 [+1.0, +5.0] (worse). Add it: +0.1e-3 [-0.5, +0.7] (no gain).
  MoneyPuck 2020-21 as the first season's prior: -0.04e-3 [-0.07, -0.00], too small to justify the credit and terms. v3 unchanged.
- Posts affected: none.

## 2026-12-11 · NHL pregame win chance v2 -> v3 · PR 104
- Change: adds starting goalie GSAx, special teams xG, lineup vs usual (injuries, scratches) and back-to-back to v2's
  5v5 xG rating; refits every game date on all earlier dates.
- Evidence: walk-forward log loss 2026-27 .6513 vs v2 .6574, all seasons .6599 vs .6653; pooled test gain -5.3e-3
  [-8.4, -2.0]; worse on 2025-26 alone (+4.1 [-2.5, +10.6]). Script: nhl/review/pregame_v3_review.py.
- Posts affected: tonight card and previews. Eric OK: Dec 11, by card.

## 2026-12-09 · Upgrades across sports · PR 100
- NBA: one shared rating (models.rating) for recap, card and season sim; injury name matching.
- NHL: pregame v2 (shrink to last season, all earlier games); live win probability with the pregame prior.
- NFL: expected points v2 (regularized); SD_TOTAL 13.5; flat field-goal curve past the minimum; quarterback-change flag.
- Evidence: each beat the old model out of sample with a 95% interval excluding a loss (docs/whitepapers/review/).
- Dropped after testing: NBA sim without decay, NHL points %, NFL rating shock sd 4.

## 2026-12-09 · Error fixes across all 28 models · PR 99
- Fixes found in the full model review (docs/whitepapers/review/<sport>-findings.md). Eric OK: by card.
