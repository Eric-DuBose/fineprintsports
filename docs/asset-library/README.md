# Asset library

Everything The Fine Print has made, each with a fixed number and one owner. `register.json` is the source; this file is
written from it by `python scripts/assets.py readme`, so don't edit the tables by hand.

## Rules

- **A new asset is added in the pull request that creates it:** `python scripts/assets.py add <type> "Name" --owner "Role"`,
  then `python scripts/assets.py readme`. A test fails when a new phone card or model whitepaper is missing.
- **Numbers never change and are never reused.** A retired asset stays listed with its status.
- **One entry per design.** Daily renders of a graphic are not new assets; they live under `graphics/`.
- **One owner each**, a role from `.claude/agents/README.md`. Write `No owner yet` rather than guess.
- **Locked** means Eric approved the layout. Repair defects freely; a design change needs his OK first.
- This repository is public, so links to private pages stay out of it.
- Types: `G` graphics, `V` videos, `A` articles, `M` models, `W` website and app, `B` brand and merch, `D` documents and pages.

## Graphics

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| G-001 | NHL Standings vs 3-2-1 | NHL | live | NHL Desk Editor | `build.py` | yes |
| G-002 | NHL Tonight | NHL | live | NHL Desk Editor | `tonight.py` | yes |
| G-003 | NHL Game Recap | NHL | live | NHL Desk Editor | `nhl/game/recap.py` | yes |
| G-004 | NHL Recap Card 1: Deserve to Win | NHL | live | NHL Desk Editor | `visual/phone/nhl_recap_cards.py` | yes |
| G-005 | NHL Recap Card 2: Where They Scored | NHL | live | NHL Desk Editor | `visual/phone/nhl_recap_cards.py` | yes |
| G-006 | NHL Recap Card 3: The Chances | NHL | live | NHL Desk Editor | `visual/phone/nhl_recap_cards.py` | yes |
| G-007 | NHL Recap Card 4: Every Shot in Order | NHL | live | NHL Desk Editor | `visual/phone/nhl_recap_cards.py` | yes |
| G-008 | NHL Preview 1: The Pick | NHL | live | NHL Desk Editor | `visual/phone/nhl_preview_cards.py` | yes |
| G-009 | NHL Preview 2: Little Things | NHL | live | NHL Desk Editor | `visual/phone/nhl_preview_cards.py` | yes |
| G-010 | NHL Preview 3: Where They Rank | NHL | live | NHL Desk Editor | `visual/phone/nhl_preview_cards.py` | yes |
| G-011 | NHL Preview 4: The Goalies | NHL | live | NHL Desk Editor | `visual/phone/nhl_preview_cards.py` | yes |
| G-012 | NHL Preview: Special Teams | NHL | retired | NHL Desk Editor | `visual/phone/nhl_preview_xg.py` |  |
| G-013 | NHL Roundup | NHL | not posting | NHL Desk Editor | `visual/phone/nhl_roundup.py` |  |
| G-014 | Deep Dive: Streak | NHL | on call | Analyst | `nhl/players/visuals.py` |  |
| G-015 | Deep Dive: Stat Sheet | NHL | on call | Analyst | `nhl/players/visuals.py` |  |
| G-016 | Deep Dive: Engines | NHL | on call | Analyst | `nhl/players/visuals.py` |  |
| G-017 | Deep Dive: Shot Maps | NHL | on call | Analyst | `nhl/players/visuals.py` |  |
| G-018 | Deep Dive: Shot Mix | NHL | retired | Analyst | `nhl/players/visuals.py` |  |
| G-019 | Deep Dive: Usage | NHL | on call | Analyst | `nhl/players/visuals.py` |  |
| G-020 | NHL Team Card | NHL | on call | NHL Desk Editor |  |  |
| G-021 | NHL Team Tide | NHL | on call | NHL Desk Editor |  |  |
| G-022 | NHL Team Lines | NHL | on call | NHL Desk Editor |  |  |
| G-023 | NHL Player Card | NHL | on call | Analyst |  |  |
| G-024 | NHL Player Card, Full Page | NHL | on call | Analyst | `nhl/players/card.py` |  |
| G-025 | NHL Five Best Defenses | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-026 | NHL Five Worst Defenses | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-027 | NHL Five Best Offenses | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-028 | NHL Five Worst Offenses | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-029 | NHL Five Best Special Teams | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-030 | NHL Five Worst Special Teams | NHL | on call | NHL Desk Editor | `nhl/rankings/cards.py` | yes |
| G-031 | NBA Standings | NBA | live | NBA Desk Editor | `nba/standings.py` | yes |
| G-032 | NBA Tonight | NBA | live | NBA Desk Editor | `nba/tonight.py` | yes |
| G-033 | NBA Game Recap | NBA | live | NBA Desk Editor | `nba/recap.py` | yes |
| G-034 | NBA Recap Card 1: Score and Story | NBA | live | NBA Desk Editor | `visual/phone/nba_recap_cards.py` | yes |
| G-035 | NBA Recap Card 2: Where the Points Came From | NBA | live | NBA Desk Editor | `visual/phone/nba_recap_cards.py` | yes |
| G-036 | NBA Recap Card 3: Biggest Swings | NBA | live | NBA Desk Editor | `visual/phone/nba_recap_cards.py` | yes |
| G-037 | NBA Recap Card 4: Deserved to Win | NBA | live | NBA Desk Editor | `visual/phone/nba_recap_cards.py` | yes |
| G-038 | NFL Standings | NFL | live | NFL Desk Editor | `nfl/weekly.py` | yes |
| G-039 | NFL Weekly Preview, page 1 | NFL | live | NFL Desk Editor | `nfl/weekly.py` | yes |
| G-040 | NFL Weekly Preview, page 2 | NFL | live | NFL Desk Editor | `nfl/weekly.py` | yes |
| G-041 | NFL Schedule Card 1: Game of the Week | NFL | live | NFL Desk Editor | `visual/phone/nfl_week.py` | yes |
| G-042 | NFL Schedule Cards 2 and 3: Every Game | NFL | live | NFL Desk Editor | `visual/phone/nfl_week.py` | yes |
| G-043 | NFL Schedule Card 4: Who Needs It Most | NFL | live | NFL Desk Editor | `visual/phone/nfl_week.py` | yes |
| G-044 | NFL Playoff Scenarios | NFL | retired | NFL Desk Editor | `nfl/weekly.py` |  |
| G-045 | NFL Game Preview | NFL | live | NFL Desk Editor | `nfl/game_preview.py` | yes |
| G-046 | NFL Game Recap | NFL | live | NFL Desk Editor | `nfl/recap.py` | yes |
| G-047 | Model vs Eric: The Scorecard | NFL | live | NFL Desk Editor | `nfl/scorecard.py` | yes |
| G-048 | The Eric Equation | NFL | not posting | NFL Desk Editor | `nfl/eric_strip.py` |  |
| G-049 | NFL Halftime Review | NFL | shelved | NFL Desk Editor |  |  |
| G-050 | NFL How They Play | NFL | shelved | NFL Desk Editor |  |  |
| G-051 | Denver Close Games | NFL | one-off | NFL Desk Editor |  |  |
| G-052 | NFL Power Rankings | NFL | substack | Editor-in-Chief |  |  |
| G-053 | NFL Team Card | NFL | substack | Editor-in-Chief |  |  |
| G-054 | NFL Luck Ledger | NFL | substack | Editor-in-Chief |  |  |
| G-055 | Denver Game by Game | NFL | substack | Editor-in-Chief |  |  |
| G-056 | NHL Calibration | NHL | on call | Statistician |  |  |
| G-057 | NBA Calibration | NBA | on call | Statistician |  |  |
| G-058 | NFL Calibration | NFL | on call | Statistician |  |  |
| G-059 | Army-Navy Preview | All | archived | Art Director |  |  |
| G-060 | NHL Phone Preview 1 | NHL | phone test | NHL Desk Editor | `visual/phone/nhl_preview.py` |  |
| G-061 | NHL Phone Preview 2 | NHL | phone test | NHL Desk Editor | `visual/phone/nhl_preview.py` |  |
| G-062 | NHL Phone Recap 1 | NHL | phone test | NHL Desk Editor |  |  |
| G-063 | NHL Phone Recap 2 | NHL | phone test | NHL Desk Editor |  |  |
| G-064 | NHL Phone Standings 1 | NHL | live | NHL Desk Editor | `visual/phone/live.py` | yes |
| G-065 | NHL Phone Standings 2 | NHL | live | NHL Desk Editor | `visual/phone/live.py` | yes |
| G-066 | NHL Phone Tonight 1 | NHL | live | NHL Desk Editor | `visual/phone/live.py` | yes |
| G-067 | NHL Phone Tonight 2 | NHL | live | NHL Desk Editor | `visual/phone/live.py` | yes |
| G-068 | NBA Phone Recap 1 (test) | NBA | phone test | NBA Desk Editor | `visual/phone/nba_recap.py` |  |
| G-069 | NBA Phone Recap 2 (test) | NBA | phone test | NBA Desk Editor | `visual/phone/nba_recap.py` |  |
| G-070 | NBA Phone Standings 1 | NBA | live | NBA Desk Editor | `visual/phone/live.py` | yes |
| G-071 | NBA Phone Standings 2 | NBA | live | NBA Desk Editor | `visual/phone/live.py` | yes |
| G-072 | NBA Phone Tonight 1 | NBA | live | NBA Desk Editor | `visual/phone/live.py` | yes |
| G-073 | NBA Phone Tonight 2 | NBA | live | NBA Desk Editor | `visual/phone/live.py` | yes |
| G-074 | NFL Phone Game Preview 1 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-075 | NFL Phone Game Preview 2 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-076 | NFL Phone Game Preview 3 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-077 | NFL Phone Game Preview 4 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-078 | NFL Phone Game Preview 5 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-079 | NFL Phone Game Preview 6 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-080 | NFL Phone Preview 1 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-081 | NFL Phone Preview 2 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-082 | NFL Phone Preview 3 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-083 | NFL Phone Preview 4 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-084 | NFL Phone Recap 1 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-085 | NFL Phone Recap 2 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-086 | NFL Phone Recap 3 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-087 | NFL Phone Recap 4 | NFL | phone test | NFL Desk Editor | visual/phone/ in draft PR 141 |  |
| G-088 | NFL Phone Standings 1 | NFL | live | NFL Desk Editor | `visual/phone/live.py` | yes |
| G-089 | NFL Phone Standings 2 | NFL | live | NFL Desk Editor | `visual/phone/live.py` | yes |
| G-090 | Who wins the Super Bowl? | NFL | live | NFL Desk Editor | `visual/phone/nfl_playoffs.py` | yes |
| G-091 | Who can clinch today | NFL | live | NFL Desk Editor | `visual/phone/nfl_playoffs.py` | yes |
| G-092 | NFL Playoff Paths (one card per team) | NFL | on call | NFL Desk Editor | `nfl/playoff_paths.py` |  |
| G-093 | NFL Single-Game Preview Cards (set of four) | NFL | live | NFL Desk Editor | `visual/phone/nfl_game_cards.py` |  |
| G-094 | NFL Recap Cards (set of four) | NFL | live | NFL Desk Editor | `visual/phone/nfl_recap_cards.py` |  |
| G-095 | NFL Playoff Whole Story card | NFL | on call | NFL Desk Editor | `nfl/playoff_story.py` |  |
| G-096 | NFL Live Playoff Picture card | NFL | live, for you only | NFL Live Picture | nfl/live_picture.py, visual/phone/nfl_live_picture.py |  |
| G-097 | NHL Worth-a-Post alert card | NHL | live, for you only | NHL Desk Editor | `nhl/game/talk.py` |  |
| G-098 | NHL Live xG look-in cards | NHL | on call | NHL Desk Editor | project files: live-xg/ |  |
| G-099 | NHL Christmas Wishes (five cards) | NHL | one-off | NHL Desk Editor | project files: nhl-christmas-wishes/ |  |
| G-100 | NHL Season Grade scorecards (32 teams) | NHL | one-off | Editor-in-Chief | project files: nhl-christmas-wishes/scorecards/ |  |
| G-101 | NBA Christmas Wishes graphic | NBA | one-off | Editor-in-Chief | project files: substack/nba-xmas/ |  |
| G-102 | NHL Most One-Sided Games card | NHL | one-off | NHL Desk Editor | project files: nhl-lopsided-2026-12-26/ |  |
| G-103 | Season Record card: you vs the model | NFL | one-off | NFL Desk Editor | project files: season-image/ |  |
| G-104 | NHL player value comparison figures | NHL | on call | Analyst | project files: player-cards/ |  |
| G-105 | NHL Coaching Change: Versus Expected | NHL | on call | NHL Desk Editor | `nhl/coaches/cards.py` |  |
| G-106 | NHL New Coach: Last Two Jobs | NHL | on call | NHL Desk Editor | `nhl/coaches/cards.py` |  |
| G-107 | NFL Chase for the No. 1 Pick card | NFL | on call | NFL Desk Editor | visual/phone/nfl_live_draft.py, visual/phone/nfl_week_end.py |  |
| G-108 | NFL Playoff Picture after Sunday card | NFL | on call | NFL Desk Editor | `visual/phone/nfl_week_end.py` |  |
| G-109 | NHL In-Progress vs. Last Game | NHL | on call | NHL Desk Editor | `nhl/lookin/story.py` |  |
| G-110 | NFL Playoff Race in four images | NFL | on call | NFL Desk Editor | `nfl/playoff_race.py` |  |
| G-111 | NBA trade card | NBA | live | NBA Desk Editor | `nba/trades/card.py` |  |
| G-112 | NHL hot player story card | NHL | live | NHL Desk Editor | `graphics/scheduled/nhl-mercuri-2026-12-29.png` |  |
| G-113 | NHL Head to Head | NHL | on call | NHL Desk Editor | `nhl/versus/versus.py` |  |
| G-114 | NHL Career in review | NHL | on call | NHL Desk Editor | `nhl/players/career.py` |  |
| G-115 | NHL trade market card | NHL | on call | NHL Desk Editor | `nhl/trades/card.py` |  |
| G-116 | NHL player rating card | NHL | on call | NHL Desk Editor | `nhl/players/rating_card.py` |  |
| G-117 | NBA Team Breakdown | NBA | draft | NBA Desk Editor | project files: nba-content/magic-breakdown-2026-12-29/ |  |
| G-118 | NHL player rating card, condensed for phones | NHL | on call | NHL Desk Editor | `nhl/players/rating_card.py` |  |
| G-119 | NHL career milestone page | NHL | on call | NHL Desk Editor | `nhl/players/milestone.py` |  |
| G-120 | NHL trade board, day two | NHL | on call | NHL Desk Editor | `nhl/trades/board.py` |  |
| G-121 | NHL player on waivers story card | NHL | on call | NHL Desk Editor | `graphics/scheduled/nhl-gibson-2027-01-01.png` |  |
| G-122 | NHL two-team comparison slide | NHL | on call | NHL Desk Editor | `nhl/players/team_compare.py` |  |

