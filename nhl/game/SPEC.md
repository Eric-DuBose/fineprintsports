# NHL game content: The Fine Print version (proposal v0.4)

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
| **Deserve-to-Win** | How often does each team win on these shots? | Replay the game's shots at average goaltending using FP-xG, with the win chance worked out exactly (Poisson-binomial; was 10,000 simulated replays until Dec 9, 2026). Same name and meter as our NFL recaps, so it's one Fine Print idea across sports | Teams above 50% should win clearly more than half of real games |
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
- **The shots said:** cumulative xG by team, solid = all situations, dashed = 5v5, power plays shaded (in the color
  of the team with the extra skater); under it xG by period (1st, 2nd, 3rd, OT, total), period leader underlined.
- **Where they came from:** offensive-zone heat map per team (blurred xG density), split into five zones (inner slot,
  high slot, left and right circles, point). Each zone is shaded by its share of the team's xG and labeled with total
  xG, shots and xG per shot, so volume and quality read together. Under each: shots, xG per shot, xG from the slot. Goalies (saves, GSAx, percentile) sit directly below the rinks.
- **Fine Print Three Stars:** top 3 by Game Score, with what drove each.
- **The fine print** band sits right under the score as the hook (v0.3): one or two sentences on what the box score hides.
- **How it swung** also lists non-goal moments that move win chance 4+ points: penalties (especially majors and late
  calls), disallowed goals, penalty shots. Max 3 non-goal rows so goals stay the spine. Fights move the model's win
  chance very little; mention one in the copy only if it's part of the story.
- **Faceoffs: did the draw drive it?** A mini rink with the nine faceoff dots; each dot is a split circle (sized by
  draws taken) showing wins per team, with the xG created within 20 seconds of a win where it's meaningful. Beside it:
  draws won, xG off won draws (and share of each team's total), and the edge in plain goals ("an edge worth about 0.09 goals"; the ~75-wins-per-goal rate stays out of the copy). Add a line only when a won draw led directly to a deciding goal.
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
| Source | Cost | What it gives | Use |
|---|---|---|---|
| **NHL public game-center API** (play-by-play, shift charts) | Free | Every event with x/y, shot type, strength, players on ice, 2010 to now | **Build and run FP-xG on this.** MoneyPuck, Evolving-Hockey, NST and HockeyStats all start from the same feed. Unofficial and not licensed; credit "Data: NHL"; Rights and Compliance to review before any paid product |
| MoneyPuck shot CSVs | Free, non-commercial only | 2M shots with their xG | Validation benchmark only; never shown on our graphics. Commercial use needs their permission |
| Sportradar NHL API | Quote-based, enterprise | Official league data partner (10-year NHL deal); play-by-play with coordinates | Upgrade path once there's revenue; the daily run already gets win odds through a Sportradar-backed tool |
| Sportlogiq / NHL EDGE tracking | Enterprise / not licensed to media | Passes, zone entries, puck and player tracking | Out of reach for now |

The cloud workspace can't reach NHL data sites, so pulls and training run in a GitHub Action or on Eric's computer.
Training uses ~5 seasons once (~600k unblocked shots); nightly updates are one night of games.

## Why anyone should trust FP-xG
The public models aren't good because of secret data; they share the same free feed. They're good because of
(1) features that capture context (rebounds, rush, prior event, off-wing, strength, shooter talent), (2) lots of
training data, (3) fixes for rink-to-rink scorekeeper bias in shot locations, and (4) years of published method and
a public track record. Ours earns trust the same way:
- **Method page** on the site: features, training seasons, what it ignores.
- **Held-out test**: train on 2021-22 to 2024-25, test on 2025-26. Publish AUC, log loss and a calibration chart
  (shots we call 20% go in about 20% of the time), next to MoneyPuck's numbers on the same shots.
- **Season check**: team xG totals vs. MoneyPuck's (expect r > 0.95).
- **Public report card**: every FP-Pregame pick logged before puck drop and scored weekly. Being wrong in public is what makes being right believable.

## Faceoffs (Eric's view, checked)
Eric's hunch holds. Across ~71,000 draws in 2017-18, team faceoff win % barely related to goals or wins, and it took
about 75 faceoff wins to add one goal of differential (Contextual faceoff study, arXiv 1902.02397). Where they matter
more: clean, backward wins in the offensive zone (38.6% lead to a shot vs 30.3% for scrambles), power-play draws,
and late 6-on-5 defensive-zone draws. So the recap shows faceoffs with their real weight: draws won, o-zone wins, and
the xG each team created within 20 seconds of a won draw as a share of its total. Flag a game when a single draw
leads directly to a deciding goal.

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
4. Names: "The Score vs. the Shots" and "Deserved standings" are working titles.

## Change log
- v0.2 (Dec 7, Eric's notes): neutral "Score vs. the Shots" name, goal-by-goal swing chart, all-situations vs 5v5 xG, goalies under the shot maps, "Modeled three stars" by Game Score.
- v0.3 (Dec 7): The fine print moved to the top as the hook; faceoff panel; penalties and other big moments in the swing chart; data-source table and trust plan.
- v0.4 (Dec 7): Fine Print Three Stars; xG by period; zone heat map replaces the circle shot map.
