# Asset library

Every graphic The Fine Print makes, the script that draws it and where it runs. Look here before changing or adding a graphic,
and update `register.json` and this table in the same pull request.

- **Locked** means Eric approved the layout. Repair defects freely; a design change needs his OK first.
- Shared parts: `brand.py` (masthead, marks), `templates/pressbox.css`, `visual/cards.py` (phone cards), `assets/logos/`, `assets/fonts/`.
- **Retired** and **archived** are done with; don't draw them again. **Shelved** pages may lend parts later: `docs/ideas/SHELF.md`.
- Images on file in the project (previews, Substack, phone tests) are marked "project files".

## NHL

| Id | Name | Status | Drawn by | Runs in | Locked |
|---|---|---|---|---|---|
| nhl-standings | NHL Standings vs 3-2-1 | live | `build.py` | post.yml (built in chat) | yes |
| nhl-tonight | NHL Tonight | live | `tonight.py` | post.yml (built in chat) | yes |
| nhl-recap | NHL Game Recap | live | `nhl/game/recap.py` | nhl-live.yml | yes |
| nhl-recap-card-1 | NHL Recap Card 1: Deserve to Win | live | `visual/phone/nhl_recap_cards.py` | nhl-live.yml | yes |
| nhl-recap-card-2 | NHL Recap Card 2: Where They Scored | live | `visual/phone/nhl_recap_cards.py` | nhl-live.yml | yes |
| nhl-recap-card-3 | NHL Recap Card 3: The Chances | live | `visual/phone/nhl_recap_cards.py` | nhl-live.yml | yes |
| nhl-recap-card-4 | NHL Recap Card 4: Every Shot in Order | live | `visual/phone/nhl_recap_cards.py` | nhl-live.yml | yes |
| nhl-preview-pick | NHL Preview 1: The Pick | live | `visual/phone/nhl_preview_cards.py` | nhl-preview.yml | yes |
| nhl-preview-little | NHL Preview 2: Little Things | live | `visual/phone/nhl_preview_cards.py` | nhl-preview.yml | yes |
| nhl-preview-ladder | NHL Preview 3: Where They Rank | live | `visual/phone/nhl_preview_cards.py` | nhl-preview.yml | yes |
| nhl-preview-goalies | NHL Preview 4: The Goalies | live | `visual/phone/nhl_preview_cards.py` | nhl-preview.yml | yes |
| nhl-preview-special | NHL Preview: Special Teams | retired | `visual/phone/nhl_preview_xg.py` | replaced by The Goalies, Dec 22 2026 |  |
| nhl-roundup | NHL Roundup | not posting | `visual/phone/nhl_roundup.py` | was nhl-preview.yml |  |
| nhl-deepdive-streak | Deep Dive: Streak | on call | `nhl/players/visuals.py` | by hand |  |
| nhl-deepdive-stats | Deep Dive: Stat Sheet | on call | `nhl/players/visuals.py` | by hand |  |
| nhl-deepdive-engines | Deep Dive: Engines | on call | `nhl/players/visuals.py` | by hand |  |
| nhl-deepdive-shotmaps | Deep Dive: Shot Maps | on call | `nhl/players/visuals.py` | by hand |  |
| nhl-deepdive-shotmix | Deep Dive: Shot Mix | retired | `nhl/players/visuals.py` |  |  |
| nhl-deepdive-usage | Deep Dive: Usage | on call | `nhl/players/visuals.py` | by hand |  |
| nhl-team-card | NHL Team Card | on call |  |  |  |
| nhl-team-tide | NHL Team Tide | on call |  |  |  |
| nhl-team-lines | NHL Team Lines | on call |  |  |  |
| nhl-player-card | NHL Player Card | on call |  |  |  |
| nhl-player-page-card | NHL Player Card, Full Page | on call | `nhl/players/card.py` | when Eric names a player | no |
| nhl-five-best-defense | NHL Five Best Defenses | on call | `nhl/rankings/cards.py` | by hand | yes |
| nhl-five-worst-defense | NHL Five Worst Defenses | on call | `nhl/rankings/cards.py` | by hand | yes |
| nhl-five-best-offense | NHL Five Best Offenses | on call | `nhl/rankings/cards.py` | by hand | yes |
| nhl-five-worst-offense | NHL Five Worst Offenses | on call | `nhl/rankings/cards.py` | by hand | yes |
| nhl-five-best-special | NHL Five Best Special Teams | on call | `nhl/rankings/cards.py` | by hand | yes |
| nhl-five-worst-special | NHL Five Worst Special Teams | on call | `nhl/rankings/cards.py` | by hand | yes |
| calib-nhl | NHL Calibration | on call |  |  |  |
| site-nhl-today | Site: NHL Home | site | `site/public/app/` | site-live.yml |  |
| site-nhl-standings | Site: NHL Standings | site | `site/public/app/` | site-live.yml |  |
| site-nhl-game | Site: NHL Game | site | `site/public/app/` | site-live.yml |  |
| site-nhl-team | Site: NHL Team | site | `site/public/app/` | site-live.yml |  |
| phone-nhl-preview-1 | NHL Phone Preview 1 | phone test | `visual/phone/nhl_preview.py` | test only |  |
| phone-nhl-preview-2 | NHL Phone Preview 2 | phone test | `visual/phone/nhl_preview.py` | test only |  |
| phone-nhl-recap-1 | NHL Phone Recap 1 | phone test |  |  |  |
| phone-nhl-recap-2 | NHL Phone Recap 2 | phone test |  |  |  |
| phone-nhl-standings-1 | NHL Phone Standings 1 | live | `visual/phone/live.py` | post.yml |  |
| phone-nhl-standings-2 | NHL Phone Standings 2 | live | `visual/phone/live.py` | post.yml |  |
| phone-nhl-tonight-1 | NHL Phone Tonight 1 | live | `visual/phone/live.py` | post.yml |  |
| phone-nhl-tonight-2 | NHL Phone Tonight 2 | live | `visual/phone/live.py` | post.yml |  |