## Videos

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| V-001 | Video: This score makes no sense | NHL | published | Video Editor | project files: social/video-samples/ |  |
| V-002 | Video: Oilers second on chances | NHL | draft | Video Editor | project files: social/video-samples/ |  |
| V-003 | Video: Better team lost | All | sample | Video Editor | project files: social/video-samples/ |  |
| V-004 | Video: Replayed 100,000 times | All | sample | Video Editor | project files: social/video-samples/ |  |
| V-005 | Video: Guess the sport | All | shelved | Video Editor | project files: social/video-samples/ |  |
| V-006 | Video: Who's really in | NFL | shelved | Video Editor | project files: social/video-samples/ |  |

## Articles

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| A-001 | Welcome post | All | published | Editor-in-Chief | project files: substack/issue-0-welcome.md |  |
| A-002 | How I rank NFL teams | NFL | published | Editor-in-Chief | project files: substack/how-i-rank.md |  |
| A-003 | Who's real? NFL power rankings (issue 1) | NFL | published | Editor-in-Chief | project files: substack/issue-1-power-rankings.md |  |
| A-004 | NFL Luck Ledger draft | NFL | unused draft | Editor-in-Chief | project files: substack/issue-1-luck-ledger.md |  |
| A-005 | Christmas Day decides the AFC | NFL | published | Editor-in-Chief | project files: substack/nfl-wk16/ |  |
| A-006 | NHL Christmas wishes: Atlantic | NHL | scheduled for Dec 25 | Editor-in-Chief | project files: nhl-christmas-wishes/four-parts/ |  |
| A-007 | NHL Christmas wishes: Metropolitan | NHL | scheduled for Dec 25 | Editor-in-Chief | project files: nhl-christmas-wishes/four-parts/ |  |
| A-008 | NHL Christmas wishes: Central | NHL | scheduled for Dec 25 | Editor-in-Chief | project files: nhl-christmas-wishes/four-parts/ |  |
| A-009 | NHL Christmas wishes: Pacific | NHL | scheduled for Dec 25 | Editor-in-Chief | project files: nhl-christmas-wishes/four-parts/ |  |
| A-010 | NBA Christmas wishes | NBA | draft, publishing not confirmed | Editor-in-Chief | project files: substack/nba-xmas/article.md |  |
| A-011 | NFL Week 17 article | NFL | due Wed Dec 30 | Editor-in-Chief |  |  |
| A-012 | NHL East article | NHL | on hold | Editor-in-Chief | project files: substack/nhl-wk1/ |  |
| A-013 | NBA team report article | NBA | on hold until mid-January | Editor-in-Chief |  |  |

