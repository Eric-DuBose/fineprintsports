"""One-time pull for the 2026 division reviews: the 2026 playoffs, official calendar-2026 totals, standings on key dates,
the 2026 draft, and ESPN's 2026 transactions and current injuries as the independent source. Runs in GitHub Actions. Data: NHL, ESPN.
Writes nhl/yearreview/data/. Posts nothing, makes no paid calls.
"""
import csv, gzip, json, pathlib, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "nhl/game"))
import fetch_games as FG, fetch_pbp as FP   # noqa: E402

get, API, TEAMS = FP.get, FP.API, FP.TEAMS
OUT = ROOT / "nhl/yearreview/data"; OUT.mkdir(parents=True, exist_ok=True)
save = lambda n, d: (OUT / n).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
REST = "https://api.nhle.com/stats/rest/en"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl"


def once(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as f: return json.load(f)
    except Exception as e:  # noqa: BLE001
        body = e.read()[:200] if hasattr(e, "read") else b""
        print("FAIL", url[:230], e, body, flush=True); return None


def rest(kind, a, b, gt, agg="true"):
    rows, start = [], 0
    exp = f'gameDate<="{b} 23:59:59" and gameDate>="{a}" and gameTypeId={gt}'
    while True:
        q = f"isAggregate={agg}&isGame=true&start={start}&limit=100&cayenneExp=" + urllib.parse.quote(exp)
        d = once(f"{REST}/{kind}?{q}")
        if not d: return rows
        rows += d.get("data", []); start += 100
        if start >= d.get("total", 0) or not d.get("data"): return rows


def rails():
    """Each game's power-play goals and chances as the league counted them, for games from Jan 1 to Dec 31 2026."""
    G = [r for s in ("20252026", "20262027") for r in csv.DictReader(open(ROOT / f"nhl/game/data/games_{s}.csv")) if r["state"] in ("OFF", "FINAL") and "2026-01-01" <= r["date"] <= "2026-12-31"]
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(lambda r: get(f"{API}/gamecenter/{r['game_id']}/right-rail"), G))
    with open(OUT / "powerplays_2026.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["game_id", "home", "away", "home_ppg", "home_ppo", "away_ppg", "away_ppo"])
        for r, d in zip(G, R):
            x = next((z for z in (d or {}).get("teamGameStats", []) if z.get("category") == "powerPlay"), None)
            if x: w.writerow([r["game_id"], r["home"], r["away"], *str(x["homeValue"]).split("/"), *str(x["awayValue"]).split("/")])
            else: print("no power play line", r["game_id"], r["date"])
    print("rails", len(G))


def playoffs():
    games = {}
    for t in TEAMS:
        for g in (get(f"{API}/club-schedule-season/{t}/20252026") or {}).get("games", []):
            if g.get("gameType") == 3 and g.get("gameState") in ("OFF", "FINAL"): games[g["id"]] = g
    ids = sorted(games); print("playoff games", len(ids))
    with ThreadPoolExecutor(8) as ex:
        pbp = list(ex.map(lambda i: get(f"{API}/gamecenter/{i}/play-by-play"), ids)); box = list(ex.map(lambda i: get(f"{API}/gamecenter/{i}/boxscore"), ids))
    with gzip.open(OUT / "events_playoffs_2026.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(FP.COLS)
        for i, p in zip(ids, pbp): w.writerows(FP.rows(i, "20252026", p))
    with gzip.open(OUT / "lineups_playoffs_2026.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(FG.L_COLS)
        for i, b in zip(ids, box): w.writerows(FG.lineup_rows(i, b))
    with open(OUT / "games_playoffs_2026.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(FG.G_COLS)
        for i in ids:
            g = games[i]; h, a = g["homeTeam"], g["awayTeam"]
            w.writerow([i, "20252026", g["gameDate"], g.get("startTimeUTC", ""), h["abbrev"], a["abbrev"], h["id"], a["id"], "", g["gameState"], h.get("score", ""), a.get("score", ""), (g.get("gameOutcome") or {}).get("lastPeriodType", "")])


def main():
    if not (OUT / "games_playoffs_2026.csv").exists(): playoffs()
    rails()
    save("standings_2026-04-16.json", get(f"{API}/standings/2026-04-16"))
    for season in ("20252026", "20262027"): save(f"clubstats_{season}.json", {t: get(f"{API}/club-stats/{t}/{season}/2") for t in TEAMS})
    for name, a, b, gt in (("late_2526", "2026-01-01", "2026-06-30", 2), ("playoffs", "2026-04-01", "2026-07-31", 3), ("early_2627", "2026-09-01", "2026-12-31", 2)):
        for kind in ("team/summary", "skater/summary", "goalie/summary"):
            r = rest(kind, a, b, gt); print(name, kind, len(r), flush=True)
            if r: save(f"{kind.split('/')[0]}_{name}.json", r)


if __name__ == "__main__":
    main()
