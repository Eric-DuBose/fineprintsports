"""NHL season to date for the website's team, standings and today pages (cheap: one pass over the event table).

    OMP_NUM_THREADS=1 python3 site/scripts/export/nhl_season.py OUT_DIR [THROUGH]

Writes OUT_DIR/season.json (league table by day, rank history, team metrics with league rank and last-10 value) and
OUT_DIR/teams/<ABBR>.json (every game this season: score, decision, shots, xG all and 5-on-5, deserve to win, pregame
chance, goalies' GSAx, plus season shot heat maps for and against and the team's player leaders).

Models (house code, nothing new): FP-xG v1 (nhl/game/xg.py; nhl/game/data/xg_model.pkl when export_nhl_games.py left one,
else the production window fit), pregame chance v2 walk-forward (nhl/game/pregame.py, the recap's model), Deserve to Win
(nhl/game/gamedata.deserve, exact Poisson-binomial). Standings are rebuilt from nhl/game/data/games_20262027.csv.
"""
import csv, json, math, os, pathlib, pickle, sys
from collections import defaultdict
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import fpjson  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "nhl/game")); sys.path.insert(0, str(ROOT))
import xg, pregame  # noqa: E402
from gamedata import deserve  # noqa: E402

OUT = pathlib.Path(sys.argv[1]); (OUT / "teams").mkdir(parents=True, exist_ok=True)
THROUGH = sys.argv[2] if len(sys.argv) > 2 else "9999-12-31"
SEASON = pregame.SEASON
ID = pregame.ID
r = lambda v, n=3: None if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else round(float(v), n)

# ---------- schedule and results (all 82 games: past ones have scores)
GS = [g for g in csv.DictReader(open(ROOT / f"nhl/game/data/games_{SEASON}.csv"))]
done = [g for g in GS if g["state"] in ("OFF", "FINAL") and g["home_score"] != "" and g["date"] <= THROUGH]
done.sort(key=lambda g: (g["date"], g["game_id"]))
NAMES = {}
for p in sorted((ROOT / "data").glob("standings_*.csv")):
    for row in csv.DictReader(open(p)):
        NAMES[row["team"]] = dict(place=row["name"], division=row["division"])
CONF = {"Atlantic": "Eastern", "Metropolitan": "Eastern", "Central": "Western", "Pacific": "Western"}
import logo_ink  # noqa: E402  (every team name prints in its logo's first color: logo_ink.py, Dec 22)
INK = {t: c[0] for t, c in logo_ink.NHL.items()}

# ---------- events, xG, pregame
EV = xg.load()
EV = EV[EV.season == SEASON]
SH = xg.features(xg.load())   # features need prior seasons only for handedness lookups; keep the season below
SH = SH[SH.season == SEASON].copy()
mp = xg.DATA / "xg_model.pkl"
if mp.exists():
    model = pickle.load(open(mp, "rb"))
else:
    allsh = xg.features(xg.load())
    model = xg.fit(allsh[xg.window(allsh)])
SH["xg"] = xg.predict(model, SH)
ALL_EV = xg.load()
ALL_SH = xg.features(ALL_EV); ALL_SH["xg"] = xg.predict(model, ALL_SH)
T = pregame.games(ALL_EV, ALL_SH)
PRE = pregame.walk_forward(pregame.features(T))   # index = gid
PRE = dict(zip(T.gid.values, PRE.values)) if len(PRE) == len(T) else PRE.to_dict()
ot = T[T.decision != "REG"]
OT_HOME = float(ot.hw.mean()) if len(ot) else 0.5

has_ev = set(SH.game_id.unique())


def on_pp(sit, home):
    """Did the scorer's team have the man advantage? sit: the feed's situation code (away goalie, away skaters, home skaters, home goalie)."""
    s = int(sit); ag, as_, hs_, hg = s // 1000 % 10, s // 100 % 10, s // 10 % 10, s % 10
    us, them = ((hs_, hg), (as_, ag)) if home else ((as_, ag), (hs_, hg))
    return us[0] - (us[1] == 0) > them[0] - (them[1] == 0) and not (us[0] == 1 and them[0] == 0)


