"""Single-game NHL preview (prototype): matchup facts plus a 10,000-game score simulation.

    OMP_NUM_THREADS=1 python3 nhl/game/preview.py BOS TBL 2026-12-10 --standings data/standings_2026-12-09.csv
        -> out/preview/<date>_<AWAY>_at_<HOME>/facts.json

Every number on the preview comes from facts.json. Prototype: not wired into posting.

Win chance: the house pregame model v3 (pregame_v3.slate: xG, starting goalies, special teams, lineup, back-to-back;
confirmed starters from --starters), v2 (pregame.py) only if v3 cannot run.
Score simulation (new, for review by the Statistician):
  1. Each side's scoring rate is the all-situations xG it creates per game times the xG the opponent allows per game,
     over the league average (an attack x defence product), each team's rates shrunk toward league average with
     SHRINK_GP games of league-average play. Overtime and shootout events are left out of the rates.
  2. The two rates are tilted (one up, the other down by the same factor, total unchanged) until the simulated chance
     of a home win equals the pregame model's number, so the sim never disagrees with the posted win chance.
  3. Regulation goals: Poisson for each side. Tied after 60: 5-minute 3-on-3 overtime at OT_RATE x the regulation
     scoring pace, first goal wins, split by the two rates; still tied, a shootout at 50/50.
  4. Empty-net goals: the leader adds 0, 1 or 2 by the regulation margin (1, 2, 3+), with the shares seen in the last
     three seasons. Tied cells of the regulation score are raised so league-average teams tie as often as the data.
  10,000 runs with a fixed seed. The card lists the three most common finals, either team winning, with their chances
  (top_finals; Eric, Dec 27), and the score grid shows every final. There is no score pick on the card.
"""
import argparse, json, pathlib, pickle, sys
from collections import Counter
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import xg, pregame, pregame_v3

ROOT = pathlib.Path(__file__).resolve().parents[2]
N_SIMS, SEED = 10_000, 20261210
SHRINK_GP = 10       # games of league-average play added to each team's rates
OT_RATE = 2.2        # 3-on-3 scoring pace vs regulation, set so ~2 in 3 overtimes end before a shootout, as in the data (sim_ot_decided_in_ot vs data_ot_decided_in_ot)
K = 16             # regulation goals per side tracked (P(16+) is negligible)
HQ_XG = 0.15       # a high-quality shot: one the xG model gives a 15% or better chance of going in
GOALIE_MIN_GP = 8    # goalies ranked among those with this many games this season
REV = {v: k for k, v in pregame.ID.items()}


def team_games(ev, sh):
    """One row per team per game this season: goals, xG (all situations and 5v5), power plays, shots."""
    T = pregame.table().set_index("gid")
    s = sh[sh.season == pregame.SEASON]
    s = s[s.period_type != "SO"]
    rows = []
    for gid, g in s.groupby("game_id"):
        if gid not in T.index: continue
        h, a = int(g.home_id.iloc[0]), int(g.away_id.iloc[0])
        five = pd.to_numeric(g.situation, errors="coerce") == 1551
        reg = g.period <= 3
        for tm, opp in ((h, a), (a, h)):
            m, o = g.team_id == tm, g.team_id == opp
            rows.append(dict(gid=gid, team=pregame.ID[tm], opp=pregame.ID[opp], home=tm == h,
                             xf=g.xg[m].sum(), xa=g.xg[o].sum(),
                             xf_reg=g.xg[m & reg & ~g.empty_net].sum(), xa_reg=g.xg[o & reg & ~g.empty_net].sum(),
                             xf5=g.xg[m & five].sum(), xa5=g.xg[o & five].sum(),
                             gf5=g.goal[m & five].sum(), ga5=g.goal[o & five].sum(),
                             ff5=int((m & five).sum()), fa5=int((o & five).sum()),
                             hq5=int((m & five & (g.xg >= HQ_XG)).sum()), hqa5=int((o & five & (g.xg >= HQ_XG)).sum()),
                             gf=g.goal[m].sum(), ga=g.goal[o].sum()))
    return pd.DataFrame(rows).sort_values("gid")


LITTLE = [  # key, label, lower is better
    ("lead_pct", "Share of game time spent leading", False), ("trail_pct", "Share of game time spent trailing", True),
    ("first_goal_pct", "Games scoring the first goal", False), ("win_scoring_first", "Record when scoring first", False),
    ("win_allowing_first", "Record when allowing the first goal", False), ("comeback_wins", "Wins after trailing", False),
    ("blown_leads", "Losses after leading", True), ("led_after_2", "Record leading after 2 periods", False),
    ("trailed_after_2", "Record trailing after 2 periods", False), ("p1_diff", "1st-period goal difference", False),
    ("p3_diff", "3rd-period goal difference", False), ("first5_diff", "Goal difference, first 5 minutes", False),
    ("past_reg", "Record in overtime and shootouts", False), ("one_goal", "Record in one-goal games", False),
    ("after_loss", "Record in the game after a loss", False), ("shg_for", "Shorthanded goals scored", False),
    ("shg_against", "Shorthanded goals allowed", True), ("pen_diff", "Power plays drawn minus given", False),
    ("extra_attacker_for", "Goals scored with the goalie pulled", False), ("en_against", "Empty-net goals allowed", True),
    ("home", "Home record", False), ("road", "Road record", False),
]


