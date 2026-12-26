"""Every NHL player's regular season totals since 2005-06, with birth dates, for how players age and when they stop (nhl/contracts/later.py).

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts): two requests a season for skaters and two for goalies.
Output: nhl/contracts/seasons.csv.gz, one row per player per season: season (starting year), player_id, G (F, D or G), born, gp, goals, assists,
toi (minutes a game; skaters), starts, sv_pct (goalies). The season under way is included and is marked by its own year. Data: NHL.
"""
import datetime as dt, gzip, json, pathlib, sys, time, urllib.error, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).parent / "seasons.csv.gz"
COLS = ["season", "player_id", "G", "born", "gp", "goals", "assists", "toi", "starts", "sv_pct"]


def get(kind, report, y, start=0):
    q = f"isAggregate=false&isGame=false&limit=100&start={start}&sort=playerId&cayenneExp=" + urllib.parse.quote(f"gameTypeId=2 and seasonId={y}{y + 1}", safe="=")
    url = f"https://api.nhle.com/stats/rest/en/{kind}/{report}?{q}"
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fineprint-stats/0.1"}), timeout=60) as f: return json.load(f)
        except urllib.error.HTTPError as e: sys.exit(f"{url}: {e} {e.read()[:300]}")
        except Exception as e:  # noqa: BLE001
            if i == 4: sys.exit(f"{url}: {e}")
            time.sleep(2 * (i + 1))


def every(kind, report, y):
    out, n = [], 1
    while len(out) < n:
        d = get(kind, report, y, len(out)); n = d["total"]
        if not d["data"]: break
        out += d["data"]
    if len(out) != n: sys.exit(f"{kind} {report} {y}: {len(out)} of {n} rows")
    return {r["playerId"]: r for r in out}


def main():
    now = dt.date.today(); last = now.year if now.month >= 10 else now.year - 1; rows = []
    for y in range(2005, last + 1):
        s, b = every("skater", "summary", y), every("skater", "bios", y); g, gb = every("goalie", "summary", y), every("goalie", "bios", y)
        for p, r in s.items():
            if p not in g: rows.append([y, p, "D" if r["positionCode"] == "D" else "F", b.get(p, {}).get("birthDate", ""), r["gamesPlayed"], r["goals"], r["assists"], round((r.get("timeOnIcePerGame") or 0) / 60, 2), "", ""])
        for p, r in g.items(): rows.append([y, p, "G", gb.get(p, {}).get("birthDate", ""), r["gamesPlayed"], "", "", "", r.get("gamesStarted") or 0, r.get("savePct") or ""])
        print(y, len(s), "skaters", len(g), "goalies", flush=True)
    with gzip.GzipFile(OUT, "wb", mtime=0) as z:
        z.write(("\n".join(",".join(map(str, r)) for r in [COLS] + rows) + "\n").encode())
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
