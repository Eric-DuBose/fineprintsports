# The Fine Print model registry

Every number we publish that comes from a model, not a box score. Each model gets a whitepaper in this folder with the
math, the assumptions, out-of-sample results and limitations. The shorter public Methods pages live in
`site/src/content/methods/`. When a model changes, update its paper and this table in the same pull request.

Status: **review** = full audit under way (Dec 9 2026), **validated** = paper written and out-of-sample checks pass.

## NHL

| # | Model | Code | Feeds | Status |
|---|---|---|---|---|
| 1 | FP-xG, expected goals per unblocked shot | `nhl/game/xg.py` | recap xG (all, 5v5), shot map, tonight xG share, pregame odds | review |
| 2 | Pregame win chance (5v5 xG share, season and last 10, plus home ice) | `nhl/game/pregame.py`, `tonight.py` | tonight card "win chance", Game of the Night closeness | review |
| 3 | Live win probability v0 (score, time, skater edge) | `nhl/game/gamedata.py` (`fit_wp`) | recap "How it swung" | review |
| 4 | Deserve to Win, shot replay | `nhl/game/gamedata.py` (`replay`) | recap Deserve to Win meter and verdict | review |
| 5 | Goalie goals saved above expected (GSAx) and percentiles | `nhl/game/gamedata.py` (`goalie_line`) | recap goalie ridgelines | review |
| 6 | Game Score and the three stars | `nhl/game/gamedata.py`, `nhl/game/recap.py` | recap stars | review |
| 7 | Faceoff value (xG in the 20 seconds after a draw) | `nhl/game/gamedata.py`, `nhl/game/validate.py` | recap faceoff bottom line | review |
| 8 | Offensive-zone time estimate ("Tilting the Ice") | `nhl/game/gamedata.py` | recap | review |
| 9 | 3-2-1 standings | `build.py`, `history.py` | daily standings | review |
| 10 | Tonight scenarios (exhaustive what-can-change) | `scenarios.py` | tonight bullets, Game of the Night stakes | review |
| 11 | Game of the Night score | `gotn.py` | tonight card order and label | review |

## NBA

| # | Model | Code | Feeds | Status |
|---|---|---|---|---|
| 12 | Pythagorean expected wins (xW, ±xW) and shrunk margin rating (FPR) | `nba/model.py` | standings ±xW; fallback pregame odds | review |
| 13 | Ridge power ratings and pregame win probability | `nba/models.py` (`power`, `pregame_wp`) | recap "Pregame win chance", fair odds and moneyline | review |
| 14 | Game prediction (rating with shot-quality margin, home court, back-to-back, injuries, projected score) | `nba/predict.py` | tonight card modeled winner and score, GOTN | review |
| 15 | Season simulation, 10,000 runs with a fading preseason prior | `nba/season_sim.py` | standings PROJ | review |
| 16 | In-game win probability and WPA | `nba/models.py` (`ingame`, `player_wpa`) | recap swing chart, player WPA | review |
| 17 | Shot quality (xFG by type and distance), expected points, Fine Print Margin | `nba/models.py` | recap shot-luck strip, tonight Fine Print Margin, predict.py target | review |
| 18 | Four Factors in points | `nba/models.py` | recap | review |
| 19 | Hollinger Game Score | `nba/models.py`, `nba/standings.py` | recap players, standings players of the week | review |
| 20 | Swing and comeback rarity | `nba/models.py` (`rarity`, `comeback`, `season_swings`) | recap How rare | review |
| 21 | NBA Game of the Night score | `nba/tonight.py` (`gotn_score`) | tonight order, live post order | review |

## NFL

| # | Model | Code | Feeds | Status |
|---|---|---|---|---|
| 22 | Expected points (EP/EPA), field goal make model, Leverage Index | `nfl/models.py` | recap EPA, player lines, kicks | review |
| 23 | FP-WP, house win probability | `nfl/wp_model.py` | recap swing chart, WPA | review |
| 24 | Deserve to Win, possession replay | `nfl/dtw_model.py` | recap Deserve to Win | review |
| 25 | Player credit and Player of the Game | `nfl/credit.py` | recap Player of the Game, player EPA and WPA | review |
| 26 | Recap QC gate | `nfl/qc.py`, `nfl/validate.py` | holds a recap that fails | review |
| 27 | Season simulation (ratings, playoff odds, seeds, likely scores, leverage, clinch flags) | `nfl/sim.py` (ratings carry-over in PR 91) | Tuesday and Wednesday graphics, standings | review |
| 28 | Rarity: upsets, comebacks, scorigami | `nfl/recap.py`, `nfl/build_game_table.py` | recap How rare | review |

## Cross-sport method notes
Deserve to Win (NHL shot replay, NFL possession replay, NBA shot-quality margin) and rarity share one public page each:
`site/src/content/methods/deserve-to-win.md`, `rarity-upsets-scorigami.md`.