def little_problems(T, G):
    """Teams whose small records don't add up to their record in the standings. T: facts' teams; G: this season's games.
    A 0-0 game settled in a shootout has no first goal, so it is the one kind of game the small records leave out."""
    nums, out = lambda s: [int(x) for x in s.split("-")], []
    for t, d in T.items():
        want = nums(d["record"]); q = G[((G.home == t) | (G.away == t)) & (G.last_period == "SO") & (G.home_score + G.away_score == 1) & G.state.isin(["OFF", "FINAL"])]
        for a, b in (("win_scoring_first", "win_allowing_first"), ("home", "road")):
            left = [w - x - y for w, x, y in zip(want, nums(d["little"][a]["disp"]), nums(d["little"][b]["disp"]))]
            if min(left) < 0 or sum(left) != len(q): out.append(f"{t} is {d['record']} but its {d['little'][a]['label']} and {d['little'][b]['label']} are {d['little'][a]['disp']} and {d['little'][b]['disp']}")
    return out


def little_things(ev):
    """The little things for every team this season: {team: {key: {label, disp, val, rank}}}. Records are W-L-OTL and
    rank by points share; shares and differences rank by value. Regulation and overtime goals only (no shootout goals)."""
    T = pregame.table().set_index("gid")
    e = ev[ev.season == pregame.SEASON]
    gl = e[(e.type == "goal") & (e.period_type != "SO")].sort_values(["game_id", "period", "sec", "idx"])
    pn = e[(e.type == "penalty") & e.pen_min.isin([2, 4])]
    recs = {}
    for gid, g in gl.groupby("game_id"):
        if gid not in T.index: continue
        x = T.loc[gid]; h, a = int(x.h), int(x.a)
        t = ((g.period - 1) * 1200 + g.sec).values; home = (g.team_id == h).values
        sit = pd.to_numeric(g.situation, errors="coerce").fillna(1551).astype(int).astype(str).str.zfill(4).values
        endt = 3600
        for tid, is_home in ((h, True), (a, False)):
            mine = home == is_home
            won = (x.hw == 1) == is_home
            slot = 0 if won else (2 if x.decision != "REG" else 1)
            d = 0; lead = trail = 0; prev = 0; led = trailed = False
            for tt, m in zip(t, mine):
                tt = min(tt, endt)
                if d > 0: lead += tt - prev
                if d < 0: trail += tt - prev
                prev = tt; d += 1 if m else -1
                led |= d > 0; trailed |= d < 0
            if d > 0: lead += endt - prev
            if d < 0: trail += endt - prev
            per = g.period.values
            pd_ = lambda k: int(mine[per == k].sum() - (~mine)[per == k].sum())
            d2 = pd_(1) + pd_(2)
            own_sk = lambda s_: int(s_[2]) if is_home else int(s_[1])
            opp_sk = lambda s_: int(s_[1]) if is_home else int(s_[2])
            own_g = lambda s_: s_[3] if is_home else s_[0]
            opp_g = lambda s_: s_[0] if is_home else s_[3]
            r = dict(gid=gid, home=is_home, slot=slot, lead=lead, trail=trail, first=bool(mine[0]), led=led, trailed=trailed,
                     d2=d2, p1=pd_(1), p3=pd_(3), first5=int(mine[t < 300].sum() - (~mine)[t < 300].sum()),
                     past_reg=x.decision != "REG", one_goal=(abs(x.hg - x.ag) <= 1) or x.decision != "REG",
                     shg_for=sum(1 for s_, m in zip(sit, mine) if m and own_sk(s_) < opp_sk(s_) and opp_g(s_) != "0" and own_g(s_) != "0"),
                     shg_against=sum(1 for s_, m in zip(sit, mine) if not m and opp_sk(s_) < own_sk(s_) and own_g(s_) != "0" and opp_g(s_) != "0"),
                     extra_for=sum(1 for s_, m in zip(sit, mine) if m and own_g(s_) == "0"),
                     en_against=sum(1 for s_, m in zip(sit, mine) if not m and own_g(s_) == "0"),
                     pen=int((pn[pn.game_id == gid].team_id != tid).sum() - (pn[pn.game_id == gid].team_id == tid).sum()))
            recs.setdefault(pregame.ID[tid], []).append(r)
    out = {}
    for team, rs in recs.items():
        R = pd.DataFrame(rs).sort_values("gid")
        def rec(mask):
            w = [int(((R.slot == k) & mask).sum()) for k in (0, 1, 2)]
            n = sum(w); return "-".join(map(str, w)), ((2 * w[0] + w[2]) / (2 * n) if n else np.nan)
        after_loss = (R.slot.shift(1) != 0) & R.slot.shift(1).notna()
        n = len(R)
        vals = {
            "lead_pct": (f"{100 * R.lead.sum() / (3600 * n):.0f}%", R.lead.sum() / n),
            "trail_pct": (f"{100 * R.trail.sum() / (3600 * n):.0f}%", R.trail.sum() / n),
            "first_goal_pct": (f"{int(R['first'].sum())} of {n}", R["first"].mean()),
            "win_scoring_first": rec(R["first"]), "win_allowing_first": rec(~R["first"]),
            "comeback_wins": (str(int(((R.slot == 0) & R.trailed).sum())), ((R.slot == 0) & R.trailed).sum()),
            "blown_leads": (str(int(((R.slot != 0) & R.led).sum())), ((R.slot != 0) & R.led).sum()),
            "led_after_2": rec(R.d2 > 0), "trailed_after_2": rec(R.d2 < 0),
            "p1_diff": (f"{int(R.p1.sum()):+d}", R.p1.sum()), "p3_diff": (f"{int(R.p3.sum()):+d}", R.p3.sum()),
            "first5_diff": (f"{int(R.first5.sum()):+d}", R.first5.sum()),
            "past_reg": rec(R.past_reg), "one_goal": rec(R.one_goal), "after_loss": rec(after_loss),
            "shg_for": (str(int(R.shg_for.sum())), R.shg_for.sum()), "shg_against": (str(int(R.shg_against.sum())), R.shg_against.sum()),
            "pen_diff": (f"{int(R.pen.sum()):+d}", R.pen.sum()),
            "extra_attacker_for": (str(int(R.extra_for.sum())), R.extra_for.sum()),
            "en_against": (str(int(R.en_against.sum())), R.en_against.sum()),
            "home": rec(R.home), "road": rec(~R.home),
        }
        out[team] = vals
    res = {}
    for team in out:
        res[team] = {}
        for k, lbl, low in LITTLE:
            allv = sorted((float(out[t][k][1]) for t in out if out[t][k][1] == out[t][k][1]), reverse=not low)
            v = float(out[team][k][1])
            res[team][k] = dict(label=lbl, disp=out[team][k][0], val=round(v, 4) if v == v else None,
                                rank=(1 + allv.index(v)) if v == v else None, low=low, tied=allv.count(v) - 1 if v == v else 0)
    return res


