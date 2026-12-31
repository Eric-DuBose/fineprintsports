# House style — "Press Box"

Every graphic in this project (NHL and, later, MLB) uses this look. The source of truth is
`templates/style.css` + `templates/pressbox.css`; this page is the summary for anyone (or any agent)
building a new chart.

The list of every graphic, with its script and whether Eric has locked the layout, is in
[docs/asset-library/README.md](docs/asset-library/README.md).

## Palette
| Token | Hex | Use |
|---|---|---|
| Paper | `#F4EFE6` | Page and panel background (cream newsprint) |
| Ink | `#1A1612` | Headlines, rules, primary text |
| Muted | `#6E655A` | Labels, column headers, footnotes |
| Accent red | `#B4361B` | The "what-if" metric (3-2-1), kicker line, ★ flags, slip arrows |
| Navy tint | `#1F3A5F14` | Background band behind the official points (PTS) column |
| Navy | `#1F3A5F` | The "official" metric (PTS) |
| Green | `#1E7A4C` | Climb arrows / positive change |
| Out shade | `#1A16120B` + 3px `#1A161299` left edge | Teams outside a playoff spot (official) |

Team names, NHL and NBA (Eric, Dec 22 2026): only exact colors a reader can see in that team's logo, never a darkened, brightened
or borrowed shade. The lists and the rule are in `logo_ink.py`. Two teams that would look alike: one takes its second logo color, or black
if it has none; when both would be black, one uses its logo's gold, silver or ice blue, darkened until it reads.
NFL names keep `nfl/inks.py` and `team_colors.py`. `tests/test_team_colors.py` checks every NHL, NBA and NFL matchup.
Logos beside names on the Tonight pages are drawn from `assets/logos_tight` (empty border cut off, `scripts/tight_logos.py`) at 40 px on a
full card, so thin outlines don't gray the main color. A mark that is too small stops matching its text (St. Louis).

## Tonight pages (NHL and NBA)
One layout, `tonight_page.py` (approved Dec 22 2026). Modeled winner: logo, full name, xx.x%. Small rows: logo and city. Every full card has
a callout for both teams; the page stops if one is missing. Full cards: every game up to 4, 3 for 5 or 6 games, 2 for 7 to 11, 1 for 12 or more.

## Type
- **NHL and NFL standings** (Eric, Dec 22 2026) are Inter throughout, with dark text on every row: `templates/nhl_standings.css` and `ST_CSS` in `nfl/weekly.py`. The NFL standings use the uncropped logos (`assets/logos/nfl_full`) and print odds as plain numbers.
- **NBA standings** player rows (Eric, Dec 22 2026): the player's team logo, large stat line, a small season curve with the game marked, and its rank and percentile large beside it.
- **Display serif:** Lora 700 — headline, division names, team names. Leaders and the hero name in *italic*.
- **Body sans:** Inter — kicker, numbers, labels, footer. Tabular numerals for every stat column.
- Kicker: Inter 800, letter-spaced caps in Accent red, phrased as a question ("What if…?").
- Headline pattern: `<Real thing> vs <What-if>` with the what-if in Accent red, "vs" in muted italic serif.

## Structure
- 4:5 portrait, 1200×1500 CSS px rendered at 2× (2400×3000) — fits X, Bluesky, Instagram uncropped.
- Header: kicker → headline left; date (serif) + "Games through …" right; double rule underneath.
- Panels: no boxes or rounded corners — a 4px Ink rule on top, thin rules between rows.
- Panel header: group name left, leader name right at the same size, stat line under the leader.
- Team logos (NFL first; Eric accepted the trademark risk, Dec 12 2026) sit beside the team name, never replacing it, at 22-28 px in tables. Files: assets/logos/nfl/ (nflverse squared_logos). No other icons. Set FP_LOGOS=0 to render without them. NHL and NBA logos (official league files) were added Dec 12 to standings and tonight graphics via `brand.team_logo(sport, abbr, px)`; files in assets/logos/nhl and assets/logos/nba. NFL, NHL and NBA recaps carry them in the record line under the headline.
- Footer: legend/method on the left, column key + data source on the right, small muted Inter.

## NHL game recap (approved by Eric, Dec 22 2026)

- One 8.5 x 11 page (2400 x 3106 px), never longer. Inter only (the logo keeps Lora). `nhl/game/recap.py`, comparisons from `nhl/game/league.py`.
- Winner first in the headline with record and points centered under each name; away on the left or in rows, home on the right or in columns everywhere else.
- Order: headline, winner's logo with one story sentence, How it swung, Deserve to win (score grid), Where they scored (rink), The chances, Every shot in order, Three stars, Goaltenders.
- The chances: each number gets one comparison that suits it. Percentile among all team games this season (xG, zone time, time in the lead); whole numbers above or below an average game (high-quality chances, inner-slot shots); share of that team's own goals or xG (power play, faceoffs); the team's own season average (faceoffs won, win impact). A darker chip is a better number.
- Panel headers 19 px, content 14.5 px, column headers 13 px, notes 12 to 13 px. No oversized stats except the Deserve to win percentage.
- Never write that a team deserved or did not deserve the result.

## NFL game recap (approved by Eric, Dec 22 2026)

