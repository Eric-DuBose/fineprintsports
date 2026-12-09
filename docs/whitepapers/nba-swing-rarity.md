# Swing and comeback rarity

Model 20 in the registry. Code: `nba/models.py` (`comeback`, `swing_profile`, `season_swings`, `rarity`), used by the
recap's "How rare" block and "Winner's low point" chip. Review: December 9, 2026. Review scripts:
`nba/review/gotn_rarity_check.py`, `ingame_check.py`, `ordering_fix_test.py`, `audit_checks.py`.

## Summary
For every final the recap measures how far the winner fell (its lowest win chance), how much the win chance moved over
the game and in the last five minutes, and the single biggest moment, then ranks the game against every final this
season ("Top 9%"). The ranking itself is plain counting and is computed correctly. Its quality depends on the in-game
model (model 16) and on the play-by-play. The review found that the 13 games with wrong scores and the 54 with scores
that ran backwards produced false swings, and that the cache storing every game's profile never refreshed; both were
fixed on December 9 (scores rebuilt from the scoring plays, cache keyed to the model constants). Early in a season the
ranking rests on a few hundred games; against the 1,230 games of 2025-26 this season's distributions differ measurably
for the low point and total swing (Kolmogorov-Smirnov p 0.015 and 0.002), so the same game can rank several points
differently depending on the reference pool.

## What it feeds
The recap's "How rare" block (Comeback, Late drama, Biggest play, Seesaw, each as "Top N%"), the "Winner's low point"
chip ("51% · Down 2, Q1 11:41. 282 of 342 winners got this low"), and the facts file's `rarity_top_pct` and `low`.

## Data
The in-game win probabilities of model 16 for every final this season, with each game's pregame margin from
`predict.pregame` (the shared rating of model 13 with back-to-backs and any cached injury report, from earlier games),
the same margin the game's recap uses, for every game from opening night. For comparison, the same measures for 2025-26 from the sportsdataverse-data play-by-play.

## The model
Plays at the same clock reading are netted into one moment. With $W_i$ the winner's win chance and $\Delta_j$ the net
change at moment $j$:

- low point: $L = \min_{t > 0} W_i$;
- seesaw: $S = \sum_j |\Delta_j|$;
- late drama: the same sum over moments in the fourth quarter's last five minutes and overtime;
- biggest play: $B = \max_j |\Delta_j|$;
- comeback: the largest deficit the winner overcame, from the running score.

For a game $x$ among the season's $n$ finals, its rarity is the share of games at least as extreme, for example
$p_L = \#\{g : L_g \le L_x\}/n$, shown as "Top $\max(1, \mathrm{round}(100 p))$%".

### Why these choices
Win-probability swings measure drama on a common scale across scores and game situations, the reason WP-based
excitement indices are used in several sports. Counting the share of games at least as extreme is an empirical
percentile with no distributional assumption, and it reads plainly.

## Assumptions
The in-game probabilities are calibrated enough that their swings mean the same thing in every game; this season's
finals are a fair reference pool.

## Validation
There is no outcome to forecast here, so the checks are on the inputs and on the stability of the percentiles
(`gotn_rarity_check.py`).

| Measure | Median 2026-27 (342 games) | Median 2025-26 (1,230) | 10th pct 26-27 | 10th pct 25-26 | 90th pct 26-27 | 90th pct 25-26 | KS p |
|---|---|---|---|---|---|---|---|
| Winner's low point | 0.327 | 0.357 | 0.082 | 0.079 | 0.686 | 0.709 | 0.209 |
| Seesaw (total swing) | 5.11 | 5.64 | 2.12 | 1.98 | 7.95 | 8.93 | 0.002 |
| Late drama | 0.178 | 0.135 | 0.000 | 0.000 | 1.905 | 2.275 | 0.172 |
| Biggest play | 0.083 | 0.082 | 0.046 | 0.044 | 0.226 | 0.268 | 0.824 |
| Comeback (points) | 6 | 6 | 1 | 0 | 15 | 14 | 0.265 |

