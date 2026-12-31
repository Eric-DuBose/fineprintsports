"""NFL season to date for the website: team seasons, league ranks by week, and a full-depth preview for every game of
the next week (the content of Eric's approved full-page preview, Dec 19, for each game).

    python3 site/scripts/export/nfl_season.py OUT_DIR      (after python3 nfl/refresh.py and export_nfl_games.py)

Reads nfl/raw/games.csv, nfl/data/pbp_2026_house.pkl (house EPA and win probability), nfl/play_replay.py
(deserve to win; games through Week 15 keep the number they were posted with), nfl/data/pick_ledger_2026.csv (our picks as posted or replayed), nfl/data/eric_picks_2026.csv,
OUT_DIR/weeks/<w>.json (standings, odds and the week's model lines from export_nfl_games.py) and the nflverse injury and
snap files in nfl/raw/avail/. Writes OUT_DIR/teams/<TEAM>.json, OUT_DIR/season.json and OUT_DIR/previews/<game_id>.json.

Score grid: 10,000 finals drawn from every real NFL final since 2000 (either team winning), weighted toward the model's
margin and total with normal kernels (sd 13.5 margin, 13.0 total) and calibrated so the share of home wins equals the
model's win chance and the mean total equals the model's total: the method of the Dec 19 preview.
"""
import json, math, pathlib, pickle, sys
from collections import defaultdict
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
NFL = ROOT / "nfl"
sys.path.insert(0, str(NFL)); sys.path.insert(0, str(pathlib.Path(__file__).parent))
import fpjson  # noqa: E402
import weekly as W  # noqa: E402

OUT = pathlib.Path(sys.argv[1])
for d in ("teams", "previews"): (OUT / d).mkdir(parents=True, exist_ok=True)
r = lambda v, n=3: None if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else round(float(v), n)
SEASON = W.SEASON
G = pd.read_csv(NFL / "raw/games.csv", low_memory=False)
g26 = G[(G.season == SEASON) & (G.game_type == "REG")].copy()
done = g26[g26.home_score.notna()].copy()
LAST_WK = int(done.week.max())
D = pd.read_pickle(NFL / "data/pbp_2026_house.pkl")
D = D[D.game_id.isin(done.game_id)]
_TD = pd.read_csv(NFL / "raw/pbp_2026.csv.gz", usecols=["game_id", "play_id", "third_down_converted", "third_down_failed"], low_memory=False)
D = D.merge(_TD, on=["game_id", "play_id"], how="left")   # nflverse's third-down flags (penalty conversions included)
S = D[D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()].copy()
S["expl"] = ((S.play_type == "pass") & (S.yards_gained >= 20)) | ((S.play_type == "run") & (S.yards_gained >= 10))
S["dropback"] = S.qb_dropback == 1
S["third"] = S.down == 3
S["success"] = S.epa_h > 0
TEAMS = sorted(W.DIV_OF)
LAST_N = 4   # NFL trend window (Eric, Dec 19: last 4 games, max 6)


def gids(t):
    x = done[(done.home_team == t) | (done.away_team == t)].sort_values("week")
    return list(x.game_id)


def side_stats(df, P_, t, side):
    db = df[df.dropback]; ru = df[(df.play_type == "run") & (df.qb_scramble != 1)]
    x = P_[(P_.posteam == t) if side == "o" else (P_.defteam == t)]
    x = x[x.fixed_drive.notna() & x.down.notna()]
    dr = x.groupby(["game_id", "fixed_drive"]).agg(minyl=("yardline_100", "min"), res=("fixed_drive_result", "last"))
    dr = dr[dr.minyl <= 20]
    return dict(epa=df.epa_h.mean(), sr=df.success.mean(), pass_epa=db.epa_h.mean(), rush_epa=ru.epa_h.mean(),
                expl=df.expl.mean(), sack=db.sack.mean() if len(db) else np.nan,
                third=(lambda c, f: c / (c + f) if c + f else np.nan)(x.third_down_converted.fillna(0).sum(), x.third_down_failed.fillna(0).sum()),
                rz=(dr.res == "Touchdown").mean() if len(dr) else np.nan, plays=len(df))


