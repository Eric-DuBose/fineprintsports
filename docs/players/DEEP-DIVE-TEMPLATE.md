# Evaluate a player: the standard (NHL, NBA, NFL)

Trigger: Eric names a player from any of the three sports in chat ("evaluate X", "deep dive on X"). On call only,
never scheduled, never posted. The Analyst for that sport's desk owns it end to end: pull the data, run the numbers,
build the visuals, write the article in Eric's voice, run the humanizer, and hand Eric the draft for review. Eric
publishes on Substack himself. Every evaluation ends with a position he can take (see "The position").

Output folder: /mnt/project-files/player-deep-dives/<player>-<date>/ (article.md, facts.json, visuals/).
First one: Brayden Point, Dec 12 2026. Use it as the model for tone, length and structure.

Every sport uses the same sections, the same four windows, the same position labels and the same visual rules. Only
the metrics and data change; those are in the sport sections at the bottom. NHL has finished tools. NBA and NFL
tools get built the first time Eric asks for a player in that sport (`nba/players/`, `nfl/players/`, following
`nhl/players/`), then reused.

## The two questions every evaluation answers

1. **Process:** is the player still creating the same quality and volume of opportunities? (NHL: xG per 60 and
   in-tight shots. NBA: shot quality and volume by zone, plus impact. NFL: EPA and success-rate drivers for the role.)
2. **Results vs process:** is the gap between what he produced and what the process predicts luck or skill? Check
   how stable that gap is year to year before you call it either.

A drop in process is real. A drop in results with steady process is mostly luck, unless the process gap has persisted
for years (then it's skill).

## Run it (NHL)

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

| Window | Seasons | NHL rank pool (forwards) |
|---|---|---|
| This season | current, to date | 15+ GP |
| Last season | previous | 40+ GP |
| Prior 3 seasons | the 3 completed seasons before this one | 120+ GP |
| Prior 5 seasons | the 5 completed seasons before this one | 200+ GP |

Every stat shows the number, the league rank over that window, and the last-10 trend (last 10 games vs the rest of
this season, 10% change = up or down). House rule. NFL uses the last 4 games, because 10 is most of an NFL season.
Rank pools: same position group, with minimums scaled to the sport (NBA: 20+ games and 15+ minutes a game per season;
NFL: qualified starters at the position, e.g. 150+ dropbacks for QBs, 40+ targets for receivers, 100+ carries for
backs, per season, scaled for partial seasons and multi-season windows).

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
| **Myth: it's luck** | Process metrics are within ~10% of his prior-3 level, and results minus expected explains the drop. Slump odds under ~5% on the house model. |
| **Playing as expected** | Results are close to expected and process is near his prior-3 level. The narrative is wrong in either direction. |
| **Real decline** | A main process metric is down 15%+ from prior-3, with a rank drop, in both last season and this one. |
| **Real rise** | The same test upward: chances up 15%+ with the rank to match, not just finishing. |
| **Mixed** | Name both parts plainly (Point: "the streak is mostly bad luck, and the decline is real but smaller than it looks"). |

Always add the projection: the process rate x remaining games x a results factor shrunk toward 1.0 by its measured
year-to-year reliability, simulated with uncertainty on both (NHL: xG per game and finishing, six-season reliability
about 0.6). Give a median and an 80% range, and say it
assumes he plays every game.

## Visuals, all sports (house style: one font, paper and ink, team color for the player, no bar, pie, ring or donut charts)

1. `01_streak`: cumulative goals vs cumulative house xG this season, streak shaded, odds in the dek.
2. `02_stat_sheet`: the four-window table, number + rank + last-10 arrow, blue top 10%, red bottom 25%.
3. `03_engines`: three small line charts by season (chances, finishing, in-tight shots) with the league median.
4. `04_shot_maps`: shaded 6x6 ft zones, peak window vs this season, per game, in-tight box drawn. NBA: half-court
   zone map. NFL: the field-position or throw-depth map that fits the role (pass depth by left/middle/right for QBs
   and receivers, run gaps or yards-before-contact zones for backs).
5. `05_shot_mix`: wrist, snap, wrist+snap shares vs the league line.
6. `06_usage`: linemates and usage table by season.

## NHL metrics (all situations unless named; empty-net shots excluded)

- House xG: FP-xG v1 (`nhl/game/xg.py`), cross-fitted: each season scored by a model trained on the 3 nearest other seasons.
- Chances: xG per 60. Shot quality: xG per unblocked shot. Finishing: goals minus xG (unblocked shots).
- In tight: within 20 ft of the net and 12 ft of the middle. Shots on goal per 60, attempts per 60 (incl. blocked).
- PP xG per game, 5v5 xG per game, ice time per game. Usage from shift charts: 5v5 and PP minutes, PP share, on-ice 5v5 xG share.

## Rules

Never @-tag or credit the account that prompted the piece. No invented numbers: if it isn't in facts.json, don't use
it. Injury facts need a named source. Don't attribute motives. Eric's voice guide (docs/voice/ERIC-VOICE.md) and house
style (docs/voice/HOUSE-STYLE.md) apply; humanizer before Eric sees it. Data: NHL. Credit "Data: NHL" on every graphic.

## NBA metrics (tools: build `nba/players/` on first use)

- Data: this season `nba/data/player_box.csv` and `plays.csv.gz` (shot x,y, players on each play); earlier seasons
  from sportsdataverse-data GitHub releases (see `nba/review/fetch_pbp_history.py`). Player value: house RAPM
  (`nba/players.py`, `Rapm`). Credit "Data: NBA via ESPN, sportsdataverse".
- Process: shots per 36 by zone (rim within 4 ft, short mid, long mid, corner 3, above-the-break 3), rim rate, 3-point
  rate, free-throw rate, usage (FGA + 0.44 FTA + TOV per 36), assists and turnovers per 36, minutes, house RAPM.
- Results vs process: points per shot vs expected points per shot (league make rate for each zone that season),
  true shooting % vs expected, plus-minus vs RAPM. Year-to-year stability decides luck vs skill (3-point % is noisy).
- Usage and teammates: minutes, starts, most-shared lineups from lineup segments, on/off.
- Engines chart: expected points per 36, shooting over expected, rim attempts per 36.

## NFL metrics (tools: build `nfl/players/` on first use)

- Data: nflverse play-by-play releases (`nfl/refresh.py` pulls them; earlier seasons from the same release URL).
  House EPA is `nfl/models.py`. Credit "Data: nflverse".
- QB: dropbacks, EPA per dropback, success rate, completion % over expected (nflverse cp), air yards per attempt,
  sack rate, scramble rate, throw-depth and direction map, EPA under the house model by down and distance.
- WR and TE: targets per game, target share, air-yards share, average depth of target, catch rate over expected,
  yards after catch over expected (nflverse xyac), EPA per target.
- RB: carries, rush EPA, success rate, explosive-run rate (10+ yards), targets and receiving EPA, short-yardage
  conversion.
- Defenders: only if Eric asks; public play-by-play is thin for them. Say so in the piece.
- Results vs process: EPA vs what depth, completion probability and expected YAC predict. Usage: snaps share is not in
  play-by-play; use dropbacks, targets or carries share and say that's the proxy.
- Windows: this season, last season, prior 3, prior 5. Last-4-games trend instead of last 10.
