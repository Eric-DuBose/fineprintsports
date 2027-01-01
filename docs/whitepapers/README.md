# The Fine Print model registry

Every number we publish that comes from a model, not a box score. Each model gets a whitepaper in this folder with the
math, the assumptions, out-of-sample results and limitations. The shorter public Methods pages live in
`site/src/content/methods/`. When a model changes, update its paper and this table in the same pull request.

Full review Dec 9 2026: every model audited line by line and validated out of sample. Errors, fixes and the ranked
improvement list for each sport are in `review/nhl-findings.md`, `review/nba-findings.md` and `review/nfl-findings.md`.

## NHL

| # | Model | Code | Feeds | Whitepaper |
|---|---|---|---|---|
| 1 | FP-xG, expected goals per unblocked shot | `nhl/game/xg.py` | recap xG (all, 5v5), shot map, tonight xG share, pregame odds | [nhl-expected-goals.md](nhl-expected-goals.md) |
| 2 | Pregame win chance v3 (5v5 xG share, starting goalie GSAx, special teams, lineup vs usual, back-to-back, home ice; date-ordered, fit on all earlier games; v2 as fallback; injury-news number logged in shadow, Dec 12) | `nhl/game/pregame_v3.py`, `tonight.py`, `nhl/game/preview.py` | tonight card "win chance", Game of the Night closeness, preview score sim | [nhl-pregame-win-chance.md](nhl-pregame-win-chance.md) |
| 2b | Pregame win chance v2 (5v5 xG share only), fallback and recap prior | `nhl/game/pregame.py` | v3 fallback, recap puck-drop chance, live WP prior | [nhl-pregame-win-chance.md](nhl-pregame-win-chance.md), v3 review [review/nhl-pregame-v3.md](review/nhl-pregame-v3.md) |
| 3 | Live win probability v2.1 (score, time, effective skater edge, pregame prior; late one-goal leads, Dec 30) | `nhl/game/gamedata.py` (`fit_wp`) | recap "How it swung" | [nhl-live-win-probability.md](nhl-live-win-probability.md) |
| 4 | Deserve to Win, shot replay | `nhl/game/gamedata.py` (`replay`) | recap Deserve to Win meter and verdict | [nhl-deserve-to-win.md](nhl-deserve-to-win.md) |
| 5 | Goalie goals saved above expected (GSAx) and percentiles | `nhl/game/gamedata.py` (`goalie_line`) | recap goalie ridgelines | [nhl-goalie-gsax.md](nhl-goalie-gsax.md) |
| 6 | Game Score and the three stars | `nhl/game/gamedata.py`, `nhl/game/recap.py` | recap stars | [nhl-game-score.md](nhl-game-score.md) |
| 7 | Faceoff value (xG in the 20 seconds after a draw) | `nhl/game/gamedata.py`, `nhl/game/validate.py` | recap faceoff bottom line | [nhl-faceoff-value.md](nhl-faceoff-value.md) |
| 8 | Offensive-zone time estimate ("Tilting the Ice") | `nhl/game/gamedata.py` | recap | [nhl-zone-time.md](nhl-zone-time.md) |
| 9 | 3-2-1 standings | `build.py`, `history.py` | daily standings | [nhl-321-standings.md](nhl-321-standings.md) |
| 10 | Tonight scenarios (exhaustive what-can-change) | `scenarios.py` | tonight bullets, Game of the Night stakes | [nhl-tonight-scenarios.md](nhl-tonight-scenarios.md) |
| 11 | Game of the Night score | `gotn.py` | tonight card order and label | [nhl-game-of-the-night.md](nhl-game-of-the-night.md) |
| 11b | Season simulation and playoff odds (pregame v3 chances, rating shifts TAU 0.2, NHL tiebreakers, best-of-seven bracket, playoff scale 1; regular season backtested on 16 mornings, playoff series and rounds on 2021-22 to 2024-25, Dec 23) | `nhl/game/season_sim.py`, `site/scripts/export/nhl_deep.py`, `site/public/app/nhl-sim.js` | site /nhl/playoffs/ and team pages (no posts) | [nhl-season-simulation.md](nhl-season-simulation.md), backtest [review/nhl-season-sim-backtest.md](review/nhl-season-sim-backtest.md) |
| 11c | Re-sign cost v2.4 for skaters, v3 for goalies (one yearly price and length for a new deal, from his rank and what 501 signings since 2024 say it pays; goalies from 274 deals since 2010, workload, record and past pay; his play is aged to the day it starts, with the chance he is still in the league) | `nhl/contracts/resign.py` | on-demand player card contract table (not posted) | [nhl-resign-cost.md](nhl-resign-cost.md) |
| 11d | Player worth v1 (one season of a player's play in dollars: goals added from who was on the ice, wins above a freely available player, the league's cap money spread over its wins; goalies from [nhl-goalie-skill.md](nhl-goalie-skill.md), private cards only and provisional; walk-forward tests 2022-23 to Dec 22 2026, Dec 26) | `nhl/worth/worth.py` (`ratings.py`, `backtest.py`) | "What he is worth" on the on-demand player card, never above 20% of the cap (not posted) | [nhl-player-worth.md](nhl-player-worth.md) |

