"""Team card numbers for all 32 teams (2026-27 to date): value, league rank and last-10 value for each row.
Run from the repo root after `python3 nhl/game/xg.py` (the xG model pickle is gitignored).
Rows: points %, goal difference/gm, 5v5 xGF/gm, 5v5 xGA/gm, power play xGF/gm, penalty kill xGA/gm, goaltending
(goals saved above expected per game), finishing (goals minus xG per game), schedule strength (opponents' points %)."""
import sys, json, pathlib, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "game"))
import pregame_v3 as p
OUT = pathlib.Path(__file__).parent / "data"; OUT.mkdir(exist_ok=True)

sh = p.prod_shots(); sh = sh[sh.season.astype(str) == "20262027"]
G = pd.read_csv("nhl/game/data/games_20262027.csv"); G = G[G.state.isin(["OFF", "FINAL"])].copy()
G["date"] = pd.to_datetime(G.date); ab = {}
for c in ("home", "away"): ab.update(dict(zip(G[c + "_id"], G[c])))
sh = sh[sh.period_type != "SO"]; ne = ~sh.empty_net
sit = pd.to_numeric(sh.situation, errors="coerce")
opp = sh.home_id.where(sh.team_id != sh.home_id, sh.away_id)
sh = sh.assign(opp=opp, five=(sit == 1551), pp=(sh.own_sk > sh.opp_sk) & (sh.opp_sk >= 3), pk=(sh.own_sk < sh.opp_sk) & (sh.own_sk >= 3))

rows = []  # one row per team-game
for g in G.itertuples():
    for tid, oid, home in ((g.home_id, g.away_id, 1), (g.away_id, g.home_id, 0)):
        gf, ga = (g.home_score, g.away_score) if home else (g.away_score, g.home_score)
        rows.append(dict(gid=g.game_id, date=g.date, tid=tid, oid=oid, gf=gf, ga=ga, home=home,
                         pts=2 if gf > ga else (1 if g.last_period in ("OT", "SO") else 0)))
T = pd.DataFrame(rows)
s = sh[ne]
def agg(mask, who, col):
    d = s[mask].groupby(["game_id", who]).xg.sum() if col == "xg" else s[mask].groupby(["game_id", who]).goal.sum()
    return d
x5f = s[s.five].groupby(["game_id", "team_id"]).xg.sum(); x5a = s[s.five].groupby(["game_id", "opp"]).xg.sum()
ppf = s[s.pp].groupby(["game_id", "team_id"]).xg.sum(); pka = s[s.pk].groupby(["game_id", "opp"]).xg.sum()
xf = s.groupby(["game_id", "team_id"]).xg.sum(); xa = s.groupby(["game_id", "opp"]).xg.sum()
for name, ser in (("x5f", x5f), ("x5a", x5a), ("ppf", ppf), ("pka", pka), ("xf", xf), ("xa", xa)):
    T[name] = [ser.get((a, b), 0.0) for a, b in zip(T.gid, T.tid)]
# power play xGF is what the team made while up a man; penalty kill xGA is what it allowed while down a man.
# careful: pk mask is the SHOOTING team short-handed, so pka (grouped by opp) is what the OTHER team made short-handed; swap:
pkf = s[s.pk].groupby(["game_id", "team_id"]).xg.sum()   # xG a team makes while short-handed
ppa = s[s.pp].groupby(["game_id", "opp"]).xg.sum()       # xG a team allows while the other side is on the power play
# a team's penalty kill: xGA while it is short-handed = xG the opponent makes on the power play
T["pka"] = [ppa.get((a, b), 0.0) for a, b in zip(T.gid, T.tid)]
g5f = s[s.five].groupby(["game_id", "team_id"]).goal.sum(); g5a = s[s.five].groupby(["game_id", "opp"]).goal.sum()
T["g5f"] = [g5f.get((a, b), 0) for a, b in zip(T.gid, T.tid)]; T["g5a"] = [g5a.get((a, b), 0) for a, b in zip(T.gid, T.tid)]
T["fin"] = T.gf - T.xf; T["gsax"] = T.xa - T.ga   # finishing (goals above expected, for), goaltending (goals saved above expected)
T = T.sort_values(["tid", "date", "gid"])
fin = T.groupby("tid").agg(gp=("gid", "size"), pts=("pts", "sum"))
ptsp = (fin.pts / (2 * fin.gp)).to_dict()
T["opp_ptsp"] = T.oid.map(ptsp)
def summ(d):
    n = len(d)
    return pd.Series(dict(gp=n, ptsp=d.pts.sum() / (2 * n), gd=(d.gf - d.ga).mean(), xgf=d.x5f.mean(), xga=d.x5a.mean(),
                          ppf=d.ppf.mean(), pka=d.pka.mean(), gsax=d.gsax.mean(), fin=d.fin.mean(), sos=d.opp_ptsp.mean()))
full = T.groupby("tid").apply(summ); l10 = T.groupby("tid").tail(10).groupby("tid").apply(summ)
low_better = {"xga", "pka"}
out = {}
for tid in full.index:
    t = ab[tid]; out[t] = {}
    for k in ["ptsp", "gd", "xgf", "xga", "ppf", "pka", "gsax", "fin", "sos"]:
        rk = full[k].rank(ascending=k in low_better, method="min")[tid]
        out[t][k] = dict(v=round(float(full[k][tid]), 3), rank=int(rk), l10=round(float(l10[k][tid]), 3))
    out[t]["gp"] = int(full.gp[tid])
for tid in full.index:   # game by game: 5v5 xG for minus against, opponent, result (last 16)
    d = T[T.tid == tid]
    out[ab[tid]]["games"] = [dict(date=str(r.date.date()), opp=ab[r.oid], res="W" if r.gf > r.ga else ("OTL" if r.pts == 1 else "L"), gf=int(r.gf), ga=int(r.ga), g5=int(r.g5f - r.g5a), net=round(r.x5f - r.x5a, 2)) for r in d.itertuples()]
    sh_ = full.xgf / (full.xgf + full.xga)
    out[ab[tid]]["xgshare"] = dict(v=round(float(sh_[tid]), 3), rank=int(sh_.rank(ascending=False, method="min")[tid]))
json.dump(out, open(OUT / "team_stats.json", "w"), indent=1)
print(pd.DataFrame({t: {k: f"{v['v']} #{v['rank']}" for k, v in d.items() if k != 'gp'} for t, d in out.items()}).T.loc[["CAR", "NJD", "OTT", "TOR", "DET"]].to_string())
