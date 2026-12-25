"""Shifts of finished current-season games the shadow test doesn't have yet, from the official time-on-ice reports (the
NHL shift-chart feed is missing about half of 2026-27). Runs in GitHub Actions (nhl-shadow.yml). One new file per run
under data/shifts/, so the repo grows by the new games only. Data: NHL."""
import csv, datetime as dt, gzip, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "nhl/lookin"), str(ROOT / "nhl/game")]
import fetch_pbp, lookin   # noqa: E402

SEASON = "20262027"


def one(gid):
    for i in range(3):
        try:
            box = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/boxscore")
            reps = lookin.toi_report(gid, "H"), lookin.toi_report(gid, "V")
            if box and all(reps): break
        except Exception as e:  # noqa: BLE001
            print(gid, e, file=sys.stderr)
        time.sleep(2 + 3 * i)
    else:
        return gid, []
    rows = []
    for side, rep in zip(("homeTeam", "awayTeam"), reps):
        for grp in box["playerByGameStats"][side].values():
            for p in grp:
                rows += [(gid, p["playerId"], box[side]["abbrev"], per, a, b) for per, a, b in rep.get(p["sweaterNumber"], [])]
    return gid, rows


def main():
    have = set()
    for f in (HERE / "data/shifts").glob("*.csv.gz"):
        with gzip.open(f, "rt") as fh:
            have |= {int(r["game_id"]) for r in csv.DictReader(fh)}
    with open(ROOT / f"nhl/game/data/games_{SEASON}.csv") as f:
        todo = sorted(int(r["game_id"]) for r in csv.DictReader(f)
                      if r["state"] in ("OFF", "FINAL") and int(r["game_id"]) not in have)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, todo))
    rows = [x for _, r in res for x in r]
    print(len(have), "games on file,", len(todo), "to pull,", sum(bool(r) for _, r in res), "pulled; failed:", [g for g, r in res if not r])
    if rows:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M")
        with gzip.open(HERE / f"data/shifts/{stamp}.csv.gz", "wt", newline="") as f:
            w = csv.writer(f); w.writerow(["game_id", "player_id", "team", "period", "start", "end"]); w.writerows(rows)


if __name__ == "__main__":
    main()
