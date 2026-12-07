"""Facts for one NHL game, from NHL play-by-play + The Fine Print's house models (FP-xG v1, live win probability v0).

Everything the recap draws comes from here; nothing is typed in by hand except the copy lines in recap.py.
"""
import json, math, os, pathlib, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import xg  # noqa: E402

DATA = HERE / "data"
DOTS = [(69, -22), (69, 22), (-69, -22), (-69, 22), (20, -22), (20, 22), (-20, -22), (-20, 22), (0, 0)]


# ---------- live win probability v0 ----------
def _states(ev):
    """One row per event in regulation: home lead, time left, skater edge, final result."""
    ev = ev[ev.period_type != "SO"].sort_values(["game_id", "idx"]).copy()
    g = ev.type == "goal"
    ev["hg"] = (g & (ev.team_id == ev.home_id)).groupby(ev.game_id).cumsum()
    ev["ag"] = (g & (ev.team_id != ev.home_id)).groupby(ev.game_id).cumsum()
    fin = ev.groupby("game_id")[["hg", "ag"]].last()
    allev = ev  # shootout winner for tied finals
    so = None
    return ev, fin


def _wp_X(diff, rem, sk):
    r = np.sqrt(rem + 0.01)
    return np.column_stack([diff / r, sk / r * 0.1, diff, rem])


def fit_wp(ev_all):
    ev = ev_all.copy()
    ev = ev.sort_values(["game_id", "idx"])
    reg = ev[ev.period <= 3]
    g = ev[(ev.type == "goal")]
    gh = g[(g.team_id == g.home_id) & (g.period_type != "SO")].groupby("game_id").size()
    ga = g[(g.team_id != g.home_id) & (g.period_type != "SO")].groupby("game_id").size()
    soh = g[(g.team_id == g.home_id) & (g.period_type == "SO")].groupby("game_id").size()
    soa = g[(g.team_id != g.home_id) & (g.period_type == "SO")].groupby("game_id").size()
    games = ev.game_id.unique()
    res = pd.DataFrame(index=games)
    res["h"] = gh.reindex(games).fillna(0); res["a"] = ga.reindex(games).fillna(0)
    res["sh"] = soh.reindex(games).fillna(0); res["sa"] = soa.reindex(games).fillna(0)
    res["home_win"] = ((res.h > res.a) | ((res.h == res.a) & (res.sh > res.sa))).astype(int)
    isg = reg.type == "goal"
    reg = reg.assign(hg=(isg & (reg.team_id == reg.home_id)).groupby(reg.game_id).cumsum(),
                     ag=(isg & (reg.team_id != reg.home_id)).groupby(reg.game_id).cumsum())
    reg = reg[pd.to_numeric(reg.situation, errors="coerce").notna()]
    sit = pd.to_numeric(reg.situation).astype(int).astype(str).str.zfill(4)
    sk = sit.str[2].astype(int) - sit.str[1].astype(int)
    rem = (3600 - ((reg.period - 1) * 1200 + reg.sec)).clip(lower=0) / 3600
    X = _wp_X((reg.hg - reg.ag).values, rem.values, sk.values)
    y = res.home_win.reindex(reg.game_id).values
    m = LogisticRegression(C=10, max_iter=500).fit(X, y)
    ot = res[(res.h == res.a) | (abs(res.h - res.a) == 1)]
    ot_games = ev[ev.period >= 4].game_id.unique()
    ot_home = res.loc[res.index.isin(ot_games), "home_win"].mean()
    return m, float(ot_home)


def wp_home(model, ot_home, minute, diff, sk):
    if minute >= 60:
        if diff: return 1.0 if diff > 0 else 0.0
        return float(min(.95, max(.05, ot_home + 0.12 * np.sign(sk))))
    rem = max(0.0, (60 - minute) / 60)
    if rem == 0:
        return 1.0 if diff > 0 else 0.0 if diff < 0 else ot_home
    return float(model.predict_proba(_wp_X(np.array([diff]), np.array([rem]), np.array([sk])))[0, 1])


