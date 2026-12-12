# Player deep dive: the standard

Owner: the NHL desk's Analyst (on call, never scheduled). Eric asks for a player in chat ("deep dive on X"); the Analyst
runs the pipeline, writes the draft in Eric's voice, runs the humanizer, and hands Eric the article and visuals for
review. Nothing is posted; Eric publishes on Substack himself. First one: Brayden Point, Dec 12 2026
(/mnt/project-files/player-deep-dives/brayden-point-2026-12-12/). NHL skaters only for now; other sports reuse the
sections and verdict rules with their own metrics.

## Run it

1. Find the player id in `nhl/game/data/players.csv`.
2. Pull his shift charts and career game log: Actions, "NHL player shift pull", Run workflow with the player id (or
   `gh api -X POST repos/eric-dubose/fineprintsports/actions/workflows/nhl-shifts.yml/dispatches -f ref=<branch> -f inputs[player_id]=<id>`).
   It commits `nhl/players/data/shifts_<id>.csv.gz` and `gamelog_<id>.csv.gz` to that branch (about 2 minutes).
3. `python3 nhl/players/deep_dive.py <id> --out <dir>` writes `facts.json` (every number in the article) and the
   player's scored shots. First run scores all shots with cross-fitted FP-xG (about 2 minutes; needs scikit-learn).
4. `python3 nhl/players/visuals.py <id> --team <ABBR> --facts <dir> --out <dir>/visuals` renders the six graphics.
   Headlines and deks in `visuals.py` are written for the first player; rewrite them for each new one.
5. Write the article from `facts.json` only. Every number in the copy must be in that file or in a check you saved
   beside it. Run the humanizer skill on the draft. Save to `/mnt/project-files/player-deep-dives/<player>-<date>/`.

## Windows (always these four, plus a season-by-season line)

| Window | Seasons | Rank pool (forwards) |
|---|---|---|
| This season | current, to date | 15+ GP |
| Last season | previous | 40+ GP |
| Prior 3 seasons | the 3 completed seasons before this one | 120+ GP |
| Prior 5 seasons | the 5 completed seasons before this one | 200+ GP |

Every stat shows the number, the league rank over that window, and the last-10 trend (last 10 games vs the rest of
this season, 10% change = up or down). House rule.

## Sections (in this order)

1. **Headline and dek.** The position in one line. No puns.
2. **The short version** (casual fan, 3 to 4 short paragraphs). The claim, the one number that answers it, the
   streak or hot run chart, and the position in plain words.
3. **Checking the claims.** If a post or narrative prompted the piece, quote each claim (no account names, no @) and
   mark it true, half true or false with the number. Verify career claims against the career game log.
4. **Four windows.** The stat sheet graphic and two or three sentences on the rows that move the most.
5. **What made him good.** The three or so engines behind his best seasons, with ranks.
6. **What changed.** The engines by season (small multiples) and the shot maps.
7. **Myth checks.** Any explanation people are giving (shot type, linemates, role, ice time) tested against data. Shot
   type: always compare to the league line, because scorer tagging drifts (snap shots went 13% to 27% of league
   shots from 2021-22 to 2026-27).
8. **Linemates and usage.** Top 5v5 linemates by shared time, 5v5 and PP minutes, share of team PP time, on-ice
   5v5 xG share. Note games with no NHL shift chart.
9. **The deep end.** The probability math (Poisson-binomial of the streak on house xG and on his own finishing), the
   empirical check (how often forwards with the same xG over the same games came up empty), year-to-year stability of
   finishing (r about 0.20) vs shot quality (r about 0.64), and what the data can't see (injuries from a named
   source, age). Technical is fine here; explain each idea once in plain words.
10. **Where I land.** The position (below), a rest-of-season range from the simulation, and what would change the call.
11. **How I did this.** Sources, model, rank pools, definitions.

## The position (required, every time)

Pick one label and state it in bold as the first line of "Where I land." Back it with the numbers named here.

| Label | Use when |
|---|---|
| **Myth: it's luck** | Chances (xG per 60) and in-tight shots are within ~10% of his prior-3 level, and goals minus xG explains the drop. Streak or slump odds under ~5% on house xG. |
| **Playing as expected** | Goals are close to xG (within ~2 per 30 games) and xG per 60 is near his prior-3 level. The narrative is wrong in either direction. |
| **Real decline** | xG per 60 or in-tight shots per game are down 15%+ from prior-3, with a rank drop, in both last season and this one. |
| **Real rise** | The same test upward: chances up 15%+ with the rank to match, not just finishing. |
| **Mixed** | Name both parts plainly (Point: "the streak is mostly bad luck, and the decline is real but smaller than it looks"). |

Always add the projection: expected goals per game x remaining games x a finishing factor shrunk toward 1.0
(six-season reliability of about 0.6), simulated with uncertainty on both. Give a median and an 80% range, and say it
assumes he plays every game.

## Visuals (house style: one font, paper and ink, team color for the player, no bar, pie, ring or donut charts)

1. `01_streak`: cumulative goals vs cumulative house xG this season, streak shaded, odds in the dek.
2. `02_stat_sheet`: the four-window table, number + rank + last-10 arrow, blue top 10%, red bottom 25%.
3. `03_engines`: three small line charts by season (chances, finishing, in-tight shots) with the league median.
4. `04_shot_maps`: shaded 6x6 ft zones, peak window vs this season, per game, in-tight box drawn.
5. `05_shot_mix`: wrist, snap, wrist+snap shares vs the league line.
6. `06_usage`: linemates and usage table by season.

## Metrics glossary (all situations unless named; empty-net shots excluded)

- House xG: FP-xG v1 (`nhl/game/xg.py`), cross-fitted: each season scored by a model trained on the 3 nearest other seasons.
- Chances: xG per 60. Shot quality: xG per unblocked shot. Finishing: goals minus xG (unblocked shots).
- In tight: within 20 ft of the net and 12 ft of the middle. Shots on goal per 60, attempts per 60 (incl. blocked).
- PP xG per game, 5v5 xG per game, ice time per game. Usage from shift charts: 5v5 and PP minutes, PP share, on-ice 5v5 xG share.

## Rules

Never @-tag or credit the account that prompted the piece. No invented numbers: if it isn't in facts.json, don't use
it. Injury facts need a named source. Don't attribute motives. Eric's voice guide (docs/voice/ERIC-VOICE.md) and house
style (docs/voice/HOUSE-STYLE.md) apply; humanizer before Eric sees it. Data: NHL. Credit "Data: NHL" on every graphic.