## NBA

| Id | Name | Status | Drawn by | Runs in | Locked |
|---|---|---|---|---|---|
| nba-standings | NBA Standings | live | `nba/standings.py` | nba-daily.yml, nba-post.yml | yes |
| nba-tonight | NBA Tonight | live | `nba/tonight.py` | nba-daily.yml, nba-post.yml | yes |
| nba-recap | NBA Game Recap | live | `nba/recap.py` | nba-live.yml | yes |
| nba-recap-card-1 | NBA Recap Card 1: Score and Story | live | `visual/phone/nba_recap_cards.py` | nba-live.yml | yes |
| nba-recap-card-2 | NBA Recap Card 2: Where the Points Came From | live | `visual/phone/nba_recap_cards.py` | nba-live.yml | yes |
| nba-recap-card-3 | NBA Recap Card 3: Biggest Swings | live | `visual/phone/nba_recap_cards.py` | nba-live.yml | yes |
| nba-recap-card-4 | NBA Recap Card 4: Deserved to Win | live | `visual/phone/nba_recap_cards.py` | nba-live.yml | yes |
| calib-nba | NBA Calibration | on call |  |  |  |
| site-nba-game | Site: NBA Game | site | `site/public/app/` | site-live.yml |  |
| site-nba-standings | Site: NBA Standings | site | `site/public/app/` | site-live.yml |  |
| phone-nba-recap-ATL-DEN-1 | NBA Phone Recap 1, ATL at DEN | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-recap-ATL-DEN-2 | NBA Phone Recap 2, ATL at DEN | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-recap-DAL-PHI-1 | NBA Phone Recap 1, DAL at PHI | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-recap-DAL-PHI-2 | NBA Phone Recap 2, DAL at PHI | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-recap-POR-IND-1 | NBA Phone Recap 1, POR at IND | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-recap-POR-IND-2 | NBA Phone Recap 2, POR at IND | phone test | `visual/phone/nba_recap.py` | test only |  |
| phone-nba-standings-1 | NBA Phone Standings 1 | live | `visual/phone/live.py` | nba-post.yml |  |
| phone-nba-standings-2 | NBA Phone Standings 2 | live | `visual/phone/live.py` | nba-post.yml |  |
| phone-nba-tonight-1 | NBA Phone Tonight 1 | live | `visual/phone/live.py` | nba-post.yml |  |
| phone-nba-tonight-2 | NBA Phone Tonight 2 | live | `visual/phone/live.py` | nba-post.yml |  |

## NFL

