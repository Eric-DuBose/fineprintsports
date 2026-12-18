"""Export NFL data for the interactive site prototype (not wired to anything).

    python3 site/prototype/export_nfl.py RECAP_GAME_ID PREVIEW_WEEK OUT_DIR    (after python3 nfl/refresh.py)

Writes nfl_standings.json, nfl_preview.json, nfl_recap.json. Records, seeds, projections and odds come from
nfl/weekly.py and nfl/sim.py (the Tuesday standings and Wednesday preview code); per-play numbers from the house
EPA and win probability in nfl/data/pbp_2026_house.pkl.
"""
import json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
NFL = ROOT / "nfl"
sys.path.insert(0, str(NFL))
import weekly as W  # noqa: E402

gid, week, out = sys.argv[1], int(sys.argv[2]), pathlib.Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
CSV = str(NFL / "raw/games.csv")
r3 = lambda v, n=3: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)


def dump(name, obj):
    (out / name).write_text(json.dumps(obj, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o)))


g = W.load(CSV)
rec = W.records(g); W.seed(rec)
R = W.sim_for(CSV)
TM = R["teams"]
D = pd.read_pickle(NFL / "data/pbp_2026_house.pkl")
TC = pd.read_csv(NFL / "ref/teamcolors.csv").drop_duplicates("team").set_index("team")
TEAMS = pd.read_csv(NFL / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")

# ---------- team metrics: season value, NFL rank, last-10 value and trend (house EPA on passes, sacks and runs)
P = D[D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()].copy()
P["succ"] = P.epa_h > 0
fin = D.groupby("game_id").week.first()
def per_game(team_col, sign=1):
    x = P.groupby(["game_id", team_col]).agg(epa=("epa_h", "sum"), n=("epa_h", "size"), s=("succ", "sum"),
                                              py=("passing_yards", "sum"), ry=("rushing_yards", "sum")).reset_index()
    return x.rename(columns={team_col: "team"}).assign(week=lambda d: d.game_id.map(fin))
off, dfn = per_game("posteam"), per_game("defteam")
pts = []
for x in g[g.done].itertuples():
    pts += [(x.home_team, x.week, x.home_score, x.away_score), (x.away_team, x.week, x.away_score, x.home_score)]
pts = pd.DataFrame(pts, columns=["team", "week", "pf", "pa"])
MET = {  # key: label, low is better
    "epa_off": ("Offense EPA per play", False), "epa_def": ("Defense EPA per play allowed", True),
    "sr_off": ("Offense success rate %", False), "sr_def": ("Defense success rate allowed %", True),
    "pass_off": ("Passing yards per game", False), "rush_off": ("Rushing yards per game", False),
    "pts_for": ("Points per game", False), "pts_against": ("Points allowed per game", True)}
def vals(last=None):
    def cut(d): return d.sort_values("week").groupby("team").tail(last) if last else d
    o, d_, p_ = cut(off).groupby("team").sum(numeric_only=True), cut(dfn).groupby("team").sum(numeric_only=True), cut(pts)
    n_o, n_p = cut(off).groupby("team").size(), p_.groupby("team").size()
    return pd.DataFrame({"epa_off": o.epa / o.n, "epa_def": d_.epa / d_.n, "sr_off": 100 * o.s / o.n, "sr_def": 100 * d_.s / d_.n,
                         "pass_off": o.py / n_o, "rush_off": o.ry / n_o, "pts_for": p_.groupby("team").pf.sum() / n_p,
                         "pts_against": p_.groupby("team").pa.sum() / n_p})
S_, L_ = vals(), vals(10)   # house rule: number, league rank, last-10 trend
metrics = {}
for t in S_.index:
    m = {}
    for k, (lbl, low) in MET.items():
        rk = int(S_[k].rank(ascending=low, method="min")[t])
        spread = S_[k].max() - S_[k].min()
        d = ((S_[k][t] - L_[k][t]) if low else (L_[k][t] - S_[k][t])) / spread
        m[k] = dict(label=lbl, season=r3(S_[k][t]), last10=r3(L_[k][t]), rank=rk, trend="up" if d > .04 else "down" if d < -.04 else "flat")
    metrics[t] = m

# ---------- standings
wk_done = int(g[g.done].week.max())
cum = {}
for x in g[g.done].sort_values("week").itertuples():
    for t, f_, a_ in ((x.home_team, x.home_score, x.away_score), (x.away_team, x.away_score, x.home_score)):
        cum.setdefault(t, []).append([int(x.week), int(f_ - a_), "W" if f_ > a_ else "L" if f_ < a_ else "T"])
teams = []
for t, r_ in rec.items():
    teams.append(dict(team=t, name=TEAMS.nickname.get(t, t), loc=TEAMS.location.get(t, t), conf=W.CONF_OF[t],
                      div=next(d for d, ts in W.DIVS.items() if t in ts), color=TC.color.get(t), color2=TC.color2.get(t),
                      **{k: r_[k] for k in ("w", "l", "t", "pf", "pa", "diff", "dw", "dl", "cw", "cl", "streak", "divrank", "seed", "xw", "luck", "pct")},
                      odds={k: r3(v, 4) for k, v in TM[t].items()}, metrics=metrics.get(t), games=cum.get(t, [])))
dump("nfl_standings.json", dict(through_week=wk_done, sims=W.N_SIM, teams=teams))
if gid == "-":   # standings only (the live site build): python3 export_nfl.py - 0 OUT_DIR
    sys.exit(0)

# ---------- preview: every game of the week, the model line, win chance, score pick, stakes swing
SG = [x for x in R["games"] if x["week"] == week]
gm_rows = g[g.week == week].set_index("game_id")
games = []
for x in SG:
    row = gm_rows.loc[x["game_id"]]
    w_, l_ = W.score_pick(x, CSV)
    by = round(abs(x["margin_med"]) * 2) / 2
    games.append(dict(game_id=x["game_id"], away=x["away"], home=x["home"], day=str(row.gameday), time=str(row.gametime),
                      p_home=r3(x["p_home"]), fav=x["fav"], line=by if x["margin_med"] > 0 else -by, total=r3(x["total_med"], 1),
                      pick=[w_, l_], market=r3(row.spread_line, 1) if pd.notna(row.spread_line) else None, lev=r3(W.leverage(x)),
                      swing={t: {k: [r3(a, 4), r3(b, 4)] for k, (a, b) in v.items()} for t, v in x["swing"].items()}))
games.sort(key=lambda z: (z["day"], z["time"]))
dump("nfl_preview.json", dict(week=week, games=games))

# ---------- recap: every play with house win probability, drives, team box
G = D[D.game_id == gid].copy()
G["t"] = 3600 - G.game_seconds_remaining
G = G[G.home_wp_h.notna()]
home, away = G.home_team.iloc[0], G.away_team.iloc[0]
plays = [dict(t=r3(r.t, 0), q=int(r.qtr), clock=str(r.time), pos=r.posteam if isinstance(r.posteam, str) else None, wp=r3(r.home_wp_h),
              wpa=r3(r.home_wpa_h), epa=r3(r.epa_h), hs=int(r.total_home_score), as_=int(r.total_away_score),
              type=r.play_type if isinstance(r.play_type, str) else None, desc=str(r.desc)[:220])
         for r in G.itertuples()]
gp = P[P.game_id == gid]
box = {}
for t in (home, away):
    o = gp[gp.posteam == t]
    allp = D[(D.game_id == gid) & (D.posteam == t)]
    box[t] = dict(plays=int(len(o)), epa=r3(o.epa_h.mean()), sr=r3(100 * o.succ.mean(), 1), pass_yds=int(o.passing_yards.fillna(0).sum()),
                  rush_yds=int(o.rushing_yards.fillna(0).sum()), sacks_taken=int(allp.sack.fillna(0).sum()),
                  turnovers=int(allp.interception.fillna(0).sum() + allp.fumble_lost.fillna(0).sum()),
                  third=f"{int(allp.down.eq(3).mul(allp.yards_gained >= allp.ydstogo).sum())}/{int((allp.down == 3).sum())}",
                  expl=int(((o.qb_dropback == 1) & (o.yards_gained >= 20)).sum() + ((o.qb_dropback != 1) & (o.yards_gained >= 10)).sum()))
drives = []
for (dn, t), d in D[(D.game_id == gid) & D.posteam.notna() & D.fixed_drive.notna()].groupby(["fixed_drive", "posteam"]):
    drives.append(dict(n=int(dn), team=t, q=int(d.qtr.iloc[0]), start=str(d.time.iloc[0]), plays=int(d.play_type.isin(["pass", "run"]).sum()),
                       yds=int(d.yards_gained.fillna(0)[d.play_type.isin(["pass", "run"])].sum()), result=str(d.fixed_drive_result.iloc[0]),
                       epa=r3(d.epa_h.sum(), 2)))
drives.sort(key=lambda z: z["n"])
cp = json.load(open(next((ROOT / "graphics/nfl").glob(f"*/{gid}.json"))))
dump("nfl_recap.json", dict(game_id=gid, home=home, away=away, names={t: TEAMS.nickname.get(t, t) for t in (home, away)},
                            colors={t: [TC.color.get(t), TC.color2.get(t)] for t in (home, away)},
                            score={home: int(G.home_score.iloc[0]), away: int(G.away_score.iloc[0])}, week=int(G.week.iloc[0]),
                            plays=plays, box=box, drives=drives, copy=dict(text=cp.get("text"), headline=cp.get("headline"), facts=cp.get("facts"))))
print("ok", out)