def st_points(P_, t):
    """Special teams proxy: points from field goals over expected (house make chance x 3), total."""
    fg = P_[(P_.field_goal_attempt == 1) & (P_.posteam == t) & P_.fg_xmake.notna()]
    return 3 * ((fg.field_goal_result == "made").astype(float) - fg.fg_xmake).sum()


rows, logs = {}, {}
import play_replay  # noqa: E402
import pick_record as PR  # noqa: E402  (the posted record: same grading as the Wednesday preview and The Scorecard)
ledger = PR.ledger(SEASON)
try:   # live-posted weeks the ledger workflow has not locked yet, read without writing (as posted_record does)
    _add = PR.lock_posted(SEASON, dry=True, quiet=True)
    if _add: ledger = pd.concat([ledger, *_add.values()], ignore_index=True)
except Exception as e: print("pending ledger weeks skipped", repr(e))
ledger = PR.grade(ledger, G)
LED = {x.game_id: x for x in ledger.itertuples()}
import eric_picks as EP  # noqa: E402
_close = G.set_index("game_id").spread_line.to_dict()   # closing line, positive = home favored (what the grade uses from Week 15)
def _sp(gid, week):
    """From Week 15 on the spread grade is the posted score pick against the closing line (pick_record.grade)."""
    if week < 15: return None, None
    try: sp = EP.model_score_pick(gid, SEASON)
    except Exception: sp = None
    c = _close.get(gid)
    return sp, (None if c is None or c != c else r(float(c), 1))
dtw_cache = {}
for t in TEAMS:
    gl = gids(t); last = set(gl[-LAST_N:])
    o, d = S[S.posteam == t], S[S.defteam == t]
    P_ = D[D.game_id.isin(gl)]; P10 = P_[P_.game_id.isin(last)]
    tg = done[done.game_id.isin(gl)]
    pf = np.where(tg.home_team == t, tg.home_score, tg.away_score); pa = np.where(tg.home_team == t, tg.away_score, tg.home_score)
    lm = tg.game_id.isin(last).values
    give = ((P_.posteam == t) & ((P_.interception == 1) | (P_.fumble_lost == 1))).sum()
    take = ((P_.defteam == t) & ((P_.interception == 1) | (P_.fumble_lost == 1))).sum()
    give10 = ((P10.posteam == t) & ((P10.interception == 1) | (P10.fumble_lost == 1))).sum()
    take10 = ((P10.defteam == t) & ((P10.interception == 1) | (P10.fumble_lost == 1))).sum()
    so, sd = side_stats(o, P_, t, "o"), side_stats(d, P_, t, "d")
    so4, sd4 = side_stats(o[o.game_id.isin(last)], P10, t, "o"), side_stats(d[d.game_id.isin(last)], P10, t, "d")
    st_all = st_points(P_, t) / max(len(gl), 1); st4 = st_points(P10, t) / max(len(last), 1)
    rows[t] = dict(pf=pf.mean(), pa=pa.mean(), pf4=pf[lm].mean(), pa4=pa[lm].mean(), to=(take - give) / len(gl), to4=(take10 - give10) / max(len(last), 1),
                   st=st_all, st4=st4,
                   **{f"o_{k}": v for k, v in so.items()}, **{f"d_{k}": v for k, v in sd.items()},
                   **{f"o4_{k}": v for k, v in so4.items()}, **{f"d4_{k}": v for k, v in sd4.items()})
    L = []
    for gid in gl:
        gr = done[done.game_id == gid].iloc[0]; home = gr.home_team == t
        if gid not in dtw_cache:
            try: dtw_cache[gid] = play_replay.home_share(D[D.game_id == gid])
            except Exception as e: print("dtw failed", gid, e); dtw_cache[gid] = None
        dh = dtw_cache[gid]
        led = LED.get(gid)
        pre = None
        if led is not None and isinstance(led.win_pct, (int, float)) and led.win_pct == led.win_pct:
            pre = float(led.win_pct) / (100 if led.win_pct > 1 else 1); pre = pre if led.pick == t else 1 - pre
        L.append(dict(gid=gid, week=int(gr.week), date=str(gr.gameday), opp=gr.away_team if home else gr.home_team, home=bool(home),
                      pf=int(gr.home_score if home else gr.away_score), pa=int(gr.away_score if home else gr.home_score),
                      dtw=r(dh if home else (1 - dh) if dh is not None else None),
                      off=r(S[(S.game_id == gid) & (S.posteam == t)].epa_h.mean()), deff=r(S[(S.game_id == gid) & (S.defteam == t)].epa_h.mean()),
                      sr=r(S[(S.game_id == gid) & (S.posteam == t)].success.mean()),
                      qb=(gr.home_qb_name if home else gr.away_qb_name) if "home_qb_name" in gr else None,
                      pick=led.pick if led is not None else None, line=r(led.our_line, 1) if led is not None else None,
                      ats=(led.ats or None) if led is not None else None,
                      score_pick=_sp(gid, int(gr.week))[0] if led is not None else None, closing=_sp(gid, int(gr.week))[1] if led is not None else None,
                      market=r(led.market_line, 1) if led is not None else None))
    logs[t] = L
