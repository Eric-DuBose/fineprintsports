# Goalie goals saved above expected (GSAx)

Model 5 in the registry. Code: `nhl/game/gamedata.py:176-206` (goalie lines, league and own percentiles),
`nhl/game/recap.py:479-488` (the goalie call-out) and `recap.py:554-556` (the goalie table). Review: December 9, 2026.

## Summary
For each goalie in a recapped game we add up the FP-xG of the unblocked, non-empty-net shots he faced and subtract the
goals he allowed. A positive number means he stopped more than a league-average goalie would have on those chances.
The recap also ranks that night against every goalie start this season with 15 or more shots, and against the
goalie's own starts. The arithmetic matches the box score on every target game. The statistical point a reader should
know is that one game's GSAx is almost all shot-level chance: across 1,013 starts this season the spread of GSAx
(SD 1.49 goals) is no wider than chance alone would produce (1.56). Over a full season GSAx per shot is only weakly
repeatable (split-half r = 0.19). The number is a fair description of one night and a poor guide to the next one.

## What it feeds
The goalie table on the recap (saves, shots, GSAx, a percentile against this season's NHL starts and one against the
goalie's own starts), a candidate call-out when $|\mathrm{GSAx}| \ge 1.5$ (`recap.py:480`), and `goalies` in the facts
file (`recap.py:624-625`).

## Data
NHL play-by-play (each shot's goalie in net and FP-xG) and box score (saves, shots against, goals against). For this
review: every 2021-22 to 2026-27 game, with xG for each season from a model that never saw that season
(`nhl/review/common.py`, `oos_shots`).

## The model
For goalie $g$ in game $k$, let $S_{gk}$ be the unblocked, non-empty-net shots he faced (goals included) and
$\hat p_i$ the FP-xG of shot $i$. Then

$$
\mathrm{xGA}_{gk} = \sum_{i \in S_{gk}} \hat p_i, \qquad
\mathrm{GSAx}_{gk} = \mathrm{xGA}_{gk} - \sum_{i \in S_{gk}} y_i .
$$

The percentile against the league is

$$
\mathrm{pct}_{gk} = 100 \times \frac{1}{|L|} \sum_{(h, m) \in L} \mathbf{1}\{\mathrm{GSAx}_{hm} < \mathrm{GSAx}_{gk}\},
$$

where $L$ is every goalie start this season with at least 15 such shots (`gamedata.py:189-193`). The own percentile
does the same over the goalie's own 15+ starts this season and is shown once he has at least four
(`gamedata.py:206`, `recap.py:556`).

If the shots were independent with the stated probabilities, the goals a goalie allows would be a Poisson-binomial
count, so under pure chance

$$
\operatorname{Var}(\mathrm{GSAx}_{gk}) = \sum_{i \in S_{gk}} \hat p_i (1 - \hat p_i).
$$

That is the yardstick used below to ask how much of a game's GSAx is anything other than chance.

GSAx is the standard public way to separate a goalie's results from the quality of shots he faced; it inherits the
strengths and the blind spots of the xG model under it (see the FP-xG paper).

## Assumptions
- FP-xG is calibrated for the shots a goalie faces. It is close overall (2026-27 goals over xG 1.009) but runs high for
  tips, rebounds and shots within 10 feet (goals over xG 0.82, 0.84 and 0.91 in 2024-25 to 2026-27). Goalies who face
  many of those shots get credit for chances FP-xG rates too high.
- Shots are independent. A rebound exists only because the previous shot was saved, so the chance-only variance above
  is slightly too large.
- The goalie field in the play-by-play is the goalie in net for that shot.

## Validation
`python nhl/review/goalie_review.py` (output `/tmp/nhl-review/goalie.md`) and
`python nhl/review/recap_facts_review.py` (output `/tmp/nhl-review/recap_facts.md`).

Reconciliation on the 15 saved target games: goals against used by the model match the box score on all 34 goalie
lines.

How much of one game is chance? 2026-27 starts with 15+ shots:

| Measure | Value |
|---|---|
| Starts | 1,013 |
| Mean GSAx | +0.049 |
| SD of GSAx | 1.493 |
| SD expected from shot-level chance alone | 1.563 |
| Share of variance beyond chance | about 0% |
| Appearances under 15 shots, ranked against the 15+ distribution | 30 |

The observed spread is slightly smaller than chance alone predicts, which fits the rebound point above. On this
evidence a single start's GSAx is a description of what happened and carries almost no information about the goalie
beyond that night.

Is it a skill over a season? Goalie-seasons with 1,000 or more unblocked shots faced, 2021-22 to 2025-26:

| Measure | GSAx per shot | Unblocked save % |
|---|---|---|
| Odd games vs even games, same season (263 goalie-seasons) | r = 0.187 | r = 0.223 |
| One season vs the next (163 pairs) | r = 0.059 | r = 0.153 |

Both measures are weakly repeatable. Raw save percentage repeats a little better, most likely because it also carries
the team's shot quality allowed, which persists from season to season; GSAx removes that. This review does not settle
how much of either is goalie skill.

## Sanity checks
- The league mean GSAx per start is near zero (+0.049 out of sample), as it should be for a calibrated model.
- Example: NYR@CAR (game 2026020490), D. Garand faced 7.01 expected goals and allowed 6, so +1.01 GSAx (73rd
  percentile) on a night he gave up six.

## Errors found in this review

| Error | Where | Severity | Status |
|---|---|---|---|
| The xG model used for the percentiles is trained on every season since 2021-22 and on this season's other games, so every other start in the league distribution is scored in sample. Compared with out-of-sample xG, each start's GSAx moves by 0.116 on average and its league percentile by 2.2 points (largest 15). | `gamedata.py:86`, `live.py:117` | could publish a wrong number (percentile shifts of a few points) | fixed Dec 9: `gamedata.py` and `live.py` train on the documented window (three completed seasons plus the current season to date, without the game being recapped). The league pool is still scored by a model that saw the current season's other games, so it is out of sample for tonight's game only |
| The own-season percentile counts tonight's start in its own denominator, so a goalie's best start of the season shows below 100 (for example 90th of 10 starts). | `gamedata.py:206` | cosmetic | fixed Dec 9: the own-season percentile compares tonight with his other starts only |
| Starts with fewer than 15 shots (30 this season) are ranked against the 15+ distribution, where a short relief outing lands near the middle by construction. | `gamedata.py:191-195` | cosmetic | fixed Dec 9: no league or own percentile under 15 unblocked shots faced; the recap prints a dash and says so in its note |

## Limitations
- Shot quality comes only from public play-by-play: no screens, no pre-shot passes, no goalie position.
- One game is too short to say anything about a goalie's ability. The recap wording ("saved 30 of 32, 1.6 goals
  better than expected") describes the night and should stay that way.
- The rink a game is played in affects recorded shot distances, which flows into xGA.

## Improvements
1. Train the xG model on the documented window (see the FP-xG paper). Removes the in-sample percentile shift
   measured above. Under an hour.
2. Drop tonight's start from the own-season percentile denominator (minutes).
3. If a goalie talent number is ever published, shrink season GSAx toward zero by its split-half reliability
   (0.19 at the shot volumes above); not built.

## How to reproduce
```
python nhl/review/xg_review.py          # caches the production-style xG used in section 3
python nhl/review/goalie_review.py      # /tmp/nhl-review/goalie.md
python nhl/review/recap_facts_review.py # reconciliation, /tmp/nhl-review/recap_facts.md
```

## Version history
- 1.0 (Dec 7, 2026): first version with the recap.
- Review (December 9, 2026): chance share, repeatability, in-sample percentile effect.
- 1.1 (2026-12-09): documented xG window; percentile pool follows the game's own season (was fixed to 2026-27); no percentile under 15 shots; own percentile excludes tonight.