# ---------- the game ----------
def build(game_id):
    pbp = json.load(open(DATA / "target" / f"{game_id}_pbp.json"))
    box = json.load(open(DATA / "target" / f"{game_id}_box.json"))
    ev_all = xg.load()
    shots_all = xg.features(ev_all)
    cached = os.environ.get("NHL_XG_MODEL")   # live.py fits once per run on games before tonight's, then shares it
    if cached and pathlib.Path(cached).exists():
        import pickle
        model = pickle.load(open(cached, "rb"))
    else:
        model = xg.fit(shots_all[shots_all.game_id != game_id])
    shots_all["xg"] = xg.predict(model, shots_all)  # season context (goalie percentiles); this game is scored out-of-sample below
    gs = shots_all[shots_all.game_id == game_id].copy()
    gs["xg"] = xg.predict(model, gs)
    wpm, ot_home = fit_wp(ev_all)

    H, A = pbp["homeTeam"], pbp["awayTeam"]
    hid, aid = H["id"], A["id"]
    ab = {hid: H["abbrev"], aid: A["abbrev"]}
    names = {}
    for r in pbp.get("rosterSpots", []):
        names[r["playerId"]] = (r["firstName"]["default"], r["lastName"]["default"], r["teamId"], r.get("positionCode", ""))
    last = lambda pid: names.get(pid, ("", "?", 0, ""))[1]
    full = lambda pid: " ".join(names.get(pid, ("", "?"))[:2])

    plays = pbp["plays"]
    minute = lambda p: ((p["periodDescriptor"]["number"] - 1) * 20) + int(p["timeInPeriod"][:2]) + int(p["timeInPeriod"][3:]) / 60

    def sk_edge(sc):  # home skaters minus away skaters
        sc = str(sc).zfill(4)
        return int(sc[2]) - int(sc[1])

    # goals, penalties, strength timeline
    goals, pens, strength = [], [], []
    hs = as_ = 0
    for p in plays:
        t, d = p["typeDescKey"], p.get("details", {}) or {}
        if p["periodDescriptor"].get("periodType") == "SO":
            continue
        m = minute(p)
        if "situationCode" in p:
            strength.append((m, sk_edge(p["situationCode"]), p["situationCode"]))
        if t == "goal":
            team = d["eventOwnerTeamId"]
            sc = str(p["situationCode"]).zfill(4)
            own = int(sc[2]) if team == hid else int(sc[1]); opp = int(sc[1]) if team == hid else int(sc[2])
            en = (int(sc[0]) if team == hid else int(sc[3])) == 0
            tag = " (EN)" if en else " (PP)" if own > opp else " (SH)" if own < opp else ""
            hs += team == hid; as_ += team == aid
            goals.append(dict(m=m, team=team, scorer=d.get("scoringPlayerId"), a1=d.get("assist1PlayerId"), a2=d.get("assist2PlayerId"),
                              tag=tag, hs=hs, as_=as_, shot=d.get("shotType", "")))
        elif t == "penalty":
            pens.append(dict(m=m, team=d["eventOwnerTeamId"], who=d.get("committedByPlayerId"), drawn=d.get("drawnByPlayerId"),
                             desc=d.get("descKey", "").replace("-", " "), dur=d.get("duration", 2)))

    end_m = max(minute(p) for p in plays if p["periodDescriptor"].get("periodType") != "SO")

    def score_at(m):
        h = sum(1 for g in goals if g["team"] == hid and g["m"] <= m); a = sum(1 for g in goals if g["team"] == aid and g["m"] <= m)
        return h, a

    def sk_at(m):
        cur = 0
        for t, e, sc in strength:
            if t <= m: cur = e
            else: break
        return cur

    def wp_at(m):
        h, a = score_at(m)
        return wp_home(wpm, ot_home, m, h - a, max(-1, min(1, sk_at(m))))

    # power-play windows from the situation codes (skater edge != 0, both goalies in)
    pps, cur, start = [], 0, 0
    for t, e, sc in strength + [(end_m + 1, 0, "1551")]:
        sc = str(sc).zfill(4)
        e = e if sc[0] == "1" and sc[3] == "1" else 0
        if e != cur:
            if cur: pps.append((start, hid if cur > 0 else aid, t))
            cur, start = e, t
    # shots for drawing: (minute, dist, angle, xg, strength)
    def shot_tuples(team):
        s = gs[gs.team_id == team]
        out = []
        for _, r in s.iterrows():
            ang = math.degrees(math.atan2(r.lat, max(r.depth, 0.1)))
            st = "EN" if r.empty_net else "5v5" if (r.own_sk == 5 and r.opp_sk == 5) else "PP" if r.own_sk > r.opp_sk else "PK" if r.own_sk < r.opp_sk else "4v4"
            out.append((r.minute, float(math.hypot(r.depth, r.lat)), ang, float(r.xg), st, int(r.goal)))
        return sorted(out)

    SH, SA = shot_tuples(hid), shot_tuples(aid)

    # deserve to win: replay unblocked non-empty-net shots
    def replay(sh_h, sh_a, n=10000):
        rng = np.random.default_rng(7)
        ph = np.array([s[3] for s in sh_h if s[4] != "EN"]); pa = np.array([s[3] for s in sh_a if s[4] != "EN"])
        gh = (rng.random((n, len(ph))) < ph).sum(1); ga = (rng.random((n, len(pa))) < pa).sum(1)
        return float(((gh > ga).sum() + (gh == ga).sum() * ot_home) / n)
    dtw_home = replay(SH, SA)

    # goalies
    def goalie_line(team):
        side = "homeTeam" if team == hid else "awayTeam"
        gl = [g for g in box["playerByGameStats"][side]["goalies"] if g.get("toi", "00:00") != "00:00"]
        out = []
        opp_shots = gs[(gs.team_id != team) & (~gs.empty_net)]
        for g in gl:
            faced = opp_shots[opp_shots.goalie_id == g["playerId"]]
            gsax = faced.xg.sum() - faced.goal.sum()
            out.append(dict(pid=g["playerId"], name=g["name"]["default"], saves=g["saves"], sa=g["shotsAgainst"], ga=g["goalsAgainst"],
                            gsax=float(gsax)))
        return out

    season = shots_all[(shots_all.season == 20262027) & (~shots_all.empty_net) & shots_all.goalie_id.notna()]
    gg = season.groupby(["game_id", "goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size"))
    gg = gg[gg.n >= 15]
    gg_gsax = (gg.xga - gg.ga).values
    pct = lambda v: int(round((gg_gsax < v).mean() * 100))
    goalies = {hid: goalie_line(hid), aid: goalie_line(aid)}
    for t in goalies:
        for g in goalies[t]:
            g["pct"] = pct(g["gsax"])
            g["xga"] = g["gsax"] + g["ga"]
    # goalie's best this season?
    for t in goalies:
        for g in goalies[t]:
            mine = (gg.xga - gg.ga)[gg.index.get_level_values(1) == g["pid"]]
            g["season_rank"] = int((mine > g["gsax"] + 1e-9).sum()) + 1
            g["season_starts"] = int(len(mine))
            g["mine"] = [float(v) for v in mine.values]
            g["own_pct"] = int(round((mine.values < g["gsax"] - 1e-9).mean() * 100)) if len(mine) else 50

    # Game Score (Luszczyszyn weights; on-ice GF/GA approximated by +/-)
    a1 = {}; a2 = {}
    for g in goals:
        if g["a1"]: a1[g["a1"]] = a1.get(g["a1"], 0) + 1
        if g["a2"]: a2[g["a2"]] = a2.get(g["a2"], 0) + 1
    pd_ = {}; pt_ = {}
    for p in pens:
        if p["who"]: pt_[p["who"]] = pt_.get(p["who"], 0) + 1
        if p["drawn"]: pd_[p["drawn"]] = pd_.get(p["drawn"], 0) + 1
    fow = {}; fol = {}
    for p in plays:
        if p["typeDescKey"] == "faceoff":
            d = p["details"]; fow[d.get("winningPlayerId")] = fow.get(d.get("winningPlayerId"), 0) + 1
            fol[d.get("losingPlayerId")] = fol.get(d.get("losingPlayerId"), 0) + 1
    ixg = gs.groupby("p1").xg.sum().to_dict()
    stars = []
    for side, team in (("homeTeam", hid), ("awayTeam", aid)):
        st = box["playerByGameStats"][side]
        for sk in st["forwards"] + st["defense"]:
            pid = sk["playerId"]
            G = sk["goals"]; A1 = a1.get(pid, 0); A2 = a2.get(pid, 0)
            gs_ = (0.75 * G + 0.7 * A1 + 0.55 * A2 + 0.075 * sk["sog"] + 0.05 * sk["blockedShots"] + 0.15 * pd_.get(pid, 0)
                   - 0.15 * pt_.get(pid, 0) + 0.01 * fow.get(pid, 0) - 0.01 * fol.get(pid, 0) + 0.15 * sk["plusMinus"])
            stars.append(dict(pid=pid, team=team, name=full(pid), gs=gs_, g=G, a=A1 + A2, sog=sk["sog"], ixg=ixg.get(pid, 0.0), goalie=False,
                              toi=sk["toi"], blk=sk["blockedShots"], pos=sk.get("position", ""), pm=sk["plusMinus"], hits=sk["hits"],
                              tk=sk.get("takeaways", 0), shifts=sk.get("shifts", 0),
                              goal_times=[g_["m"] for g_ in goals if g_["scorer"] == pid]))
        for g in st["goalies"]:
            if g.get("toi", "00:00") == "00:00": continue
            gl = next(x for x in goalies[team] if x["pid"] == g["playerId"])
            stars.append(dict(pid=g["playerId"], team=team, name=full(g["playerId"]), gs=-0.75 * g["goalsAgainst"] + 0.1 * g["saves"],
                              goalie=True, saves=g["saves"], sa=g["shotsAgainst"], gsax=gl["gsax"]))
    stars.sort(key=lambda s: -s["gs"])

    # faceoffs by dot, oriented so the away team attacks right
    fo_dots = {d: [0, 0, 0.0, 0.0] for d in DOTS}
    fo_wins = {hid: 0, aid: 0}
    fo_log = []
    abs_m = lambda p: minute(p)
    for p in plays:
        if p["typeDescKey"] != "faceoff" or p["periodDescriptor"].get("periodType") == "SO": continue
        d = p["details"]; x, y = d.get("xCoord", 0), d.get("yCoord", 0)
        if p.get("homeTeamDefendingSide") == "left": x, y = -x, -y   # home defends right -> away attacks right
        dot = min(DOTS, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
        w = d["eventOwnerTeamId"]
        fo_dots[dot][0 if w == aid else 1] += 1
        fo_wins[w] += 1
        fo_log.append((abs_m(p), w, dot, p["periodDescriptor"]["number"]))
    fo_times = [f[0] for f in fo_log]
    decider = ""
    for i, (m, w, dot, per) in enumerate(fo_log):
        nxt = fo_times[i + 1] if i + 1 < len(fo_times) else 999
        win = gs[(gs.team_id == w) & (gs.minute > m) & (gs.minute <= min(m + 20 / 60, nxt))]
        fo_dots[dot][2 if w == aid else 3] += float(win.xg.sum())
    # faceoff impact: deserve-to-win with every chance created off a won draw removed
    def off_draw(team, m_):
        for i, (m, w, dot, per) in enumerate(fo_log):
            nxt = fo_times[i + 1] if i + 1 < len(fo_times) else 999
            if w == team and m < m_ <= min(m + 20 / 60, nxt): return True
        return False
    dtw_home_nofo = replay([s_ for s_ in SH if not off_draw(hid, s_[0])], [s_ for s_ in SA if not off_draw(aid, s_[0])])
    fo_impact_home = dtw_home - dtw_home_nofo   # win-chance points home gained from chances off its own won draws, net of the away team's

    # offensive-zone time (estimate): time between consecutive live events, credited to the zone the earlier event happened in
    oz = {hid: 0.0, aid: 0.0, "N": 0.0}
    live = [p for p in plays if p["periodDescriptor"].get("periodType") != "SO"]
    for p, q in zip(live, live[1:]):
        if p["typeDescKey"] in ("stoppage", "period-end", "goal", "game-end", "penalty", "delayed-penalty"): continue
        if q["periodDescriptor"]["number"] != p["periodDescriptor"]["number"]: continue
        d = p.get("details", {}); z, own = d.get("zoneCode"), d.get("eventOwnerTeamId")
        if z is None or own is None: continue
        dt = (minute(q) - minute(p)) * 60
        if dt <= 0 or dt > 60: continue
        if z == "N": oz["N"] += dt
        else: oz[own if z == "O" else (aid if own == hid else hid)] += dt

    # winning goal off a draw?
    if goals:
        wg = goals[-1]
        prior = [f for f in fo_log if f[0] <= wg["m"]]
        if prior and prior[-1][1] == wg["team"] and (wg["m"] - prior[-1][0]) * 60 <= 20:
            secs = round((wg["m"] - prior[-1][0]) * 60)
            decider = f" The winner came {secs} seconds after a won draw."

    # power plays: opportunities and goals per team
    ppo = {hid: 0, aid: 0}
    for s, team, e in pps:
        if e - s > 0.2: ppo[team] += 1
    ppg = {hid: sum(1 for g in goals if g["team"] == hid and g["tag"] == " (PP)"), aid: sum(1 for g in goals if g["team"] == aid and g["tag"] == " (PP)")}

    linescore = {hid: [0, 0, 0, 0], aid: [0, 0, 0, 0]}
    for g in goals:
        linescore[g["team"]][min(3, int(g["m"] // 20))] += 1

    # big non-goal moments: penalties that moved win chance 4+ points
    big = []
    for p in pens:
        before, after = wp_at(p["m"] - 0.01), wp_at(p["m"] + 0.02)
        if abs(after - before) >= 0.04:
            helped = aid if p["team"] == hid else hid
            who = last(p["who"]) if p["who"] else ab[p["team"]]
            big.append((p["m"], helped, f"{who} {p['desc']}, {ab[helped]} power play"))
    big = sorted(big, key=lambda b: -abs(wp_at(b[0] + .02) - wp_at(b[0] - .01)))[:3]

    return dict(game_id=game_id, date=pbp["gameDate"], hid=hid, aid=aid, H=H, A=A, ab=ab, names=names, goals=goals, pens=pens, pps=pps,
                SH=SH, SA=SA, end_m=end_m, wp_at=wp_at, dtw_home=dtw_home, goalies=goalies, stars=stars, fo_dots=fo_dots,
                fo_wins=fo_wins, decider=decider, ppo=ppo, ppg=ppg, linescore=linescore, big=big, ot=end_m > 60,
                outcome=pbp.get("gameOutcome", {}).get("lastPeriodType", "REG"), gs=gs, start_utc=pbp.get("startTimeUTC"),
                league_gsax=[float(v) for v in gg_gsax], dtw_home_nofo=dtw_home_nofo, fo_impact_home=fo_impact_home, oz=oz, last=last, full=full, ot_home=ot_home)


if __name__ == "__main__":
    F = build(int(sys.argv[1]))
    print(F["ab"], "home xG", sum(s[3] for s in F["SH"]), "away xG", sum(s[3] for s in F["SA"]), "DTW home", F["dtw_home"])
    print("goalies", F["goalies"]); print("stars", F["stars"][:4]); print("pps", F["pps"]); print("big", F["big"])
    print("fo", F["fo_wins"], F["fo_dots"], F["decider"])
    for g in F["goals"]:
        print(round(g["m"], 2), F["ab"][g["team"]], F["last"](g["scorer"]), g["tag"], round(F["wp_at"](g["m"] + .01), 3))
    print("low home", min(F["wp_at"](m / 10) for m in range(0, int(F["end_m"] * 10))), "high", max(F["wp_at"](m / 10) for m in range(0, int(F["end_m"] * 10))))
