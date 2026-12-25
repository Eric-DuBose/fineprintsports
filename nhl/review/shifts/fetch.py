"""Pull NHL shift charts for every finished regular-season game, for the player-level (on-ice) model experiment.
Runs in GitHub Actions (.github/workflows/nhl-shifts-all.yml): the cloud workspace can't reach NHL hosts. Posts nothing.
Output: nhl/review/shifts/shifts_<season>.csv.gz (game_id, player_id, period, start, end in seconds into the period).
Data: NHL."""
import csv, gzip, json, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path(__file__).parent
URL = "https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={}"


def get(gid, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(URL.format(gid), headers={"User-Agent": "fineprint-stats/0.1"})
            with urllib.request.urlopen(req, timeout=30) as f:
                return json.load(f)["data"]
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("FAIL", gid, e, file=sys.stderr); return []
            time.sleep(2 * (i + 1))


def secs(t):
    m, s = t.split(":"); return int(m) * 60 + int(s)


for f in sorted((ROOT / "nhl/game/data").glob("games_*.csv")):
    season = f.stem.split("_")[1]
    games = [int(r["game_id"]) for r in csv.DictReader(open(f)) if r["state"] in ("OFF", "FINAL")]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(get, games))
    n = miss = 0
    with gzip.open(OUT / f"shifts_{season}.csv.gz", "wt", newline="") as fh:
        w = csv.writer(fh); w.writerow(["game_id", "player_id", "period", "start", "end"])
        for g, d in zip(games, res):
            rows = [r for r in d if r.get("typeCode") == 517 and r.get("startTime") and r.get("endTime")]
            miss += not rows
            for r in rows:
                w.writerow([g, r["playerId"], r["period"], secs(r["startTime"]), secs(r["endTime"])]); n += 1
    print(season, len(games), "games,", n, "shifts,", miss, "games with none", flush=True)