SH["is5"] = (SH.own_sk == 5) & (SH.opp_sk == 5) & ~SH.empty_net & ~SH.own_pulled
# ---------- per game, per team
rows = defaultdict(list)
for g in done:
    gid, h, a = int(g["game_id"]), g["home"], g["away"]
    hs, as_ = int(g["home_score"]), int(g["away_score"])
    dec = g["last_period"] if g["last_period"] in ("OT", "SO") else "REG"
    s = SH[SH.game_id == gid] if gid in has_ev else None
    e = EV[EV.game_id == gid] if gid in has_ev else None
    hid = int(g["home_id"]); aid = int(g["away_id"])
    pre_h = PRE.get(gid)
    dtw_h = None; per = {}
    if s is not None and len(s):
        sh_h = s[(s.team_id == hid) & ~s.empty_net]; sh_a = s[(s.team_id == aid) & ~s.empty_net]
        dtw_h = deserve(sh_h.xg.values, sh_a.xg.values, OT_HOME)
        sog = e[e.type.isin(["shot-on-goal", "goal"]) & (e.period_type != "SO")]
        # power plays as pregame.team_stats counts them (the previews' numbers): offsetting same-second minors dropped, a pulled goalie's
        # extra attacker counts as even strength, penalty shots left out
        pn = e[(e.type == "penalty") & e.pen_min.isin([2, 4])]
        k_ = pn.groupby(["period", "sec"]).team_id.nunique(); off_ = set(k_[k_ > 1].index)
        pn = pn[[(p_, s_) not in off_ for p_, s_ in zip(pn.period, pn.sec)]]
        gl_ = e[(e.type == "goal") & (e.period_type != "SO")]
        ppg_ = {t_: sum(on_pp(x_, t_ == hid) for x_ in gl_[gl_.team_id == t_].situation) for t_ in (hid, aid)}
        for tid, opp in ((hid, aid), (aid, hid)):
            mine, theirs = s[s.team_id == tid], s[s.team_id == opp]
            gl = []
            for gk, fc in theirs[~theirs.empty_net].groupby("goalie_id"):
                gl.append([int(gk), r(fc.xg.sum() - fc.goal.sum(), 2), int(len(fc))])
            per[tid] = dict(sf=int((sog.team_id == tid).sum()), sa=int((sog.team_id == opp).sum()),
                            xf=r(mine[~mine.empty_net].xg.sum(), 2), xa=r(theirs[~theirs.empty_net].xg.sum(), 2),   # no empty net, as on the recaps
                           
                            xf5=r(mine[mine.is5].xg.sum(), 2), xa5=r(theirs[theirs.is5].xg.sum(), 2),
                            cf5=int(mine.is5.sum()), ca5=int(theirs.is5.sum()),
                            gf5=int(mine[mine.is5].goal.sum()), ga5=int(theirs[theirs.is5].goal.sum()),
                            ppg=ppg_[tid],
                            ppo=int((pn.team_id == opp).sum()),
                            ppga=ppg_[opp],
                            pko=int((pn.team_id == tid).sum()), goalies=gl)
    for t, o, home, gf, ga, tid in ((h, a, True, hs, as_, hid), (a, h, False, as_, hs, aid)):
        res = "W" if gf > ga else ("OTL" if dec != "REG" else "L")
        row = dict(gid=gid, date=g["date"], opp=o, home=home, gf=gf, ga=ga, dec=dec, res=res,
                   pre=r(pre_h if home else (1 - pre_h if pre_h is not None else None)),
                   dtw=r(dtw_h if home else (1 - dtw_h if dtw_h is not None else None)))
        row.update(per.get(tid, {}))
        rows[t].append(row)

# ---------- standings by day (from results), official points and 3-2-1
teams = sorted(rows)
dates = sorted({g["date"] for g in done})
tab = {t: dict(gp=0, w=0, l=0, otl=0, rw=0, otw=0, pts=0, p321=0, gf=0, ga=0) for t in teams}
hist = {t: [] for t in teams}   # [date, gp, pts, p321, league rank pts, league rank 321, div rank pts]
by_date = defaultdict(list)
for g in done: by_date[g["date"]].append(g)
def rank_of(key):
    order = sorted(teams, key=lambda t: (-tab[t][key], -(tab[t][key] / max(tab[t]["gp"], 1)), -tab[t]["rw"], t))
    return {t: i + 1 for i, t in enumerate(order)}
for d in dates:
    for g in by_date[d]:
        h, a = g["home"], g["away"]; hs, as_ = int(g["home_score"]), int(g["away_score"])
        dec = g["last_period"] if g["last_period"] in ("OT", "SO") else "REG"
        for t, gf, ga in ((h, hs, as_), (a, as_, hs)):
            T_ = tab[t]; T_["gp"] += 1; T_["gf"] += gf; T_["ga"] += ga
            if gf > ga:
                T_["w"] += 1; T_["pts"] += 2
                if dec == "REG": T_["rw"] += 1; T_["p321"] += 3
                else: T_["otw"] += 1; T_["p321"] += 2
            elif dec == "REG": T_["l"] += 1
            else: T_["otl"] += 1; T_["pts"] += 1; T_["p321"] += 1
    rp, r3 = rank_of("pts"), rank_of("p321")
    for t in teams:
        hist[t].append([d, tab[t]["gp"], tab[t]["pts"], tab[t]["p321"], rp[t], r3[t]])