T = pd.DataFrame(rows).T.astype(float)
# season metrics shown everywhere: number, NFL rank (1 = best), last-4 value and trend
MET = [("pf", "Points per game", True, 1), ("pa", "Points allowed per game", False, 1), ("o_epa", "Offense EPA per play", True, 3),
       ("d_epa", "Defense EPA per play allowed", False, 3), ("o_pass_epa", "Passing EPA per dropback", True, 3), ("o_rush_epa", "Rushing EPA per carry", True, 3),
       ("d_pass_epa", "Pass defense EPA per dropback", False, 3), ("d_rush_epa", "Run defense EPA per carry", False, 3),
       ("o_sr", "Offense success rate", True, 3), ("d_sr", "Defense success rate allowed", False, 3), ("o_third", "Third-down conversion rate", True, 3),
       ("d_third", "Third-down rate allowed", False, 3), ("o_rz", "Red-zone touchdown rate", True, 3), ("d_rz", "Red-zone TD rate allowed", False, 3),
       ("o_expl", "Explosive play rate", True, 3), ("d_expl", "Explosive plays allowed", False, 3), ("o_sack", "Sack rate allowed", False, 3),
       ("d_sack", "Defensive sack rate", True, 3), ("to", "Turnover margin per game", True, 2), ("st", "Field goals over expected (points per game)", True, 2)]
L4 = {"pf": "pf4", "pa": "pa4", "to": "to4", "st": "st4"}
metrics = defaultdict(dict)
for k, lab, hi, nd in MET:
    col = T[k]; rk = col.rank(ascending=not hi, method="min", na_option="bottom")
    k4 = L4.get(k, k.replace("o_", "o4_").replace("d_", "d4_"))
    for t in TEAMS:
        v, v4 = T.at[t, k], T.at[t, k4] if k4 in T else np.nan
        thr = 0.02 * abs(v) + (0.01 if nd >= 3 else 0.3)
        tr = None if v4 != v4 else ("flat" if abs(v4 - v) < thr else ("up" if (v4 > v) == hi else "down"))
        rk4 = int((T[k4] > v4).sum() + 1) if hi and k4 in T and v4 == v4 else int((T[k4] < v4).sum() + 1) if k4 in T and v4 == v4 else None
        metrics[t][k] = dict(v=r(v, nd), rank=int(rk[t]), l4=r(v4, nd), rank4=rk4, trend=tr)
# unit ranks: offense, defense, special teams (season and last 4) for "who is hot"
unit = {}
for t in TEAMS:
    unit[t] = dict(off=metrics[t]["o_epa"]["rank"], off4=metrics[t]["o_epa"]["rank4"], deff=metrics[t]["d_epa"]["rank"], def4=metrics[t]["d_epa"]["rank4"],
                   st=metrics[t]["st"]["rank"], st4=metrics[t]["st"]["rank4"])