## NBA

| # | Model | Code | Feeds | Whitepaper |
|---|---|---|---|---|
| 12 | Pythagorean expected wins (xW, ±xW) and shrunk margin rating (FPR) | `nba/model.py` | standings ±xW; fallback pregame odds | [nba-pythagorean-fpr.md](nba-pythagorean-fpr.md) |
| 13 | Shared power rating and pregame win probability (one full-strength rating for recap, card and sim: past margins corrected for missing players, Dec 12) | `nba/models.py` (`rating`), `nba/predict.py` (`pregame`) | recap "Pregame win chance", fair odds and moneyline, tonight card, sim | [nba-power-ratings.md](nba-power-ratings.md) |
| 14 | Game prediction v3 (full-strength rating, home court, back-to-back, tonight's absences from the ESPN report valued by Game Score with minutes handed down the depth chart, projected score) | `nba/predict.py` | tonight card modeled winner and score, GOTN | [nba-game-prediction.md](nba-game-prediction.md) |
| 15 | Season simulation, 10,000 runs on the shared rating, long absences carried to their return dates | `nba/season_sim.py` | standings PROJ | [nba-season-simulation.md](nba-season-simulation.md) |
| 16 | In-game win probability and WPA | `nba/models.py` (`ingame`, `player_wpa`) | recap swing chart, player WPA | [nba-in-game-win-probability.md](nba-in-game-win-probability.md) |
| 17 | Shot quality (xFG by type and distance), expected points, Fine Print Margin | `nba/models.py` | recap shot-luck strip, tonight Fine Print Margin | [nba-shot-quality.md](nba-shot-quality.md) |
| 18 | Four Factors in points | `nba/models.py` | recap | [nba-four-factors.md](nba-four-factors.md) |
| 19 | Hollinger Game Score | `nba/models.py`, `nba/standings.py` | recap players, standings players of the week | [nba-game-score.md](nba-game-score.md) |
| 20 | Swing and comeback rarity | `nba/models.py` (`rarity`, `comeback`, `season_swings`) | recap How rare | [nba-swing-rarity.md](nba-swing-rarity.md) |
| 21 | NBA Game of the Night score | `nba/tonight.py` (`gotn_score`) | tonight order, live post order | [nba-game-of-the-night.md](nba-game-of-the-night.md) |

## NFL

| # | Model | Code | Feeds | Whitepaper |
|---|---|---|---|---|
| 22 | Expected points (EP/EPA, regularized v2), field goal make model | `nfl/models.py` | recap EPA, player lines, kicks | [nfl-expected-points.md](nfl-expected-points.md) |
| 23 | FP-WP v3.3, house win probability (separate model for the last 10:00 and a kneel-out rule, Dec 27; field goal tries priced from make and miss, and a second late fit for a team in the lead, Dec 29; a floor for a tied or barely trailing team that can run the clock down and kick, Jan 1) | `nfl/wp_model.py` | recap swing chart, WPA | [nfl-win-probability.md](nfl-win-probability.md) |
| 24 | Deserve to Win, play replay (v3) | `nfl/play_replay.py` | recap Deserve to Win, modeled final, The Verdict | [nfl-deserve-to-win.md](nfl-deserve-to-win.md) |
| 25 | Player credit and Player of the Game | `nfl/credit.py` | recap Player of the Game, player EPA and WPA | [nfl-player-credit.md](nfl-player-credit.md) |
| 26 | Recap QC gate | `nfl/qc.py`, `nfl/validate.py` | holds a recap that fails | [nfl-recap-qc.md](nfl-recap-qc.md) |
| 27 | Season simulation (ratings, playoff odds, seeds, likely scores, leverage, clinch flags) | `nfl/sim.py` (ratings carry-over in PR 91, QB-change flag, full NFL tiebreaks; per-quarterback value in shadow, Dec 12), `nfl/availability.py`, `nfl/pick_record.py` (write-once pick ledger) | Tuesday and Wednesday graphics, standings | [nfl-season-simulation.md](nfl-season-simulation.md) |
| 28 | Rarity: upsets, comebacks, scorigami | `nfl/recap.py`, `nfl/build_game_table.py` | recap How rare | [nfl-rarity-upsets-scorigami.md](nfl-rarity-upsets-scorigami.md) |

## Cross-sport method notes
Deserve to Win (NHL shot replay, NFL possession replay, NBA shot-quality margin) and rarity share one public page each:
`site/src/content/methods/deserve-to-win.md`, `rarity-upsets-scorigami.md`.
