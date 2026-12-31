"""Pull NHL shift charts for every finished game of a season, for team cards and line-combo breakdowns.

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). SEASON env (default 20262027). Games come from
nhl/game/data/games_<season>.csv (state OFF/FINAL). Output nhl/team/data/shifts_<season>.csv.gz with every shift by both
teams: game_id, player_id, team, period, start, end (seconds into the period). Games already in the file are kept.
Data: NHL. Credit "Data: NHL".
"""
import csv, gzip, json, os, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).parent / "data"
SEASON = os.environ.get("SEASON", "20262027")
URL = "https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={}"


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fineprint-stats/0.1"}), timeout=30) as f:
                return json.load(f)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("FAIL", url, e, file=sys.stderr); return None
            time.sleep(1.5 * (i + 1))


def secs(t):
    if not t: return ""
    m, s = t.split(":"); return int(m) * 60 + int(s)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"shifts_{SEASON}.csv.gz"
    old, have = [], set()
    if path.exists():
        with gzip.open(path, "rt") as fh:
            for r in csv.reader(fh):
                if r and r[0] != "game_id": old.append(r); have.add(int(r[0]))
    with open(ROOT / f"nhl/game/data/games_{SEASON}.csv") as fh:
        games = sorted(int(r["game_id"]) for r in csv.DictReader(fh) if r["state"] in ("OFF", "FINAL"))
    todo = [g for g in games if g not in have]
    print(len(games), "finished games,", len(todo), "to pull")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda g: (g, get(URL.format(g))), todo))
    n = miss = 0
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["game_id", "player_id", "team", "period", "start", "end"])
        w.writerows(old)
        for g, d in res:
            rows = [r for r in (d or {}).get("data", []) if r.get("typeCode") == 517 and r.get("startTime") and r.get("endTime")]
            if not rows: miss += 1; continue
            for r in rows:
                w.writerow([g, r["playerId"], r.get("teamAbbrev", ""), r["period"], secs(r["startTime"]), secs(r["endTime"])]); n += 1
    print(n, "new shifts;", miss, "games with no shift data")


if __name__ == "__main__":
    main()
