# Game of the Night score

Model 11 in the registry. Code: `gotn.py` (weights in `W`), method notes in `GOTN.md`. Review: December 9, 2026.

## Summary
Every game on the slate gets a score out of 100 from seven parts: how strong both teams are, whether both are among
the league's best, what the standings can change tonight, a cross-conference bonus, how close the pregame win chance
is to even, streaks and a possible 3-2-1 flip, and national TV. The highest score is the default Game of the Night.
The score is a ranking of interest with hand-set weights, so there is no outcome to fit it to. The review checked that
it is computed as documented (13 of 13 archived nights since the current weights reproduce the logged totals exactly),
that every part stays in bounds, and what its inputs do. The closeness part depends on the pregame model. If that model
is missing, closeness counts 5 of 10 for every game, and since December 9, 2026 the run prints a warning when it happens.

## What it feeds
The Game of the Night label and the card order on the tonight graphic, the evening caption, and the recap's "Game of
the Night" kicker.

## Data
The morning standings snapshot, the scenario file for the slate (`out/scenarios.json`, archived in
`data/scenarios/`), the season results log (`data/history/games.csv`) for streaks, the slate's TV listings and the
pregame win chance from `tonight.py` (model 2).

## The model
For a game between away team $a$ and home team $h$, with points percentages $p_a, p_h$, league ranks by points
percentage $r_a, r_h$, $q = \min(p_a, p_h)$, home win chance $w$ in percent, and $\operatorname{clip}(x) = \min(1,
\max(0, x))$:

| Part | Max | Formula (`gotn.py:70-95`) |
|---|---|---|
| Quality | 20 | $20\,\operatorname{clip}\big((\tfrac12 \cdot \tfrac{p_a + p_h}{2} + \tfrac12 q - 0.40)/0.40\big)$ |
| Marquee | 25 | $25\,\operatorname{clip}\big((16 - \max(r_a, r_h))/12\big)$ |
| Stakes | 20 | $20\,\operatorname{clip}(0.75\,S_{\max} + 0.5\,S_{\min})$; per team $S$ = 0.6 if playoff status can change tonight, + 0.3 if first place can change, + $0.1\,\operatorname{clip}((\max R - \min R)/2)$ for other rank movement, capped at 1 |
| Cross-conference | 10 | East vs West only: $10\,\operatorname{clip}\big((q - 0.45)/0.25\big)$ |
| Closeness | 10 | $10\,\operatorname{clip}\big(1 - \lvert w - 50 \rvert / 25\big)$; 5 if $w$ is missing |
| Narrative | 10 | 4 if a 3-2-1 playoff flip is possible, plus for each team $\min\big(3, \max(W_s - 2, P_s - 4, L_s - 3, 0)\big)$ from its win, point and regulation-loss streaks; capped at 10 |
| Showcase | 5 | 5 on US national TV (anything but ESPN+) |

The weights are editorial judgments, tuned in November against picks the editors made by hand (`GOTN.md`). Leaning
quality and marquee on the weaker team keeps one great team from carrying a mismatch. Stakes come from the exhaustive
scenario engine (model 10), so "can change" means "changes in at least one combination of tonight's results".

## Assumptions
- `data/history/games.csv` is current (it is rebuilt by `history.py` earlier in the same morning run).
- The scenario file covers the same slate (checked: `gotn.py` exits if a game is missing).
- The pregame win chance is close to calibrated. The pregame win chance paper reports how close, season by season.

## Validation
There is no ground truth for "the most interesting game", so validation here means reproducibility and behavior
(`python nhl/review/gotn_review.py`, output `/tmp/nhl-review/gotn.md`).

| Check | Result |
|---|---|
| Recompute each archived night from `configs/tonight_D.py` and `data/scenarios/D.json`, compare top three totals with `logs/D.md` | 13 of 13 nights from Nov 25 (the v2 weights) to Dec 7 match exactly. Nov 17 to 24 were logged under the v1 weights and differ as expected. |
| Dec 8 and Dec 9 (first nights with our own pregame model) | Cannot be reproduced offline: the pregame model reads a git-ignored file. Recomputed without it, every game gets closeness 5 and the top totals fall from 58.0, 32.8, 30.0 to 54.3, 28.9, 25.8 (Dec 8) and from 31.4, 21.2, 13.2 to 27.4, 18.1, 9.5 (Dec 9). The top pick did not change on either night. |
| Bounds on 166 game scores | every part within $[0, \max]$ |

