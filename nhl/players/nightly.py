"""Get last night's games ready for the rating cards (nhl-cards.yml, 3 AM ET). Nothing here is committed: the morning jobs keep the repo's own copies.

    python3 nhl/players/nightly.py               the schedule, lineups, play-by-play and shift reports of every finished game, then who was on the ice for what

Stops, and so keeps the cards already up, when a finished game still has no play-by-play after three tries ten minutes apart. A West Coast game that ran past 3 AM is waited for the same way.
"""
import csv, datetime as dt, gzip, pathlib, subprocess, sys, time
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/game")]; DATA = ROOT / "nhl/game/data"; SEASON = "20262027"; DONE, GOING = ("OFF", "FINAL"), ("PRE", "LIVE", "CRIT")


def open_games(games, have, today):
    """(finished games with no play-by-play, last night's games that aren't over). games: rows of games_<season>.csv."""
    return sorted(int(g["game_id"]) for g in games if g["state"] in DONE and int(g["game_id"]) not in have), sorted(int(g["game_id"]) for g in games if g["date"] == str(today - dt.timedelta(days=1)) and g["state"] in GOING)


def on_file():
    with gzip.open(DATA / f"events_{SEASON}.csv.gz", "rt") as f: ids = {int(r["game_id"]) for r in csv.DictReader(f)}
    return ids | {int(p.name.split(".")[0]) for p in (DATA / "live").glob("*.csv.gz")}


def main(tries=3, wait=600):
    import live; py = lambda *a: subprocess.run([sys.executable, *a], cwd=ROOT, check=True); today = dt.datetime.now(ZoneInfo("America/New_York")).date()
    for i in range(tries):
        py("nhl/game/fetch_games.py"); games = list(csv.DictReader(open(DATA / f"games_{SEASON}.csv"))); missing, going = open_games(games, on_file(), today)
        if missing: live.fetch(missing); missing, going = open_games(games, on_file(), today)
        if not missing and not going: break
        print(f"try {i + 1}: {len(missing)} finished games without play-by-play, {len(going)} of last night's games not over")
        if i < tries - 1: time.sleep(wait)
    if missing: sys.exit(f"no play-by-play for {missing}")
    if going: print(f"::warning::{len(going)} of last night's games are not final; the cards go through the rest")
    py("nhl/shadow/fetch_shifts.py"); py("nhl/players/onice.py")


if __name__ == "__main__": main()
