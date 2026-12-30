# Game of the Night — how it's picked

One formula, scored the same way every day by `gotn.py`, so the pick is consistent and explainable.
The top score is the default Game of the Night. Weights live in one line (`W = ...` in gotn.py) and get tuned as we go.

## The score (100 points max) — v2

| Component | Max | What it measures | How it's computed |
|---|---|---|---|
| **Marquee** | 25 | A heavyweight matchup: two of the league's best | League rank by points % of the *lower-ranked* team: both in the top 4 = 25, sliding to 0 when the weaker team is 16th or lower |
| **Quality** | 20 | How good both teams are | Half the teams' average points %, half the weaker team's (so one great team can't carry a mismatch). .400 = 0, .800 = full |
| **Stakes** | 20 | What tonight can actually change | From the exhaustive scenario run, for each team: playoff spot can flip in/out (0.6), 1st in the division on the line (0.3), any other rank movement (up to 0.1). Bigger team's stakes count 75%, the other's 50% |
| **Cross-conference** | 10 | East vs West is rare (each pair meets twice a year) | Only for East–West games, scaled by the weaker team's points %: .450 = 0, .700+ = full |
| **Closeness** | 10 | A real contest | Win probability: 50/50 = 10, 75/25 or wider = 0. No line posted = 5 |
| **Narrative** | 10 | Reasons to care beyond the table | ★ 3-2-1 flip possible: +4. Each team, up to +3: win streak of 3+, point streak of 5+, or regulation skid of 4+ |
| **Showcase** | 5 | Most people can watch it | US national TV (anything other than ESPN+) |

## How to use it
1. Run `scenarios.py` for the slate, then `python3 gotn.py` (reads tonight.py and out/scenarios.json).
2. Set `GOTN` in tonight.py to the top game.
3. **Overrides are allowed**: if the top two are within 3 points, or something the formula can't see matters
   (a rematch, a milestone night, a trade return), pick by judgment and say why in the daily log.
4. **Thread days** (docs/process/GOTN-THREAD-TEST.md): if `graphics/gotn/<date>.json` names a game, that game is `GOTN` in
   tonight.py. Eric approved the question for that game; on any other pick the preview goes out without it.
5. The daily log records the top 3 scores and their breakdowns, so we can look back and tune.

## Backtest (v2)
| Date | v2 pick | Next | v1 pick | What we ran |
|---|---|---|---|---|
| Nov 17 | Edmonton at Florida 43.7 | Dallas at Vegas 39.6 | Edmonton at Florida | Ottawa at Winnipeg |
| Nov 18 | Montreal at New Jersey 39.5 | Colorado at Utah 37.5 | Colorado at Utah | Colorado at Utah |
| Nov 19 | Edmonton at Tampa Bay 68.4 | Montreal at Carolina 45.6 | same | Edmonton at Tampa Bay |
| Nov 21 | Edmonton at Carolina 64.7 | New Jersey at St. Louis 32.3 | same | Edmonton at Carolina |
| Nov 22 | Carolina at NY Rangers 47.6 | Edmonton at St. Louis 35.2 | same | Carolina at NY Rangers |
| Nov 23 | Minnesota at San Jose 29.8 | Anaheim at Seattle 29.7 | same | Minnesota at San Jose |
| Nov 25 | Carolina at Tampa Bay 52.2 | St. Louis at NY Islanders 46.6 | St. Louis at NY Islanders | Carolina at Tampa Bay (re-issued) |

## Change log
- 2026-11-21 v1: first version. Cross-conference bonus added at Eric's request, weighted against points,
  standings position and playoff impact rather than automatic.
- 2026-11-25 v2: Eric: Carolina at Tampa Bay (league's best record vs. a top-5 team) has to be the Game of the Night
  even with little standings movement. Added **Marquee** (25), quality now leans on the weaker team, stakes 30→20,
  quality 30→20, cross-conference 15→10. v1 had it 40.4 vs 62.4 for St. Louis at the Islanders; v2 has it 52.2 vs 46.6.
