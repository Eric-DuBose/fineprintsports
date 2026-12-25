"""Every shift of every finished game this season, for season line sheets. Runs in GitHub Actions (the cloud workspace can't reach NHL hosts).

The NHL's shift-chart feed is missing about half of this season's games, so this reads the official time-on-ice reports instead
(same parser as nhl/lookin/lookin.py) for any game the file doesn't have yet. Output: nhl/holiday/data/shifts_20262027.csv.gz. Data: NHL.
"""
import csv, gzip, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/lookin"), str(ROOT / "nhl/game")]
import fetch_pbp, lookin   # noqa: E402

S = "20262027"; OUT = ROOT / f"nhl/holiday/data/shifts_{S}.csv.gz"


def one(gid):
    for i in range(3):
        try:
            box = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/boxscore")
            H, V = lookin.toi_report(gid, "H"), lookin.toi_report(gid, "V")
            if box and H and V: break
        except Exception as e:  # noqa: BLE001
            print(gid, e, file=sys.stderr)
        time.sleep(2 + 3 * i)
    else: return gid, None
    rows = []
    for side, rep in (("homeTeam", H), ("awayTeam", V)):
        for grp in box["playerByGameStats"][side].values():
            for p in grp:
                rows += [(gid, p["playerId"], box[side]["abbrev"], per, a, b) for per, a, b in rep.get(p["sweaterNumber"], [])]
    return gid, rows


if __name__ == "__main__":
    with gzip.open(OUT, "rt") as f: old = [tuple(r) for r in csv.reader(f)][1:]
    have = {int(r[0]) for r in old}
    with open(ROOT / f"nhl/game/data/games_{S}.csv") as f:
        todo = sorted(int(r["game_id"]) for r in csv.DictReader(f) if r["state"] in ("OFF", "FINAL") and int(r["game_id"]) // 10000 % 100 == 2 and int(r["game_id"]) not in have)
    print(len(have), "games on file,", len(todo), "to pull")
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, todo))
    bad = [g for g, r in res if not r]; new = [x for _, r in res if r for x in r]
    with gzip.open(OUT, "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["game_id", "player_id", "team", "period", "start", "end"]); w.writerows(old); w.writerows(new)
    print(len(new), "new shifts; failed:", bad)
