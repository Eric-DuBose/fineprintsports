# NFL recap QC gate and season sweep

Version 1.2 (December 9, 2026: season sweep rerun on the retrained EP and FP-WP). Registry entry 26. Code: `nfl/qc.py` (the checks), `nfl/recap.py` 1099 to
1101 (calls them), `nfl/live.py` 95 to 99 (holds the post), `nfl/validate.py` (weekly gates and the season sweep).
Review scripts: `nfl/review/qc_sweep.py`, `nfl/review/qc_review.py`.

## Summary

Every NFL recap runs eight groups of checks before it can post; a failure holds the post for a person. The review ran
the season sweep on all 192 decided 2026 games with the current models, without touching tracked files, and got the
published result: 190 pass, 2 held (Jayden Daniels in Week 9 and Caleb Williams in Week 12, both on the house EPA
vs nflverse EPA check), 9 games with warnings. The 98% gate passes (99.0%). The review then measured how close every
game came to each numeric threshold. The "chart ends at the result" check could not fail before December 9, because
`recap.py` writes the final result into the series it checks; the gate now also holds a recap whose last modeled snap
comes with more than two minutes left in regulation. The EPA comparison
binds through its relative clause: 12 player lines differ from nflverse by more than 6 points, 2 of them fail. The
two holds are real model problems (EP spikes, see the EP paper), so on this season the gate did its job. The weekly
`validate.py` run also grades the saved win probability model on this season's games; past seasons and Deserve to Win
are read from saved results.

Update, December 9: after the regularized EP model shipped and FP-WP was refit on it (EP and FP-WP papers),
`python nfl/validate.py --retrain` passed every gate and the sweep went to 191 of 192. Daniels clears; Williams is
still held, and that gap is no longer an EP spike (below).

## What it feeds

The post/hold decision for every NFL recap (`live.py` 95 to 99 sets status "held: model QC (...)";
`social/post.py` refuses a held recap), the `qc` block of `nfl/raw/facts/<game>.json`, and the weekly
`nfl/VALIDATION.md`.

## Data

The 2026 season through Week 13: 193 games with a final score, 192 decided (one tie, left out of this sweep). Each game is
rebuilt by `recap.py` with `NO_RENDER=1` from the git-ignored caches, after rescoring the season with the house EP and
FP-WP models (`refresh.score()`).

## The model

The gate is a set of rules. For game $g$ with header score $(H, A)$, player credit table $\mathcal P$, Player of the
Game $j^\*$, scrimmage plays $\mathcal K$ and FP-WP series $\{W_t\}$, the post is held when any of these holds
(`qc.py` line numbers):

1. Score (15 to 18): the last play-by-play running score differs from $(H, A)$.
2. Player of the Game (21 to 26): $j^\*$ is on the losing team, has $E_{j^\*} \le 0$ or $W_{j^\*} \le 0$, or has
   no name.
3. EPA against nflverse (30 to 36): for any passer, rusher or receiver with house EPA sum $h$ and nflverse EPA sum
   $n$ on the same plays,
   $$\big(|h - n| > 6 \ \wedge\ |h - n| > 0.5 \max(|h|, |n|)\big) \ \vee\ \big(\operatorname{sgn} h \ne \operatorname{sgn} n \ \wedge\ |h| > 3 \ \wedge\ |n| > 3\big),$$
   or any offensive player's EPA is outside $\pm 40$ (line 48).
4. Team EPA (51 to 53): $|\sum_{k \in \mathcal K_t} e_k| > 60$ for either team.
5. Win probability (56 to 60): any $W_t$ not finite or outside $[0,1]$; the last $W_t$ not equal to the result;
   fewer than 60 points.
6. Swing plays (63 to 65): not 3 to 5, or a kneel among them.
7. Drive strip (68): a possession without an outcome label.
8. Deserve to win (71 to 72): outside $[0,1]$ or fewer than 12 possessions. Since Dec 22, 2026 also: Deserve to win, The Verdict
   and the modeled final must favor the same team.
9. The rendered page (`page()`, Dec 22, 2026): no cut-off text, nothing over the footer, no text under 14 px.

Warnings (logged, not held): a big receiving or rushing line with a touchdown and negative EPA and no lost fumble,
no play moving WP by 2 points, a winner's deserve-to-win under 5%, a tie.

`validate.py` adds three season gates: FP-WP held-out Brier within 0.005 of nflverse's market WP, AUC at least 0.83
and calibration within 0.08 (lines 37 to 46); Deserve to Win replay spread 0.85 to 1.15 per season and rest-of-season
error within 0.05 points of the score (Dec 22, 2026; before that, agreement with the result); and at least 98% of the season's decided games passing the gate above (line 81).

