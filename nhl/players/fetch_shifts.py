"""Pull NHL shift charts for every game one player played (2021-22 on), for player deep dives.

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). PLAYER_ID env (default 8478010, Brayden Point).
Games come from nhl/game/data/lineups_*.csv.gz. Output: nhl/players/data/shifts_<player_id>.csv.gz with every shift
by both teams in those games: game_id, player_id, team, period, start, end (seconds into the period).
Also gamelog_<player_id>.csv.gz: his full regular-season career game log (goals, assists, shots, PP goals, TOI).
Data: NHL. Credit "Data: NHL".
"""
import csv, glob, gzip, json, os, pathlib, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).parent / "data"
PID = int(os.environ.get("PLAYER_ID", "8478010"))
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
    games = set()
    for f in sorted(glob.glob(str(ROOT / "nhl/game/data/lineups_*.csv.gz"))):
        with gzip.open(f, "rt") as fh:
            for r in csv.DictReader(fh):
                if r["player_id"] == str(PID): games.add(int(r["game_id"]))
    games = sorted(games)
    print(len(games), "games for", PID)
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda g: (g, get(URL.format(g))), games))
    OUT.mkdir(parents=True, exist_ok=True)
    n = miss = 0
    with gzip.open(OUT / f"shifts_{PID}.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["game_id", "player_id", "team", "period", "start", "end"])
        for g, d in res:
            rows = [r for r in (d or {}).get("data", []) if r.get("typeCode") == 517 and r.get("startTime") and r.get("endTime")]
            if not rows: miss += 1; continue
            for r in rows:
                w.writerow([g, r["playerId"], r.get("teamAbbrev", ""), r["period"], secs(r["startTime"]), secs(r["endTime"])]); n += 1
    print(n, "shifts;", miss, "games with no shift data")
    # career game log (every regular season since his debut), for streaks and seasons before our play-by-play
    with gzip.open(OUT / f"gamelog_{PID}.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["season", "game_id", "date", "opp", "goals", "assists", "shots", "pp_goals", "toi"])
        for y in range(2010, 2027):
            d = get(f"https://api-web.nhle.com/v1/player/{PID}/game-log/{y}{y + 1}/2") or {}
            for r in d.get("gameLog", []):
                w.writerow([f"{y}{y + 1}", r.get("gameId"), r.get("gameDate"), r.get("opponentAbbrev"), r.get("goals"),
                            r.get("assists"), r.get("shots"), r.get("powerPlayGoals"), r.get("toi")])


if __name__ == "__main__":
    main()
