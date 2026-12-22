"""The posted NHL recap (v10 layout), as data for the site's game pages (/nhl/games/?id=...), plus the deeper layers.

Called by site/prototype/export_nhl_games.py once per game, after it has run nhl/game/recap.py on that game:

    v10 = nhl_recap.extras(M, F, shots_all)    # M = recap.py's namespace, F = gamedata.build(...)

Every number comes from the house code in nhl/game/ (PR 173): gamedata (shots, win chance, Deserve to win, goalies,
F["szn"]), league.table (where each team number ranks among every team game this season), recap.summary (headline and
story sentence) and recap.record / recap.points. This file only reshapes them for the page and adds the deeper layers.
"""
import math
import pandas as pd
import gamedata, league, xg

r = lambda v, n=3: None if v is None else round(float(v), n)
HQ = 0.15                     # a high-quality chance: 15%+ to score
DANGER = [("Low", 0, 0.05), ("Medium", 0.05, HQ), ("High", HQ, 9)]
ROWS = ["xg5", "xg", "oz", "lead", "hq", "slot", "ppg", "ppxg", "foxg", "fo", "imp"]
_CACHE = {}


def _inner(zone_of):
    """Same distance-and-angle placement as the rink map (recap8.chances), so the counts agree."""
    def inner(dp, la):
        an, q = math.atan2(la, max(dp, .1)), math.hypot(dp, la)
        return zone_of(max(-41, min(41, q * math.sin(an))), max(0, min(62, q * math.cos(an)))) == "Inner slot"
    return inner


def season_shots(shots_all, game_id):
    """gamedata.build's F["szn"] as of any game: this season's unblocked shots through it, no empty nets, with xG."""
    return shots_all[(shots_all.season == xg.season_of(game_id)) & (shots_all.game_id <= game_id) & (~shots_all.empty_net)]


def season_table(F, shots_all, through, zone_of):
    """league.table once for the whole export window (rows for a game only use that game's own events, so filtering to
    game_id <= g later gives the table as of game g). Cached per season."""
    season = xg.season_of(F["game_id"])
    if season in _CACHE and _CACHE[season][0] >= F["game_id"]:
        return _CACHE[season][1]
    szn = season_shots(shots_all, through)
    load0 = xg.load
    xg.load = lambda *a, **k: (lambda E: E[E.season == season])(load0())   # this season only (the exporter's load returns every season)
    try:
        T = league.table(dict(szn=szn, game_id=through, ot_home=F["ot_home"]), _inner(zone_of))
    finally:
        xg.load = load0
    _CACHE[season] = (through, T.round(6))
    return _CACHE[season][1]


def _trend(v, v10):
    if v10 is None or v is None: return None
    if abs(v10 - v) < 0.02 * abs(v) + 0.01: return "flat"
    return "up" if v10 > v else "down"


def chances(F, T_all, dates):
    """The chances panel: tonight's number for each row, its percentile among every team game this season, the league
    average game, each team's season average and league rank, last 10 and the season one game at a time."""
    gid, ab = F["game_id"], F["ab"]
    T = T_all[T_all.index.get_level_values(0) <= gid]
    N = len(T)
    PCT = (T.rank(method="min") - 1) / N
    AVG, SD = T.mean(), T.std()
    MEAN = T.groupby(level="team_id").mean()
    SEA = MEAN.rank(ascending=False, method="min")
    out = dict(n=N, n_teams=int(len(MEAN)), avg={k: r(AVG[k], 4) for k in ROWS}, sd={k: r(SD[k], 4) for k in ROWS}, teams={})
    for t in (F["aid"], F["hid"]):
        mine = T.xs(t, level="team_id").sort_index()
        d = {"gids": [int(g) for g in mine.index], "dates": [dates.get(int(g)) for g in mine.index]}
        for k in ROWS:
            s = mine[k]; v10 = float(s.tail(10).mean()) if len(s) >= 10 else None
            d[k] = dict(v=r(T.loc[(gid, t), k], 4), pct=r(PCT.loc[(gid, t), k], 4), mean=r(MEAN.loc[t, k], 4), rank=int(SEA.loc[t, k]),
                        l10=r(v10, 4), trend=_trend(float(MEAN.loc[t, k]), v10), series=[r(x, 4) for x in s])
        out["teams"][ab[t]] = d
    return out