# power rating by week (house ratings on games through each week) -> rank history for the bump chart
rank_hist = defaultdict(list)
for w in range(1, LAST_WK + 1):
    dn = done[done.week <= w]
    try:
        rt, hfa = W.ratings(dn)
    except Exception as e:
        print("ratings failed week", w, e); continue
    order = sorted(rt, key=lambda k: -rt[k])
    for i, t in enumerate(order): rank_hist[t].append([w, r(rt[t], 2), i + 1])
rt_now, hfa_now = W.ratings(done)

# standings and odds from the latest as-of week file (export_nfl_games.py)
wk_files = sorted((OUT / "weeks").glob("*.json"), key=lambda p: int(p.stem))
WEEKS = {int(p.stem): json.loads(p.read_text()) for p in wk_files}
left_ = g26[g26.home_score.isna()]
NEXT = int(left_.week.min()) if len(left_) else None        # the week with games still to play (can be the current week)
cur = WEEKS.get(NEXT) or {}                                  # the model's lines as they stood entering that week
latest = WEEKS[max(WEEKS)] if WEEKS else {}                  # standings and odds with every result so far
TEAM_ROWS = {x["team"]: x for x in latest.get("teams", [])}
INK = {t: W.ink(t) for t in TEAMS}

# ---------- team files
sched_left = g26[g26.home_score.isna()].sort_values(["week", "gameday"])
for t in TEAMS:
    up = sched_left[(sched_left.home_team == t) | (sched_left.away_team == t)]
    out = dict(team=t, name=W.NICK.get(t, t), place=W.TEAMS.location.get(t, t) if "location" in W.TEAMS else t, ink=INK[t], div=W.DIV_OF[t], conf=W.CONF_OF[t],
               games=logs[t], metrics=metrics[t], units=unit[t], rating=rank_hist.get(t, []), row=TEAM_ROWS.get(t),
               schedule=[dict(gid=x.game_id, week=int(x.week), date=str(x.gameday), opp=x.away_team if x.home_team == t else x.home_team,
                              home=x.home_team == t) for x in up.itertuples()],
               metric_labels={k: dict(label=l, hi=hi) for k, l, hi, _ in MET})
    fpjson.dump(OUT / "teams" / f"{t}.json", out)

# ---------- full-depth previews for the next week
rng = np.random.default_rng(19)
GH = G[G.home_score.notna() & (G.season >= 2000)]
wsc = np.maximum(GH.home_score, GH.away_score).astype(int); lsc = np.minimum(GH.home_score, GH.away_score).astype(int)
pairs = pd.Series(list(zip(wsc, lsc))).value_counts()
pairs = pairs[[a > b for a, b in pairs.index]]
cand = np.array([c for (a, b) in pairs.index for c in ((a, b), (b, a))]); base = np.repeat(pairs.values.astype(float), 2)
cm, ct = cand[:, 0] - cand[:, 1], cand.sum(1)
MB = [(15, 99), (8, 14), (4, 7), (1, 3), (-3, -1), (-7, -4), (-14, -8), (-99, -15)]
TB = [(0, 40), (41, 48), (49, 56), (57, 64), (65, 200)]


def score_grid(p_home, total, margin):
    MU, TOT = margin, total
    for _ in range(40):
        lw = 0.5 * np.log(base) - (cm - MU) ** 2 / (2 * 13.5 ** 2) - (ct - TOT) ** 2 / (2 * 13.0 ** 2)
        p = np.exp(lw - lw.max()); p /= p.sum()
        pw, et = (p * (cm > 0)).sum(), (p * ct).sum()
        MU += (p_home - pw) * 20; TOT += (total - et) * 0.8
    F = cand[rng.choice(len(cand), 10000, p=p)]
    mm, tt = F[:, 0] - F[:, 1], F.sum(1)
    grid = [[int(((mm >= a) & (mm <= b) & (tt >= c) & (tt <= d)).sum()) for (c, d) in TB] for (a, b) in MB]
    top = pd.Series([f"{a}-{b}" for a, b in F]).value_counts().head(10)
    return dict(grid=grid, mb=MB, tb=TB, home_win=r(float((mm > 0).mean())), mean_total=r(float(tt.mean()), 1),
                top=[[k, int(v)] for k, v in top.items()], p_one_score=r(float((np.abs(mm) <= 8).mean())))


