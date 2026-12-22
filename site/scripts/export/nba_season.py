"""NBA for the website: every final this season (game pages), team seasons, standings and tonight's previews.

    OMP_NUM_THREADS=1 python3 site/scripts/export/nba_season.py OUT_DIR [--days N] [--today YYYY-MM-DD]

Reads only the season tables the NBA desk already commits (nba/data/: games, plays with shot x/y, box scores,
standings, slates, season sims, injuries) and the house models in nba/models.py and nba/predict.py. Nothing is fetched
here except what predict.pregame already does for the card (ESPN injuries for tonight, when reachable).

Writes OUT_DIR/index.json (days, games, teams), games/<id>.json (recap: win chance after every play, shots with house
expected FG%, scoring runs, quarter lines, box score with Game Score and win chance added, rotation stints, swing
rarity, expected points and Four Factor points), previews/<id>.json (tonight), teams/<CODE>.json (season log, rating
over time, stats with league rank and last-10 value) and season.json (standings, odds from the latest season sim).
"""
import argparse, csv, json, math, pathlib, sys
from collections import defaultdict
from datetime import date, timedelta
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import fpjson  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "nba")); sys.path.insert(0, str(ROOT))
import models as M  # noqa: E402
import predict as P  # noqa: E402
import teams as TM  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--days", type=int, default=0); ap.add_argument("--today")
A = ap.parse_args()
OUT = pathlib.Path(A.out)
for d in ("games", "previews", "teams"): (OUT / d).mkdir(parents=True, exist_ok=True)
r = lambda v, n=3: None if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else round(float(v), n)
G = M.GAMES.sort_values("date").copy()
DATA = ROOT / "nba/data"
LAST_FINAL = G.date_et.max()
TODAY = A.today or (date.fromisoformat(LAST_FINAL) + timedelta(1)).isoformat()

# ---------- teams: names, conference, colors (house inks, clash rule)
STAND = sorted(DATA.glob("standings_*.csv"))
ST = list(csv.DictReader(open(STAND[-1]))) if STAND else []
names = {}
for g in G.itertuples():
    names[g.home] = dict(name=g.home_nick, full=g.home_name); names[g.away] = dict(name=g.away_nick, full=g.away_name)
def TO_ESPN(t):
    """Any team code (standings, slate) -> the ESPN code games.csv uses."""
    if t in names: return t
    return next((k for k, v in TM.ESPN_ABBR.items() if v == t and k in names), t)
CONF = {TO_ESPN(x["team"]): x["conf"] for x in ST}
for t in names:
    names[t]["place"] = names[t]["full"].replace(" " + names[t]["name"], "")
    names[t]["conf"] = CONF.get(t)
    try: names[t]["ink"] = TM.team_ink(TM.abbr(t))
    except Exception: names[t]["ink"] = "#1A1612"
def inks(a, h):
    try:
        ca, ch = TM.team_inks(TM.abbr(a), TM.abbr(h)); return {a: ca, h: ch}
    except Exception:
        return {a: names[a]["ink"], h: names[h]["ink"]}

# ---------- every final: the pregame number the recap uses, then the full game page
tg = M.tg()
xfg_tab, band = M.xfg_table()
SHOTS = M.shots()
pre = {}
def pregame_for(gid, h, a, d):
    if gid not in pre:
        try: pre[gid] = P.pregame(h, a, d)
        except Exception as e:
            print("pregame failed", gid, repr(e)[:120]); wp, m = M.pregame_wp(h, a, asof=d); pre[gid] = dict(p_home=wp, margin=m, score_home=None, score_away=None)
    return pre[gid]