## Models

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| M-001 | NBA Four Factors in points | NBA | in use | Statistician | `docs/whitepapers/nba-four-factors.md` |  |
| M-002 | NBA Game of the Night score | NBA | in use | Statistician | `docs/whitepapers/nba-game-of-the-night.md` |  |
| M-003 | NBA Game prediction | NBA | in use | Statistician | `docs/whitepapers/nba-game-prediction.md` |  |
| M-004 | NBA Hollinger Game Score | NBA | in use | Statistician | `docs/whitepapers/nba-game-score.md` |  |
| M-005 | NBA In-game win probability and WPA | NBA | in use | Statistician | `docs/whitepapers/nba-in-game-win-probability.md` |  |
| M-006 | NBA team rating and pregame win chance | NBA | in use | Statistician | `docs/whitepapers/nba-power-ratings.md` |  |
| M-007 | NBA Pythagorean wins and Fine Print Rating | NBA | in use | Statistician | `docs/whitepapers/nba-pythagorean-fpr.md` |  |
| M-008 | NBA Season simulation | NBA | in use | Statistician | `docs/whitepapers/nba-season-simulation.md` |  |
| M-009 | NBA Shot quality | NBA | in use | Statistician | `docs/whitepapers/nba-shot-quality.md` |  |
| M-010 | NBA Swing and comeback rarity | NBA | in use | Statistician | `docs/whitepapers/nba-swing-rarity.md` |  |
| M-011 | NFL Deserve to Win | NFL | in use | Statistician | `docs/whitepapers/nfl-deserve-to-win.md` |  |
| M-012 | NFL expected points, EPA, field-goal make model and leverage index | NFL | in use | Statistician | `docs/whitepapers/nfl-expected-points.md` |  |
| M-013 | NFL player credit, impact and Player of the Game | NFL | in use | Statistician | `docs/whitepapers/nfl-player-credit.md` |  |
| M-014 | NFL rarity: upsets, comebacks and scorigami | NFL | in use | Statistician | `docs/whitepapers/nfl-rarity-upsets-scorigami.md` |  |
| M-015 | NFL recap QC gate and season sweep | NFL | in use | Statistician | `docs/whitepapers/nfl-recap-qc.md` |  |
| M-016 | NFL season simulation | NFL | in use | Statistician | `docs/whitepapers/nfl-season-simulation.md` |  |
| M-017 | NFL win probability (FP-WP) | NFL | in use | Statistician | `docs/whitepapers/nfl-win-probability.md` |  |
| M-018 | NHL 3-2-1 standings | NHL | in use | Statistician | `docs/whitepapers/nhl-321-standings.md` |  |
| M-019 | NHL Deserve to Win | NHL | in use | Statistician | `docs/whitepapers/nhl-deserve-to-win.md` |  |
| M-020 | NHL expected goals (FP-xG) | NHL | in use | Statistician | `docs/whitepapers/nhl-expected-goals.md` |  |
| M-021 | NHL Faceoff value | NHL | in use | Statistician | `docs/whitepapers/nhl-faceoff-value.md` |  |
| M-022 | NHL Fine Print metrics | NHL | in use | Statistician | `docs/whitepapers/nhl-fine-print-metrics.md` |  |
| M-023 | NHL Game of the Night score | NHL | in use | Statistician | `docs/whitepapers/nhl-game-of-the-night.md` |  |
| M-024 | NHL Game Score and the Fine Print Three Stars | NHL | in use | Statistician | `docs/whitepapers/nhl-game-score.md` |  |
| M-025 | NHL Goalie goals saved above expected (GSAx) | NHL | in use | Statistician | `docs/whitepapers/nhl-goalie-gsax.md` |  |
| M-026 | NHL Live win probability | NHL | in use | Statistician | `docs/whitepapers/nhl-live-win-probability.md` |  |
| M-027 | NHL player page numbers | NHL | in use | Statistician | `docs/whitepapers/nhl-player-stats.md` |  |
| M-028 | NHL player worth | NHL | in use | Statistician | `docs/whitepapers/nhl-player-worth.md` |  |
| M-029 | NHL Pregame win chance | NHL | in use | Statistician | `docs/whitepapers/nhl-pregame-win-chance.md` |  |
| M-030 | NHL re-sign cost | NHL | in use | Statistician | `docs/whitepapers/nhl-resign-cost.md` |  |
| M-031 | NHL season simulation and playoff odds | NHL | in use | Statistician | `docs/whitepapers/nhl-season-simulation.md` |  |
| M-032 | NHL Tonight scenarios | NHL | in use | Statistician | `docs/whitepapers/nhl-tonight-scenarios.md` |  |
| M-033 | NHL Offensive-zone time estimate | NHL | in use | Statistician | `docs/whitepapers/nhl-zone-time.md` |  |
| M-034 | NHL goalie skill | NHL | in use | Statistician | `docs/whitepapers/nhl-goalie-skill.md` |  |
| M-035 | App Play tab games | Multi | in test | Statistician | `docs/whitepapers/app-play-games.md` |  |
| M-036 | Last 5 adjusted for tonight's opponent | NHL | in test | Statistician | `nhl/lookin/opponent.py` |  |