def grid(F):
    """Deserve to win as a score grid: each team's exact goal distribution from its non-empty-net shots (Poisson-binomial)."""
    pa = gamedata._pmf([x[3] for x in F["SA"] if x[4] != "EN"]); ph = gamedata._pmf([x[3] for x in F["SH"] if x[4] != "EN"])
    trim = lambda p: [r(v, 5) for v in p[:16]]
    # Deserve to win as the game went: the replay using only the shots taken so far
    ev = sorted([(x[0], 1, x[3]) for x in F["SH"] if x[4] != "EN"] + [(x[0], 0, x[3]) for x in F["SA"] if x[4] != "EN"])
    run, hs, as_ = [[0.0, r(gamedata.deserve([], [], F["ot_home"]))]], [], []
    for m, home, p in ev:
        (hs if home else as_).append(p)
        run.append([r(m, 2), r(gamedata.deserve(hs, as_, F["ot_home"]))])
    return dict(away=trim(pa), home=trim(ph), ot_home=r(F["ot_home"]), run=run)


def shot_rows(F, zone_of):
    """Every unblocked shot with who took it, the shot type, and the flags the filters use."""
    gs, ab = F["gs"].sort_values("minute"), F["ab"]
    out = []
    for _, s in gs.iterrows():
        own = s.own_sk - s.own_pulled
        st = ("EN" if s.empty_net else "EA" if s.own_pulled and own == s.opp_sk else "5v5" if (s.own_sk == 5 and s.opp_sk == 5)
              else "PP" if own > s.opp_sk else "PK" if own < s.opp_sk else "4v4")
        lat, dep = float(s.lat), float(s.depth)
        out.append(dict(m=r(s.minute, 3), team=ab[int(s.team_id)], who=F["full"](s.p1) if pd.notna(s.p1) else "", type=s.shot_type if isinstance(s.shot_type, str) else "",
                        d=r(math.hypot(dep, lat), 1), x=r(dep, 1), y=r(lat, 1), xg=r(s.xg, 4), st=st, g=int(s.goal),
                        reb=int(s.rebound), rush=int(s.rush), z=zone_of(lat, dep), sog=int(s.type in ("shot-on-goal", "goal"))))
    return out