first_page = (date.fromisoformat(LAST_FINAL) - timedelta(A.days - 1)).isoformat() if A.days else "0000"
SW = M.season_swings()
SWI = SW.set_index("game_id")
pb_all = M.PB
index_days = defaultdict(list)
for g in G.itertuples():
    gid, h, a, d = str(g.game_id), g.home, g.away, g.date_et
    pr = pregame_for(gid, h, a, d)
    ink = inks(a, h)
    row = SWI.loc[gid] if gid in SWI.index else None
    summ = dict(id=gid, date=d, start=g.date, home=h, away=a, hs=int(g.home_score), as_=int(g.away_score), ink=ink,
                pre_home=r(pr["p_home"]), margin=r(pr["margin"], 1), ot=int((g.home_lines.count("|") + 1) > 4) if isinstance(g.home_lines, str) else 0,
                low=r(row.low) if row is not None else None, swing=r(row.swing, 2) if row is not None else None, page=d >= first_page)
    index_days[d].append(summ)
    if d < first_page:
        continue
    try:
        p = M.ingame(gid, pr["margin"])
    except Exception as e:
        print(gid, "ingame failed", repr(e)[:150]); summ["page"] = False; continue
    p = p[p.type != "Substitution"]
    p["el"] = [M.elapsed(a_, t_) for a_, t_ in zip(p.period, p.t)]
    # win chance after every play, thinned to one point per moment (same game clock)
    wp = []
    for (el,), grp in p.groupby(["el"], sort=False):
        last = grp.iloc[-1]
        wp.append([r(el, 2), r(last.hwp), int(last.home_score), int(last.away_score)])
    wp.sort(key=lambda x: x[0])
    # moments: biggest win-chance changes, netted by clock
    key = p.period.astype(str) + "|" + p.clock.astype(str)
    mom = p.groupby(key, sort=False).agg(dwp=("dwp", "sum"), el=("el", "first"), text=("text", "last"), team=("team", "last"),
                                         hs=("home_score", "last"), as_=("away_score", "last"), hwp=("hwp", "last"))
    mom = mom.reindex(mom.dwp.abs().sort_values(ascending=False).index).head(8).sort_values("el")
    moments = [dict(el=r(x.el, 2), d=r(x.dwp), after=r(x.hwp), text=str(x.text)[:140], team=x.team if isinstance(x.team, str) else None,
                    hs=int(x.hs), as_=int(x.as_)) for x in mom.itertuples()]
    # shots: court location, distance, house expected FG%
    sh = SHOTS[SHOTS.game_id == gid]
    shots = []
    for z in sh.itertuples():
        xf = xfg_tab.get((z.db, z.fam), band[z.db])
        xx, yy = pd.to_numeric(z.x, errors="coerce"), pd.to_numeric(z.y, errors="coerce")
        ok = (xx == xx) and 0 <= xx <= 50 and -5 <= yy <= 94
        shots.append([z.team, r(M.elapsed(z.period, M.secs_left(z.period, z.clock)), 2), int(z.pts_att), int(z.made), r(xf),
                      r(xx, 1) if ok else None, r(yy, 1) if ok else None, r(z.dist, 0), z.fam, int(z.period)])
    fts = p[p.type.astype(str).str.startswith("Free Throw")]
    ft = [[x.team, r(x.el, 2), int(bool(x.scoring))] for x in fts.itertuples()]
    # scoring runs (unanswered points)
    runs, cur, pts_, st_ = [], None, 0, None
    sc_ = p[p.scoring == True]
    prev = None
    for x in sc_.itertuples():
        if x.team == cur: pts_ += int(x.value)
        else:
            if cur: runs.append((pts_, cur, st_, prev))
            cur, pts_, st_ = x.team, int(x.value), x
        prev = x
    if cur: runs.append((pts_, cur, st_, prev))
    runs = [dict(pts=n, team=t, el0=r(s.el, 2), el1=r(e.el, 2), hs0=int(s.home_score - (s.value if t == h else 0)), as0=int(s.away_score - (s.value if t == a else 0)),
                 hs1=int(e.home_score), as1=int(e.away_score)) for n, t, s, e in sorted(runs, key=lambda q: -q[0])[:5]]
    # box score with Game Score and WPA
    wpa = p[p.p1.notna()].groupby("p1").wpa.sum()
    box = pb_all[(pb_all.game_id == gid) & (pb_all.dnp != True)].copy()
    plist = []
    for _, b in box.iterrows():
        try: gs = M.game_score(b)
        except Exception: gs = None
        plist.append(dict(id=str(b.player_id), name=b["name"], short=b["short"], team=b.team, pos=b.pos, starter=bool(b.starter), min=b.MIN,
                          pts=b.PTS, reb=b.REB, ast=b.AST, stl=b.STL, blk=b.BLK, to=b.TO, fg=b.FG, tp=b["3PT"], ft=b.FT, pm=b["+/-"],
                          gs=r(gs, 1), wpa=r(wpa.get(str(b.player_id), 0.0))))
    # rotation stints
    try:
        stt = M.stints(gid, pr["margin"])
        stints = [[x.team, str(x.player_id), r(x.on, 2), r(x.off, 2), int(x.pf), int(x.pa), r(x.wp)] for x in stt.itertuples()]
    except Exception as e:
        print(gid, "stints failed", repr(e)[:100]); stints = []
    try: ep = M.expected_points(gid)
    except Exception: ep = {}
    try:   # expected points = the possession replay, as the recap and tonight card print it (models.replay_points, PR 185)
        for t, v in M.replay_points(gid).items():
            if t in ep: ep[t]["shot_count_xpts"] = ep[t]["xpts"]; ep[t]["xpts"] = v
            else: ep[t] = {"xpts": v}
    except Exception as e: print(gid, "replay_points failed", repr(e)[:100])
    try: ff = {t: {k: r(v, 1) for k, v in M.four_factor_points(gid, t).items()} for t in (h, a)}
    except Exception: ff = {}
    try: rar = {k: r(v) for k, v in M.rarity(gid).items() if k != "game_id"}
    except Exception: rar = None
    tgg = tg[tg.game_id == gid].set_index("team")
    teamstats = {t: {k: r(tgg.loc[t, k], 3) for k in ("poss", "efg", "tovr", "orbr", "ftr", "ortg", "drtg", "fga", "fta", "tpa", "tpm")} for t in (h, a) if t in tgg.index}
    lines = {h: [int(v) for v in str(g.home_lines).split("|")], a: [int(v) for v in str(g.away_lines).split("|")]}
    rec = dict(game_id=gid, date=d, start=g.date, home=h, away=a, names={h: names[h], a: names[a]}, ink=ink, score={h: int(g.home_score), a: int(g.away_score)},
               records={h: g.home_record, a: g.away_record}, lines=lines, pre=dict(p_home=r(pr["p_home"]), margin=r(pr["margin"], 1),
               score_home=pr.get("score_home"), score_away=pr.get("score_away"),
               inj_home=pr.get("inj_home"), inj_away=pr.get("inj_away")),
               wp=wp, moments=moments, shots=shots, ft=ft, runs=runs, box=plist, stints=stints,
               xpts={t: {k: r(v, 3) for k, v in e.items()} for t, e in ep.items()}, ff=ff, rarity=rar, team=teamstats,
               end=r(p.el.max(), 2))
    fpjson.dump(OUT / "games" / f"{gid}.json", rec)
    print(gid, d, a, "at", h, "ok", flush=True)