## Website and app

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| W-001 | Site: NHL Home | NHL | site | Webmaster | `site/public/app/` |  |
| W-002 | Site: NHL Standings | NHL | site | Webmaster | `site/public/app/` |  |
| W-003 | Site: NHL Game | NHL | site | Webmaster | `site/public/app/` |  |
| W-004 | Site: NHL Team | NHL | site | Webmaster | `site/public/app/` |  |
| W-005 | Site: NBA Game | NBA | site | Webmaster | `site/public/app/` |  |
| W-006 | Site: NBA Standings | NBA | site | Webmaster | `site/public/app/` |  |
| W-007 | Site: NFL Game | NFL | site | Webmaster | `site/public/app/` |  |
| W-008 | Site: NFL Preview | NFL | site | Webmaster | `site/public/app/` |  |
| W-009 | Site: NFL Standings | NFL | site | Webmaster | `site/public/app/` |  |
| W-010 | Site: NFL Home | NFL | site | Webmaster | `site/public/app/` |  |
| W-011 | Site: Model Page | All | site | Webmaster | `site/public/app/` |  |
| W-012 | fineprintsports.com (private) | All | private | Webmaster | `site/` |  |
| W-013 | Interactive site prototype | All | prototype | Webmaster | `site/prototype/` |  |
| W-014 | The Fine Print iPhone and Android app | All | in development | Webmaster | `app/` |  |
| W-015 | App icon and splash screen | All | in development | App Designer | `app/assets/` |  |
| W-016 | Phone sign-in for X | All | live | Data Engineer | `site/functions/signin/x/` |  |
| W-017 | NHL Live Game Page | NHL | in development | Webmaster | `site/public/app/nhl-live.js` |  |
| W-018 | Beta Section | All | in development | Webmaster | `site/src/data/beta.ts` |  |
| W-019 | NHL Player Cards | NHL | in development | NHL Desk Editor | `nhl/players/cards.py` |  |