## Sanity checks
What the closeness part can do, using the walk-forward pregame probabilities from the pregame review on 2026-27
games:

| Pregame model | Mean closeness points | SD | Games with 8 or more of 10 |
|---|---|---|---|
| In use before December 9, 2026 (squeezed toward 50%) | 8.38 | 1.33 | 66% |
| Calibrated alternative ("multi" in the pregame paper) | 5.69 | 2.96 | 28% |

With the model in use before December 9, 2026 the part added 8 or 9 points to almost every game and so barely separated
them.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| Silent fallback: if `nhl/game/data/xg_model.pkl` is missing (it is git-ignored, so a fresh checkout has none) the pregame model raises, `tonight.py` prints "model unavailable" and keeps going, and `gotn.py` gives every game the "no line" closeness of 5. Picks can change on close nights with no error. (The tonight card itself would then crash in `modeled()` on a `None` win chance.) | `tonight.py:51-59`, `gotn.py:86` | could publish wrong | fixed Dec 9: `tonight.py` now stops with a clear message if the team stats cannot be built (they need the same xG pickle), and if only the win-chance fit fails it prints a WARNING to the log, leaves every win chance empty (never a partial slate) and labels the card "win chance unavailable". `gotn.py` prints a WARNING naming the games scored with half closeness credit |
| Closeness is driven by a pregame model that does not beat a points-percentage baseline and is compressed: in the walk-forward test 90% of its home win chances fell between 46% and 60%, and on Dec 8 all ten games were between 46% and 54%. | `nhl/game/pregame.py:67` | could publish wrong (ordering) | fixed Dec 9 with the pregame fix (E1): today's home chances now span 20% to 81% across all pairings, against 41% to 61% before |
| League ranks for Marquee break ties in points percentage by dictionary order. | `gotn.py:101` | cosmetic | fixed Dec 9: ties in points % break by points, then the NHL tiebreakers, then team abbreviation |

## Limitations
- The weights are opinions. They have been checked against editors' picks on 7 nights and against nothing else.
- Streaks use `data/history/games.csv` as it is on disk; if `history.py` has not run that morning the streaks are a day
  old.
- Stakes count possibilities, not probabilities; a one-in-a-thousand flip earns the same 0.6 as a likely one.

## Improvements
1. Make the missing-model case fail (about 15 minutes; prevents silent changes).
2. Feed closeness from a calibrated pregame model (comes with the pregame fix). Measured effect: the part's spread
   across games rises from SD 1.33 to 2.96 points.
3. Weight stakes by the scenario engine's share of combinations (`flip_share` and rank sets) instead of yes or no.
4. Log audience response per game (views, replies) next to the scores, so the weights can be fit to something real
   after a season. Not testable yet.

## How to reproduce
```
python nhl/review/pregame_review.py   # needed for the closeness table (about 6 minutes)
python nhl/review/gotn_review.py      # writes /tmp/nhl-review/gotn.md
```

## Version history
- v1 (Nov 21, 2026), v2 (Nov 25, 2026: Marquee added, Stakes and Quality 30 to 20, Cross-conference 15 to 10).
- Review (December 9, 2026): reproduction and behavior checks above; silent fallback logged.
- v2.1 (2026-12-09): loud fallback, deterministic league-rank ties. Closeness now reads the unpenalized pregame model, so logged scores from before Dec 10 will not reproduce exactly.
- 2026-12-09, later the same day: no change to `gotn.py`, but closeness now reads pregame model v2.0 (xG rating shrunk toward last season's, fit on all earlier seasons). Its chances are a little wider than v1.1's (walk-forward SD 0.119 against 0.097), so closeness separates games a little more. On December 9 the three home chances moved from 63.6%, 59.0% and 55.3% to 66.7%, 65.2% and 64.0%.