# ---------- team seasons: game log, rating over time, stats with rank and last 10
xm = {str(k): v for k, v in pd.read_csv(DATA / "xmargin.csv", dtype={"game_id": str}).set_index("game_id").xm.items()}
dates = sorted(G.date_et.unique())
rating_hist = defaultdict(list)
step_dates = dates[::3] + ([dates[-1]] if dates[-1] not in dates[::3] else [])
for d in step_dates + [TODAY]:
    try:
        rt, hca, pace = M.rating(d)
    except Exception as e:
        print("rating failed", d, e); continue
    order = rt.sort_values(ascending=False)
    for i, (t, v) in enumerate(order.items()):
        rating_hist[t].append([d, r(v, 2), i + 1])
STATS = [("net", "Net rating", True, 1), ("ortg", "Offense (points per 100)", True, 1), ("drtg", "Defense (allowed per 100)", False, 1),
         ("efg", "Shooting eFG%", True, 3), ("tovr", "Turnover %", False, 3), ("orbr", "Off. rebound %", True, 3), ("ftr", "Free throw rate", True, 3),
         ("pace", "Pace (possessions)", True, 1), ("fpm", "Shot quality margin", True, 1)]
tl = tg.sort_values("date").copy()
tl["fpm"] = [xm.get(gid, np.nan) * (1 if home else -1) for gid, home in zip(tl.game_id, tl.home)]
tl["pace"] = tl.poss
def summ_stats(df):
    if not len(df): return {}
    s = lambda c: df[c].sum()
    return dict(ortg=100 * s("pts") / s("poss"), drtg=100 * s("pts_o") / s("poss"), net=100 * (s("pts") - s("pts_o")) / s("poss"),
                efg=(s("fgm") + .5 * s("tpm")) / s("fga"), tovr=s("tov") / (s("fga") + .44 * s("fta") + s("tov")),
                orbr=s("orb") / (s("orb") + s("drb_o")), ftr=s("ftm") / s("fga"), pace=df.poss.mean(), fpm=df.fpm.mean())