# ---------- season metrics with league rank and last-10 value
def agg(gs):
    if not gs: return {}
    ev = [x for x in gs if "xf" in x]
    s = lambda k, L=ev: sum(x[k] for x in L)
    out = dict(gf=s("gf", gs) / len(gs), ga=s("ga", gs) / len(gs))
    if ev:
        out.update(sf=s("sf") / len(ev), sa=s("sa") / len(ev),
                   pp=100 * s("ppg") / max(s("ppo"), 1), pk=100 - 100 * s("ppga") / max(s("pko"), 1),
                   xg5=100 * s("xf5") / max(s("xf5") + s("xa5"), 1e-9), cf5=100 * s("cf5") / max(s("cf5") + s("ca5"), 1),
                   gf5=100 * s("gf5") / max(s("gf5") + s("ga5"), 1), xf=s("xf") / len(ev), xa=s("xa") / len(ev),
                   gsax=sum(sum(q[1] for q in x["goalies"]) for x in ev),
                   dtw=100 * sum(x["dtw"] for x in ev if x.get("dtw") is not None) / max(1, sum(1 for x in ev if x.get("dtw") is not None)),
                   shp=100 * sum(x["gf"] for x in ev) / max(s("sf"), 1),
                   svp=100 - 100 * sum(x["ga"] for x in ev) / max(s("sa"), 1))
    return out
MET = [("gf", "Goals for per game", True, 2), ("ga", "Goals against per game", False, 2), ("sf", "Shots on goal per game", True, 1),
       ("sa", "Shots allowed per game", False, 1), ("pp", "Power play %", True, 1), ("pk", "Penalty kill %", True, 1),
       ("xg5", "5-on-5 xG share %", True, 1), ("cf5", "5-on-5 shot share %", True, 1), ("gf5", "5-on-5 goal share %", True, 1),
       ("xf", "xG created per game", True, 2), ("xa", "xG allowed per game", False, 2), ("gsax", "Goals saved above expected", True, 1),
       ("dtw", "Average deserve-to-win %", True, 1), ("shp", "Shooting %", True, 1), ("svp", "Save %", True, 1)]
season = {t: agg(rows[t]) for t in teams}
last10 = {t: agg(rows[t][-10:]) for t in teams}
metrics = {t: {} for t in teams}
for k, label, hi, nd in MET:
    vals = {t: season[t].get(k) for t in teams if season[t].get(k) is not None}
    order = sorted(vals, key=lambda t: -vals[t] if hi else vals[t])
    for i, t in enumerate(order):
        v, v10 = vals[t], last10[t].get(k)
        better = None if v10 is None else ((v10 > v) if hi else (v10 < v)) if k != "gsax" else (v10 / 10 > v / max(len(rows[t]), 1))
        same = v10 is not None and abs(v10 - (v if k != "gsax" else v / max(len(rows[t]), 1) * 10)) < (0.02 * abs(v) + 0.01 if k != "gsax" else 0.3)
        metrics[t][k] = dict(v=r(v, nd), rank=i + 1, l10=r(v10, nd), trend=None if v10 is None else ("flat" if same else "up" if better else "down"))

