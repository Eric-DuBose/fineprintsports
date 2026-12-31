# NFL rarity: upsets, comebacks and scorigami

Version 1.3 (December 9, 2026: game table rebuilt on the refit FP-WP). Registry entry 28. Code: `nfl/recap.py`, `nfl/build_game_table.py`,
`nfl/data/scores_1920_1998.csv`. Review scripts: `nfl/review/rarity_review.py`.

## Summary

Every NFL recap says how unusual the game was. The header prints whether the final score is a scorigami (a score no
NFL or AFL game had ended with since 1920) or how many times it has happened. Hero callouts can rank the winner's
pregame chance against every decided game of the season and print the winner's lowest in-game chance. A rarity meter
shows the four most extreme of seven measures against every decided game since 2022. None of this is a fitted model:
each number is a count or an empirical share. The review checked the inputs and the counting. The scorigami history
is sound: the 1920 to 1998 file matches its source game for game, and the source agrees with nflverse on all 5,852
games of 1999 to 2020. The counting had three faults that put wrong text on graphics, all fixed December 9, 2026: an ordinal suffix bug that
printed "51TH" or "182TH" on 17 of this season's recaps, a scorigami count that included games played after the game
being recapped, and two different win-probability models feeding the upset and comeback lines on the same card.

Update, December 9: all six items are fixed. The suffix rule is right for every count, every "of 2026" number and the
meter's reference set count only games that kicked off no later than the recapped game, and the game table is rebuilt
from the house win probability, so the hero callout and the meter print the same pregame chance (57 of 62 cards
disagreed before, 0 now).

## What it feeds

| Graphic element | Code | Source of the number |
|---|---|---|
| Header line "SCORIGAMI · FIRST 27–5 FINAL SINCE 1920" or "NO SCORIGAMI · 72ND 34–17 FINAL SINCE 1920" | `recap.py` 886 to 889 | count of finals with the same (winner, loser) points |
| Hero callout "BIGGEST UPSET OF 2026", ranked | `recap.py` 104 to 107, 172 to 175 | house FP-WP at the opening kickoff |
| Hero callout "LOW POINT" | `recap.py` 181 to 182 | house FP-WP minimum |
| Hero callout "SCORIGAMI" | `recap.py` 925 | same count as the header |
| Rarity meter: upset, versus the spread, comeback, back-and-forth, blowout, shootout, defensive slog | `recap.py` 818 to 862 | `data/game_table.pkl`, house FP-WP since December 9 (nflverse `vegas_home_wp` before) |

## Data

* `nfl/data/scores_1920_1998.csv`: 10,958 regular-season and playoff finals, 1920 to 1998, from FiveThirtyEight's
  `nfl-elo-game` repository. AFL teams appear from 1960 (for example Buffalo, Denver and Kansas City are present in
  1965 and absent in 1959), so the set is NFL plus AFL.