- One 2400 x 3106 page. Inter only (the logo keeps Lora). `nfl/recap.py`, Deserve to win from `nfl/play_replay.py`.
- One text scale on the whole page: 14 px notes, 17 px names and values, 22 px callouts, 34 px hero numbers, 44 px title. When a game runs long only the spacing gives way, never the text. `nfl/qc.py` holds a page with cut-off or smaller text.
- Order: headline and line, one story sentence or two, four callouts (one short line each), How it swung, Deserve to win (score grid, modeled final shaded, real final outlined), Drive by drive, the swing plays, How rare (top three), The matchups (QB, RB, WR1, WR2, TE, DEF, ST), Who won it (Player of the Game, three biggest win-chance movers per team), The Verdict.
- Deserve to win, the modeled final and The Verdict come from one set of play values. Never two models on one page.
- Team text in exact logo colors (`logo_ink.py`); clashes use the second logo color, then black.
- No "everyone else" row for the rest of the team: a balancing number reads as if teammates hurt the team.

## NBA game recap (approved by Eric, Dec 22 2026)

- One 2400 x 3000 page. Inter only (the logo keeps Lora). `nba/recap.py`, percentages from `nba/models.py`.
- Order: headline, How it swung (small chart, four biggest swings) beside Deserved to win, How rare, Where it was won (court heatmap with points by spot), The rotation.
- How rare: the same visual for all four measures on every game, a common-to-rare line with a dot, red for the top 10%. Rank, then one or two short sentences on what happened in the game. No distribution curves here.
- Court: deeper color means more points. Threes are split into corner, wing and top.
- Deserved to win prints to the nearest 5%, and a toss-up names no team. Never write that a team deserved or did not deserve the result.

## Model vs Eric: The Scorecard (approved by Eric, Dec 22 2026)
Weekly, Tuesday 11:00 AM ET, regular season only; the playoff version needs its own design. Code: `nfl/scorecard.py`.
- Every game in one table: final, closing line stated once, model pick, Eric's pick. No single game is highlighted.
- Results are lights: green #45AD72 hit, red #B3261E missed, neutral #CFC6B5 no result. No checkmarks, x marks, "Even" or "Tie".
- Both final scores are heavy; the winner's is in the team color, the other in black. Column headers are centered.
- The footnote does not print Eric's record from before Week 15 (his ask).

## NFL Wednesday schedule phone cards (picked by Eric Dec 22 2026)
- Four cards in his order: Game of the Week, every game (two cards), who needs it most. The full pages go to the website only.
- `visual/phone/nfl_week.py` draws them from the numbers the full page saved, so the two always agree. Win chance prints as xx.x%.
- "Who needs it most" lists up to eight teams by the gap between playoff chance with a win and with a loss; it is left out when fewer than three teams have a gap of 2 points.

## NHL and NBA recap phone cards (picked by Eric Dec 22 2026)
- One post, four cards, his order. NHL: Deserve to win, where they scored, the chances, every shot in order. NBA: score and story, where the points
  came from, the biggest swings, Deserved to win. Every card carries the final score at the top.
- `nhl/game/recap.py --cards` and `nba/recap.py --cards` draw them in the same run as the full page, so the numbers can't differ.
- All four are 1080 x 1440. Goal tables tighten for a high-scoring game and stop spreading at 46 px a row for a quiet one.
- A missing logo, cut-off text or type under 16 px stops the cards, and the full page posts alone.

## NHL game preview phone cards (picked by Eric Dec 22 2026)
- One post, four cards, his order: the pick, little things, where they rank, the goalies (`visual/phone/nhl_preview_cards.py`).
- The pick prints the number of finals per 100 simulated games in a 0 to 7 grid, darker where likelier, and lists the three most likely finals with their chances, either team winning (Eric, Dec 27 2026). First is boxed and shaded, second has a dotted box, third has a lighter shade and no box, the same on the grid and in the list. Each mark is in the color of the team that wins that score. There is no score pick.
- The goalies may be expected starters if the card says so. With fewer than three starts for either one, the post goes with three cards.
- Alt text is written from the facts by code, so it always matches the card.

## NFL phone cards: odds and clinching (approved Dec 22 2026)
- "Who wins the Super Bowl?" prints the chances from Tuesday's standings page (`title_odds` in its JSON), never a new run.
- "Who can clinch today" lists teams that today's games can settle first, then teams whose own game today is step one. It prints up to
  the three simplest paths for a goal and says "or other results" when there are more. A clinching claim needs both `nfl/clinch.py`
  and the separate `nfl/clinch_check.py` to agree.
- A quiet gameday gets larger type; a busy one is split evenly over up to four cards, with the playoff chances and "Already in" on the last.

## Ranked-teams table (approved by Eric, Dec 25 2026)
- Drawn by `nhl/rankings/cards.py`: the NHL's five best and five worst defenses, offenses and special teams. Use it for any ranked list of teams.
- Column titles print once, at the top, with the NHL average under them. Numbers sit centered on the left, then the score, then a short write-up.
- One modeled score per team with its 95% range. The columns that feed the score are shaded, and no weights are printed.
- Columns read in the order a fan would follow: the shots, their value, the goalies or the finish, the result.
- The footer is two plain lines. Near-ties are named there.
- "Worst" tables start with last place. Write-ups are checked by hand for each date.
- One date at a time for now: a recurring version needs a whitepaper and a registry entry first (Model Reviewer, Dec 25 2026).
