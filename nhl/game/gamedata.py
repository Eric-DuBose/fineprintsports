"""Facts for one NHL game, from NHL play-by-play + The Fine Print's house models (FP-xG v1, pregame win chance v2,
live win probability v2).

Everything the recap draws comes from here; nothing is typed in by hand except the copy lines in recap.py.
"""
import json, math, os, pathlib, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import xg, pregame, card_prior  # noqa: E402

DATA = HERE / "data"
DOTS = [(69, -22), (69, 22), (-69, -22), (-69, 22), (20, -22), (20, 22), (-20, -22), (-20, 22), (0, 0)]
# Wins per goal for a faceoff edge on the recap: nhl/game/VALIDATION.md, "Faceoff value", all draws (2026-27 to Dec 8,
# shots in the draw's own second excluded). Update it when validate.py is rerun.
FO_WINS_PER_GOAL = 66
FO_DIRECT = 10   # seconds after a won draw that count as "direct"
MIN_SHOTS_PCT = 15   # goalie percentiles only for appearances with 15+ unblocked shots faced (the league pool's floor)


def official_power_plays(rail, hid, aid):
    """({team: chances}, {team: goals}) as the league counts them, from the game's right-rail page ("1/4"); None when it isn't there."""
    for r in (rail or {}).get("teamGameStats") or []:
        if r.get("category") == "powerPlay":
            v = [str(r.get(k, "")).split("/") for k in ("homeValue", "awayValue")]
            if all(len(x) == 2 and x[0].isdigit() and x[1].isdigit() for x in v):
                return {hid: int(v[0][1]), aid: int(v[1][1])}, {hid: int(v[0][0]), aid: int(v[1][0])}
    return None


def effective_edge(sc):
    """situationCode (away goalie, away skaters, home skaters, home goalie) -> (home skater edge, home goalie pulled,
    away goalie pulled). A pulled goalie's extra attacker is even strength, not a power play, so it is not counted."""
    sc = str(sc).zfill(4)
    a_g, a_s, h_s, h_g = (int(c) for c in sc)
    return (h_s - (h_g == 0)) - (a_s - (a_g == 0)), int(h_g == 0), int(a_g == 0)


def goal_tag(sc, home):
    """Strength tag for a goal by the home (home=True) or away team: " (EN)" empty net, " (PS)" penalty shot,
    " (PP)" / " (SH)" by effective skaters (a pulled goalie's extra attacker is even strength), "" even strength."""
    a_g, a_s, h_s, h_g = (int(c) for c in str(sc).zfill(4))
    own, opp, own_g, opp_g = (h_s, a_s, h_g, a_g) if home else (a_s, h_s, a_g, h_g)
    own_eff = own - (own_g == 0)
    if opp_g == 0: return " (EN)"
    if own == 1 and opp == 0: return " (PS)"
    return " (PP)" if own_eff > opp else " (SH)" if own_eff < opp else ""


# ---------- live win probability v2 ----------
# logit P(home wins) = lpre * rem + w . x. lpre is the logit of the pregame chance (pregame.py, from games before this
# one), rem the share of regulation left. Every column of x is 0 at puck drop (level score, even strength, no goalie
# pulled, rem = 1), so the chance at puck drop is exactly the pregame chance; the pregame weight then moves linearly
# from 1 to w[7] at the final horn. Validated in nhl/review/upgrade_review.py and nhl/game/validate.py.
LPRE_CLIP = (0.01, 0.99)


def logit_pre(p):
    p = np.clip(np.asarray(p, float), *LPRE_CLIP)
    return np.log(p / (1 - p))


LATE_FROM = "2026-12-30"   # games from this date use the late-lead term; finished games keep the numbers they were posted with
LATE = 300 / 3600          # last five minutes of regulation, as a share of the 60


def _wp_X(diff, rem, sk, en_h=0, en_a=0, lpre=0.0, late=False):
    """(features, offset). late adds one term: a one-goal lead, by how far into the last five minutes it is (nhl/review/late_lead_check.py). sk = effective skater edge, en_h / en_a = that team's goalie is pulled."""
    diff, rem, sk = (np.asarray(v, float) for v in (diff, rem, sk))
    lpre = np.broadcast_to(np.asarray(lpre, float), diff.shape)
    r = np.sqrt(rem + 0.01)
    X = np.column_stack([diff / r, sk / r * 0.1, diff, 1 - rem, sk, np.broadcast_to(en_h, diff.shape),
                         np.broadcast_to(en_a, diff.shape), lpre * (1 - rem)])
    if late: X = np.column_stack([X, np.where(np.abs(diff) == 1, diff, 0) * np.clip(1 - rem / LATE, 0, 1)])
    return X, lpre * rem