season = {t: summ_stats(d_) for t, d_ in tl.groupby("team")}
last10 = {t: summ_stats(d_.tail(10)) for t, d_ in tl.groupby("team")}
THR = {"net": 1, "ortg": 1, "drtg": 1, "efg": .01, "tovr": .01, "orbr": .01, "ftr": .01, "pace": 1, "fpm": 1}
metrics = defaultdict(dict)
for k, lab, hi, nd in STATS:
    vals = {t: v[k] for t, v in season.items() if v.get(k) == v.get(k)}
    order = sorted(vals, key=lambda t: -vals[t] if hi else vals[t])
    for i, t in enumerate(order):
        v, v10 = vals[t], last10[t].get(k)
        tr = None if v10 is None or v10 != v10 else ("flat" if abs(v10 - v) < THR[k] else ("up" if (v10 > v) == hi else "down"))
        metrics[t][k] = dict(v=r(v, nd), rank=i + 1, l10=r(v10, nd), trend=tr)
for t in names:
    gl = tl[tl.team == t]
    games = []
    for x in gl.itertuples():
        pr = pre.get(x.game_id, {})
        ph = pr.get("p_home")
        games.append(dict(gid=x.game_id, date=x.date, opp=x.opp, home=bool(x.home), pf=int(x.pts), pa=int(x.pts_o), res="W" if x.pts > x.pts_o else "L",
                          ortg=r(x.ortg, 1), drtg=r(x.drtg, 1), poss=r(x.poss, 1), efg=r(x.efg), tovr=r(x.tovr), orbr=r(x.orbr), ftr=r(x.ftr),
                          xm=r(x.fpm, 1), pre=r(ph if x.home else (1 - ph) if ph is not None else None)))
    sched = M.pd.read_csv(DATA / "schedule.csv", dtype={"game_id": str})
    up = sched[(sched.date >= TODAY) & ((sched.home == t) | (sched.away == t))].head(12)
    out = dict(team=t, **names[t], games=games, rating=rating_hist.get(t, []), metrics=metrics.get(t, {}),
               stat_labels={k: dict(label=l, hi=hi) for k, l, hi, _ in STATS},
               schedule=[dict(gid=x.game_id, date=x.date, opp=x.away if x.home == t else x.home, home=x.home == t) for x in up.itertuples()])
    fpjson.dump(OUT / "teams" / f"{t}.json", out)

# ---------- standings and odds (latest table + season sim saved by the desk)
sims = sorted(DATA.glob("sim_*.json"))
proj = {}
try:
    import season_sim
    R_ = season_sim.run(TODAY, {x["team"]: (int(x["w"]), int(x["l"])) for x in ST})
    proj = {TO_ESPN(t): v for t, v in R_.items() if not t.startswith("_")}
except Exception as e:
    print("season sim failed:", repr(e)[:200])