def situations(ev, team):
    X = context()
    L = X["little"][team]
    out = {k: L[k]["disp"] for k in ("home", "road", "led_after_2", "trailed_after_2", "one_goal")}
    out.update(scored_first=L["win_scoring_first"]["disp"], allowed_first=L["win_allowing_first"]["disp"],
               third_period_diff=int(L["p3_diff"]["disp"]))
    return out


def rank_of(vals, team, low=False):
    s = sorted(vals.values(), reverse=not low)
    return 1 + s.index(vals[team])


def en_table(ev):
    """Empty-net goals the leader added, by regulation margin without them (1, 2, 3+), last three seasons:
    {margin: {goals added: share}}. Returns the table and the number of games behind each margin."""
    seasons = sorted(ev.season.unique())[-3:]
    gl = ev[(ev.type == "goal") & ev.season.isin(seasons) & (ev.period <= 3)].copy()
    sit = pd.to_numeric(gl.situation, errors="coerce").fillna(1551).astype(int).astype(str).str.zfill(4)
    home = gl.team_id == gl.home_id
    gl["en"] = np.where(home, sit.str[0] == "0", sit.str[3] == "0")   # defending goalie digit is 0
    gl["side"] = np.where(home, 1, -1)
    ends = ev[ev.season.isin(seasons)].groupby("game_id").period.max()
    reg_games = ends[ends == 3].index
    gl = gl[gl.game_id.isin(reg_games)]
    m_no = gl[~gl.en].groupby("game_id").side.sum()
    lead_en = (gl[gl.en].side * 1).groupby(gl[gl.en].game_id).apply(list)
    tab, n = {}, {}
    for d in (1, 2, 3):
        gs = m_no[(m_no.abs() == d) if d < 3 else (m_no.abs() >= 3)]
        added = [sum(1 for x in lead_en.get(g, []) if np.sign(x) == np.sign(v)) for g, v in gs.items()]
        c = pd.Series(added).clip(upper=2).value_counts(normalize=True).sort_index()
        tab[d] = {int(k): float(v) for k, v in c.items()}; n[d] = int(len(gs))
    return tab, n


def reg_tie_share(ev):
    """Share of games still tied after regulation, last three seasons."""
    seasons = sorted(ev.season.unique())[-3:]
    mx = ev[ev.season.isin(seasons)].groupby("game_id").period.max()
    return float((mx >= 4).mean())


def ot_check(ev):
    """Share of games reaching overtime that ended in overtime (not a shootout), last three seasons."""
    seasons = sorted(ev.season.unique())[-3:]
    e = ev[ev.season.isin(seasons)]
    mx = e.groupby("game_id").period.max()
    so = (e.period_type == "SO").groupby(e.game_id).any()
    ot = mx[mx >= 4].index
    return float(1 - so.reindex(ot).mean())


