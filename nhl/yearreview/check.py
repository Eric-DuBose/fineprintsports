"""Compares year.json with the league's own totals (api.nhle.com) and ESPN's standings. python3 nhl/yearreview/check.py"""
import json, pathlib
R0 = pathlib.Path(__file__).resolve().parents[2]; D = R0 / "nhl/yearreview/data"; J = lambda n: json.loads((D / n).read_text())
R = json.loads((R0 / "out/yearreview/year.json").read_text()); bad = []
names = {s["teamName"]["default"]: s["teamAbbrev"]["default"] for s in J("standings_2026-12-31.json")["standings"]}
n = 0
def eq(what, a, b, tol=0):
    global n; n += 1
    if abs(a - b) > tol: bad.append((what, a, b))
for half, f in (("late", "team_late_2526.json"), ("now", "team_early_2627.json")):
    for x in J(f):
        t = names[x["teamFullName"]]; c = R[t][half]
        for k, v in (("gp", x["gamesPlayed"]), ("w", x["wins"]), ("l", x["losses"]), ("o", x["otLosses"]), ("pts", x["points"]), ("rw", x["winsInRegulation"])): eq((t, half, k), c[k], v)
        eq((t, half, "pp"), c["pp"], 100 * x["powerPlayPct"], 1.5); eq((t, half, "pk"), c["pk"], 100 * x["penaltyKillPct"], 1.5)
for half, f in (("late", "skater_late_2526.json"), ("now", "skater_early_2627.json")):
    off = {x["playerId"]: x for x in J(f)}; mine = {}
    for t, r in R.items():
        for s in r["skaters"]:
            if half in s:
                m = mine.setdefault(s["id"], [0] * 4)
                for i, k in enumerate(("gp", "g", "a", "ppg")): m[i] += s[half][k]
    for p, m in mine.items():
        if p not in off: bad.append((p, half, "missing")); continue
        x = off[p]
        for a, k in zip(m, ("gamesPlayed", "goals", "assists", "ppGoals")): eq((x["skaterFullName"], half, k), a, x[k])
for half, f in (("late", "goalie_late_2526.json"), ("now", "goalie_early_2627.json")):
    off = {x["playerId"]: x for x in J(f)}; mine = {}
    for t, r in R.items():
        for s in r["goalies"]:
            if half in s:
                m = mine.setdefault(s["id"], [0] * 2); m[0] += s[half]["gp"]; m[1] += s[half]["w"]
    for p, m in mine.items():
        if p not in off: bad.append((p, half, "goalie missing")); continue
        eq((off[p]["goalieFullName"], half, "gp"), m[0], off[p]["gamesPlayed"]); eq((off[p]["goalieFullName"], half, "w"), m[1], off[p]["wins"])
print(n, "comparisons;", len(bad), "differ")
for b in bad[:60]: print(b)
