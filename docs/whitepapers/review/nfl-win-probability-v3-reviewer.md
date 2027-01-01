# FP-WP v3 (model 23): Model Reviewer verdict, December 27, 2026

**PASS WITH CONDITIONS.** Shortened from the reviewer's report. Log loss differences are v3 minus v2.3; intervals are 95%, whole games resampled.

## Conditions and what was done

| Condition | Done |
|---|---|
| The kneel rule ignored field position; at its own 1 or 2 a leader cannot kneel three times | One yard of room is now required for each kneel, with tests at the own 2 and own 7 |
| The switch date assumes a merge before Monday's game | Merge planned for Monday, December 28, before 3 PM ET; a missing game date now comes from the schedule |
| Changelog and whitepaper with an honest selection history | Added, with the result without 2023 and a pre-registered test from December 28 on |
| `validate.py` left the season file on today's model (not a merge condition) | It now puts the file back |

## Definition of done

| # | Result | Note |
|---|---|---|
| 1 Beats the old model | Pass, fragile | Whole game −0.0010 (−0.0017 to −0.0003); 2023 carries much of the gain |
| 2 Calibrated each season | Fail, as does v2.3 | Whole-game intercept in 2024, bins in 2025 and 2026. Last 5:00 of one-score games passes every season |
| 3 No input runs away | Pass | The spread's late range fell from 3.27 to 2.12 logit |
| 4 Sharpness against the market | Not applicable | No in-game market number |
| 5 Real slate | Partial | Last-play field goals still too low |
| 6 Production matches the test | Pass | Same code path; no live-feed file was available to check |
| 7 No leakage | Pass on inputs | Scope chosen after the test seasons were scored |
| 8 Honest precision | Pass | Whole percents only |
| 9 Caveats listed | Fail at review | Since written in the whitepaper |

## Left for the January review

Last-play field goals, tied games inside 2:00, 6-point leads, fourth downs near the goal line, small clock steps, whole-game
calibration, and a plain average of the full-game and late models, which scored about the same with a tighter interval.

# v3.1, field goal tries: Model Reviewer verdict, December 29, 2026

**PASS WITH CONDITIONS.** Shortened from the reviewer's report.

| Condition | Status |
|---|---|
| Long kicks overrated: 48% said, 32% made from 63 yards or more | Done from 60 yards; the reviewer agreed with 60 over its own 55. Now 34% said |
| Changelog, whitepaper, registry and an amended forward test | Done |
| Eric's yes, a green run, and a merge before 3 PM ET | Tracked in the changelog and the pull request |
| NFL desk checks any listed swing just before a field goal try in Ravens at Bengals | Thursday, December 31 |

Left for January: third downs in field goal range for a leader, penalty snaps before a try, tying kicks at the gun, and a smoother
make curve near 60 yards. Whole-game calibration still fails check 2 of the definition of done, as it did in v3.

# v3.2, second late fit for the leader: Model Reviewer verdict, December 29, 2026

**PASS WITH CONDITIONS**, after two blocks the same morning. Shortened from the reviewer's reports.

| Round | Verdict | Why |
|---|---|---|
| Second fit for every team | Block | 2023 to 2026 gain not proven; last-minute numbers got more extreme for trailing teams |
| Leaders only | Block | The scope was chosen after seeing 2023 to 2026 |
| Leaders only, tested on 2010 to 2018 | Pass with conditions | Test fixed before its only run; no leakage found; the interval excludes a loss |

Conditions: Eric approves v3.2 knowing that training only on earlier seasons gives an interval that just includes a loss; keep
`stalled_before_try`; documents and checks done; merge before 3 PM ET; track v3.2 against v3.1 from December 31. Not checked: input
contributions, market sharpness, a full slate replay, a rendered recap.

# v3.3, run down and kick: Model Reviewer verdict, January 1, 2027

**PASS WITH CONDITIONS.** Shortened from the reviewer's report. The reviewer refit all nine 2010 to 2018 test seasons and matched all 2,218
saved predictions.

| Condition | Status |
|---|---|
| A penalty between the last kneel and the kick dropped the offense by up to 30 points for one snap | Done: fourth downs that are not the try are covered |
| The make curve gives 29% at 70 yards; the longest make since 2006 is 68 | Done: no make past 70 yards in this plan |
| Rerun the test and report both results | Done: −.0046 before the fixes, −.0043 after, both intervals below zero |
| Rebuild the 2022 to 2025 game table; changelog, whitepaper, registry, forward test | Done |
| Eric's yes, a green run, past recaps redrawn, and a merge before 3 PM ET Saturday | 9 of 9 recaps clean; the rest is tracked in the changelog and the pull request |

Left for January: see the January 1 list in docs/models/REFINEMENT.md. Not checked: the December 31 play-by-play itself, and a 2010 to 2018 fit trained only on earlier seasons.
The reviewer did not see the version after the two fixes.