## Brand and merch

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| B-001 | Profile Icon | All | live | Art Director | `brand.py` |  |
| B-002 | X Header | All | live | Art Director | `assets/brand/make_x_header.py` |  |
| B-003 | Substack Banner | All | live | Art Director | `assets/brand/make_x_header.py` |  |
| B-004 | Substack Logo | All | live | Art Director |  |  |
| B-005 | Link Preview Card | All | site | Art Director |  |  |
| B-006 | Shirt logo: main brand | All | files ready | Public Relations and Merchandising | project files: merch/main/ |  |
| B-007 | Shirt logo: hockey | All | files ready | Public Relations and Merchandising | project files: merch/hockey/ |  |
| B-008 | Shirt logo: football | All | files ready | Public Relations and Merchandising | project files: merch/football/ |  |
| B-009 | Eric's voice guide | All | in use | Editor-in-Chief | `docs/voice/ERIC-VOICE.md` |  |
| B-010 | X Header, dark | All | files ready | Art Director | `assets/brand/x-header-dark.png` |  |
| B-011 | Bluesky Header, dark | All | files ready | Art Director | `assets/brand/bluesky-header-dark.png` |  |
| B-012 | Substack Banner, dark | All | files ready | Art Director | `assets/brand/substack-banner-dark.png` |  |