def reg_pmf(lh, la, infl):
    """Regulation score without empty-net goals: independent Poisson, the tied cells raised by `infl` (hockey has
    more ties than independent scoring gives: teams protect leads and chase deficits), renormalised."""
    from scipy.stats import poisson
    k = np.arange(K)
    J = np.outer(poisson.pmf(k, lh), poisson.pmf(k, la))
    J[np.diag_indices(K)] *= infl
    return J / J.sum()


def finals_pmf(lh, la, infl, en):
    """Exact distribution of final scores {(home, away): p}: regulation, empty-net goals by margin, OT, shootout."""
    J = reg_pmf(lh, la, infl)
    pot = 1 - np.exp(-(lh + la) * OT_RATE * 5 / 60); qh = lh / (lh + la)
    D = {}
    def add(h, a, p): D[(h, a)] = D.get((h, a), 0) + p
    for i in range(K):
        for j in range(K):
            p = J[i, j]
            if p < 1e-12: continue
            d = abs(i - j)
            if d == 0:
                add(i + 1, j, p * (pot * qh + (1 - pot) * .5)); add(i, j + 1, p * (pot * (1 - qh) + (1 - pot) * .5)); continue
            for m, q in en[min(d, 3)].items():
                add(i + m * (i > j), j + m * (j > i), p * q)
    return D


def sim(lh, la, n, rng, infl, en):
    J = reg_pmf(lh, la, infl)
    cell = rng.choice(K * K, size=n, p=J.ravel())
    hg, ag = cell // K, cell % K
    d = hg - ag
    for m in (1, 2, 3):
        sel = (np.abs(d) == m) if m < 3 else (np.abs(d) >= 3)
        ks, ps = zip(*sorted(en[m].items()))
        add = rng.choice(ks, size=n, p=ps) * sel
        hg = hg + add * (d > 0); ag = ag + add * (d < 0)
    tie = d == 0
    p_ot_goal = 1 - np.exp(-(lh + la) * OT_RATE * 5 / 60)
    otg = tie & (rng.random(n) < p_ot_goal)
    home_ot = rng.random(n) < lh / (lh + la)
    so = tie & ~otg
    home_so = rng.random(n) < 0.5
    hw = (d > 0) | (otg & home_ot) | (so & home_so)
    hg = hg + (otg & home_ot) + (so & home_so)
    ag = ag + (otg & ~home_ot) + (so & ~home_so)
    dec = np.where(otg, "OT", np.where(so, "SO", "REG"))
    return hg, ag, hw, dec


def top_finals(hg, ag, n=3):
    """The n most common finals of the simulated games, either team winning, as (home goals, away goals, games). Eric, Dec 27:
    the card lists these with their chances in place of one score pick. A tie in the count goes to the lower score."""
    c = Counter(zip(np.asarray(hg).tolist(), np.asarray(ag).tolist()))
    return [(h, a, k) for (h, a), k in sorted(c.items(), key=lambda x: (-x[1], sum(x[0]), x[0]))[:n]]


def winner_final(hg, ag, p_home):
    """The most common final the modeled winner wins, "home-away". Not on the preview card; older formats print one score."""
    home_pick = round(p_home, 4) >= .5   # same rounding the cards use to name the pick
    won = (hg > ag) if home_pick else (ag > hg)
    h, a, _ = top_finals(hg[won], ag[won], 1)[0]
    return f"{h}-{a}"


def p_home_analytic(lh, la, infl):
    """Home win chance of the sim, exactly (empty-net goals never change the winner)."""
    J = reg_pmf(lh, la, infl)
    win = np.tril(J, -1).sum(); tie = np.trace(J)
    p_ot = 1 - np.exp(-(lh + la) * OT_RATE * 5 / 60)
    return win + tie * (p_ot * lh / (lh + la) + (1 - p_ot) * 0.5)


_CTX = {}


def context():
    """Slate-wide inputs, computed once per process (a slate builds every game from the same data)."""
    if not _CTX:
        ev = pregame._season_events()
        sh = xg.features(ev)
        sh["xg"] = xg.predict(pickle.load(open(xg.DATA / "xg_model.pkl", "rb")), sh)
        st, _ = pregame.team_stats()
        T = pregame.table()
        R = pregame.ratings(T); lr, ntrain = pregame.fit(T)
        _CTX.update(ev=ev, sh=sh, st=st, TG=team_games(ev, sh), T=T, R=R, lr=lr, ntrain=ntrain,
                    en=en_table(ev), tie=reg_tie_share(ev), ot=ot_check(ev))
        _CTX["little"] = little_things(ev)
    return _CTX