table = []
for x in ST:
    c = TO_ESPN(x["team"])
    table.append(dict(team=c, place=x["name"], conf=x["conf"], w=int(x["w"]), l=int(x["l"]), home=x["home"], away=x["away"], ppg=float(x["ppg"]),
                      opp=float(x["opp_ppg"]), streak=x["streak"], l10=x["l10"], net=metrics[c].get("net"), rating=(rating_hist.get(c) or [[None, None, None]])[-1][1],
                      proj=[proj[c]["proj_w"], proj[c]["proj_l"], proj[c]["p10"], proj[c]["p90"]] if c in proj else None))
# standings by day for the race chart, from the finals
wl = defaultdict(lambda: [0, 0]); race = defaultdict(list)
for d in dates:
    for g in G[G.date_et == d].itertuples():
        hw = g.home_score > g.away_score
        wl[g.home][0 if hw else 1] += 1; wl[g.away][1 if hw else 0] += 1
    for t in names: race[t].append([d, wl[t][0], wl[t][1]])

# ---------- tonight: slate with the card's prediction and both teams' profiles
slate_f = DATA / f"slate_{TODAY}.csv"
upcoming = []
if slate_f.exists():
    rt = P.ratings(TODAY); prof = P.profile(TODAY)
    inj = P.fetch_injuries(TODAY, fetch=False)
    gotn_f = DATA / f"gotn_{TODAY}.json"; gotn = json.loads(gotn_f.read_text()) if gotn_f.exists() else {}
    sched = pd.read_csv(DATA / "schedule.csv", dtype={"game_id": str})
    for i, x in enumerate(csv.DictReader(open(slate_f))):
        h, a = TO_ESPN(x["home"]), TO_ESPN(x["away"])
        try:
            pd_ = P.predict(h, a, TODAY, rating=rt, prof=prof, b2b=[t for t in (h, a) if M.back_to_back(t, TODAY)], inj=inj)
        except Exception as e:
            print("preview failed", a, h, e); continue
        gid = next((s.game_id for s in sched.itertuples() if s.date == TODAY and s.home == h and s.away == a), f"{TODAY}-{a}-{h}")
        h2h = P.head_to_head(a, h, TODAY)
        sp = dict(id=gid, date=TODAY, home=h, away=a, time=x.get("time_et"), tv=x.get("tv"), line=x.get("line"), ink=inks(a, h),
                  p_home=r(pd_["p_home"]), margin=r(pd_["margin"], 1), score_home=pd_["score_home"], score_away=pd_["score_away"], total=r(pd_["total"], 1),
                  inj_home=pd_["inj_home"], inj_away=pd_["inj_away"], gotn=bool(gotn and gotn.get("home") in (x["home"], h) and gotn.get("away") in (x["away"], a)),
                  b2b=[t for t in (h, a) if M.back_to_back(t, TODAY)], h2h=h2h, upcoming=True,
                  teams={t: dict(metrics=metrics.get(t, {}), record=f"{wl[t][0]}-{wl[t][1]}", last=[gg for gg in (json.loads((OUT / 'teams' / f'{t}.json').read_text())["games"])][-10:]) for t in (h, a)})
        fpjson.dump(OUT / "previews" / f"{gid}.json", sp)
        index_days[TODAY].append({k: sp[k] for k in ("id", "date", "home", "away", "time", "tv", "line", "ink", "p_home", "margin", "score_home", "score_away", "gotn", "upcoming")})
    print("previews", TODAY, len(index_days[TODAY]))

odds = json.loads(sims[-1].read_text()) if sims else None
fpjson.dump(OUT / "season.json", dict(through=LAST_FINAL, table=table, race=race, rating=rating_hist, metrics=metrics,
                                                 stat_labels={k: dict(label=l, hi=hi) for k, l, hi, _ in STATS}, tonight_sim=odds))
fpjson.dump(OUT / "index.json", dict(sport="nba", through=LAST_FINAL, today=TODAY, days=sorted(index_days),
                                                games={d: v for d, v in sorted(index_days.items())}, teams=names))
print("nba:", len(G), "finals,", sum(1 for v in index_days.values() for x in v if x.get("page")), "game pages, today", TODAY)
