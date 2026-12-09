# Swing and comeback rarity

Model 20 in the registry. Code: `nba/models.py` (`comeback`, `swing_profile`, `season_swings`, `rarity`), used by the
recap's "How rare" block and "Winner's low point" chip. Review: December 9, 2026. Review scripts:
`nba/review/gotn_rarity_check.py`, `ingame_check.py`, `ordering_fix_test.py`, `audit_checks.py`.

## Summary
For every final the recap measures how far the winner fell (its lowest win chance), how much the win chance moved over
the game and in the last five minutes, and the single biggest moment, then ranks the game against every final this
season ("Top 9%"). The ranking itself is plain counting and is computed correctly. Its quality depends on the in-game
model (model 16) and on the play-by-play: the 13 games with wrong scores and the 54 with scores that run backwards produce
false swings, and the cache that stores every game's profile never refreshes. Early in a season the ranking rests on a
few hundred games; against the 1,230 games of 2025-26 this season's distributions differ measurably for the low point and
total swing (Kolmogorov-Smirnov p 0.02 and 0.003), so the same game can rank several points differently depending on the
reference pool.

## What it feeds
The recap's "How rare" block (Comeback, Late drama, Biggest play, Seesaw, each as "Top N%"), the "Winner's low point"
chip ("50% · Down 2, 11:41 left. 285 of 341 winners got this low"), and the facts file's `rarity_top_pct` and `low`.

## Data
The in-game win probabilities of model 16 for every final this season, with each game's pregame margin from model 13
fitted on earlier games. For comparison, the same measures for 2025-26 from the sportsdataverse-data play-by-play.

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
| Winner's low point | 0.323 | 0.354 | 0.097 | 0.084 | 0.578 | 0.622 | 0.020 |
| Seesaw (total swing) | 5.39 | 5.88 | 2.54 | 2.33 | 8.02 | 9.03 | 0.003 |
| Late drama | 0.172 | 0.135 | 0.000 | 0.000 | 1.928 | 2.278 | 0.164 |
| Biggest play | 0.086 | 0.083 | 0.050 | 0.048 | 0.225 | 0.271 | 0.333 |
| Comeback (points) | 6 | 6 | 1 | 0 | 15 | 14 | 0.218 |

Winners whose chance fell below 10%: 10.8% this season, 11.6% in 2025-26. Comebacks of 15 or more: 37 games this season,
104 in 2025-26. A low point at this season's 5th percentile (5.1%) would be "Top 5%" against this season and "Top 6%"
against 2025-26.

The in-game model itself is validated in the model 16 paper (Brier 0.1489 on 2025-26 against 0.1633 for a score-and-time
model; close to calibrated below 10% and above 90%, the region the low point lives in).

## Sanity checks
Percentiles are between 0 and 1 and include the game itself, so the rarest game is "Top 1%" at most. The swing measures use
the same netting by clock as the recap's chart. The 50% low point on the Celtics-Hawks recap is a correct reading: the
winner never trailed by much, and 285 of 341 winners got at least that low, which the chip states.

## Errors found in this review
- Wrong play-by-play scores (findings 4) produce false swings and wrong low points and comebacks in up to 54 games;
  `comeback()` reads the raw scores directly. Could publish. Open; the fix is in `models.plays()`.
- The swing chart and therefore the low point start from a different pregame value than the header (findings 7). Open.
- The cache `nba/raw/swings.csv` is returned whenever it covers every game id (`nba/models.py:425-428`), so any change to
  the WP model or a corrected play-by-play file leaves stale values in "How rare" (findings 12). Could publish. Open.
- Cosmetic: the low-point chip gives the clock without the quarter ("11:41 left", `nba/recap.py:336`). Open.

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
