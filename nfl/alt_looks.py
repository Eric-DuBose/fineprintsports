"""Alternate looks by game: which team wears a non-standard uniform, and which logo and accent color go with it.

Data: nfl/data/alt_looks_<season>.csv, one row per team per game. Teams announce these before the season and
sometimes change late, so check the coming week's rows before the Wednesday preview.
Nothing posted reads this yet; a graphic opts in by calling logo_path() or look()."""
import csv, functools, pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent
LOGOS = REPO / "assets/logos"

@functools.lru_cache(maxsize=None)
def _table(season):
    p = REPO / f"nfl/data/alt_looks_{season}.csv"
    if not p.exists(): return {}
    with open(p, newline="") as f:
        return {(r["game_id"], r["team"]): r for r in csv.DictReader(f)}

def look(game_id, team):
    """The row for this team in this game, or None when it wears its standard look."""
    return _table(game_id.split("_")[0]).get((game_id, team))

def logo_path(team, game_id=None):
    """Best logo file for a team: the game's alternate mark if we have one, else the full logo, else the squared crop."""
    row = look(game_id, team) if game_id else None
    if row and row["alt_logo"]:
        p = LOGOS / "nfl_alt" / row["alt_logo"]
        if p.exists(): return p
    for p in (LOGOS / "nfl_full" / f"{team}.png", LOGOS / "nfl" / f"{team}.png"):
        if p.exists(): return p
    return None

def accent(team, game_id, default=None):
    """Accent color for the game's look, or `default` (the team's usual color) when none is set."""
    row = look(game_id, team)
    return (row and row["accent"]) or default