# ---------- shot heat maps (5-on-5, offensive half; 6 ft cells), per 60-ish: xG per game; league average for contrast
CELL = 6
SH["dcell"] = np.clip((SH.depth.clip(lower=-6) + 6) // CELL, 0, 12).astype(int)   # -6..72 ft in front of the goal line
SH["lcell"] = np.clip((SH.lat + 42) // CELL, 0, 13).astype(int)                   # -42..42 ft across
def grid(df, n_games):
    gsum = df[df.is5].groupby(["dcell", "lcell"]).xg.sum()
    out = [[0.0] * 14 for _ in range(13)]
    for (d, l), v in gsum.items(): out[d][l] = round(v / max(n_games, 1), 4)
    return out
team_of = {v: k for k, v in ID.items()}
gp_ev = {t: sum(1 for x in rows[t] if "xf" in x) for t in teams}
n_team_games = sum(gp_ev.values())
lg = grid(SH, n_team_games)   # league: xG per team-game in each cell

# ---------- player leaders (skaters: goals, individual xG, shots; goalies: GSAx)
PL = pd.read_csv(ROOT / "nhl/game/data/players.csv").drop_duplicates("player_id").set_index("player_id")
pname = lambda pid: PL.name.get(int(pid), str(pid)) if pd.notna(pid) else "?"
ppos = lambda pid: PL.pos.get(int(pid), "") if pd.notna(pid) else ""
skaters = SH.groupby(["team_id", "p1"]).agg(ixg=("xg", "sum"), g=("goal", "sum"), n=("goal", "size"),
                                             ixg5=("xg", lambda s: s[SH.loc[s.index, "is5"]].sum())).reset_index()
gk = SH[~SH.empty_net].groupby(["goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size")).reset_index()
gk_team = SH[~SH.empty_net].assign(def_team=lambda d: np.where(d.team_id == d.home_id, d.away_id, d.home_id)).groupby("goalie_id").def_team.agg(lambda s: s.value_counts().index[0])

for t in teams:
    tid = next(k for k, v in ID.items() if v == t)
    mine = SH[SH.team_id == tid]; theirs = SH[(SH.team_id != tid) & ((SH.home_id == tid) | (SH.away_id == tid))]
    sk = skaters[skaters.team_id == tid].sort_values("ixg", ascending=False).head(14)
    gks = gk[gk.goalie_id.map(gk_team) == tid].sort_values("n", ascending=False).head(4)
    out = dict(team=t, place=NAMES.get(t, {}).get("place", t), division=NAMES.get(t, {}).get("division"), ink=INK.get(t),
               games=rows[t], hist=hist[t], metrics=metrics[t],
               heat=dict(cell=CELL, d0=-6, l0=-42, xf=grid(mine, gp_ev[t]), xa=grid(theirs, gp_ev[t]), league=lg),
               skaters=[dict(name=pname(x.p1), pos=ppos(x.p1), g=int(x.g), ixg=r(x.ixg, 2), ixg5=r(x.ixg5, 2), shots=int(x.n)) for x in sk.itertuples()],
               goalies=[dict(name=pname(x.goalie_id), faced=int(x.n), ga=int(x.ga), xga=r(x.xga, 2), gsax=r(x.xga - x.ga, 2)) for x in gks.itertuples()],
               schedule=[dict(gid=int(g["game_id"]), date=g["date"], opp=g["away"] if g["home"] == t else g["home"], home=g["home"] == t,
                              start=g["start_utc"]) for g in GS if t in (g["home"], g["away"]) and g["state"] not in ("OFF", "FINAL")][:12])
    fpjson.dump(OUT / "teams" / f"{t}.json", out)

def streak(gs):
    if not gs: return ""
    last, n = gs[-1]["res"], 0
    for x in reversed(gs):
        if x["res"] != last: break
        n += 1
    return {"W": "W", "L": "L", "OTL": "OT"}[last] + str(n)


table = []
for t in teams:
    T_ = tab[t]
    l10 = rows[t][-10:]
    table.append(dict(team=t, place=NAMES.get(t, {}).get("place", t), division=NAMES.get(t, {}).get("division"),
                      conference=CONF.get(NAMES.get(t, {}).get("division")), **T_,
                      l10="-".join(str(sum(x["res"] == k for x in l10)) for k in ("W", "L", "OTL")),
                      streak=streak(rows[t]),
                      xpts=r(sum((x["dtw"] or 0) * 2 for x in rows[t] if x.get("dtw") is not None), 1),
                      dtw_games=sum(1 for x in rows[t] if x.get("dtw") is not None),
                      pts_dtw_games=sum(2 if x["res"] == "W" else 1 if x["res"] == "OTL" else 0 for x in rows[t] if x.get("dtw") is not None),
                      metrics={k: metrics[t].get(k) for k in ("xg5", "gf", "ga", "pp", "pk", "gsax")}))
upsets = []
for t in teams:
    for x in rows[t]:
        if x["home"] and x.get("pre") is not None:
            w = x["gf"] > x["ga"]
            upsets.append(dict(gid=x["gid"], date=x["date"], home=t, away=x["opp"], hs=x["gf"], as_=x["ga"], dec=x["dec"],
                               pre_home=x["pre"], dtw_home=x.get("dtw"), winner_pre=r(x["pre"] if w else 1 - x["pre"])))
upsets.sort(key=lambda u: u["winner_pre"])
season_out = dict(season=SEASON, through=dates[-1] if dates else None, dates=dates, table=table, ink=INK,
                  upsets=upsets[:40], metric_labels={k: dict(label=l, hi=hi) for k, l, hi, _ in MET}, ot_home=r(OT_HOME),
                  n_games=len(done), n_with_events=sum(1 for g in done if int(g["game_id"]) in has_ev))
fpjson.dump(OUT / "season.json", season_out)
print("nhl season:", len(done), "games,", season_out["n_with_events"], "with play-by-play, through", season_out["through"])
