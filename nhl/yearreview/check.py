"""Checks the year review's inputs against the league's own totals. python3 nhl/yearreview/check.py (after year.py)

Teams: our Jan-Apr half against the league's final 2025-26 table minus its Dec 31 2025 table, and this season against its Dec 31 2026 table.
Players: season totals per team, skater and goalie, from the same game files, against the club stats pages.
Not covered: expected goals (ours, no official number) and the exact Jan 1 split for a player, which rests on game dates the team check proves."""
import json, pathlib, sys
import pandas as pd
R0 = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R0 / "nhl/holiday")); import facts as FA   # noqa: E402
D = R0 / "nhl/yearreview/data"; J = lambda n: json.loads((D / n).read_text()); R = json.loads((R0 / "out/yearreview/year.json").read_text()); bad = []; n = {}
def eq(kind, what, a, b, tol=0):
    n[kind] = n.get(kind, 0) + 1
    if abs(a - b) > tol: bad.append((kind, *what, a, b))
tab = lambda f: {s["teamAbbrev"]["default"]: s for s in J(f)["standings"]}
fin, dec, now = tab("standings_2026-04-16.json"), tab("standings_2025-12-31.json"), tab("standings_2026-12-31.json")
K = dict(gp="gamesPlayed", w="wins", l="losses", o="otLosses", pts="points", rw="regulationWins")
for t, r in R.items():
    for k, f in K.items(): eq("team", (t, "late", k), r["late"][k], fin[t][f] - dec[t][f]); eq("team", (t, "now", k), r["now"][k], now[t][f])
    # The table adds one goal for a shootout win (and one against for a loss); ours leaves them out.
    for k, f, so in (("gf", "goalFor", "shootoutWins"), ("ga", "goalAgainst", "shootoutLosses")):
        eq("team", (t, "late", k), round(r["late"][k] * r["late"]["gp"]), fin[t][f] - dec[t][f] - fin[t][so] + dec[t][so]); eq("team", (t, "now", k), round(r["now"][k] * r["now"]["gp"]), now[t][f] - now[t][so])
G = pd.concat([FA.games(FA.P), FA.games(FA.S, "2026-12-31")]); ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}
for s, f in ((FA.P, "clubstats_20252026.json"), (FA.S, "clubstats_20262027.json")):
    L = pd.read_csv(FA.D / f"lineups_{s}.csv.gz"); L = L[L.game_id.isin(set(G.game_id))]; L["t"] = L.team_id.map(ids); C = J(f)
    sk = L[L.pos != "G"].groupby(["t", "player_id"]).agg(gp=("game_id", "nunique"), g=("goals", "sum"), a=("assists", "sum"), ppg=("ppg", "sum"), pm=("plus_minus", "sum"), sog=("sog", "sum"))
    go = L[(L.pos == "G") & (L.toi_sec.fillna(0) > 0)].groupby(["t", "player_id"]).agg(gp=("game_id", "nunique"), w=("decision", lambda d: (d == "W").sum()), sv=("saves", "sum"), sa=("shots_against", "sum"), ga=("goals_against", "sum"))
    for t, c in C.items():
        for x in c["skaters"]:
            k = (t, x["playerId"])
            if k not in sk.index: bad.append((s, t, x["lastName"]["default"], "not in ours")); continue
            for a, b in (("gp", "gamesPlayed"), ("g", "goals"), ("a", "assists"), ("ppg", "powerPlayGoals"), ("pm", "plusMinus"), ("sog", "shots")): eq("skater", (s, t, x["lastName"]["default"], a), sk.loc[k, a], x[b])
        for x in c["goalies"]:
            k = (t, x["playerId"])
            if k not in go.index: bad.append((s, t, x["lastName"]["default"], "goalie not in ours")); continue
            for a, b in (("gp", "gamesPlayed"), ("w", "wins"), ("sv", "saves"), ("sa", "shotsAgainst"), ("ga", "goalsAgainst")): eq("goalie", (s, t, x["lastName"]["default"], a), go.loc[k, a], x[b])
print(n, sum(n.values()), "comparisons;", len(bad), "differ")
for b in bad[:70]: print(b)
