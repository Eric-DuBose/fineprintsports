# NHL game content: what's out there (Dec 2026)

Research for The Fine Print's NHL game-by-game content. What the best-known accounts and sites show
before, during and after a game, which models sit underneath, and what we take from each.
Nothing here is copied; it's a map of the field so our version is clearly different.

## The field

| Source | Pre-game | Live / final | Post-game | Models underneath | Take | Leave |
|---|---|---|---|---|---|---|
| **Hockey Game Bot** (Matt Donders; X, Bluesky) | Lineups, matchup card | Goal alerts with scorer and assists, goal GIFs, penalties, end-of-period summaries, milestone flags | Final score card with team stats | None; it's a fast feed of official events | Speed and completeness: every game, every night | Volume (dozens of posts a game) and no analysis. We are not a ticker |
| **The Athletic** (Dom Luszczyszyn) | Model win odds per game, team ratings, "Game Score Value Added" player values | — | Game Score leaders | **Game Score** (box-score weights: 0.75 G, 0.7 A1, 0.55 A2, 0.075 SOG, 0.05 BLK, ±0.15 penalties drawn/taken, ±0.01 faceoffs, ±0.15 on-ice GF/GA), GSVA, team projections | One number per player per game that people understand | Paywalled long-form; box-score-only Game Score ignores shot quality |
| **JFresh / HockeyStats.com** | Win odds from a second-by-second Monte Carlo of each team's projected lineup | — | Player and goalie cards | XGBoost xG, prior-informed RAPM player impacts, projected TOI from Daily Faceoff lineups; percentile cards (EV Off, EV Def, PP, PK, Finishing, WAR) | **Percentile bars**: everyone reads "92nd percentile" instantly | Player-season cards are their signature; we do games, not players |
| **MoneyPuck** | Pre-game win % (scoring chances 54%, goaltending 29%, win ability 17%, home ice, back-to-back penalty ~4%), goalie start probability | Live win probability; **Deserve To Win O'Meter** (re-simulates the game's shots at average goaltending) | Shot maps with xG per shot | Shot xG (location, angle, type, prior event, time since, strength, off-wing, empty net) | Deserve-to-win is the best single "story behind the score" idea in hockey | Their meter, name and layout. Ours already exists in our NFL recaps and is built on our own models |
| **Natural Stat Trick** | — | — | Game reports: 5v5 Corsi/xG by player, game-flow (cumulative shot attempts/xG), heat maps | Their own xG; high-danger chance zones | Cumulative xG "flow" line is the clearest picture of a game | Table-heavy; built for analysts, not a feed |
| **Evolving-Hockey** | Playoff series previews | — | RAPM, GAR/WAR, game-level xG | Own xG, RAPM, GAR | Rigor; publishing method notes | Subscription data, not for redistribution |
| **HockeyViz** (Micah McCurdy) | — | — | Shot-rate maps, "tide" charts | Isolated shot-rate impacts (Magnus) | Showing *where* a team got its shots vs. league average | Dense visuals that need a legend to read |
| **Tracking projects** (e.g. Pocket CBJ) | — | — | Within an hour: shot origin (rush, forecheck, cycle), shot zone (point, exterior, home plate, inner slot), shot contributions | Hand-tracked microstats | Shot *origin* tells a story xG alone doesn't | Hand tracking doesn't scale to 16 games a night |
| **NHL.com / NHL EDGE** | On Tap notes, milestones | Official game center | Skating speed, shot speed, zone time | Puck and player tracking | Milestones and fastest-shot style "fine print" facts | Official voice; no opinion |
| **"Rono"** | Not found under that name. Eric to confirm the handle and it gets added | | | | | |

## What nobody does well (our opening)
1. **One graphic that answers "what did the shots say, and why did the score differ?"** MoneyPuck has the meter, NST has the flow, the
   Athletic has Game Score, the bot has speed. Nobody puts verdict + why + who in one neutral, readable page.
2. **The whole slate judged at once.** Every account covers single games. Nobody posts a morning table of every
   game: score, what the shots said, and whether the result was earned.
3. **Alternate standings built from that verdict.** We already own "what-if" standings (3-2-1). A "Deserved"
   table (points each team earned by the shots) is the same idea and fits the brand.
4. **Pre-game previews that explain the number.** Everyone shows a win %. Few say *why*: which edge (shots,
   goalie, special teams, rest) moves it, and by how much.

## Sources
- MoneyPuck model notes: https://moneypuck.com/about.htm
- HockeyStats.com win odds method: https://hockeystats.com/methodology/win-odds
- JFresh player card explainer: https://jfresh.substack.com/p/player-card-20-explainer
- Hockey Game Bot: https://mattdonders-com.pages.dev/apps/hockey-game-bot
- Game Score weights (as reproduced): https://shrinkingthegame.substack.com/p/creating-game-score-for-the-pwhl
- Pocket CBJ tracking charts: https://pocketcbj.substack.com/p/tracking-game-visualization-explainer
- PuckSignal guide (NST-style metrics glossary): https://pucksignal.com/guide