| Id | Name | Status | Drawn by | Runs in | Locked |
|---|---|---|---|---|---|
| nfl-standings | NFL Standings | live | `nfl/weekly.py` | daily-graphics.yml | yes |
| nfl-schedule | NFL Weekly Preview, page 1 | live | `nfl/weekly.py` | daily-graphics.yml | yes |
| nfl-schedule-2 | NFL Weekly Preview, page 2 | live | `nfl/weekly.py` | daily-graphics.yml | yes |
| nfl-schedule-phone-gotw | NFL Schedule Card 1: Game of the Week | live | `visual/phone/nfl_week.py` | daily-graphics.yml | yes |
| nfl-schedule-phone-games | NFL Schedule Cards 2 and 3: Every Game | live | `visual/phone/nfl_week.py` | daily-graphics.yml | yes |
| nfl-schedule-phone-need | NFL Schedule Card 4: Who Needs It Most | live | `visual/phone/nfl_week.py` | daily-graphics.yml | yes |
| nfl-scenarios | NFL Playoff Scenarios | retired | `nfl/weekly.py` |  |  |
| nfl-preview | NFL Game Preview | live | `nfl/game_preview.py` | by hand, posted by post.yml | yes |
| nfl-recap | NFL Game Recap | live | `nfl/recap.py` | nfl-live.yml |  |
| nfl-scorecard | Model vs Eric: The Scorecard | live | `nfl/scorecard.py` | nfl-scorecard.yml, Tuesday 11:00 AM ET | yes |
| nfl-equation | The Eric Equation | not posting | `nfl/eric_strip.py` | nfl-live.yml draws it, nothing posts it |  |
| nfl-halftime | NFL Halftime Review | shelved |  |  |  |
| nfl-howtheyplay | NFL How They Play | shelved |  |  |  |
| nfl-denver | Denver Close Games | one-off |  |  |  |
| sub-rankings | NFL Power Rankings | substack |  |  |  |
| sub-teamcard | NFL Team Card | substack |  |  |  |
| sub-luck | NFL Luck Ledger | substack |  |  |  |
| sub-denver | Denver Game by Game | substack |  |  |  |
| calib-nfl | NFL Calibration | on call |  |  |  |
| site-nfl-game | Site: NFL Game | site | `site/public/app/` | site-live.yml |  |
| site-nfl-preview | Site: NFL Preview | site | `site/public/app/` | site-live.yml |  |
| site-nfl-standings | Site: NFL Standings | site | `site/public/app/` | site-live.yml |  |
| site-nfl-today | Site: NFL Home | site | `site/public/app/` | site-live.yml |  |
| phone-nfl-game-preview-1 | NFL Phone Game Preview 1 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-game-preview-2 | NFL Phone Game Preview 2 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-game-preview-3 | NFL Phone Game Preview 3 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-game-preview-4 | NFL Phone Game Preview 4 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-game-preview-5 | NFL Phone Game Preview 5 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-game-preview-6 | NFL Phone Game Preview 6 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-preview-1 | NFL Phone Preview 1 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-preview-2 | NFL Phone Preview 2 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-preview-3 | NFL Phone Preview 3 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-preview-4 | NFL Phone Preview 4 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-recap-1 | NFL Phone Recap 1 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-recap-2 | NFL Phone Recap 2 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-recap-3 | NFL Phone Recap 3 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-recap-4 | NFL Phone Recap 4 | phone test | `visual/phone/ in draft PR 141` | test only |  |
| phone-nfl-standings-1 | NFL Phone Standings 1 | live | `visual/phone/live.py` | daily-graphics.yml |  |
| phone-nfl-standings-2 | NFL Phone Standings 2 | live | `visual/phone/live.py` | daily-graphics.yml |  |
| phone-nfl-odds | Who wins the Super Bowl? | live | `visual/phone/nfl_playoffs.py` | nfl-cards.yml |  |
| phone-nfl-clinch | Who can clinch today | live | `visual/phone/nfl_playoffs.py` | nfl-cards.yml |  |
| phone-nfl-playoff-paths | NFL Playoff Paths (one card per team) | on call | `nfl/playoff_paths.py` | by hand |  |

## Brand

| Id | Name | Status | Drawn by | Runs in | Locked |
|---|---|---|---|---|---|
| brand-icon | Profile Icon | live | `brand.py` | by hand |  |
| brand-xheader | X Header | live | `assets/brand/make_x_header.py` | by hand |  |
| brand-subbanner | Substack Banner | live |  |  |  |
| brand-sublogo | Substack Logo | live |  |  |  |
| brand-og | Link Preview Card | site |  |  |  |

## Other

| Id | Name | Status | Drawn by | Runs in | Locked |
|---|---|---|---|---|---|
| armynavy | Army-Navy Preview | archived |  |  |  |
| site-model | Site: Model Page | site | `site/public/app/` | site-live.yml |  |
