"""One-off pull for sample graphics: NHL standings now (CSV in the house columns) and a day's schedule with TV.
Runs in GitHub Actions (the cloud workspace can't reach NHL hosts). Posts nothing.
Usage: python3 nhl/sample_pull.py [YYYY-MM-DD]  (default: today, ET)"""
import csv, datetime as dt, json, pathlib, sys, zoneinfo
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
import fetch_pbp

D = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date().isoformat()
js = fetch_pbp.get(f"{fetch_pbp.API}/standings/now")
rows = []
print("standings keys:", sorted(js["standings"][0].keys()))
for t in js["standings"]:
    rw, row, w = t["regulationWins"], t["regulationPlusOtWins"], t["wins"]
    so_w, so_l = t.get("shootoutWins", w - row), t.get("shootoutLosses", 0)
    rows.append(dict(team=t["teamAbbrev"]["default"], name=(t.get("placeName") or t.get("teamPlaceName") or t.get("teamName") or t["teamAbbrev"])["default"], division=t["divisionName"],
                     gp=t["gamesPlayed"], w=w, l=t["losses"], otl=t["otLosses"], pts=t["points"], rw=rw, so_w=so_w,
                     ot_w=row - rw, ot_l=t["otLosses"] - so_l, so_l=so_l))
date = js["standings"][0].get("date")
cols = ["team", "name", "division", "gp", "w", "l", "otl", "pts", "rw", "so_w", "so_l", "ot_w", "ot_l"]
(ROOT / "data" / "sample").mkdir(exist_ok=True)
with open(ROOT / "data" / "sample" / f"standings_now_{date}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, cols); w.writeheader(); [w.writerow({k: r[k] for k in cols}) for r in rows]
sched = fetch_pbp.get(f"{fetch_pbp.API}/schedule/{D}")
(ROOT / "data" / "sample" / f"schedule_{D}.json").write_text(json.dumps(sched))
print("standings date", date, "teams", len(rows), "schedule", D, "games",
      sum(len(d.get("games", [])) for d in (sched or {}).get("gameWeek", []) if d.get("date") == D))