* `nfl/raw/games.csv`: the nflverse schedule file (Lee Sharpe's `nfldata`), 7,469 finals from 1999 through Week 13 of 2026.
* `nfl/data/game_table.pkl`: one row per decided game from 2022 on (1,328 games: 282, 285, 285, 284 and 192 by season),
  built by `build_game_table.py` from nflverse play-by-play. Since December 9 every play carries the house win
  probability (`wp_model.apply`, the model on the recap's chart and hero line); before, it carried nflverse's
  market-informed `vegas_home_wp`. The FP-WP model was fit on 2016 to 2025, so the 2022 to 2025 rows are in sample;
  they are a reference distribution, not a test.

## The measures

Let $W_k$ be the winner's win probability before play $k$, with $k = 0$ the opening state, $s$ the closing point
spread (home favored when positive), $m$ the final home margin, and $\mathcal{R}$ the reference set. For a measure $X$
where larger is more extreme, the share printed for game $g$ is

$$\rho(g) = \frac{1}{|\mathcal{R}|}\sum_{h \in \mathcal{R}} \mathbf{1}\{X_h \ge X_g\},$$

and the inequality flips when smaller is more extreme. The card prints "Top $\max(1, \mathrm{round}(100\rho))$%" when
$\rho < 0.5$ and "Typical" otherwise. The game itself is in $\mathcal{R}$, so $\rho \ge 1/|\mathcal{R}|$.

| Measure | $X$ | Extreme is | Shown when |
|---|---|---|---|
| Upset | $W_0$ | low | winner's $W_0 < 0.5$ |
| Versus the spread | $\lvert m - s \rvert$ | high | always a candidate |
| Comeback | $\min_{k \ge 1} W_k$ | low | low point at least 5 points under $W_0$ |
| Back-and-forth | number of sign changes of $W_k - 0.5$ | high | at least one |
| Blowout | $\lvert m \rvert$ | high | margin of 14 or more |
| Shootout, defensive slog | combined points | high, low | always candidates |

The four candidates with the smallest $\rho$ are shown. The hero upset rank is the rank of $W_0$ among this season's
decided games that kicked off no later than this one (rank 1 is the lowest pregame chance that still won); the
meter's reference set $\mathcal{R}$ is cut the same way, so a recap rendered again later prints the same numbers.

A score is a scorigami when the count
$$n(a, b) = \#\{\text{finals } h : \max(H_h, A_h) = a,\ \min(H_h, A_h) = b\}$$
over all finals since 1920 that kicked off no later than this game, the game included, equals 1. This is Jon Bois's definition (Bois 2016).

Why counts and shares rather than a model: a share against real games is exact, needs no assumptions, and a reader can
check it. The cost is that the measures that use $W_k$ inherit the win-probability model's errors (see the FP-WP paper).

## Assumptions

* A tie is not a decided game and is left out of the reference set and of the upset rank.
* The pregame chance is the first model state of the game, the opening kickoff, which already includes the closing spread.
* Finals from 1920 to 1998 are taken from one source (FiveThirtyEight); there is no second pre-1999 source in the
  sandbox to compare against (we had no access to Pro-Football-Reference).

## Validation

Method: rebuild every input and every printed number for the 192 decided 2026 games and compare with an independent
computation (`python nfl/review/rarity_review.py /tmp/nfl-dl/nfl_games_538.csv`).

| Check | Result |
|---|---|
| Repo file vs FiveThirtyEight `nfl_games.csv` (git history of `nfl-elo-game`, commit f7d430b), 1920 to 1998 | 10,958 rows each, 0 differing score pairs |
| FiveThirtyEight vs nflverse, 1999 to 2020 (two independent sources) | 5,852 games each, 0 differing score pairs |
| Duplicate games in the 1920 to 1998 file | 0 |
| Distinct final scores through the 2025 season | 1,095 |
| Distinct final scores through Week 13 of 2026 | 1,102 |
| Scorigamis in 2026 so far (as of each game's date) | 7: 59-37 (CHI at CAR, Week 1), 39-22 (GB at MIN, Week 1), 43-36 (TEN at CIN, Week 8), 46-40 (SF at DAL, Week 10), 38-18 (PIT at CIN, Week 10), 51-30 (TEN at DAL, Week 11), 27-5 (DEN at PIT, Week 12) |

Scorigamis by season, 2016 to 2026: 5, 8, 8, 7, 12, 6, 3, 9, 7, 4, 7.

## Sanity checks

* Every 2026 game in `games.csv` with a score is in `game_table.pkl` (192 decided games, the tie excluded).
* The share $\rho$ is between $1/|\mathcal{R}|$ and 1 for every measure and every game.
* House and nflverse opening win chances for the winner differ by 2.6 points on average and by at most 7.4 points.
* After the rebuild (December 9), the game table's winner pregame chance equals the hero line's for all 192 games, and
  the meter and hero upset percentages agree on all 62 cards where both can appear. Over the 1,328 games the rebuild
  moved the winner's pregame chance by 2.4 points on average and the low point by 3.5; the house model crosses 50%
  more often (4.66 flips per game against 3.99), so back-and-forth shares shift.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| R1 | wrong text published | `recap.py` 889 | Ordinal suffix is "th" for every count ending in 1, 2 or 3 except 1 to 3 and 21 to 23, so "51TH", "33TH", "182TH". With today's counts 17 of the 192 decided 2026 recaps print a wrong suffix; across counts 2 to 399 the rule is wrong 21% of the time. | fixed Dec 9 (one `ordn` for every ordinal on the card); 0 wrong suffixes. Examples: "51TH" to "51ST", "33TH" to "33RD", "182TH" to "182ND" |
| R2 | could publish wrong | `recap.py` 886 | The scorigami count uses every game in `games.csv` with a score, including games played after the recapped game. A recap re-rendered later can lose its scorigami line or print a larger count. 43 of 193 games of 2026 would print a different count if rendered today. The upset rank, the swing rank and the meter's reference set had the same property. | fixed Dec 9: games that kicked off no later than this one. Against a re-render with the whole season, 44 of 192 scorigami counts change (none gains or loses the scorigami star) and 185 of 192 upset ranks change, 56 of them on games where the upset callout can show (2026 Week 2, New Orleans at Baltimore: 9th to 3rd, since 25 games had been played) |
| R3 | could publish wrong | `recap.py` 104 to 107 vs 829 to 831; 835 to 837 | Two pregame chances on one card: the hero upset callout uses house FP-WP, the meter's upset line uses nflverse `vegas_home_wp`. In 57 of the 62 games of 2026 where both lines are eligible the two printed percentages differ. The comeback line puts the house low point against a distribution of nflverse low points and gates on the nflverse pregame chance. | fixed Dec 9: `build_game_table.py` uses house FP-WP for every row; 0 of 62 cards disagree |
| R4 | cosmetic | `recap.py` 173 | Upset rank suffix gives "111ST", "112ND", "113RD". Only reachable late in a season and rarely in the top four callouts. | fixed Dec 9 with R1 |
| R5 | cosmetic | `recap.py` 913 to 915 | With a spread of exactly 0, the away team is treated as the favorite, so a home win in a pick'em prints "(upset)". No 2026 game has closed at 0. | fixed Dec 9: prints "(pick'em)" |
| R6 | documentation | `site/src/content/methods/rarity-upsets-scorigami.md` | The page says a game is called a comeback only when $\rho \le 0.10$. The code shows a "COMEBACK" cell whenever the low point is 5 points under the pregame chance and it ranks among the four rarest measures; the mean $\rho$ of 2026 comeback lines is 0.38. | fixed Dec 9: the page now says what the code does |

The exact fixes are in `docs/whitepapers/review/nfl-findings.md`.

## Limitations

* The meter's reference set starts in 2022, so "Top 3%" means 3% of about 1,300 games. Earlier seasons are available
  and could be added once the house model scores them.
* Back-and-forth, versus the spread and upset all read the closing spread (directly or through win probability).
  The spread is the market's number, not ours.
* Pre-1999 finals come from a single public source.

## Improvements

Tested in this review: none of the counting changes needs a model test; each fix is exact. (1) to (3) shipped on
December 9: the suffix fix, counting only games that kicked off no later than the recapped game, and the game table
rebuilt from house FP-WP. Still open: (4) extend the reference set back to 2016, which the play-by-play already covers.

## Reproduce

```
python nfl/review/common.py                       # caches nflverse play-by-play 2012-2026 under /tmp/nfl-review
git clone https://github.com/fivethirtyeight/nfl-elo-game.git /tmp/nfl-dl/elo
git -C /tmp/nfl-dl/elo show f7d430b:data/nfl_games.csv > /tmp/nfl-dl/nfl_games_538.csv
python nfl/review/rarity_review.py /tmp/nfl-dl/nfl_games_538.csv
```

## Version history

* 1.0 (December 7, 2026): methods page published.
* 1.1 (December 9, 2026): full review; history cross-checked; errors R1 to R6 logged.
* 1.2 (December 9, 2026): R1 to R6 fixed; game table rebuilt from house FP-WP; every rank and count as of the game.
* 1.3 (December 9, 2026): FP-WP was refit on the retrained EP model, so `python nfl/build_game_table.py` rebuilt all
  1,328 rows (2022 to 2026). Pregame chances moved by 0.3 points on average (at most 1.2), in-game low points by 0.8 on
  average (at most 10), and the count of 50% crossings changed in 403 games, mostly by one. No method changed.

## References

* Bois, J. (2016). Scorigami. SB Nation.
* Carl, S. and Baldwin, B. nflfastR and the nflverse data releases.
* FiveThirtyEight. nfl-elo-game: historical NFL game results (GitHub).
