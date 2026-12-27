"""Every NHL player's regular season totals since 2005-06, with birth dates, for how players age and when they stop (nhl/contracts/later.py).

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts): each team's season stats and roster, then a player page for any birth date
the rosters lack. Output: nhl/contracts/seasons.csv.gz, one row per player per season: season (starting year), player_id, G (F, D or G), born,
gp, goals, assists, toi (minutes a game; skaters), starts, sv_pct (goalies). The season under way is included. Data: NHL.
"""
import datetime as dt, gzip, json, pathlib, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = pathlib.Path(__file__).parent / "seasons.csv.gz"
COLS = ["season", "player_id", "G", "born", "gp", "goals", "assists", "toi", "starts", "sv_pct"]
TEAMS = "ANA ARI ATL BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PHX PIT SEA SJS STL TBL TOR UTA VAN VGK WPG WSH".split()


def get(path):
    """One page, or None where the league has none (a team that did not exist that season)."""
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://api-web.nhle.com/v1/{path}", headers={"User-Agent": "fineprint-stats/0.1"}), timeout=60) as f: return json.load(f)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2 * (i + 1))
    sys.exit(f"{path}: no answer after 5 tries")


def main():
    now = dt.date.today(); last = now.year if now.month >= 10 else now.year - 1
    jobs = [(y, t) for y in range(2005, last + 1) for t in TEAMS]
    with ThreadPoolExecutor(6) as ex:
        stats = list(ex.map(lambda j: get(f"club-stats/{j[1]}/{j[0]}{j[0] + 1}/2"), jobs)); rosters = list(ex.map(lambda j: get(f"roster/{j[1]}/{j[0]}{j[0] + 1}"), jobs))
        born = {p["id"]: p.get("birthDate", "") for r in rosters if r for k in ("forwards", "defensemen", "goalies") for p in r.get(k, [])}
        tot, teams = {}, {}
        for (y, _), d in zip(jobs, stats):
            if not d or not (d.get("skaters") or d.get("goalies")): continue
            teams[y] = teams.get(y, 0) + 1
            for r in d.get("skaters", []):
                x = tot.setdefault((y, r["playerId"]), dict(G="D" if r["positionCode"] == "D" else "F", gp=0, g=0, a=0, sec=0.)); n = r["gamesPlayed"]
                x["gp"] += n; x["g"] += r["goals"]; x["a"] += r["assists"]; x["sec"] += n * (r.get("avgTimeOnIcePerGame") or 0)
            for r in d.get("goalies", []):
                x = tot.setdefault((y, r["playerId"]), dict(G="G", gp=0, gs=0, sa=0, ga=0))
                x["gp"] += r["gamesPlayed"]; x["gs"] += r.get("gamesStarted") or 0; x["sa"] += r.get("shotsAgainst") or 0; x["ga"] += r.get("goalsAgainst") or 0
        print("teams a season", teams); need = sorted({p for _, p in tot} - {p for p, b in born.items() if b}); print(len(need), "birth dates from player pages")
        born.update({p: (d or {}).get("birthDate", "") for p, d in zip(need, ex.map(lambda p: get(f"player/{p}/landing"), need))})
    short = {y: n for y, n in teams.items() if n < 30}
    if short or len(teams) != last - 2004: sys.exit(f"teams are missing: {teams}")
    rows = []
    for (y, p), x in sorted(tot.items()):
        if x["G"] == "G": rows.append([y, p, "G", born.get(p, ""), x["gp"], "", "", "", x["gs"], round(1 - x["ga"] / x["sa"], 4) if x["sa"] else ""])
        else: rows.append([y, p, x["G"], born.get(p, ""), x["gp"], x["g"], x["a"], round(x["sec"] / x["gp"] / 60, 2) if x["gp"] else "", "", ""])
    with open(OUT, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as z: z.write(("\n".join(",".join(map(str, r)) for r in [COLS] + rows) + "\n").encode())
    print(len(rows), "rows,", sum(not r[3] for r in rows), "without a birth date")


if __name__ == "__main__":
    main()
