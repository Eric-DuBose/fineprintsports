"""Export NHL data for the interactive site prototype (not wired to anything).

    OMP_NUM_THREADS=2 python3 site/prototype/export_nhl.py RECAP_GAME_ID PREVIEW_AWAY PREVIEW_HOME PREVIEW_DATE STANDINGS_DATE OUT_DIR

Writes nhl_standings.json, nhl_preview.json, nhl_recap.json. Every number comes from the house code
(nhl/game/gamedata.py for recaps, nhl/game/preview.py for previews and team metrics, data/standings_*.csv).
"""
import glob, json, math, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nhl" / "game"))
import gamedata, preview  # noqa: E402

recap_id, pa, ph, pdate, sdate, out = sys.argv[1:7]
out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
r2 = lambda v, n=3: None if v is None else round(float(v), n)


def dump(name, obj):
    (out / name).write_text(json.dumps(obj, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o)))


# ---------- standings: every team's metrics (number, league rank, last-10 trend) + points path by date
S = pd.read_csv(ROOT / f"data/standings_{sdate}.csv")
teams = list(S.team)
metrics = {}
for i in range(0, len(teams), 2):
    F = preview.build(teams[i], teams[i + 1], sdate, f"data/standings_{sdate}.csv")
    for t, v in F["teams"].items():
        metrics[t] = dict(metrics=v["metrics"], last10=v["last10"], recent=v["recent"], situations=v.get("situations"))
hist = {}
for f in sorted(glob.glob(str(ROOT / "data/standings_*.csv"))):
    d = pathlib.Path(f).stem.split("_")[1]
    if d > sdate: continue
    for r in pd.read_csv(f).itertuples():
        hist.setdefault(r.team, []).append([d, int(r.gp), int(r.pts)])
rows = []
for r in S.itertuples():
    otw = int(r.ot_w) + int(r.so_w)
    rows.append(dict(team=r.team, name=r.name, division=r.division, gp=int(r.gp), w=int(r.w), l=int(r.l), otl=int(r.otl),
                     pts=int(r.pts), rw=int(r.rw), otw=otw, p321=3 * int(r.rw) + 2 * otw + int(r.otl), hist=hist.get(r.team, []),
                     **metrics.get(r.team, {})))
dump("nhl_standings.json", dict(through=sdate, teams=rows))

# ---------- preview with the full score grid (exact finals distribution from the same sim inputs)
F = preview.build(pa, ph, pdate, f"data/standings_{sdate}.csv")
sim = F["sim"]
X = preview.context()
en = {int(k): {int(a): b for a, b in v.items()} for k, v in sim["en_by_margin"].items()}
EX = preview.finals_pmf(sim["lam_home"], sim["lam_away"], sim["tie_infl"], en)
grid = [[h, a, r2(p, 5)] for (h, a), p in EX.items() if p >= 0.0005] if isinstance(next(iter(EX)), tuple) else \
       [[int(k.split("-")[0]), int(k.split("-")[1]), r2(p, 5)] for k, p in EX.items() if p >= 0.0005]
F["grid"] = grid
dump("nhl_preview.json", F)

# ---------- recap
G = gamedata.build(int(recap_id))
hid, aid = G["hid"], G["aid"]
ab = G["ab"]
def shots(sh, team):
    return [dict(m=r2(m, 2), x=r2(d * math.cos(math.radians(a)), 1), y=r2(d * math.sin(math.radians(a)), 1), xg=r2(x), st=s, g=int(g))
            for m, d, a, x, s, g in sh]
wp = [[r2(m / 4, 2), r2(G["wp_at"](m / 4), 3)] for m in range(0, int(G["end_m"] * 4) + 1)]
name = lambda pid: G["full"](pid) if pid else None
goals = [dict(m=r2(g["m"], 2), team=ab[g["team"]], scorer=name(g["scorer"]), a1=name(g["a1"]), a2=name(g["a2"]), tag=g["tag"].strip(" ()"),
              hs=g["hs"], as_=g["as_"], wp=r2(G["wp_at"](g["m"] + .01))) for g in G["goals"]]
pens = [dict(m=r2(p["m"], 2), team=ab[p["team"]], who=name(p["who"]), desc=p["desc"], dur=p["dur"]) for p in G["pens"]]
stars = [dict(name=s["name"], team=ab[s["team"]], gs=r2(s["gs"], 2), goalie=s["goalie"],
              **({k: s[k] for k in ("saves", "sa")} | {"gsax": r2(s["gsax"], 2)} if s["goalie"] else
                 {k: s[k] for k in ("g", "a", "sog", "toi", "blk", "pos", "pm", "hits")} | {"ixg": r2(s["ixg"])}))
         for s in G["stars"]]
goalies = {ab[t]: [{k: (r2(v) if isinstance(v, float) else v) for k, v in g.items() if k != "mine"} | {"mine": [r2(v, 2) for v in g["mine"]]}
                   for g in gl] for t, gl in G["goalies"].items()}
fo = [dict(x=k[0], y=k[1], away=v[0], home=v[1], xg_away=r2(v[2]), xg_home=r2(v[3])) for k, v in G["fo_dots"].items()]
copy = json.load(open(next((ROOT / "graphics/nhl/recaps").glob(f"*/{recap_id}.json"))))
dump("nhl_recap.json", dict(
    game_id=recap_id, date=G["date"], home=ab[hid], away=ab[aid], home_name=G["H"]["commonName"]["default"] if isinstance(G["H"].get("commonName"), dict) else ab[hid],
    away_name=G["A"]["commonName"]["default"] if isinstance(G["A"].get("commonName"), dict) else ab[aid],
    score={ab[hid]: G["H"]["score"], ab[aid]: G["A"]["score"]}, outcome=G["outcome"], end_m=r2(G["end_m"], 2),
    pre_home=r2(G["pre_home"]), dtw_home=r2(G["dtw_home"]), dtw_home_nofo=r2(G["dtw_home_nofo"]),
    shots={ab[hid]: shots(G["SH"], hid), ab[aid]: shots(G["SA"], aid)}, wp=wp, goals=goals, pens=pens,
    pps=[[r2(s, 2), ab[t], r2(e, 2)] for s, t, e in G["pps"]], stars=stars[:8], goalies=goalies, fo=fo,
    fo_wins={ab[k]: v for k, v in G["fo_wins"].items()}, oz={(ab.get(k, k)): r2(v, 1) for k, v in G["oz"].items()},
    ppo={ab[k]: v for k, v in G["ppo"].items()}, ppg={ab[k]: v for k, v in G["ppg"].items()},
    linescore={ab[k]: v for k, v in G["linescore"].items()}, league_gsax=[r2(v, 2) for v in G["league_gsax"]],
    copy=dict(text=copy.get("text"), headline=copy.get("headline"), alt=copy.get("alt"), copy=copy.get("copy"), facts=copy.get("facts"))))
print("ok", out)
