---
title: "Game of the Night score"
dek: "How we pick the one NHL game to watch each night, with a formula anyone can check."
sport: nhl
version: "2.1"
updated: 2026-12-09
order: 30
---

## Summary
Every game on the slate gets a score out of 100 from seven components. The highest score is the default Game of
the Night. Editors may override the pick when the top two are within 3 points or when the formula can't see
something important (a rematch, a milestone, a trade return), and every override is logged with a reason.

## Notation
For a game between teams $a$ and $h$, let $p_a, p_h$ be points percentages ($p = \text{PTS} / 2\,GP$), $r_a, r_h$ league ranks by points
percentage (1 = best; ties go to more points, then the NHL tiebreakers), $q = \min(p_a, p_h)$ the weaker team's points percentage, and $w$ the pregame home win
probability.

## Components

| Component | Max | Formula |
|---|---|---|
| Marquee | 25 | $25 \cdot \mathrm{clip}\!\left(\frac{16 - \max(r_a, r_h)}{12}, 0, 1\right)$: full when both teams are top 4, zero when the weaker is 16th or lower |
| Quality | 20 | $20 \cdot \mathrm{clip}\!\left(\frac{\tfrac12 \cdot \tfrac{p_a + p_h}{2} + \tfrac12 q - 0.400}{0.400}, 0, 1\right)$ |
| Stakes | 20 | $20 \cdot \min\!\left(1,\; 0.75\, S_{\max} + 0.5\, S_{\min}\right)$, where $S$ for each team is $0.6$ if a playoff spot can flip, $+0.3$ if first in the division is on the line, $+$ up to $0.1$ for other rank movement, all from the exhaustive scenario run |
| Cross-conference | 10 | East vs West only: $10 \cdot \mathrm{clip}\!\left(\frac{q - 0.450}{0.250}, 0, 1\right)$ |
| Closeness | 10 | $10 \cdot \mathrm{clip}\!\left(1 - \frac{\lvert w - 0.5 \rvert}{0.25}, 0, 1\right)$; 5 for every game when our pregame model is unavailable, with a warning in the log |
| Narrative | 10 | $+4$ if a 3-2-1 playoff flip is possible, plus for each team $\min\!\big(3,\ \max(W_s - 2,\ P_s - 4,\ L_s - 3,\ 0)\big)$ where $W_s, P_s, L_s$ are its current win, point and regulation-loss streaks; capped at 10 |
| Showcase | 5 | 5 if the game is on US national TV (anything other than ESPN+) |

## Calibration
The weights were set by judgment and tuned against editors' picks (see the backtest in `GOTN.md`). In v2 the
Marquee term was added because a matchup of two top-five teams should win the night even when little in the
standings can change. We will refit the weights against audience response (views, replies) once enough nights are
logged.

## Limitations
It is a ranking of interest, not a prediction. The stakes term depends on the scenario engine's tiebreakers (see
[3-2-1 standings](/methods/nhl-321-standings/)).

Changelog: v1 2026-11-21; v2 2026-11-25 (Marquee added, Stakes 30→20, Quality 30→20, Cross-conference 15→10);
v2.1 2026-12-09 (closeness uses the corrected pregame model, whose chances are no longer squeezed toward 50%; a missing
model is flagged instead of passing silently; rank ties broken by points).