Rerun on December 9 after the shared-rating upgrade (pregame margins from the shared rating, scaled by 16/11.5 in model
16; 2025-26 with the parametric copy of the same rating). With the earlier December 9 fixes only, the low point row read
0.324, 0.355, 0.096, 0.082, 0.610, 0.658 and p 0.015; before any fix, 0.323, 0.354, 0.097, 0.084, 0.578, 0.622 and p
0.020. The sharper pregame chances widen the low point's spread in both seasons and the two seasons now agree (p 0.21);
the seesaw is still lower this season than last.

Winners whose chance fell below 10%: 12.6% this season, 12.0% in 2025-26. Comebacks of 15 or more: 38 games this season,
104 in 2025-26. A low point at this season's 5th percentile (5.1%) would be "Top 5%" against this season and "Top 7%"
against 2025-26.

The in-game model itself is validated in the model 16 paper (Brier 0.1458 on 2025-26 against 0.1633 for a score-and-time
model; close to calibrated below 10% and above 90%, the region the low point lives in).

## Sanity checks
Percentiles are between 0 and 1 and include the game itself, so the rarest game is "Top 1%" at most. The swing measures use
the same netting by clock as the recap's chart. The 50% low point on the Celtics-Hawks recap was a correct reading: the
winner never trailed by much, and 285 of 341 winners got at least that low, which the chip stated. With the curve now
starting at the printed pregame chance it read 51%, 282 of 342; with the shared pregame margin it reads 54%, 262 of 342.
The Dec 8 Spurs-Grizzlies recap's low point is the tip itself (63.8%, tied at Q1 12:00), 297 of 342 winners lower.

## Errors found in this review
- Wrong play-by-play scores (findings 4) produce false swings and wrong low points and comebacks in up to 54 games;
  `comeback()` reads the raw scores directly. Could publish. Fixed Dec 9 in `models.plays()`, which every reader,
  `comeback()` included, now goes through: backwards games 54 to 0, finals off 13 to 1 (that game, 401910021, is held).
- The swing chart and therefore the low point started from a different pregame value than the header (findings 7).
  Fixed Dec 9; see the model 16 paper. Low points on the eight published recaps moved by 0.2 to 2.7 points.
- The cache `nba/raw/swings.csv` was returned whenever it covered every game id, so any change to the WP model or a
  corrected play-by-play file left stale values in "How rare" (findings 12). Could publish. Fixed Dec 9: each row now
  stores a key built from `SIGMA`, `SIGMA_LIVE`, `TAU_EXP`, `POSS_VAL` and a play-by-play cleaning version
  (`SWING_DATA_VERSION = 2`, the score rebuild), and the cache rebuilds when any of them differs.
- Cosmetic: the low-point chip gave the clock without the quarter ("11:41 left"). Fixed Dec 9: it now reads "Down 2,
  Q1 11:41". The same chip also said "Down" for the absolute margin even when the winner led at its low point; that
  happened in 3 of 342 games and now reads "Up" or "Tied" (`audit_checks.py`, `after_fix_dec9`).

## Limitations
In October and November the reference pool is small, and the 10% tails rest on a few dozen games. Seesaw and late drama
grow with the number of plays and overtime, so overtime games rank as dramatic almost automatically. All measures depend on
the in-game model's spread: a model that is too confident makes every swing look bigger.

## Improvements tested and proposed
- Use last season's games plus this season's as the reference pool until this season has 600 finals (the 2025-26
  measures are computed in `gotn_rarity_check.py`). Not yet wired in.
- Rebuild the cache when the model constants change (store them with the cache).
- Rebuild scores from scoring plays (model 16 paper), which removes every backwards step.

## How to reproduce
```
python -I nba/review/fetch_history.py
python nba/review/gotn_rarity_check.py      # about 2 minutes; does not touch nba/raw/
python nba/review/ordering_fix_test.py
```

## Version history
- 1.0 (Dec 2026): first version, written in the December 9 model review.
- 1.1 (Dec 9, 2026): score rebuild, pregame scaling, cache key and low-point chip fixed; validation table rerun.
- 1.2 (Dec 9, 2026): pregame margins from the shared rating (models 13 and 14) for every game, the same call the recap
  makes; the cache key now includes the back-to-back points and the home edge, and the data version is 3, so the cache
  rebuilt. Rarity table rerun.
