"""The deeper numbers behind the article: 5v5 shot quality, finishing, goaltending, splits, for every team and its key players.

    python3 nhl/holiday/deep.py 2026-12-22      # fits FP-xG on the production window (about 25 s) -> out/holiday/deep_<date>.json

Terms: xg5 = share of 5v5 expected goals. finish = goals minus expected. gsax = expected minus allowed, no empty net, no shootout.
"""
import json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import facts as FA, xg   # noqa: E402


def rk(s, low=False): return s.rank(ascending=low, method="min").astype(int)


def deep(day):
    G = FA.games(FA.S, day); gids = set(G.game_id)
    ab = dict(zip(G.home_id, G.home)); ab.update(zip(G.away_id, G.away))
    sh = xg.features(xg.load()); m = xg.fit(sh[xg.window(sh)]); sh = sh[sh.game_id.isin(gids) & (sh.period_type != "SO")].copy(); sh["xg"] = xg.predict(m, sh)
    sh["t"] = sh.team_id.map(ab); sh["o"] = np.where(sh.team_id == sh.home_id, sh.away_id if "away_id" in sh else 0, sh.home_id)
    aw = dict(zip(G.game_id, G.away)); hm = dict(zip(G.game_id, G.home)); sh["o"] = [aw[g] if hm[g] == t else hm[g] for g, t in zip(sh.game_id, sh.t)]
    sit = pd.to_numeric(sh.situation, errors="coerce"); ne = ~sh.empty_net; five = sh[(sit == 1551) & ne]; al = sh[ne]
    LU = pd.read_csv(FA.D / f"lineups_{FA.S}.csv.gz"); LU = LU[LU.game_id.isin(gids)]; LP = pd.read_csv(FA.D / f"lineups_{FA.P}.csv.gz")
    LP = LP[LP.game_id // 10000 % 100 == 2]
    T = pd.DataFrame(index=sorted(set(ab.values()))); gp = pd.concat([G.home, G.away]).value_counts()
    f, a = five.groupby("t"), five.groupby("o")
    T["xgf5"], T["xga5"], T["gf5"], T["ga5"] = f.xg.sum() / gp, a.xg.sum() / gp, f.goal.sum(), a.goal.sum()
    T["xg5"] = 100 * T.xgf5 / (T.xgf5 + T.xga5); T["g5"] = 100 * T.gf5 / (T.gf5 + T.ga5)
    F, A = al.groupby("t"), al.groupby("o"); T["finish"] = F.goal.sum() - F.xg.sum(); T["gsax"] = A.xg.sum() - A.goal.sum()
    pp = sh[(sh.own_sk > sh.opp_sk) & ne & ~sh.own_pulled]; T["ppg"], T["ppxg"] = pp.groupby("t").goal.sum(), pp.groupby("t").xg.sum(); T["pka"], T["pkxga"] = pp.groupby("o").goal.sum(), pp.groupby("o").xg.sum()
    third = sh[sh.period == 3]; T["p3"] = third.groupby("t").goal.sum() - third.groupby("o").goal.sum()
    first = sh[sh.period == 1]; T["p1"] = first.groupby("t").goal.sum() - first.groupby("o").goal.sum()
    for c in ("xg5", "g5", "finish", "gsax", "xgf5", "p3", "p1"): T[c + "_r"] = rk(T[c])
    T["xga5_r"] = rk(T.xga5, True)
    for tag, lo in (("dec", "2026-12-01"),):
        g = set(G[G.date >= lo].game_id); z = five[five.game_id.isin(g)]; T["xg5_" + tag] = 100 * z.groupby("t").xg.sum() / (z.groupby("t").xg.sum() + z.groupby("o").xg.sum())
        T["xg5_" + tag + "_r"] = rk(T["xg5_" + tag])
    L = FA.per_team(G); k = LU[LU.pos != "G"].assign(t=lambda d: d.team_id.map(ab))
    sx = al.groupby("p1").agg(xg=("xg", "sum"), ng=("goal", "sum")); names = {}
    last = LP[LP.pos != "G"].groupby("player_id").agg(g=("goals", "sum"), a=("assists", "sum"), sog=("sog", "sum"), gp=("game_id", "nunique"))
    P = k.groupby("player_id").agg(name=("name", "last"), t=("t", "last"), pos=("pos", "last"), gp=("game_id", "nunique"), g=("goals", "sum"), a=("assists", "sum"), sog=("sog", "sum"), toi=("toi_sec", "mean"), ppg=("ppg", "sum"), pm=("plus_minus", "sum")).join(sx.xg)
    P["dt_r"] = rk(P.toi.where(P.pos == "D").fillna(0))
    gk = LU[(LU.pos == "G") & (LU.toi_sec.fillna(0) > 0)].assign(t=lambda d: d.team_id.map(ab)); gx = al.groupby("goalie_id").agg(x=("xg", "sum"), ga=("goal", "sum"))
    K = gk.groupby("player_id").agg(name=("name", "last"), t=("t", "last"), gp=("game_id", "nunique"), sa=("shots_against", "sum"), sv=("saves", "sum")).join(gx); K["gsax"] = K.x - K.ga; K["r"] = rk(K.gsax)
    out = {}
    stand = FA.build.compute(FA.build.load_csv(ROOT / f"data/standings_{day}.csv")); order = [t["team"] for d in stand.values() for t in d]; inn = {t["team"] for d in stand.values() for t in d if t["in_off"]}
    for t in order:
        x = L[L.team == t]; r = {c: (int(v) if c.endswith("_r") or c in ("gf5", "ga5", "ppg", "pka", "p1", "p3") else round(float(v), 1 if c not in ("xgf5", "xga5") else 2)) for c, v in T.loc[t].items()}
        rec = lambda z: FA.rec(z) if len(z) else "0-0-0"
        r["months"] = {n: rec(x[(x.date >= lo) & (x.date < hi)]) for n, lo, hi in (("oct", "2026-09", "2026-11"), ("nov", "2026-11", "2026-12"), ("dec", "2026-12", "2027"))}
        r["l20"] = rec(x.tail(20)); r["l15"] = rec(x.tail(15)); r["vs_in"] = rec(x[x.opp.isin(inn)]); r["vs_out"] = rec(x[~x.opp.isin(inn)]); r["reg"] = int(((~x.ot) & x.w).sum())
        r["gf_l15"], r["ga_l15"] = round(x.tail(15).gf.mean(), 2), round(x.tail(15).ga.mean(), 2)
        tm = P[P.t == t].assign(p=lambda d: d.g + d.a).sort_values(["p", "g"], ascending=False); goals = tm.g.sum(); r["top3_goal_share"] = round(100 * tm.g.nlargest(3).sum() / goals); r["ten_goal"] = int((tm.g >= 10).sum())
        r["def_pts"] = int(tm[tm.pos == "D"].p.sum())
        r["players"] = [dict(n=q.name, pos=q.pos, gp=int(q.gp), g=int(q.g), a=int(q.a), p=int(q.p), sog=int(q.sog), shp=round(100 * q.g / max(q.sog, 1), 1), xg=round(float(q.xg) if q.xg == q.xg else 0, 1), toi=round(q.toi / 60, 1), ppg=int(q.ppg), pm=int(q.pm),
                             last=(lambda z: f"{int(z.g)}G {int(z.a)}A in {int(z.gp)}, {100 * z.g / max(z.sog, 1):.1f}% sh")(last.loc[i]) if i in last.index else "rookie/none") for i, q in zip(tm.index, tm.rename(columns={"name": "name_"}).assign(name=tm.name.values).itertuples())]
        r["goalies"] = [dict(n=q.name, gp=int(q.gp), sv=round(q.sv / q.sa, 3), gsax=round(q.gsax, 1), r=int(q.r)) for q in K[K.t == t].assign(sv=lambda d: d["sv"]).sort_values("gp", ascending=False).itertuples()]
        out[t] = r
    return out


if __name__ == "__main__":
    day = sys.argv[1]; R = deep(day); (ROOT / f"out/holiday/deep_{day}.json").write_text(json.dumps(R, indent=1, ensure_ascii=False)); print(len(R), "teams")
