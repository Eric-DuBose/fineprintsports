"""The 2026 playoffs: each team's chances, skaters and goalies. python3 nhl/yearreview/playoffs.py -> out/yearreview/playoffs.json"""
import json, pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/game")]
import xg   # noqa: E402

D = ROOT / "nhl/yearreview/data"
G = pd.read_csv(D / "games_playoffs_2026.csv"); raw = pd.read_csv(D / "events_playoffs_2026.csv.gz", low_memory=False)
base = xg.features(xg.load()); m = xg.fit(base[xg.window(base)])
tmp = xg.load(["20252026"]); raw = raw.astype({c: t for c, t in tmp.dtypes.items() if c in raw and raw[c].dtype != t and raw[c].notna().all()}, errors="ignore")
sh = xg.features(raw.copy()); sh["xg"] = xg.predict(m, sh); ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}; sh["t"] = sh.team_id.map(ids)
opp = {(r.game_id, a): b for r in G.itertuples() for a, b in ((r.home, r.away), (r.away, r.home))}; sh["o"] = [opp[g, t] for g, t in zip(sh.game_id, sh.t)]
ne = ~sh.empty_net.astype(bool); five = sh[(pd.to_numeric(sh.situation, errors="coerce") == 1551) & ne]; al = sh[ne]
L = pd.read_csv(D / "lineups_playoffs_2026.csv.gz"); L["t"] = L.team_id.map(ids); out = {}
for t in sorted(set(ids.values())):
    g = G[(G.home == t) | (G.away == t)]; w = ((g.home == t) & (g.home_score > g.away_score)) | ((g.away == t) & (g.away_score > g.home_score)); a, b = five[five.t == t], five[five.o == t]
    f, c = al[al.t == t], al[al.o == t]; k = L[(L.t == t) & (L.pos != "G")]; x = al.groupby("p1").xg.sum()
    sk = [dict(n=z.name.iloc[-1], pos=z.pos.iloc[-1], gp=len(z), g=int(z.goals.sum()), a=int(z.assists.sum()), xg=round(float(x.get(p, 0)), 1)) for p, z in k.groupby("player_id")]
    q = L[(L.t == t) & (L.pos == "G") & (L.toi_sec.fillna(0) > 0)]; s = al.groupby("goalie_id").agg(x=("xg", "sum"), y=("goal", "sum"))
    gk = [dict(n=z.name.iloc[-1], gp=len(z), w=int((z.decision == "W").sum()), l=int((z.decision == "L").sum()), sv=round(float(z.saves.sum() / z.shots_against.sum()), 3), gsax=round(float(s.x.get(p, 0) - s.y.get(p, 0)), 1)) for p, z in q.groupby("player_id")]
    out[t] = dict(w=int(w.sum()), l=int((~w).sum()), ot=int((g.last_period != "REG").sum()), otw=int((w & (g.last_period != "REG")).sum()), gf=int(np.where(g.home == t, g.home_score, g.away_score).sum()), ga=int(np.where(g.home == t, g.away_score, g.home_score).sum()),
                  xg5=round(100 * a.xg.sum() / (a.xg.sum() + b.xg.sum()), 1), xgf=round(f.xg.sum(), 1), xga=round(c.xg.sum(), 1), gne=int(f.goal.sum()), ane=int(c.goal.sum()), skaters=sorted(sk, key=lambda r: (-(r["g"] + r["a"]), -r["g"]))[:25], goalies=sorted(gk, key=lambda r: -r["gp"]))
(ROOT / "out/yearreview/playoffs.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for t, r in out.items(): print(t, {k: v for k, v in r.items() if k not in ("skaters", "goalies")}, r["goalies"], [f"{s['n']} {s['g']}-{s['a']} x{s['xg']}" for s in r["skaters"][:9 if t in ("CAR", "PHI", "PIT") else 3]])
