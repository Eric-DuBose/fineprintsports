# Visual research for the sport sections (December 2026)

Eric asked for deeper, more interactive versions of every graphic we post. Before building, the Webmaster looked at
how the best public sports-data sites tell the same stories, then kept what fits our house rules: no bar, pie, ring
or donut charts, no busy dot plots, one font, and every stat shown with its number, league rank and recent trend.
Everything below is drawn by our own code in `site/public/app/` (no chart library, nothing loaded from a CDN).

| Source | What we took | Where it is on the site |
|---|---|---|
| [nflverse WPCHARTS](https://github.com/nflverse/nfldata/blob/master/WPCHARTS.md) and the [nflfastR win probability docs](https://cran.r-project.org/web/packages/nflfastR/readme/README.html) | Win chance after every play as one line, home team on top, shaded by who leads; quarter lines and a team label on each side | "How it swung" on NHL, NFL and NBA game pages (`wpChart` in `core.js`) |
| [FanGraphs: win probability graphs update](https://blogs.fangraphs.com/win-probability-graphs-update/) | A reader that follows the pointer and the arrow keys, showing the score, the clock and the play; numbered marks for the biggest swings that link to a table | Same chart: the readout above it and the "biggest swings" table under it |
| [FanGraphs win expectancy library](https://library.fangraphs.com/misc/we) | Win probability added as a per-player column | "Who won it" (NFL) and "Every player" (NBA) tables |
| [HockeyViz](https://www.patreon.com/hockeyviz) and the [Magnus model notes](https://www.hockeyviz.com/txt/magnus5EV) | Half-rink maps of where a team's chances came from against league average, smoothed, color only where a team beats average | NHL team pages (heat maps) and NHL game pages (shot maps) |
| [Evolving-Hockey glossary](https://evolving-hockey.com/glossary/general-terms/) | Plain definitions next to every hockey measure; 5-on-5 shares as the headline number | NHL game and team pages, model guide |
| [FiveThirtyEight: how mapping shots in the NBA changed it forever](https://fivethirtyeight.com/features/how-mapping-shots-in-the-nba-changed-it-forever) and [Goldsberry's CourtVision paper](https://www.sloansportsconference.com/research-papers/courtvision-new-visual-and-spatial-analytics-for-the-nba) | Hexagon shot charts: size for volume, color for points per shot against expected | NBA game pages, "Where the shots came from" (hot and cold view) |
| [FlowingData: top NBA player by zone](https://flowingdata.com/2018/12/27/top-nba-player-by-zone) | A switch from the summary to every single shot | NBA shot chart "Every shot" view and the shot-type table |
| [nfelo EPA tiers](https://nfeloapp.com/nfl-power-ratings/nfl-epa-tiers) | All 32 teams on offense against defense, the two teams in the game picked out | NFL preview "Where they sit in the league" and NFL game "This game in each team's season" |
| [FiveThirtyEight: how each NFL team's playoff odds have changed](https://fivethirtyeight.com/features/how-each-nfl-teams-playoff-odds-have-changed-this-season/) | Playoff odds as lines over the weeks, only the teams that moved in color | NFL standings "How the odds moved" |
| [FiveThirtyEight: the playoff implications of every game](https://fivethirtyeight.com/features/the-playoff-implications-of-every-game-for-every-nfl-team) | Odds with a win and with a loss, and the swing between them | NFL preview "What's on the line" and NFL team pages "Rest of the season" |
| [CDC COVE: bump chart](https://www.cdc.gov/cove/data-visualization-types/bump-chart.html) | Rank over time with every team in light gray and a few in color, click or press Enter to add one | Rank charts on NHL, NFL and NBA team and standings pages (`bump` in `core.js`) |
| [Edward Tufte: sparkline theory and practice](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/) | Word-sized lines next to the number, with the last point marked | "The numbers" and matchup tables (last 10 games; NFL last 6) |
| [Charlie Park: Edward Tufte's slopegraphs](https://charliepark.org/slopegraphs) | Two columns of ranks joined by lines, moved teams in color | NHL standings "Who climbs and who slips under 3-2-1" |
| [Deque: how to make interactive charts accessible](https://www.deque.com/blog/how-to-make-interactive-charts-accessible/) | Every control reachable by keyboard with a visible focus ring, charts named for screen readers, hover details also reachable by keyboard, and the 3:1 (chart marks) and 4.5:1 (text) contrast targets, which we aim for but have not audited color by color | All interactive parts: segmented buttons (`aria-pressed`), sortable tables (`aria-sort`), the win-chance reader (arrow keys), rank lines (Tab and Enter) |

## What we left out
- Bar-style breakdowns (four factors, phase shares): shown as tables with the number in the team's color instead.
- Busy all-shot dot plots: the NBA "Every shot" view is a choice behind a switch, and the default is the hexagon summary.
- Animated replays: they look good but slow phones down and add nothing a reader can't get from the reader line.