## Documents and pages

| No. | Name | Sport | Status | Owner | Where | Locked |
|---|---|---|---|---|---|---|
| D-001 | Design rules | All | in use | Art Director | `DESIGN.md` |  |
| D-002 | House writing style | All | in use | Copy Editor | `docs/voice/HOUSE-STYLE.md` |  |
| D-003 | Review path before anything goes public | All | in use | Editor-in-Chief | `docs/process/REVIEW-PATH.md` |  |
| D-004 | Game day change rules | All | in use | Data Engineer | `docs/process/GAME-DAY-CHANGES.md` |  |
| D-005 | Operations runbook | All | in use | Data Engineer | `RUNBOOK.md` |  |
| D-006 | Posting schedule | All | in use | Social Producer | `docs/POSTING-SCHEDULE.md` |  |
| D-007 | Game of the Night formula | All | in use | NHL Desk Editor | `GOTN.md` |  |
| D-008 | Game of the Night thread test | All | in use | Social Producer | `docs/process/GOTN-THREAD-TEST.md` |  |
| D-009 | Engagement playbook | All | in use | Social Producer | `docs/social/ENGAGEMENT-PLAYBOOK.md` |  |
| D-010 | Growth and money plan | All | in use | Strategist | `docs/strategy/GROWTH-AND-MONEY.md` |  |
| D-011 | Ideas backlog | All | in use | Ideas Lead | `docs/ideas/IDEAS-BACKLOG.md` |  |
| D-012 | Shelved ideas | All | in use | Ideas Lead | `docs/ideas/SHELF.md` |  |
| D-013 | Data sources and terms | All | in use | Rights and Compliance | `docs/data/SOURCES.md` |  |
| D-014 | Model change log | All | in use | Statistician | `docs/models/CHANGELOG.md` |  |
| D-015 | Monthly model refinement plan | All | in use | Statistician | `docs/models/REFINEMENT.md` |  |
| D-016 | Phone legibility standard | All | in use | Visual Editor | `docs/visual/VISUAL-EDITOR.md` |  |
| D-017 | Website visual research | All | in use | Web Designer | `docs/site/VISUAL-RESEARCH.md` |  |
| D-018 | Player deep dive template | All | in use | Analyst | `docs/players/DEEP-DIVE-TEMPLATE.md` |  |
| D-019 | Waiting on Eric | All | retired | Chief of Staff | private page |  |
| D-020 | Fine Print asset library | All | current | Art Director | private page |  |
| D-021 | Business review, December 2026 | All | current | Strategist | private page |  |
| D-022 | X vs Bluesky vs Instagram | All | reference | Strategist | private page |  |
| D-023 | X engagement plan | All | current | Social Producer | private page |  |
| D-024 | Asking better questions (two-week practice) | All | current | Social Producer | private page |  |
| D-025 | Instagram and TikTok launch plan | All | reference | Social Producer | private page |  |
| D-026 | Instagram and TikTok content plan | All | current | Social Producer | private page |  |
| D-027 | Game of the Night test plan | All | current | Social Producer | private page |  |
| D-028 | Model versions: post lookup | All | current | Statistician | private page |  |
| D-029 | How our win chances hold up | All | reference | Statistician | private page |  |
| D-030 | NHL phone-first mockups | All | reference | Visual Editor | private page |  |
| D-031 | NBA phone-first mockups | All | reference | Visual Editor | private page |  |
| D-032 | NFL phone-first mockups | All | reference | Visual Editor | private page |  |
| D-033 | Org map | All | live | Chief of Staff | project files |  |
| D-034 | Roster accuracy plan | all | live | Data Engineer | `https://claude.ai/artifact/XYzjUDZzfpApWxfEQ14tsx` |  |