inj = pd.read_csv(NFL / "raw/avail/injuries_2026.csv", low_memory=False) if (NFL / "raw/avail/injuries_2026.csv").exists() else None
snaps = pd.read_csv(NFL / "raw/avail/snap_counts_2026.csv", low_memory=False) if (NFL / "raw/avail/snap_counts_2026.csv").exists() else None
eric = pd.read_csv(NFL / "data/eric_picks_2026.csv") if (NFL / "data/eric_picks_2026.csv").exists() else None


def has_report(teams, week):
    """Has either team given a game status yet? The page says so instead of "No one listed" when the final report isn't out."""
    return inj is not None and bool(((inj.week == week) & inj.team.isin(teams) & inj.report_status.notna()).any())


def injuries(t, week):
    if inj is None: return []
    x = inj[(inj.team == t) & (inj.week == week) & inj.report_status.isin(["Out", "Doubtful", "Questionable"])]
    if not len(x): return []
    share = {}
    if snaps is not None:
        s = snaps[(snaps.team == t)]
        share = s.groupby("player").apply(lambda q: max(q.offense_pct.mean(), q.defense_pct.mean())).to_dict()
    out = [dict(name=y.full_name, pos=y.position, status=y.report_status, injury=y.report_primary_injury if isinstance(y.report_primary_injury, str) else None,
                snaps=r(share.get(y.full_name), 2)) for y in x.itertuples()]
    out.sort(key=lambda z: -(z["snaps"] or 0))
    return out[:6]


RADAR = [("o_epa", "d_epa", "EPA per play"), ("o_pass_epa", "d_pass_epa", "Passing"), ("o_rush_epa", "d_rush_epa", "Running"),
         ("o_third", "d_third", "Third downs"), ("o_rz", "d_rz", "Red zone")]
DIV_LEAD = {}
for t, x in TEAM_ROWS.items():
    if x.get("divrank") == 1: DIV_LEAD[t] = True
