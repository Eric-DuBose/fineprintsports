# Player pages: what each number is

Code: `site/scripts/export/nhl_deep.py` (the "players" block) writes `players.json` and `rosters/<TEAM>.json`; the
pages are `site/public/app/nhl-deep.js` (Players, each player's page, the team roster and leaders). Added December 23,
2026. Site only.

## Data
Box-score lines from `nhl/game/data/lineups_20262027.csv.gz` (ice time, goals, assists, shots on goal, hits, blocks,
penalty minutes, plus-minus; for goalies shots against, saves, goals against and the decision), play-by-play from
`events_*.csv.gz` (primary assists, faceoffs, penalties taken and drawn) and unblocked shots with FP-xG from the
production fit. Full names from `players.csv`. A player traded during the season keeps every game on his page and is
listed with his latest team.

## Skaters
- **ixG** (individual expected goals): the sum of FP-xG over the player's own unblocked shots, all situations,
  shootouts left out. **5v5 ixG**: the same at 5-on-5 with no empty net or pulled goalie.
- **G − ixG**: goals minus ixG, finishing above or below the chances.
- **Game Score per game**: the house Game Score ([Game Score](nhl-game-score.md)) for each game, averaged:
  $0.75G + 0.70A_1 + 0.55A_2 + 0.075\,\mathrm{SOG} + 0.05\,\mathrm{BLK} + 0.15\,\mathrm{PD} - 0.15\,\mathrm{PT} +
  0.01\,\mathrm{FOW} - 0.01\,\mathrm{FOL} + 0.15\,(\pm)$. Primary assists come from the goal events; secondary
  assists are the box-score assists minus those. Plus-minus stands in for on-ice goals for and against, and the on-ice
  shot attempt term is left out, as on the game pages, until we pull shift charts.
- **TOI**: minutes per game. **P/60**: points per 60 minutes on the ice. **FO%**: faceoffs won over taken, shown
  from 50 draws.

## Goalies
- **SV%**: 1 minus goals against over shots against (box score). **GAA**: goals against per 60 minutes in net.
- **GSAx**: FP-xG of the unblocked, non-empty-net shots he faced minus the goals he allowed on them
  ([goals saved above expected](nhl-goalie-gsax.md)).
- **Game Score**: $-0.75\,\mathrm{GA} + 0.1\,\mathrm{saves}$.

## Rank, last 10 and trend
Ranks are among skaters with 10 or more games and goalies with 8 or more (ties share a rank); a player below the cut
shows "-". "Last 10" is the same line over his last 10 games. The trend arrow compares rates: for totals, per game in
the last 10 against per game over the season; for rates, the two rates. Within 10% (and at least 0.02 per game, or
half a point of save percentage) reads as flat. No arrow before 12 games.

## What is not here yet
On-ice expected goals for and against (the chances while a player is on the ice) need the NHL's shift charts for every
game; the house pulls them only for single-player deep dives (`nhl/players/fetch_shifts.py`). Adding a league-wide
shift pull to the daily data job would give on-ice xG, a full Game Score and real time-on-ice by strength.
