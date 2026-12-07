# NHL game content: The Fine Print version (proposal v0.2)

Status: **proposal, nothing built or scheduled yet.** Research is in [RESEARCH.md](RESEARCH.md); a layout mock with
sample numbers is in [mock/](mock/). Brand rules from DESIGN.md apply to everything here (masthead with the rink lens
logo and handles on top, Press Box style, fill the page, dark legible text, no league or team logos, credit sources).

## Who owns what
The Statistician builds first; the Analyst can't pick angles until the numbers exist.

| Role | Owns in this project |
|---|---|
| **Statistician** | Data pull (play-by-play with shot locations), the four house models below, validation against official finals, the facts file per game |
| **Analyst** | Callout rules: which "fine print" item leads each game, the slate-wide story ("3 of 12 results went against the shots"), the Deserved-standings angle |
| NHL Desk Editor | What gets made and posted each day; keeps it inside the existing daily run |
| Reporter / Art Director | Copy from the facts file; visual QA. Same as NFL |

## The house models (Statistician)
Same pattern as the NFL EPA model: our own, trained on public play-by-play, validated against a public benchmark,
method notes published.

| Model | What it answers | How | Validation target |
|---|---|---|---|
| **FP-xG** | How likely was each shot to go in? | Gradient-boosted on unblocked shots, 2021-22 to 2025-26. Features: distance, angle, shot type, strength state, empty net, previous event (type, distance, seconds since; this captures rebounds and rush chances), score state, shooter off-wing | Log loss and AUC on a held-out season; season team xG within a few % of MoneyPuck's |
| **FP-WP** (live) | Who's winning, minute by minute? | Logistic on score difference × time left × strength state, with the pre-game number as a prior that fades | Calibration: games at 70% won ~70% of the time |
| **FP-Pregame** | Who should win tonight, and why? | Logistic blend of: 5v5 xG share (recent-weighted, regressed), PP xG/60 vs opponent PK xGA/60, confirmed starter's goals saved above expected, home ice, back-to-back. Each term shown on the card in goals, so the "why" is readable | Log loss vs. the market number we already print; we show both |
| **Deserve-to-Win** | How often does each team win on these shots? | Replay the game's shots 10,000 times at average goaltending using FP-xG; rebound chains count once. Same name and meter as our NFL recaps, so it's one Fine Print idea across sports | Teams above 50% should win clearly more than half of real games |
| **Game Score** | Who actually drove the result? | v1 = published Game Score (credited), with individual xG added so a player who generated chances but didn't score still shows. Goalies: goals saved above expected. Weights tuned in v2 | Correlation with next-game results vs. plain Game Score |

Rarity callouts reuse what we have: score-line rarity and "first time since" from the season history files.

## The content
Ordered by value per credit. Each line says when it runs and how many posts it adds.

### 1. Morning: "The Score vs. the Shots" (new, slate-wide, 1 post a day)
One 4:5 page beside the 3-2-1 standings. Every game from last night as a row:
final score · shots · xG (all situations and 5v5) · Deserve-to-Win % · top Game Score.
Neutral framing (Eric, Dec 7): we never say a team "didn't deserve" a win. Top strip states it plainly: "4 of 11 winners were out-chanced." This is the piece nobody else makes, it costs one post,
and it feeds item 4.

### 2. Post-game recap one-pager (Game of the Night only to start)
Mirror of the NFL recap so the brand reads as one product. See the mock.
- Header: kicker "THE SCORE VS. THE SHOTS", headline (winner first in team colors), line score by period with SOG and xG, records, OT/SO tag.
- Deck + 4 auto-ranked callouts (Analyst rules): upset size vs. FP-Pregame, comeback (lowest win chance), goalie
  steal (GSAx ≥ 2), special teams swing, streaks, rarity of the score line, a player's Game Score rank this season.
- **How it swung:** one row per goal (time, scorer, score), a bar showing who was favored after it and by how much,
  and the swing in win chance. Replaced the line chart (v0.2): easier to read at a glance.
- **Deserve-to-Win meter** with a neutral one-line verdict ("On these shots, Carolina wins about 7 times in 10").
- **The shots said:** cumulative xG by team, solid = all situations, dashed = 5v5, power plays shaded; under it a
  5v5 / power play / shorthanded xG split.
- **Where they came from:** half-rink shot map per team, circle size = xG, filled = goal; under each, volume
  (shots, xG per shot) and quality from the slot. Goalies (saves, GSAx, percentile) sit directly below the rinks.
- **Modeled three stars:** top 3 by Game Score (not the arena's picks), with what drove each.
- **The fine print:** the one thing the box score hides (Analyst picks it): outshot but out-chanced, a goal worth 30% of win chance, etc.
Start with Game of the Night only; every game is the same code, so scaling to the full slate is a schedule change, not new work.

### 3. Pre-game: "The Fine Print on tonight's game" (Game of the Night, 1 post)
A deep card for the GOTN pick (gotn.py already chooses it). FP-Pregame number next to the market number, the
edge breakdown in goals ("Shots +0.21 · Goalie −0.12 · Special teams +0.08 · Home +0.10"), each team's last-10 xG
share as a strip, special-teams matchup, likely starters with GSAx, standings stakes from scenarios.py
(including the ★ 3-2-1 line). The existing Tonight slate card stays as is; this adds depth to one game.

### 4. Weekly: Deserved standings (Tuesday, 1 post)
Standings if each game's points went by Deserve-to-Win share. Beside the real table, the gap is the story
("Team X is 6 points luckier than their shots"). Same "what-if" lens as 3-2-1, so it's on brand. Frame early-season
gaps as positioning, per the playoff-framing rule.

### Not doing (on purpose)
Live goal alerts and period updates. That's the bot's lane, it means dozens of posts a night, and speed isn't our edge.

## Data
- **Play-by-play with shot coordinates** is required for everything above. Two options; Rights and Compliance reviews
  before either is used:
  1. The Sportradar feed the daily run already uses, if its play-by-play includes shot locations (no new source; check first).
  2. NHL.com's public game-center API (play-by-play, shifts). Free, widely used, but not an official licensed feed. Credit "Data: NHL".
- The cloud workspace can't reach NHL data sites, so pulls and model training run in a GitHub Action (fits the
  free minutes for a nightly pull) or on Eric's computer.
- Training uses ~5 seasons of shots once (about 600k rows); nightly updates are one night of games.

## Rollout
| Phase | Work | Posts added | Needs from Eric |
|---|---|---|---|
| 0 | This research + spec + mock | none | Feedback on formats and names |
| 1 | Data pull + FP-xG + Deserve-to-Win, backtested on this season | none | OK the data source |
| 2 | Morning "The Score vs. the Shots" + GOTN recap, draft-and-approve in chat for a week like NFL | 2 a day | OK to add to the daily run |
| 3 | GOTN pre-game card with FP-Pregame | 1 a day | OK to post |
| 4 | Tuesday Deserved standings | 1 a week | OK to post |

## Decisions for Eric
1. Which pieces to build first (recommended: 1 and 2 together, since they share the same models).
2. Data source (recommended: check Sportradar play-by-play first, NHL API as fallback).
3. Who "Rono" is, so they can be added to the research.
4. Names: "The Score vs. the Shots" and "Deserved standings" are working titles.

## Change log
- v0.2 (Dec 7, Eric's notes): neutral "Score vs. the Shots" name, goal-by-goal swing chart, all-situations vs 5v5 xG, goalies under the shot maps, "Modeled three stars" by Game Score.