The design follows a simple principle: test what would be embarrassing in public, and compare the house numbers with
an independent public model where one exists (nflverse EPA, Baldwin 2021), since a large disagreement on the same
plays is more often a data or model error than a difference of opinion.

## Assumptions

* nflverse EPA is a fair referee for the house EPA on a single player's plays. It is a different model, so a gap can
  be the house model being right; the gate holds the post for a person to decide.
* The play-by-play final score is correct (check 1 compares two fields of the same feed; the official score check is
  upstream in the data pull).
* Thresholds were set by hand on Dec 8, 2026 after the Week 13 Lamb recap. They are not fit to anything.

## Validation

### Season sweep (`qc_sweep.py`)

| Measure | Result |
|---|---|
| Decided games | 192 |
| Pass | 190 (99.0%; gate 98%) |
| Held | 2026_09_LA_WAS: Jayden Daniels house EPA −11.6 vs nflverse −5.5 (passer); 2026_12_CHI_DET: Caleb Williams +12.3 vs +4.8 (passer) |
| Games with a warning | 9 |
| Sweep time | 694 s with 3 workers |

This matches the methods page's second pass of Dec 8 (190 pass, the same two holds).

### Season sweep after the EP upgrade (`validate.py --retrain`, December 9)

| Measure | Result |
|---|---|
| Decided games | 192 |
| Pass | 191 (99.5%; gate 98%) |
| Held | 2026_12_CHI_DET: Caleb Williams house EPA +11.3 vs nflverse +4.8 (passer) |
| Cleared | 2026_09_LA_WAS: Jayden Daniels −5.6 vs −5.5 (was −11.6) |
| Games with a warning | 8 |
| FP-WP gates | 2025 Brier 0.1597 vs 0.1581, 2026 0.1579 vs 0.1552, 2026 to date 0.1579 vs 0.1552; all pass |
| Deserve-to-win gates | unchanged (the model does not use EP); pass |

The Williams gap of 6.5 points is now spread over his 48 plays: the largest single-play gap is 2.3 points (a sack at
his own 2 with 1:26 left in the first half, house −0.4 vs nflverse −2.7) and no play involves an implausible
safety chance. The house model values that game's passing more than nflverse does across the board, so the hold is a
real disagreement between two models for a person to look at, not a known fault.

### Warnings

| Game | Warning |
|---|---|
| 2026_03_ATL_GB | Christian Watson: 7 rec, 96 yds, 1 TD but EPA −0.5 |
| 2026_05_CLE_NYJ | Braelon Allen: 24 carries, 116 yds, 1 TD but EPA −3.3 |
| 2026_06_TEN_IND | winner deserve-to-win only 2% |
| 2026_08_MIN_DET | Jahmyr Gibbs: 24 carries, 153 yds, 1 TD but EPA −3.1 |
| 2026_08_ATL_TB | Bucky Irving: 27 carries, 170 yds, 1 TD but EPA −5.1 |
| 2026_09_BUF_MIN | James Cook: 31 carries, 107 yds, 1 TD but EPA −4.2 |
| 2026_10_WAS_NYG | Stefon Diggs: 6 rec, 83 yds, 1 TD but EPA −0.8 |
| 2026_11_ARI_KC | no play moved win probability by 2 points |
| 2026_12_PHI_DAL | winner deserve-to-win only 5% |

Negative EPA on a 100-yard rushing day with a touchdown is common in EP models: many short gains on early downs lose
expected points even when the yards add up. These are warnings by design.

### How close games came to each threshold (`qc_review.py`)

| Check | Threshold | 2026 result |
|---|---|---|
| 3a EPA gap, 5,031 player lines | rule above | 2 fail; 12 lines with a gap over 6, 26 over 5, 67 over 4 (in 56 games); median gap 0.54, 90th percentile 1.90, 99th 4.25 |
| 3a largest gaps that pass | | four passer lines with gaps of 8.0 to 8.5 points pass because each total is large (+17.7 vs +9.2, −23.3 vs −15.0, +28.3 vs +20.3, −25.0 vs −17.1) |
| 4 team EPA | ±60 | largest 37.5 |
| 5 WP points | at least 60 | fewest 133 |
| 5 ends at the result | exact | always equal, since `recap.py` writes the result in |
| 5 last model state | two minutes left in regulation (since December 9) | every regulation game's last model state is within 47 seconds of the end; 12 overtime games |
| 8 winner DTW | warning under 0.05 | 2 games; 32 winners under 0.5 |

House minus nflverse EPA per passer line has mean +0.06 and standard deviation 2.5 points: no overall bias, and the
held lines are in the tails.

## Sanity checks

* Check 2 can fail only through the fallback in `pick_potg` (`credit.py` 170 to 172), because the main rule already
  requires positive EPA and WPA on the winning side; the review found no 2026 game that reached the fallback.