def card_numbers(TG, teams):
    """Numbers the funnel and finish cards show, so the copy checker knows them: 5-on-5 attempts, HQ share, HQ shots and
    goals per game (season and last 10), and goals vs. expected goals by month (September folded into October)."""
    G = pd.read_csv(ROOT / f"nhl/game/data/games_{pregame.SEASON}.csv", usecols=["game_id", "date"]).set_index("game_id").date
    out = {}
    for t in teams:
        g = TG[TG.team == t]
        fl = {}
        for w, x in (("season", g), ("last10", g.tail(10))):
            fl[w] = dict(att=round(x.ff5.mean(), 2), hq_pct=round(100 * x.hq5.sum() / max(x.ff5.sum(), 1), 1),
                         hq=round(x.hq5.mean(), 2), goals=round(x.gf5.mean(), 2))
        dt_ = pd.to_datetime(g.gid.map(G)); dt_ = dt_.where(dt_.dt.month != 9, dt_ + pd.offsets.MonthBegin(1))
        mon = {m: dict(goals=int(x.gf.sum()), xg=round(float(x.xf.sum()), 1), gap=round(float(x.gf.sum() - x.xf.sum()), 1))
               for m, x in g.groupby(dt_.dt.strftime("%B").values)}
        out[t] = dict(flow=fl, months=mon)
    return out