class WPModel:
    """Logistic regression with a fixed offset and no intercept, fit by L-BFGS with the same light ridge penalty as
    the v1 model (sklearn C = 10: objective = sum of log losses + |w|^2 / 20)."""
    def __init__(self, C=10.0):
        self.C = C

    def fit(self, X, off, y):
        from scipy.optimize import minimize
        from scipy.special import expit
        y = np.asarray(y, float)

        def f(w):
            z = X @ w + off
            return (np.sum(np.logaddexp(0, z) - y * z) + w @ w / (2 * self.C),
                    X.T @ (expit(z) - y) + w / self.C)
        r = minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 2000, "gtol": 1e-6})
        if not r.success:
            raise RuntimeError(f"live win probability fit did not converge: {r.message}")
        self.coef_ = r.x
        return self

    def prob(self, X, off):
        from scipy.special import expit
        return expit(X @ self.coef_ + off)


def fit_wp(ev_all, pre, late=False):
    """Fit on every regulation event of the games in ev_all that have a pregame chance in `pre` (game id -> home win
    chance, pregame.walk_forward). Returns (model, home win rate in games that went past regulation)."""
    ev = ev_all.copy()
    ev = ev.sort_values(["game_id", "idx"])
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
    pre = pre.dropna()
    reg = ev[(ev.period <= 3) & ev.game_id.isin(pre.index)]
    isg = reg.type == "goal"
    reg = reg.assign(hg=(isg & (reg.team_id == reg.home_id)).groupby(reg.game_id).cumsum(),
                     ag=(isg & (reg.team_id != reg.home_id)).groupby(reg.game_id).cumsum())
    reg = reg[pd.to_numeric(reg.situation, errors="coerce").notna()]
    sit = pd.to_numeric(reg.situation).astype(int).astype(str).str.zfill(4)
    a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
    sk = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)   # effective skater edge: an extra attacker is not a power play
    rem = (3600 - ((reg.period - 1) * 1200 + reg.sec)).clip(lower=0) / 3600
    X, off = _wp_X((reg.hg - reg.ag).values, rem.values, sk.values, (h_g == 0).astype(int).values,
                   (a_g == 0).astype(int).values, logit_pre(pre.reindex(reg.game_id).values), late)
    y = res.home_win.reindex(reg.game_id).values
    m = WPModel().fit(X, off, y); m.late = late
    ot_games = ev[ev.period >= 4].game_id.unique()
    ot_home = res.loc[res.index.isin(ot_games), "home_win"].mean()
    return m, float(ot_home)


def wp_home(model, ot_home, minute, diff, sk, en_h=0, en_a=0, lpre=0.0):
    """Home win chance. sk = effective skater edge (effective_edge), en_h / en_a = that team's goalie is pulled,
    lpre = logit_pre(pregame home win chance)."""
    if minute >= 60:
        if diff: return 1.0 if diff > 0 else 0.0
        return float(min(.95, max(.05, ot_home + 0.12 * np.sign(sk))))
    rem = max(0.0, (60 - minute) / 60)
    if rem == 0:
        return 1.0 if diff > 0 else 0.0 if diff < 0 else ot_home
    X, off = _wp_X([diff], [rem], [sk], en_h, en_a, lpre, getattr(model, 'late', False))
    return float(model.prob(X, off)[0])


def _pmf(p):
    """Probability of 0, 1, 2, ... goals from independent shots with chances p (Poisson-binomial, by convolution)."""
    f = np.array([1.0])
    for q in p:
        f = np.convolve(f, [1 - q, q])
    return f


def deserve(ph, pa, ot_home):
    """Exact Deserve to Win for the home team: P(home goals > away goals) + ot_home x P(equal)."""
    j = np.outer(_pmf(ph), _pmf(pa))
    i, k = np.indices(j.shape)
    return float(j[i > k].sum() + ot_home * j[i == k].sum())


