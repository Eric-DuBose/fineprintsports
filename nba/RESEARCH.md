# NBA game content: what already exists, and the gap The Fine Print can own
*NBA desk research, December 2026. Statistician (data, models) and Analyst (angles) for the NBA Desk Editor.*

## Who does what in this work
- **Statistician owns it.** Previews, game scores and recaps are model work first: a power rating, a pregame
  win probability, an in-game win probability, luck adjustment and player value. Every number is the Statistician's.
- **Analyst adds the callout.** Once the numbers exist, the Analyst picks the one angle per game worth a headline
  ("Boston shot 8 points above its shot quality"). The Reporter turns that into copy; the Art Director checks the page.
- Same split as NHL: the Statistician builds the engine once, the Analyst reads it nightly.

## The landscape (what people already read)
| Source | What they do well | What we take | What we leave |
|---|---|---|---|
| **Cleaning the Glass** (Ben Falk) | Garbage-time-filtered team ratings, Four Factors, luck-adjusted record | Filter garbage time; Four Factors as the "why" of a game | Paywalled tables, no graphics |
| **Dunks & Threes** (Taylor Snarr) | EPM player metric, pregame game predictions and win totals | A player-impact layer in previews; a public prediction track record | Opaque player model we can't rebuild |
| **inpredictable** (Mike Beuoy) | Win probability, WPA, "most exciting games", comeback rarity | In-game WP chart and swing size; rarity of a comeback | Dated site, no social format |
| **NBA "Inside the Game" (Leverage, xFG%)** | Official WP-based player credit with tracking data (Leverage, launched 2026 with AWS) | Validates the idea: credit players by win probability moved | Needs tracking data we don't have; we build a play-by-play version |
| **Alleygorithm** (EWA) | Wins added from WPA per possession, open validation, honest vs. Vegas | Publish our own accuracy, Brier score, vs. the market | — |
| **Basketball-Reference** | Hollinger Game Score, box, history | Game Score is free and familiar; rarity lookups ("first since…") | — |
| **The Athletic** (Hollinger, Vecenie, etc.) | Context and long-form analysis; Hollinger invented Game Score | Story-first framing | Long text doesn't travel on X |
| **ESPN BPI / Matchup Predictor** | Pregame odds on every game | Readers expect a % on a preview | Black box |
| **Owen Phillips (The F5)**, **Kirk Goldsberry** | Beautiful single charts: game flow, shot maps | One clean chart beats ten numbers | Hand-made, not every game |
| **Bots** (StatMuse, Underdog NBA, Polymarket Hoops) | Speed: scores, lines, milestones within seconds | Post fast after the final | Fact drops without a "why" |
| **FiveThirtyEight RAPTOR** | Was the public standard for previews | — | Retired in 2023; leaves a gap for an open, explained forecast |

The NHL analogues Eric named (Hockey Game Bot's game charts, JFresh's player cards) don't have a strong NBA
equivalent on X: nobody posts a consistent, branded, per-game chart that says *why* the result happened and
*whether it was deserved*. That is the gap.

## The Fine Print angle: "the story behind the score"
1. **Deserved to win?** Basketball's biggest noise is shooting variance, mostly opponent 3-point and free-throw
   shooting. We report a **Fine Print Margin**: the margin if every 3 and free throw had gone in at a normal rate.
   Same idea as hockey's expected goals, built from play-by-play only. No one posts this per game on X.
2. **Where it was decided.** Four Factors turned into points (shooting, turnovers, offensive rebounds, free throws),
   so the recap can say "Denver won the glass by 11 points' worth" instead of listing rebound totals.
3. **When it was decided.** House in-game win probability, the swing of the night, and the player who moved it most.
4. **How rare.** Comebacks, blowouts and lines checked against history ("3rd 20-point comeback this season").
5. **An open forecast.** A house pregame % on every game, with its season record printed in the footer.

## Data
Public NBA site feeds (cdn.nba.com: schedule, box scores, play-by-play) have everything the models need.
They are the NBA's own data, so Rights and Compliance must review before the desk posts publicly, and every
graphic credits "Data: NBA.com". Basketball-Reference is the fallback for history and validation. No tracking
data is needed.