* The sweep in the review ran the same `recap.py` code path as `validate.py` with the same environment
  (`NO_RENDER=1`, one thread per process); only the game-table rebuild was skipped.
* Are the two holds right? Both come from house EP spikes near a goal line late in a half (EP paper, E1). In the EP
  review's like-for-like refit, the regularized EP candidate B brings Daniels within the threshold (−7.1 vs −5.5) and
  leaves Williams outside it (+11.3 vs +4.8), so B would cut the holds from two to one on that measure. The shipped
  model did exactly that (sweep above).

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| Q1 | could publish wrong | `qc.py` 58 to 59, `recap.py` 205 and 1101 | `final_home_wp` is `ser[-1][1]`, and `recap.py` 205 appends the exact result to `ser`, so "ends at the result" is always true. A feed cut off mid-fourth-quarter passes check 5 if it has 60 points. | fixed Dec 9: `qc.py` fails a game whose last modeled snap is in regulation with more than 120 s left. Season sweep after the fix: 190 of 192 pass, the same two holds as before, so no false holds |
| Q2 | cosmetic | `nfl/validate.py` 62, `refresh.py` 99 to 104 | The sweep runs `refresh.py --no-download`, which rewrites the tracked `nfl/data/game_table.pkl`. A Tuesday validation leaves the tree dirty. | fixed Dec 9: `validate.py` rescores in-process, rebuilds this season's table rows for the sweep and puts the tracked `game_table.pkl` back byte for byte on exit (also on a crash); only `VALIDATION.md` changes |
| Q3 | cosmetic | `nfl/validate.py` 37 to 56 | The FP-WP and DTW gates read `wp_validation.json` and `dtw_validation.json` and recompute only with `--retrain`. A weekly run checks old numbers. Same as W4 and D1 in those papers. | partly fixed Dec 9: every run now adds a row scoring the saved FP-WP on this season's decided games so far, with the same gates (2026, 192 games: Brier 0.1579 vs 0.1552, AUC 0.851, calibration gap 0.058, pass). The DTW gate still reads its saved JSON; changing what it tests (D1) is held for Eric |
| Q4 | cosmetic | `recap.py` 1056 | `from playwright.async_api import async_playwright` runs even with `NO_RENDER=1`, so the sweep needs a browser stack it never uses. | fixed Dec 9 |

## Limitations

* Check 3a compares with another model, not with truth. It catches a house model that strays from nflverse; it does
  not catch an error both models share.
* The relative clause lets gaps up to 8.5 points through on big totals. That is deliberate, and four 2026 lines sit
  there; a person reading those games would see two quarterbacks rated quite differently by the two models.
* The thresholds are hand-set. With no labeled set of "bad recaps", the false-hold and missed-error rates are
  unknown. The evidence so far is one known bad recap (Week 13 Lamb, v1 rules), which the gate would have held, and
  two holds in the first sweep. Daniels traced to an EP fault that is now fixed; Williams is still held, as a real
  disagreement between two models.
* Graphics checks (layout, caption length, final score in the caption) live in `live.py` and were not swept here.

## Improvements

| Idea | Measured | Verdict |
|---|---|---|
| Replace the vacuous end-of-series test with a last-state time test (120 s) | 0 of 192 games would fail; catches truncated feeds | ship |
| Ship EP candidate B (EP paper) | in the refit, Daniels moves inside the threshold, Williams stays outside | shipped Dec 9; sweep 191 of 192 |
| Absolute-only EPA rule (gap over 6 fails) | 12 games would be held instead of 2 | keep the current rule: the 10 extra lines have the same sign in both models and nflverse totals of 9.1 points or more in size, and there is no labeled set to show they are errors |
| Have `validate.py` recompute the FP-WP and DTW gates weekly on the current season | not timed | proposed |

## Reproduce

```
python nfl/review/qc_sweep.py         # ~12 min; /tmp/nfl-review/qc_sweep.json (rescoring writes git-ignored caches only)
python nfl/review/qc_review.py        # ~1 min; /tmp/nfl-review/qc_review.json, qc_epa_gaps.pkl
```

## Version history

* 1.2 (Dec 9, 2026): sweep rerun after EP candidate B and the FP-WP refit: 191 of 192 pass, Williams still held.
* 1.1 (Dec 9, 2026): Q1, Q2 and Q4 fixed, Q3 partly (FP-WP to-date row). A recap whose game has no pregame
  spread now stops with a "HOLD:" message and is not drafted (see W1 in the FP-WP paper).
* 1.0 (Dec 8, 2026, PR 70): gate added after the Week 13 Cowboys at Seahawks recap; first sweep found the
  feed-order bug (8 games), second sweep 190 of 192.

## References

* Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. *Open Source Football.*