def build(away, home, date, standings, starters=None):
    X = context()
    ev, sh, st, TG = X["ev"], X["sh"], X["st"], X["TG"]
    S = pd.read_csv(ROOT / standings).set_index("team")

    # ---- team metrics: (season, last 10), league rank of the season value
    def agg(g):
        return dict(xf=g.xf.mean(), xa=g.xa.mean(), gf5=100 * g.gf5.sum() / max(g.gf5.sum() + g.ga5.sum(), 1),
                    xg5=100 * g.xf5.sum() / (g.xf5.sum() + g.xa5.sum()), fin=g.gf.sum() - g.xf.sum(),
                    xf_reg=g.xf_reg.mean(), xa_reg=g.xa_reg.mean(), gp=len(g),
                    ff5=100 * g.ff5.sum() / (g.ff5.sum() + g.fa5.sum()),
                    hq5=100 * g.hq5.sum() / max(g.hq5.sum() + g.hqa5.sum(), 1))
    A = {t: (agg(g), agg(g.tail(10))) for t, g in TG.groupby("team")}
    METRICS = {  # key: (label, source, low is better, format)
        "gf": ("Goals for per game", "st", False, "{:.2f}"), "ga": ("Goals against per game", "st", True, "{:.2f}"),
        "pp": ("Power play %", "st", False, "{:.1f}"), "pk": ("Penalty kill %", "st", False, "{:.1f}"),
        "ff5": ("5-on-5 shot share %", "A", False, "{:.1f}"),
        "xg5": ("5-on-5 xG share %", "A", False, "{:.1f}"),
        "hq5": ("5-on-5 high-quality shot share %", "A", False, "{:.1f}"), "gf5": ("5-on-5 goal share %", "A", False, "{:.1f}"),
        "xf": ("xG created per game", "A", False, "{:.2f}"), "xa": ("xG allowed per game", "A", True, "{:.2f}"),
    }
    def val(t, k, i):
        return st[t][k][i] if METRICS[k][1] == "st" else A[t][i][k]
    teams = {}
    for t in (away, home):
        r = S.loc[t]
        m = {}
        for k, (lbl, src, low, fmt) in METRICS.items():
            season = {x: val(x, k, 0) for x in A}
            rng_ = max(season.values()) - min(season.values())
            y, l = val(t, k, 0), val(t, k, 1)
            d = (y - l if low else l - y) / rng_
            m[k] = dict(label=lbl, season=round(float(y), 2), last10=round(float(l), 2), rank=rank_of(season, t, low),
                        trend="up" if d > .04 else "down" if d < -.04 else "flat", fmt=fmt)
        pts_rank = 1 + sorted(S.pts / S.gp, reverse=True).index(r.pts / r.gp)
        teams[t] = dict(name=r["name"], division=r.division, gp=int(r.gp), w=int(r.w), l=int(r.l), otl=int(r.otl), pts=int(r.pts),
                        record=f"{int(r.w)}-{int(r.l)}-{int(r.otl)}", pts_pct_rank=int(pts_rank),
                        div_rank=int(1 + list(S[S.division == r.division].sort_values(["pts", "gp"], ascending=[False, True]).index).index(t)),
                        metrics=m, finishing=round(float(A[t][0]["fin"]), 1))
        # last 10 record
        last = TG[TG.team == t].tail(10)
        T = pregame.table().set_index("gid")
        w = l = o = 0
        for gid, row in last.set_index("gid").iterrows():
            x = T.loc[gid]; won = (x.hw == 1) == row.home
            if won: w += 1
            elif x.decision != "REG": o += 1
            else: l += 1
        teams[t]["last10"] = f"{w}-{l}-{o}"
        lg_ = last.iloc[-1]
        teams[t]["last_game"] = dict(gid=int(lg_.gid), opp=lg_.opp, home=bool(lg_.home), gf=int(lg_.gf), ga=int(lg_.ga))
        # last 5 results, newest first (shootout winner counted, shootout goals not): for the writer's "winless in 3" lines
        rec = []
        gd = pd.read_csv(ROOT / f"nhl/game/data/games_{pregame.SEASON}.csv", usecols=["game_id", "date"]).set_index("game_id").date
        for gid, row in TG[TG.team == t].tail(5).set_index("gid").iloc[::-1].iterrows():
            x = T.loc[gid]; won = (x.hw == 1) == row.home
            rec.append(dict(gid=int(gid), date=str(gd.get(gid, "")), opp=row.opp, home=bool(row.home), gf=int(row.gf), ga=int(row.ga), decision=x.decision,
                            result="W" if won else ("OTL" if x.decision != "REG" else "L")))
        teams[t]["recent"] = rec
        res = [("W" if (T.loc[g_].hw == 1) == hm else "x") for g_, hm in zip(TG[TG.team == t].gid, TG[TG.team == t].home)][::-1]
        # the whole run, not just the five games listed (Dec 28 2026: "won 5 straight" went out when San Jose had won 6)
        teams[t]["won_in_a_row"] = next((i for i, x in enumerate(res) if x != "W"), len(res))
        teams[t]["winless_in"] = next((i for i, x in enumerate(res) if x == "W"), len(res))

    # team goals saved above expected (all goalies): opponents' xG minus goals, empty nets and shootouts left out
    sv = sh[(sh.season == pregame.SEASON) & ~sh.empty_net & (sh.period_type != "SO")]
    rows = []
    for gid, g in sv.groupby("game_id"):
        for tm in (int(g.home_id.iloc[0]), int(g.away_id.iloc[0])):
            o = g[g.team_id != tm]
            rows.append((pregame.ID[tm], gid, o.xg.sum() - o.goal.sum()))
    R = pd.DataFrame(rows, columns=["team", "gid", "sv"]).sort_values("gid")
    gs_s, gs_l = R.groupby("team").sv.sum(), R.groupby("team").tail(10).groupby("team").sv.sum()
    pg_s, pg_l = R.groupby("team").sv.mean(), R.groupby("team").tail(10).groupby("team").sv.mean()
    for t in (away, home):
        d = pg_l[t] - pg_s[t]
        teams[t]["metrics"]["gsax"] = dict(label="Team goals saved above expected", season=round(float(gs_s[t]), 1),
                                           last10=round(float(gs_l[t]), 1), rank=rank_of(gs_s.to_dict(), t, False), fmt="{:+.1f}",
                                           trend="up" if d > .1 else "down" if d < -.1 else "flat",
                                           arrow="▲" if d > .1 else "▼" if d < -.1 else "▬")
    league = {k: {x: round(float(val(x, k, 0)), 2) for x in A} for k in ("pp", "pk")}

    for t in (away, home):
        teams[t]["situations"] = situations(ev, t)
        teams[t]["little"] = X["little"][t]

    # ---- head to head, this season and last
    T = pregame.table()
    hh = T[((T.h == REV[home]) & (T.a == REV[away])) | ((T.h == REV[away]) & (T.a == REV[home]))]
    dates = ev[ev.game_id.isin(hh.gid)].groupby("game_id").season.first()
    h2h = []
    for r in hh.itertuples():
        hn, an = pregame.ID[r.h], pregame.ID[r.a]
        h2h.append(dict(gid=int(r.gid), season=int(r.season), home=hn, away=an, hg=int(r.hg + (r.decision == "SO" and r.hw == 1)),
                        ag=int(r.ag + (r.decision == "SO" and r.hw == 0)), decision=r.decision,
                        winner=hn if r.hw == 1 else an))

    # ---- pregame win chance: v3 (xG, starting goalies, special teams, lineup, back-to-back), v2 if v3 can't run
    report_live = False   # the injury report and the published starters were both read for this win chance
    off_roster = {}   # skaters taken out because they left the NHL roster
    taken_out = {}   # skaters the win chance took out of a team's last lineup (pregame_v3.newly_out)
    in_goal, known, ruled_out = {}, set(), set()   # who the win chance puts in goal (v2 assumes nobody)
    R, lr, ntrain = X["R"], X["lr"], X["ntrain"]
    try:
        ph, det = pregame_v3.slate(date, [(away, home)], starters)
        p_home, ntrain, model_v = ph[f"{away}@{home}"], det["train_games"], pregame_v3.RELEASE
        dg = det["games"][f"{away}@{home}"]
        in_goal = {t: int(dg["starters"][side]) for t, side in ((away, "away"), (home, "home")) if dg["starters"][side] == dg["starters"][side]}
        known = set(dg["known"])
        taken_out = (det.get("news") or {}).get("taken_out") or {}
        off_roster = (det.get("news") or {}).get("off_roster") or {}
        nd = det.get("news") or {}
        report_live = all(((nd.get("teams") or {}).get(t) or {}).get("live") for t in (away, home))
        ruled_out = {p_ for t in (away, home) for p_ in ((nd.get("teams") or {}).get(t) or {}).get("goalies_out", [])}
        print(f"pregame v3 {away}@{home}: {nd.get('status', 'news not run')}; news-aware home chance "
              f"{100 * nd['p_home'][f'{away}@{home}']:.1f}% vs posted {100 * p_home:.1f}%"
              f"{' (posted)' if nd.get('used') else ' (shadow only)'}" if nd.get("p_home") else
              f"pregame v3 {away}@{home}: {nd.get('status', 'news not run')}", file=sys.stderr)
    except Exception as e:
        print(f"WARNING: pregame v3 unavailable for {away}@{home} ({type(e).__name__}: {e}); using v2", file=sys.stderr)
        in_goal, known = {}, set()
        p_home, model_v = pregame.win_prob(lr, R, REV[home], REV[away]), "v2"

    # ---- goalies: season GSAx (unblocked shots, empty net left out), rank among goalies with GOALIE_MIN_GP games
    s = sh[(sh.season == pregame.SEASON) & ~sh.empty_net & sh.goalie_id.notna() & (sh.period_type != "SO")]
    gg = s.groupby(["goalie_id", "game_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), team=("team_id", "first"))
    G = gg.groupby(level=0).agg(xga=("xga", "sum"), ga=("ga", "sum"), gp=("ga", "size"))
    G["gsax"] = G.xga - G.ga
    Q = G[G.gp >= GOALIE_MIN_GP]
    PL = pd.read_csv(xg.DATA / "players.csv"); P = PL.set_index("player_id").name
    sog = sh[(sh.season == pregame.SEASON) & sh.type.isin(["shot-on-goal", "goal"]) & ~sh.empty_net & (sh.period_type != "SO")]
    goalies = {}
    for t in (away, home):
        faced = s[s.team_id != REV[t]]
        faced = faced[(faced.home_id == REV[t]) | (faced.away_id == REV[t])]
        starts = faced.groupby("game_id").goalie_id.agg(lambda x: x.value_counts().index[0])
        # The goalie the win chance above assumes, never a second guess made here (Dec 28 2026: the card said Hildeby while
        # the win chance had Vasilevskiy). No goalie to show when the model used none, or nobody has published a starter.
        gid, confirmed = in_goal.get(t), t in known
        if gid is None or gid not in G.index or (gid in ruled_out and not confirmed):
            print(f"::warning::{away}@{home}: no goalie card, {t}'s goalie in the win chance is "
                  f"{'reported out: ' + str(P.get(gid, gid)) if gid in ruled_out else 'not published yet' if gid is None else 'without a game this season'}")
            goalies[t] = None; continue
        row = G.loc[gid]
        mine = gg.loc[gid].sort_index()
        l10 = mine.tail(10)
        sv = sog[sog.goalie_id == gid]
        rk = 1 + int((Q.gsax > row.gsax + 1e-9).sum()) if gid in Q.index else None
        goalies[t] = dict(name=str(P.get(gid, gid)), gp=int(row.gp), gsax=round(float(row.gsax), 1), xga=round(float(row.xga), 1),
                          ga=int(row.ga), gsax_per_gp=round(float(row.gsax / row.gp), 2), rank=rk, of=int(len(Q)),
                          last10_gsax=round(float((l10.xga - l10.ga).sum()), 1), last10_gp=int(len(l10)),
                          sv=round(1 - sv.goal.sum() / len(sv), 3), starts_last5=int((starts.tail(5) == gid).sum()),
                          status="confirmed starter" if confirmed else "expected starter (not confirmed)", confirmed=confirmed,
                          pid=gid)

    # ---- score sim
    lgx = TG.xf_reg.mean()
    def shr(t, k):
        g = TG[TG.team == t]; n = len(g)
        return (g[k].sum() + SHRINK_GP * lgx) / (n + SHRINK_GP)
    lgg = TG[TG.team.notna()].gf.mean()   # goals per team-game, all situations (scale xG to goals)
    scale = (TG.gf.sum() - 0) / TG.xf.sum()
    base_h = shr(home, "xf_reg") * shr(away, "xa_reg") / lgx
    base_a = shr(away, "xf_reg") * shr(home, "xa_reg") / lgx
    en, en_n = X["en"]
    # convert to regulation non-empty-net goals: league regulation non-EN goals per team-game / league xG_reg per team-game
    e = ev[(ev.season == pregame.SEASON) & (ev.type == "goal") & (ev.period <= 3)]
    sit = pd.to_numeric(e.situation, errors="coerce").fillna(1551).astype(int).astype(str).str.zfill(4)
    en_mask = np.where(e.team_id == e.home_id, sit.str[0] == "0", sit.str[3] == "0")
    reg_goals_pg = (~en_mask).sum() / len(TG)
    conv = reg_goals_pg / lgx
    bh, ba = base_h * conv, base_a * conv
    # tie inflation: league-average teams reproduce the data's share of games tied after regulation
    tie_data = X["tie"]
    lo, hi = 1.0, 2.0
    for _ in range(50):
        infl = (lo + hi) / 2
        if np.trace(reg_pmf(reg_goals_pg, reg_goals_pg, infl)) < tie_data: lo = infl
        else: hi = infl
    lo, hi = 0.5, 2.0
    for _ in range(60):
        k = (lo + hi) / 2
        if p_home_analytic(bh * k, ba / k, infl) < p_home: lo = k
        else: hi = k
    # rounded before the sim: the card runs the same games again from facts.json, so its grid and the list always agree
    lh, la, infl = round(float(bh * k), 3), round(float(ba / k), 3), round(float(infl), 3)
    rng = np.random.default_rng(SEED)
    hg, ag, hw, dec = sim(lh, la, N_SIMS, rng, infl, en)
    EX = finals_pmf(lh, la, infl, en)
    ex_top = sorted(EX.items(), key=lambda x: -x[1])[:6]
    finals = pd.Series([f"{h}-{a}" for h, a in zip(hg, ag)]).value_counts()
    top = finals.index[0]; th, ta = map(int, top.split("-"))
    w_home = hw.mean()
    pick_final = winner_final(hg, ag, p_home)
    pick_final_any = pick_final   # kept for older readers; a coin-flip pick shows the same score
    h_, a_ = map(int, pick_final.split("-"))
    pick_final_pct = round(100 * float(((hg == h_) & (ag == a_)).mean()), 1)   # share of ALL sims at this exact score
    win_scores = pd.Series([f"{h}-{a}" for h, a, w in zip(hg, ag, hw) if w == (w_home >= .5)]).value_counts()
    sim_out = dict(n=N_SIMS, seed=SEED, home_win=round(float(w_home), 4), model_home_win=round(p_home, 4),
                   lam_home=round(float(lh), 3), lam_away=round(float(la), 3), tilt=round(float(k), 4),
                   untilted_home=round(float(p_home_analytic(bh, ba, infl)), 4), tie_infl=round(float(infl), 3), tie_data=round(tie_data, 3),
                   exact_top=[(f"{h}-{a}", round(100 * q, 1)) for (h, a), q in ex_top],
                   exact_mean_total=round(sum((h + a) * q for (h, a), q in EX.items()), 2),
                   ot_share=round(float((dec != "REG").mean()), 4), so_share=round(float((dec == "SO").mean()), 4),
                   mean_home=round(float(hg.mean()), 2), mean_away=round(float(ag.mean()), 2),
                   mean_total=round(float((hg + ag).mean()), 2), median_total=float(np.median(hg + ag)),
                   pick_final=pick_final, pick_final_any=pick_final_any, pick_final_pct=pick_final_pct,
                   top_finals=[dict(home=h, away=a, pct=round(100 * k / N_SIMS, 1)) for h, a, k in top_finals(hg, ag)],
                   most_common=top, most_common_pct=round(100 * finals.iloc[0] / N_SIMS, 1),
                   top5=[(s_, round(100 * c / N_SIMS, 1)) for s_, c in finals.head(6).items()],
                   winner_top=win_scores.index[0], winner_top_pct=round(100 * win_scores.iloc[0] / N_SIMS, 1),
                   one_goal=round(float((np.abs(hg - ag) == 1).mean()), 4),
                   home_by2plus=round(float(((hg - ag) >= 2).mean()), 4), away_by2plus=round(float(((ag - hg) >= 2).mean()), 4),
                   en_by_margin=en, en_n=en_n, ot_rate=OT_RATE,
                   data_ot_decided_in_ot=round(X["ot"], 3),
                   sim_ot_decided_in_ot=round(float((dec == "OT").sum() / max((dec != "REG").sum(), 1)), 3),
                   league_reg_goals_pg=round(float(reg_goals_pg), 3), league_xg_reg_pg=round(float(lgx), 3),
                   train_games=ntrain, shrink_gp=SHRINK_GP, model=model_v)
    cards = card_numbers(TG, (away, home))
    return dict(date=date, season=int(pregame.SEASON), away=away, home=home, report_live=report_live, taken_out=taken_out, off_roster=off_roster, teams=teams, goalies=goalies, h2h=h2h, sim=sim_out, league=league,
                cards=cards,
                roster_goalies={t: sorted(PL[(PL.pos == "G") & (PL.team_id.map(pregame.ID) == t)].name) for t in (away, home)},
                model_starters={t: dict(pid=q, name=str(P.get(q, q))) for t, q in in_goal.items()},   # for claims.preview_goalies
                through=int(TG.gid.max()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("away"); ap.add_argument("home"); ap.add_argument("date")
    ap.add_argument("--standings", required=True)
    ap.add_argument("--starters", help='confirmed starters, "BOS=Michael DiPietro;TBL=Andrei Vasilevskiy"')
    a = ap.parse_args()
    st_ = dict(x.split("=", 1) for x in a.starters.split(";")) if a.starters else None
    F = build(a.away, a.home, a.date, a.standings, st_)
    out = ROOT / "out" / "preview" / f"{a.date}_{a.away}_at_{a.home}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(F, indent=1, default=str))
    print(json.dumps(F, indent=1, default=str))
