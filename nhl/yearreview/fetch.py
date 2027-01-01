"""One-time pull for the 2026 division reviews: the 2026 playoffs, official calendar-2026 totals, standings on key dates,
the 2026 draft, and ESPN's 2026 transactions and current injuries as the independent source. Runs in GitHub Actions. Data: NHL, ESPN.
Writes nhl/yearreview/data/. Posts nothing, makes no paid calls.
"""
import csv, gzip, json, pathlib, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "nhl/game"))
import fetch_games as FG, fetch_pbp as FP   # noqa: E402

get, API, TEAMS = FP.get, FP.API, FP.TEAMS
OUT = ROOT / "nhl/yearreview/data"; OUT.mkdir(parents=True, exist_ok=True)
save = lambda n, d: (OUT / n).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
REST = "https://api.nhle.com/stats/rest/en"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl"


def rest(kind, a, b, gt):
    rows, start = [], 0
    exp = f'gameDate>="{a}" and gameDate<="{b} 23:59:59" and gameTypeId={gt}'
    while True:
        q = urllib.parse.urlencode(dict(isAggregate="true", isGame="true", start=start, limit=100, cayenneExp=exp,
                                        sort=json.dumps([{"property": "points" if kind != "goalie/summary" else "wins", "direction": "DESC"}, {"property": "playerId" if "team" not in kind else "teamId", "direction": "ASC"}])), quote_via=urllib.parse.quote)
        d = get(f"{REST}/{kind}?{q}") or {}
        rows += d.get("data", [])
        start += 100
        if start >= d.get("total", 0): return rows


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
    for name, a, b, gt in (("late_2526", "2026-01-01", "2026-06-30", 2), ("full_2526", "2025-10-01", "2026-06-30", 2), ("playoffs", "2026-04-01", "2026-07-31", 3), ("early_2627", "2026-09-01", "2026-12-31", 2)):
        for kind in ("team/summary", "skater/summary", "goalie/summary", "team/powerplay", "team/penaltykill"):
            r = rest(kind, a, b, gt); print(name, kind, len(r)); save(f"{kind.replace('/summary', '').replace('/', '-')}_{name}.json", r)
    if (OUT / "bracket_2026.json").exists():
        d = "2026-04-16"; save(f"standings_{d}.json", get(f"{API}/standings/{d}")); return
    for d in ("2025-12-31", "2026-04-16", "2026-12-31"):
        s = get(f"{API}/standings/{d}") or {}; print("standings", d, len(s.get("standings", []))); save(f"standings_{d}.json", s)
    save("bracket_2026.json", get(f"{API}/playoff-bracket/2026")); save("draft_2026.json", get(f"{API}/draft/picks/2026/all"))
    save("rosters_now.json", {t: get(f"{API}/roster/{t}/current") for t in TEAMS})
    tx, page = [], 1
    while True:
        d = get(f"{ESPN}/transactions?limit=100&page={page}&dates=20260101-20261231") or {}
        tx += d.get("transactions", []); print("transactions page", page, "of", d.get("pageCount"), len(tx))
        if page >= (d.get("pageCount") or 1): break
        page += 1
    save("espn_transactions_2026.json", [dict(date=x.get("date"), team=(x.get("team") or {}).get("abbreviation"), text=x.get("description")) for x in tx])
    save("espn_injuries.json", get(f"{ESPN}/injuries"))
    for s, n in (("2026", "2526"), ("2027", "2627")):
        save(f"espn_standings_{n}.json", get(f"https://site.api.espn.com/apis/v2/sports/hockey/nhl/standings?season={s}&seasontype=2&level=3"))


if __name__ == "__main__":
    main()