# ---------- the game ----------
def build(game_id):
    pbp = json.load(open(DATA / "target" / f"{game_id}_pbp.json"))
    box = json.load(open(DATA / "target" / f"{game_id}_box.json"))
    ev_all = xg.load()
    shots_all = xg.features(ev_all)
    season = xg.season_of(game_id)
    cached = os.environ.get("NHL_XG_MODEL")   # live.py fits once per run on games before tonight's, then shares it
    if cached and pathlib.Path(cached).exists():
        import pickle
        model = pickle.load(open(cached, "rb"))
    else:   # documented window: the three completed seasons before this game's season, plus its season to date
        model = xg.fit(shots_all[xg.window(shots_all, season) & (shots_all.game_id != game_id)])
    shots_all["xg"] = xg.predict(model, shots_all)  # season context (goalie percentiles); this game is scored out-of-sample below
    gs = shots_all[shots_all.game_id == game_id].copy()
    gs["xg"] = xg.predict(model, gs)
    H, A = pbp["homeTeam"], pbp["awayTeam"]
    hid, aid = H["id"], A["id"]
    # Puck-drop number: what the Tonight card posted (card_prior.py). Without a card row, pregame v2 from the games
    # before this one. The live model is fit on every earlier game's walk-forward v2 chance either way.
    T = pregame.games(ev_all, shots_all)
    pre_card = card_prior.card_pregame(pbp["gameDate"], A["abbrev"], H["abbrev"])
    if pre_card is None and pbp["gameDate"] >= card_prior.FROM:
        print(f"WARNING: no card number for {A['abbrev']}@{H['abbrev']} {pbp['gameDate']}; recap opens on pregame v2", file=sys.stderr)
    pre_home = pregame.chance_before(T, game_id, hid, aid, season) if pre_card is None else pre_card
    wpm, ot_home = fit_wp(ev_all[ev_all.game_id != game_id], pregame.walk_forward(pregame.features(T)), late=pbp["gameDate"] >= LATE_FROM)
    lpre = float(logit_pre(pre_home))
    ab = {hid: H["abbrev"], aid: A["abbrev"]}
    names = {}
    for r in pbp.get("rosterSpots", []):
        names[r["playerId"]] = (r["firstName"]["default"], r["lastName"]["default"], r["teamId"], r.get("positionCode", ""))
    last = lambda pid: names.get(pid, ("", "?", 0, ""))[1]
    full = lambda pid: " ".join(names.get(pid, ("", "?"))[:2])

    plays = pbp["plays"]
    minute = lambda p: ((p["periodDescriptor"]["number"] - 1) * 20) + int(p["timeInPeriod"][:2]) + int(p["timeInPeriod"][3:]) / 60

    # goals, penalties, strength timeline
    goals, pens, strength = [], [], []
    hs = as_ = 0
    for p in plays:
        t, d = p["typeDescKey"], p.get("details", {}) or {}
        if p["periodDescriptor"].get("periodType") == "SO":
            continue
        m = minute(p)
        if "situationCode" in p:
            strength.append((m, effective_edge(p["situationCode"]), p["situationCode"]))
        if t == "goal":
            team = d["eventOwnerTeamId"]
            tag = goal_tag(p["situationCode"], team == hid)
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
        cur = (0, 0, 0)
        for t, e, sc in strength:
            if t <= m: cur = e
            else: break
        return cur

    def wp_at(m):
        h, a = score_at(m)
        e, en_h, en_a = sk_at(m)
        return wp_home(wpm, ot_home, m, h - a, max(-2, min(2, e)), en_h, en_a, lpre)

    # power-play windows from the situation codes (skater edge != 0, both goalies in)
    pps, cur, start = [], 0, 0
    for t, e, sc in strength + [(end_m + 1, (0, 0, 0), "1551")]:
        sc = str(sc).zfill(4)
        e = e[0] if sc[0] == "1" and sc[3] == "1" else 0
        if e != cur:
            if cur: pps.append((start, hid if cur > 0 else aid, t))
            cur, start = e, t
    # shots for drawing: (minute, dist, angle, xg, strength)
    def shot_tuples(team):
        s = gs[gs.team_id == team]
        out = []
        for _, r in s.iterrows():
            ang = math.degrees(math.atan2(r.lat, max(r.depth, 0.1)))
            own = r.own_sk - r.own_pulled   # extra attacker (own goalie pulled) is not a power play
            st = ("EN" if r.empty_net else "EA" if r.own_pulled and own == r.opp_sk else "5v5" if (r.own_sk == 5 and r.opp_sk == 5)
                  else "PP" if own > r.opp_sk else "PK" if own < r.opp_sk else "4v4")
            out.append((r.minute, float(math.hypot(r.depth, r.lat)), ang, float(r.xg), st, int(r.goal)))
        return sorted(out)

    SH, SA = shot_tuples(hid), shot_tuples(aid)

    # deserve to win: unblocked non-empty-net shots replayed at average goaltending, worked out exactly (no simulation noise)
    def replay(sh_h, sh_a):
        return deserve([s[3] for s in sh_h if s[4] != "EN"], [s[3] for s in sh_a if s[4] != "EN"], ot_home)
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
            out.append(dict(pid=g["playerId"], name=g["name"]["default"], saves=g["saves"], sa=max(g["shotsAgainst"], g["saves"] + g["goalsAgainst"]), ga=g["goalsAgainst"],
                            gsax=float(gsax), n=int(len(faced))))
        return out

    pool = shots_all[(shots_all.season == season) & (~shots_all.empty_net) & shots_all.goalie_id.notna()]   # this game's season
    gg = pool.groupby(["game_id", "goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size"))
    gg = gg[gg.n >= MIN_SHOTS_PCT]
    gg_gsax = (gg.xga - gg.ga).values
    pct = lambda v: int(round((gg_gsax < v).mean() * 100))
    goalies = {hid: goalie_line(hid), aid: goalie_line(aid)}
    for t in goalies:
        for g in goalies[t]:
            # no percentile for a short appearance: the pool holds only 15+ shot starts
            g["pct"] = pct(g["gsax"]) if g["n"] >= MIN_SHOTS_PCT else None
            g["xga"] = g["gsax"] + g["ga"]
    # goalie's best this season?
    for t in goalies:
        for g in goalies[t]:
            mine = (gg.xga - gg.ga)[gg.index.get_level_values(1) == g["pid"]]
            others = mine[mine.index.get_level_values(0) != game_id]   # tonight is not in its own denominator
            g["season_rank"] = int((mine > g["gsax"] + 1e-9).sum()) + 1
            g["season_starts"] = int(len(mine))
            g["mine"] = [float(v) for v in mine.values]
            g["own_pct"] = (int(round((others.values < g["gsax"] - 1e-9).mean() * 100)) if len(others) and g["n"] >= MIN_SHOTS_PCT
                            else None)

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
                              goalie=True, saves=g["saves"], sa=gl["sa"], gsax=gl["gsax"]))
    # Game Score, then (on an exact tie) goals, points, shots on goal, then the winning team's player
    won = hid if box["homeTeam"]["score"] > box["awayTeam"]["score"] else aid
    stars.sort(key=lambda s: (-round(s["gs"], 6), -s.get("g", 0), -s.get("a", 0) - s.get("g", 0), -s.get("sog", 0), s["team"] != won))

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

    # Direct faceoff chances: the draw winner's own shots within FO_DIRECT seconds, stopping at the next draw or stoppage or as
    # soon as the other team has the puck (its shot or takeaway, or the winner's giveaway). Over 106,872 draws (2025-26 and
    # 2026-27) the winner's extra offensive-zone xG peaks 4 to 9 seconds after the draw and then levels off.
    fo_direct = {hid: set(), aid: set()}
    for i, p in enumerate(plays):
        if p["typeDescKey"] != "faceoff" or p["periodDescriptor"].get("periodType") == "SO": continue
        w = p["details"]["eventOwnerTeamId"]
        for q in plays[i + 1:]:
            t, own = q["typeDescKey"], (q.get("details") or {}).get("eventOwnerTeamId")
            if t in ("faceoff", "stoppage", "period-end") or q["periodDescriptor"]["number"] != p["periodDescriptor"]["number"]: break
            if (minute(q) - minute(p)) * 60 > FO_DIRECT + 1e-6: break
            if t in ("shot-on-goal", "missed-shot", "goal", "takeaway") and own != w or t == "giveaway" and own == w: break
            if t in ("shot-on-goal", "missed-shot", "goal"): fo_direct[w].add(round(minute(q), 4))
            if t == "goal": break
    isd = lambda team, s_: round(s_[0], 4) in fo_direct[team] and s_[4] != "EN"
    fo_direct_xg = {hid: sum(s_[3] for s_ in SH if isd(hid, s_)), aid: sum(s_[3] for s_ in SA if isd(aid, s_))}
    fo_direct_home = dtw_home - replay([s_ for s_ in SH if not isd(hid, s_)], [s_ for s_ in SA if not isd(aid, s_)])

    # offensive-zone time (estimate): time between consecutive live events, credited to the zone the earlier event happened in
    oz = {hid: 0.0, aid: 0.0, "N": 0.0}
    live = [p for p in plays if p["periodDescriptor"].get("periodType") != "SO"]
    for p, q in zip(live, live[1:]):
        if p["typeDescKey"] in ("stoppage", "period-end", "goal", "game-end", "penalty", "delayed-penalty"): continue
        if q["periodDescriptor"]["number"] != p["periodDescriptor"]["number"]: continue
        d = p.get("details", {}); z, own = d.get("zoneCode"), d.get("eventOwnerTeamId")
        if z is None or own is None: continue
        if p["typeDescKey"] == "blocked-shot" and d.get("reason") != "teammate-blocked":
            z = {"O": "D", "D": "O"}.get(z, z)   # the NHL codes a block from the blocker's view; the owner is the shooter
        dt = (minute(q) - minute(p)) * 60
        if dt <= 0 or dt > 60: continue
        if z == "N": oz["N"] += dt
        else: oz[own if z == "O" else (aid if own == hid else hid)] += dt

    # winning goal off a draw?
    if goals:
        # the winner is the goal that put the winning team one past the loser's final total, not the last goal scored;
        # a draw at the goal's own clock time is the restart after it, so only earlier draws count
        won = hid if sum(g["team"] == hid for g in goals) > sum(g["team"] == aid for g in goals) else aid
        lost_n = sum(g["team"] != won for g in goals)
        mine = [g for g in goals if g["team"] == won]
        wg = mine[lost_n] if len(mine) > lost_n else goals[-1]
        prior = [f for f in fo_log if f[0] < wg["m"]]
        if prior and prior[-1][1] == wg["team"] and (wg["m"] - prior[-1][0]) * 60 <= 20:
            secs = round((wg["m"] - prior[-1][0]) * 60)
            decider = f" The winner came {secs} seconds after a won draw."

    # power plays: opportunities and goals per team
    ppo = {hid: 0, aid: 0}
    for s, team, e in pps:
        if e - s > 0.2: ppo[team] += 1
    ppg = {hid: sum(1 for g in goals if g["team"] == hid and g["tag"] == " (PP)"), aid: sum(1 for g in goals if g["team"] == aid and g["tag"] == " (PP)")}

    rail = DATA / "target" / f"{game_id}_rail.json"      # ours, counted from the plays, differed from the league's in 41 of 140 recaps (Dec 29 2026)
    ppo, ppg = official_power_plays(json.loads(rail.read_text()) if rail.exists() else None, hid, aid) or (ppo, ppg)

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

    szn = shots_all[(shots_all.season == season) & (shots_all.game_id <= game_id) & (~shots_all.empty_net)]
    return dict(szn=szn, fo_direct_xg=fo_direct_xg, fo_direct_home=fo_direct_home, game_id=game_id, date=pbp["gameDate"], hid=hid, aid=aid, H=H, A=A, ab=ab, names=names, goals=goals, pens=pens, pps=pps,
                SH=SH, SA=SA, end_m=end_m, wp_at=wp_at, dtw_home=dtw_home, goalies=goalies, stars=stars, fo_dots=fo_dots,
                fo_wins=fo_wins, decider=decider, ppo=ppo, ppg=ppg, linescore=linescore, big=big, ot=end_m > 60,
                outcome=pbp.get("gameOutcome", {}).get("lastPeriodType", "REG"), gs=gs, start_utc=pbp.get("startTimeUTC"),
                league_gsax=[float(v) for v in gg_gsax], dtw_home_nofo=dtw_home_nofo, fo_impact_home=fo_impact_home, oz=oz, last=last, full=full, ot_home=ot_home,
                pre_home=pre_home, pre_from_card=pre_card is not None)


if __name__ == "__main__":
    F = build(int(sys.argv[1]))
    print(F["ab"], "home xG", sum(s[3] for s in F["SH"]), "away xG", sum(s[3] for s in F["SA"]), "DTW home", F["dtw_home"])
    print("goalies", F["goalies"]); print("stars", F["stars"][:4]); print("pps", F["pps"]); print("big", F["big"])
    print("fo", F["fo_wins"], F["fo_dots"], F["decider"])
    for g in F["goals"]:
        print(round(g["m"], 2), F["ab"][g["team"]], F["last"](g["scorer"]), g["tag"], round(F["wp_at"](g["m"] + .01), 3))
    print("low home", min(F["wp_at"](m / 10) for m in range(0, int(F["end_m"] * 10))), "high", max(F["wp_at"](m / 10) for m in range(0, int(F["end_m"] * 10))))
