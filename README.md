# The Fine Print
*The story behind the score.* Sports graphics for @FinePrintSports (X) and @fineprintsports.bsky.social.

| Desk | Status | Start here |
|---|---|---|
| NHL | live, auto-posts | `RUNBOOK.md` |
| NFL | draft-and-approve | `nfl/RUNBOOK.md` |
| NBA | standings preview + recap prototype, not live | `nba/RUNBOOK.md` |
| MLB, MLS | planned | `.claude/agents/` |
| Website (fineprintsports.com) | built, not deployed | `site/README.md` |

## NHL 3-2-1

Daily NHL graphics and a validated season database, built around one question:
**what if regulation wins were worth 3 points?** (3 = regulation win, 2 = OT/SO win, 1 = OT/SO loss, 0 = regulation loss)

## What's here
| Path | What it is |
|---|---|
| `build.py` | Morning recap: official standings vs 3-2-1, playoff shading, ★ flips |
| `tonight.py` | Evening preview: each game's standings impact, TV, win probability, storylines |
| `scenarios.py` | Exhaustive outcome engine — every REG/OT result of a slate run through NHL tiebreaks |
| `history.py` | Replays every game since opening night; fails loudly if it doesn't match official standings |
| `data/history/` | `games.csv` (every result + REG/OT/SO), `daily_standings.csv` (every team, every game day), `flips.csv` |
| `data/standings_*.csv`, `data/games_*.csv` | Daily snapshots and nightly results |
| `graphics/` | Archive of every published graphic |
| `templates/` | Press Box house style (CSS) |
| `DESIGN.md` | Visual rules every graphic follows |
| `RUNBOOK.md` | The daily procedure |
| `daylog.py`, `logs/` | Daily schedule log: results, leaders, flips, and the full slate with every storyline |
| `configs/` | Each night's preview config, archived |

## Daily run
See `RUNBOOK.md`. Short version:
```
python3 build.py --csv data/standings_<D-2>.csv --games data/games_<D-1>.csv --through <D-1> --out out/nhl_321_<D>.png
python3 history.py            # must print "Validated"
python3 scenarios.py data/standings_<D-1>.csv AWAY@HOME ...
python3 tonight.py
```
Requires Python 3 and Google Chrome (headless) for rendering; fonts Lora + Inter.

## Data notes
Season results transcribed from Hockey-Reference and nightly scores from Sportradar; every replay is validated
against the official standings. For an automated public pipeline, move to the NHL's own feed (`api-web.nhle.com`)
or a licensed provider.
