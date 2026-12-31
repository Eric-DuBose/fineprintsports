"""Line and pair breakdown per team: 5v5 time together, xG for and against while the unit is on the ice.
Needs nhl/team/data/shifts_20262027.csv.gz (workflow "NHL team shift pull") and the xG model pickle.
Only games with shift data count (coverage printed). Forward lines = same 3 forwards, pairs = same 2 defensemen."""
import sys, json, pathlib, itertools, collections, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "game"))
import pregame_v3 as p
D = pathlib.Path(__file__).parent / "data"
sh = p.prod_shots(); sh = sh[(sh.season.astype(str) == "20262027") & (sh.period_type != "SO")]
S = pd.read_csv(D / "shifts_20262027.csv.gz")
L = pd.concat([pd.read_csv(f) for f in pathlib.Path("nhl/game/data").glob("lineups_20262027*.csv.gz")])
pos = L.drop_duplicates("player_id").set_index("player_id").pos.map(lambda x: "D" if x == "D" else ("G" if x == "G" else "F")).to_dict()
name = L.drop_duplicates("player_id").set_index("player_id").name.to_dict()
G = pd.read_csv("nhl/game/data/games_20262027.csv"); ab = {}
for c in ("home", "away"): ab.update(dict(zip(G[c + "_id"], G[c])))
S = S[S.player_id.map(pos).isin(["F", "D"])].copy()
S["a"] = (S.period.clip(upper=4) - 1) * 1200 + S.start; S["b"] = (S.period.clip(upper=4) - 1) * 1200 + S.end   # OT: period 4 starts at 3600
sh = sh[sh.game_id.isin(S.game_id.unique())]
sh["t"] = (sh.period.clip(upper=4) - 1) * 1200 + sh.sec
tm = {}  # team -> unit key -> [toi, xgf, xga]
def add(team, kind, key, i, v):
    tm.setdefault((team, kind), {}).setdefault(key, [0.0, 0.0, 0.0])[i] += v
for gid, g in S.groupby("game_id"):
    end = int(g.b.max()) + 1
    on = {}  # team -> list of sets per second
    for team, tg in g.groupby("team"):
        arr = [[] for _ in range(end)]
        for r in tg.itertuples():
            for s in range(int(r.a), min(int(r.b), end)): arr[s].append(r.player_id)
        on[team] = arr
    teams = list(on)
    if len(teams) != 2: continue
    for s in range(end):
        a, b = on[teams[0]][s], on[teams[1]][s]
        if len(a) != 5 or len(b) != 5: continue
        for team, pl in ((teams[0], a), (teams[1], b)):
            F = tuple(sorted(x for x in pl if pos[x] == "F")); Dd = tuple(sorted(x for x in pl if pos[x] == "D"))
            if len(F) == 3 and len(Dd) == 2: add(team, "F", F, 0, 1); add(team, "D", Dd, 0, 1); add(team, "FD", (F, Dd), 0, 1)
    sg = sh[(sh.game_id == gid) & (pd.to_numeric(sh.situation, errors="coerce") == 1551) & ~sh.empty_net]
    for r in sg.itertuples():
        t = int(r.t)
        if t >= end: continue
        shooter = ab[r.team_id]; other = [x for x in teams if x != shooter]
        if shooter not in on or not other: continue
        for team, sign in ((shooter, 1), (other[0], 2)):
            pl = on[team][t]
            if len(pl) != 5: continue
            F = tuple(sorted(x for x in pl if pos[x] == "F")); Dd = tuple(sorted(x for x in pl if pos[x] == "D"))
            if len(F) == 3: add(team, "F", F, sign, r.xg)
            if len(Dd) == 2: add(team, "D", Dd, sign, r.xg)
            if len(F) == 3 and len(Dd) == 2: add(team, "FD", (F, Dd), sign, r.xg)
out = {}
cov = S.groupby("team").game_id.nunique().to_dict()
for (team, kind), units in tm.items():
    if kind == "FD": continue
    used, picks = set(), []
    for key, v in sorted(units.items(), key=lambda kv: -kv[1][0]):
        if used & set(key) or v[0] < 120: continue
        used |= set(key); picks.append((key, v))
        if len(picks) == (4 if kind == "F" else 3): break
    out.setdefault(team, {})[kind] = [dict(players=[name[x] for x in k], toi=round(v[0] / 60, 1), xgf60=round(v[1] / v[0] * 3600, 2) if v[0] else 0,
                                            xga60=round(v[2] / v[0] * 3600, 2) if v[0] else 0, xgf=round(v[1], 2), xga=round(v[2], 2)) for k, v in picks]
    out[team]["games"] = cov.get(team, 0)
for (team, kind), units in tm.items():   # matrix: top lines x top pairs, 5v5 time together and net xG per 60
    if kind != "FD": continue
    cells = []
    for fu in out[team]["F"]:
        row = []
        for du in out[team]["D"]:
            agg = [0.0, 0.0, 0.0]
            for (F, Dd), v in units.items():
                if {name[x] for x in F} == set(fu["players"]) and {name[x] for x in Dd} == set(du["players"]):
                    agg = [a + b for a, b in zip(agg, v)]
            row.append(dict(toi=round(agg[0] / 60, 1), net60=round((agg[1] - agg[2]) / agg[0] * 3600, 2) if agg[0] >= 60 else None, xgf=round(agg[1], 2), xga=round(agg[2], 2)))
        cells.append(row)
    out[team]["matrix"] = cells
json.dump(out, open(D / "lines.json", "w"), indent=1)
for t in ("CAR", "NJD"):
    print(t, out[t]["games"], "games")
    for k in ("F", "D"):
        for u in out[t][k]: print(" ", k, u)
