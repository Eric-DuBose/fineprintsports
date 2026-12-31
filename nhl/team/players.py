"""League-wide skater table for player cards (2026-27 to date), written to nhl/team/data/players.csv.
Production (all games): goals, assists, points, shots-based individual xG (all strengths), TOI per game, last-10 games.
On ice (games with shift data only): 5v5 minutes, xG for and against while on the ice, and the same for the last 10 covered games.
Needs the xG model pickle, shifts_20262027.csv.gz and the lineups pull."""
import sys, pathlib, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "game"))
import pregame_v3 as p
D = pathlib.Path(__file__).parent / "data"
sh = p.prod_shots(); sh = sh[(sh.season.astype(str) == "20262027") & (sh.period_type != "SO")]
G = pd.read_csv("nhl/game/data/games_20262027.csv"); G = G[G.state.isin(["OFF", "FINAL"])]; dt = dict(zip(G.game_id, G.date))
ab = {}
for c in ("home", "away"): ab.update(dict(zip(G[c + "_id"], G[c])))
L = pd.concat([pd.read_csv(f) for f in pathlib.Path("nhl/game/data").glob("lineups_20262027*.csv.gz")]); L = L[L.game_id.isin(G.game_id)]
L = L[(L.pos != "G") & (L.toi_sec > 0)].copy(); L["team"] = L.team_id.map(ab); L["date"] = L.game_id.map(dt); L["grp"] = np.where(L.pos == "D", "D", "F")
# individual xG: the shooter's xG on every unblocked shot (all strengths, no empty net)
ix = sh[~sh.empty_net].groupby(["game_id", "p1"]).xg.sum().rename("ixg")
L = L.merge(ix, left_on=["game_id", "player_id"], right_index=True, how="left"); L["ixg"] = L.ixg.fillna(0)
a1 = sh[sh.goal.astype(bool) & sh.p2.notna()].groupby(["game_id", "p2"]).size().rename("a1")
L = L.merge(a1, left_on=["game_id", "player_id"], right_index=True, how="left"); L["a1"] = L.a1.fillna(0)
L["pts"] = L.goals + L.assists
L = L.sort_values(["player_id", "date", "game_id"])
def prod(d):
    t = d.tail(10)
    return pd.Series(dict(name=d["name"].iloc[-1], team=d.team.iloc[-1], pos=d.pos.iloc[-1], grp=d.grp.iloc[-1], gp=len(d), g=d.goals.sum(), a=d.assists.sum(), pts=d.pts.sum(),
                          toi=d.toi_sec.mean() / 60, g_pg=d.goals.mean(), a1_pg=d.a1.mean(), ixg_pg=d.ixg.mean(), pts_pg=d.pts.mean(),
                          g_pg10=t.goals.mean(), a1_pg10=t.a1.mean(), ixg_pg10=t.ixg.mean(), pts_pg10=t.pts.mean()))
P = L.groupby("player_id").apply(prod)
# on ice, 5v5, from shifts
S = pd.read_csv(D / "shifts_20262027.csv.gz"); posn = L.drop_duplicates("player_id").set_index("player_id").pos
S = S[S.player_id.isin(posn.index)].copy()
S["a"] = (S.period.clip(upper=4) - 1) * 1200 + S.start; S["b"] = (S.period.clip(upper=4) - 1) * 1200 + S.end
sh["t"] = (sh.period.clip(upper=4) - 1) * 1200 + sh.sec
rec = {}  # (player, game) -> [sec5v5, xgf, xga]
for gid, g in S.groupby("game_id"):
    end = int(g.b.max()) + 1; arr = {}
    for team, tg in g.groupby("team"):
        a = [[] for _ in range(end)]
        for r in tg.itertuples():
            for s in range(int(r.a), min(int(r.b), end)): a[s].append(r.player_id)
        arr[team] = a
    teams = list(arr)
    if len(teams) != 2: continue
    for s in range(end):
        x, y = arr[teams[0]][s], arr[teams[1]][s]
        if len(x) == 5 and len(y) == 5:
            for pl in x + y: rec.setdefault((pl, gid), [0, 0.0, 0.0])[0] += 1
    sg = sh[(sh.game_id == gid) & (pd.to_numeric(sh.situation, errors="coerce") == 1551) & ~sh.empty_net]
    for r in sg.itertuples():
        t = int(r.t)
        if t >= end: continue
        shooter = ab[r.team_id]; oth = [x for x in teams if x != shooter]
        if shooter not in arr or not oth: continue
        for pl in arr[shooter][t]: rec.setdefault((pl, gid), [0, 0.0, 0.0])[1] += r.xg
        for pl in arr[oth[0]][t]: rec.setdefault((pl, gid), [0, 0.0, 0.0])[2] += r.xg
R = pd.DataFrame([(k[0], k[1], *v) for k, v in rec.items()], columns=["player_id", "game_id", "sec", "xgf", "xga"])
R["date"] = R.game_id.map(dt); R = R.sort_values(["player_id", "date", "game_id"])
def oi(d, suf):
    s = d.sec.sum()
    return pd.Series({f"oi_games{suf}": len(d), f"oi_min{suf}": s / 60, f"xgf60{suf}": d.xgf.sum() / s * 3600 if s else np.nan, f"xga60{suf}": d.xga.sum() / s * 3600 if s else np.nan})
O = R.groupby("player_id").apply(lambda d: oi(d, "")).join(R.groupby("player_id").apply(lambda d: oi(d.tail(10), "10")))
P = P.join(O); P["xgpct"] = P.xgf60 / (P.xgf60 + P.xga60); P["xgpct10"] = P.xgf6010 / (P.xgf6010 + P.xga6010)
P.to_csv(D / "players.csv"); print(len(P), P.oi_games.describe()[["count", "mean"]].round(1).to_dict())
print(P[P.name.str.contains("Aho|Kaprizov")][["name", "team", "gp", "pts", "xgpct", "oi_games"]])