def goalies(F, zone_of):
    """Goaltenders panel: tonight, this start among his own and every start this season (15+ unblocked shots faced),
    high-quality and slot saves, season GSAE with rank (10+ starts), and save percentage by shot danger against the league."""
    z = F["szn"]
    z = z[z.goalie_id.notna()].copy()
    inner = _inner(zone_of)
    z["inner"] = [inner(d_, l_) for d_, l_ in zip(z.depth, z.lat)]
    g = z.groupby(["goalie_id", "game_id"]).agg(x=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size")).reset_index()
    g = g[g.n >= gamedata.MIN_SHOTS_PCT].sort_values("game_id"); g["s"] = g.x - g.ga
    allg = g.groupby("goalie_id").s.agg(["sum", "size"])
    tot = allg[allg["size"] >= 10]["sum"]
    l10 = g.groupby("goalie_id").tail(10).groupby("goalie_id").s.agg(["sum", "size"])
    lg_bucket = {}
    for name, lo, hi in DANGER:
        b = z[(z.xg >= lo) & (z.xg < hi)]
        lg_bucket[name] = dict(sv=r(1 - b.goal.mean(), 4) if len(b) else None, n=int(len(b)))
    q10 = set(tot.index)
    def bucket_rank(name, lo, hi, pid):   # save % on these shots among goalies with 10+ starts
        b = z[(z.xg >= lo) & (z.xg < hi) & z.goalie_id.isin(q10)].groupby("goalie_id").goal.agg(["mean", "size"])
        b = b[b["size"] >= 20]
        if pid not in b.index: return None, int(len(b))
        return int((b["mean"] < b.loc[pid, "mean"] - 1e-9).sum()) + 1, int(len(b))
    out = {}
    for t in (F["aid"], F["hid"]):
        rows = []
        for q in F["goalies"][t]:
            if not (q["sa"] or q["n"]): continue
            pid = q["pid"]
            me = z[(z.game_id == F["game_id"]) & (z.goalie_id == pid)]
            mine = g[g.goalie_id == pid]
            st = lambda d_: [int((d_.goal == 0).sum()), int(len(d_))]
            ok = q["n"] >= gamedata.MIN_SHOTS_PCT
            season = z[z.goalie_id == pid]
            last = season[season.game_id.isin(mine.game_id.tail(10))]
            dz = []
            for name, lo, hi in DANGER:
                s_, t_, l_ = (d_[(d_.xg >= lo) & (d_.xg < hi)] for d_ in (season, me, last))
                rk, of = bucket_rank(name, lo, hi, pid)
                dz.append(dict(name=name, lo=lo, hi=hi if hi < 9 else None, tonight=st(t_), season=st(s_), last10=st(l_),
                               league=lg_bucket[name]["sv"], rank=rk, of=of))
            rows.append(dict(pid=int(pid), name=q["name"], saves=q["saves"], sa=q["sa"], ga=q["ga"], xga=r(q["xga"]), gsax=r(q["gsax"]),
                             first=r(me.minute.min(), 2) if len(me) else None,
                             own=[int((mine.s > q["gsax"] + 1e-9).sum()) + 1, int(len(mine))] if ok else None,
                             lg=[int((g.s > q["gsax"] + 1e-9).sum()) + 1, int(len(g))] if ok else None,
                             hq=st(me[me.xg >= HQ]), slot=st(me[me.inner]),
                             season=dict(gsax=r(allg["sum"].get(pid), 2), starts=int(allg["size"].get(pid, 0)),
                                         rank=int((tot > tot[pid] + 1e-9).sum()) + 1 if pid in tot.index else None,
                                         l10=r(l10["sum"].get(pid), 2) if l10["size"].get(pid, 0) == 10 else None,
                                         l10_rank=None),
                             danger=dz))
        rows.sort(key=lambda v: v["first"] if v["first"] is not None else 99)
        out[F["ab"][t]] = rows
    l10ok = l10[l10["size"] == 10]["sum"]
    for rows in out.values():
        for q in rows:
            if q["pid"] in l10ok.index: q["season"]["l10_rank"] = int((l10ok > l10ok[q["pid"]] + 1e-9).sum()) + 1
    return dict(teams=out, n_ranked=int(len(tot)), league=lg_bucket, n_l10=int(len(l10ok)))


def swings(F):
    """Every event that moved the win chance (goals and penalties), before and after, home view. The page adds the drift
    from the clock between events, so jumps plus drift add up to the whole game."""
    w, ab, ev = F["wp_at"], F["ab"], []
    for g in F["goals"]:
        ev.append(dict(m=r(g["m"], 3), k="goal", team=ab[g["team"]], who=F["full"](g["scorer"]), tag=g["tag"].strip(" ()"),
                       before=r(w(max(0, g["m"] - .01))), after=r(w(g["m"] + .02)), score=[g["as_"], g["hs"]]))
    for p in F["pens"]:
        ev.append(dict(m=r(p["m"], 3), k="pen", team=ab[p["team"]], who=F["full"](p["who"]) if p["who"] else ab[p["team"]], desc=p["desc"],
                       dur=p["dur"], before=r(w(max(0, p["m"] - .01))), after=r(w(p["m"] + .02))))
    ev.sort(key=lambda e: e["m"])
    return dict(events=ev, start=r(w(0)), end=r(w(F["end_m"] - .01)), end_m=r(F["end_m"], 2))


def story(M, F):
    """Headline and story sentence from recap.summary (rule based, same as the graphic)."""
    A, H, hid, aid = F["ab"][F["aid"]], F["ab"][F["hid"]], F["hid"], F["aid"]
    AN, HN = F["A"]["commonName"]["default"], F["H"]["commonName"]["default"]
    wh = F["H"]["score"] > F["A"]["score"]
    W, L = ((HN, M.get("HC"), F["H"]["score"], H), (AN, M.get("AC"), F["A"]["score"], A)) if wh else ((AN, M.get("AC"), F["A"]["score"], A), (HN, M.get("HC"), F["H"]["score"], H))
    GOALS = [(g["m"], A if g["team"] == aid else H) for g in F["goals"]]
    marks = sorted(GOALS) + [(F["end_m"], None)]; d = 0; behind = ahead = 0
    for (m, t), (m2, _) in zip(marks, marks[1:]):
        d += 1 if t == W[3] else -1; behind += (m2 - m) * (d < 0); ahead += (m2 - m) * (d > 0)
    try:
        head, body = M["summary"](W, L, ahead, behind)
    except Exception as e:   # a game the rules don't cover yet (no skater stars, say) keeps the rest of the page
        print("summary failed", F["game_id"], repr(e)); head, body = None, None
    rec = {}
    for t in (A, H):   # records after this game, as the graphic prints them (recap.record / recap.points)
        try: rec[t] = f'{M["record"](t)}, {M["points"](t)} points'
        except Exception: rec[t] = None
    return dict(head=head, body=body, winner=W[3], records=rec, ahead=r(ahead, 2), behind=r(behind, 2))


def extras(M, F, shots_all, through, dates):
    zone_of = M["zone_of"]
    T = season_table(F, shots_all, through, zone_of)
    return dict(story=story(M, F), chances=chances(F, T, dates), grid=grid(F), shots=shot_rows(F, zone_of), goalies=goalies(F, zone_of),
                swings=swings(F), fo_direct_xg={F["ab"][k]: r(v) for k, v in F["fo_direct_xg"].items()})
