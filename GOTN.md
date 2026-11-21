# Game of the Night — how it's picked

One formula, scored the same way every day by `gotn.py`, so the pick is consistent and explainable.
The top score is the default Game of the Night. Weights live in one line (`W = ...` in gotn.py) and get tuned as we go.

## The score (100 points max)

| Component | Max | What it measures | How it's computed |
|---|---|---|---|
| **Quality** | 30 | How good both teams are | Average points % of the two teams. .400 or worse = 0, .800 or better = full 30 |
| **Stakes** | 30 | What tonight can actually change | From the exhaustive scenario run, for each team: playoff spot can flip in/out (0.6), 1st in the division on the line (0.3), any other rank movement (up to 0.1). Bigger team's stakes count 75%, the other's 50% |
| **Cross-conference** | 15 | East vs West is rare (each pair meets twice a year) | Only for East–West games, scaled by the *weaker* team's points %: .450 = 0, .700+ = full 15. Two good teams get the full bonus; a mismatch gets little |
| **Closeness** | 10 | A real contest | Win probability: 50/50 = 10, 75/25 or wider = 0. No line posted = 5 |
| **Narrative** | 10 | Reasons to care beyond the table | ★ 3-2-1 flip possible: +4. Each team, up to +3: win streak of 3+, point streak of 5+, or regulation skid of 4+ (1 point per game past those marks) |
| **Showcase** | 5 | Most people can watch it | US national TV (anything other than ESPN+) |

## How to use it
1. Run `scenarios.py` for the slate, then `python3 gotn.py` (reads tonight.py and out/scenarios.json).
2. Set `GOTN` in tonight.py to the top game.
3. **Overrides are allowed**: if the top two are within 3 points, or something the formula can't see matters
   (a rematch, a milestone night, a trade return), pick by judgment and say why in the daily log.
4. The daily log records the top 3 scores and their breakdowns, so we can look back and tune.

## Backtest (first version)
| Date | Formula's pick | Next | What we ran |
|---|---|---|---|
| Nov 17 | Edmonton at Florida 53.6 | Ottawa at Winnipeg 53.2 | Ottawa at Winnipeg (near tie, judgment call) |
| Nov 18 | Colorado at Utah 48.7 | Montreal at New Jersey 29.0 | Colorado at Utah |
| Nov 19 | Edmonton at Tampa Bay 61.5 | Montreal at Carolina 38.0 | Edmonton at Tampa Bay |
| Nov 21 | Edmonton at Carolina 54.6 | New Jersey at St. Louis 46.5 | Edmonton at Carolina |

## Change log
- 2026-11-21 v1: first version. Cross-conference bonus added at Eric's request, weighted against points,
  standings position and playoff impact rather than automatic.