week_games = cur.get("games", [])
prev_out = []
for gm in week_games:
    a, h = gm["away"], gm["home"]
    if gm["game_id"] in set(done.game_id): continue
    row = g26[g26.game_id == gm["game_id"]]
    row = row.iloc[0] if len(row) else None
    # our line is "fav by x": home margin = +x when home is the favorite
    hm = abs(gm["line"]) if gm["fav"] == h else -abs(gm["line"])
    grid = score_grid(gm["p_home"], gm["total"] or 45.0, hm)
    e = None
    if eric is not None:
        ex = eric[eric.game_id == gm["game_id"]]
        if len(ex): e = dict(away=int(ex.iloc[-1].away_score), home=int(ex.iloc[-1].home_score))
    radar = {}
    for side, (off, de) in (("away_ball", (a, h)), ("home_ball", (h, a))):
        radar[side] = [dict(label=lab, off=metrics[off][ok]["rank"], deff=metrics[de][dk]["rank"]) for ok, dk, lab in RADAR]
    gaps = []
    for ok, dk, lab in RADAR:
        for off, de in ((a, h), (h, a)):
            gaps.append(dict(label=lab, off=off, deff=de, off_rank=metrics[off][ok]["rank"], def_rank=metrics[de][dk]["rank"],
                             gap=abs(metrics[off][ok]["rank"] - metrics[de][dk]["rank"])))
    gaps.append(dict(label="Special teams", off=a, deff=h, off_rank=metrics[a]["st"]["rank"], def_rank=metrics[h]["st"]["rank"],
                     gap=abs(metrics[a]["st"]["rank"] - metrics[h]["st"]["rank"]), st=True))
    gaps.sort(key=lambda z: -z["gap"])
    weather = None
    if row is not None:
        weather = dict(roof=row.roof if isinstance(row.roof, str) else None, temp=r(row.temp, 0) if "temp" in row else None,
                       wind=r(row.wind, 0) if "wind" in row else None, surface=row.surface if isinstance(row.surface, str) else None)
    market = None
    if row is not None and row.spread_line == row.spread_line:
        market = dict(spread=r(row.spread_line, 1), total=r(row.total_line, 1),
                      home_ml=r(row.home_moneyline, 0) if row.home_moneyline == row.home_moneyline else None,
                      away_ml=r(row.away_moneyline, 0) if row.away_moneyline == row.away_moneyline else None)
    pv = dict(game_id=gm["game_id"], week=NEXT, day=gm["day"], time=gm["time"], away=a, home=h, ink=dict(zip((a, h), W.pair_colors(a, h))),
              names={a: W.NICK[a], h: W.NICK[h]}, records={t: TEAM_ROWS.get(t, {}) for t in (a, h)},
              model=dict(p_home=gm["p_home"], fav=gm["fav"], line=abs(gm["line"]), total=gm["total"], pick=gm["pick"]), eric=e, market=market,
              network=row.get("network") if row is not None and "network" in row else None, weather=weather,
              got_here={t: logs[t] for t in (a, h)}, radar=radar, gaps=gaps[:3],
              scatter=[dict(team=t, pf=r(T.at[t, "pf"], 1), pa=r(T.at[t, "pa"], 1), conf=W.CONF_OF[t], lead=bool(DIV_LEAD.get(t))) for t in TEAMS],
              sim=grid, hot={t: unit[t] for t in (a, h)}, swing=gm.get("swing"), injuries={t: injuries(t, NEXT) for t in (a, h)}, injury_report=has_report((a, h), NEXT),
              metrics={t: metrics[t] for t in (a, h)}, h2h=[dict(season=int(x.season), week=int(x.week), away=x.away_team, home=x.home_team,
                                                                as_=int(x.away_score), hs=int(x.home_score))
                                                           for x in G[G.home_score.notna() & (((G.home_team == a) & (G.away_team == h)) | ((G.home_team == h) & (G.away_team == a)))].tail(6).itertuples()])
    fpjson.dump(OUT / "previews" / f"{gm['game_id']}.json", pv)
    prev_out.append(gm["game_id"])

def _record():
    """The model's record exactly as the Wednesday preview and The Scorecard print it (pick_record.posted_record)."""
    try: return PR.posted_record(G, SEASON, (NEXT or LAST_WK + 1), pending=True)
    except Exception as e: print("posted record skipped", repr(e)); return None


fpjson.dump(OUT / "season.json", dict(season=SEASON, last_week=LAST_WK, next_week=NEXT, teams={t: dict(name=W.NICK[t], ink=INK[t], div=W.DIV_OF[t], conf=W.CONF_OF[t]) for t in TEAMS},
                                      rank_hist=rank_hist, rating=dict(now={t: r(v, 2) for t, v in rt_now.items()}, hfa=r(hfa_now, 2)),
                                      metrics=metrics, metric_labels={k: dict(label=l, hi=hi) for k, l, hi, _ in MET}, units=unit,
                                      ledger=[dict(week=int(x.week), gid=x.game_id, away=x.away, home=x.home, pick=x.pick, line=r(x.our_line, 1), market=r(x.market_line, 1),
                                                   source=x.source, ats=x.ats or None,
                                                   score_pick=_sp(x.game_id, int(x.week))[0], closing=_sp(x.game_id, int(x.week))[1]) for x in ledger.itertuples()],
                                      record=_record(),
                                      results={x.game_id: [int(x.away_score), int(x.home_score)] for x in done.itertuples()},
                                      schedule=[dict(gid=x.game_id, week=int(x.week), date=str(x.gameday), time=str(x.gametime), away=x.away_team, home=x.home_team,
                                                     as_=None if x.away_score != x.away_score else int(x.away_score), hs=None if x.home_score != x.home_score else int(x.home_score))
                                                for x in g26.sort_values(["week", "gameday", "gametime"]).itertuples()],
                                      previews=prev_out))
print("nfl season: through week", LAST_WK, "next", NEXT, "previews", len(prev_out))
