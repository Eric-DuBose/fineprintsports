"""The approved NFL recap page (Eric, Dec 22 2026), as data for the site's game pages (/nfl/games/?id=...), plus the deeper layers.

Called by site/prototype/export_nfl_games.py once per game, after it has run nfl/recap.py on that game:

    rec["page"] = nfl_recap.extras(M, lk, pf)
        M   recap.py's namespace
        lk  play_replay.posted(gid): the Deserve to win number the game was posted with, or None
        pf  "facts" from the posted file graphics/nfl/<date>/<game_id>.json, or {}

Every number comes from the house code in nfl/: recap.py (panels and printed strings), play_replay.py (Deserve to win, the
modeled final, The Verdict), dtw_model.py (the possession replay that games through Week 15 were posted with), credit.py
(player credit). This file only reshapes them and splits them by play. Numbers the graphic prints go out as the
string it prints, so the page cannot round them another way.

One model a page: games through Week 15 keep their posted number, which came from the possession replay, so their grid of
finals is that same replay's draws and their Verdict and DEF/ST rows are the unit numbers posted with it.
"""
import html, json, pathlib, pickle, re, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
NFL = ROOT / "nfl"
sys.path.insert(0, str(NFL))
import credit as CR, dtw_model, play_replay as PR   # noqa: E402

r = lambda v, n=3: None if v is None or pd.isna(v) else round(float(v), n)
strip = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(s or "")).replace("&nbsp;", " "))).strip()
WEEK13 = json.loads((pathlib.Path(__file__).parent / "nfl_week13_posted.json").read_text())   # what those 14 graphics printed
s_ = lambda v: v if isinstance(v, str) else None
GRP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}
_C = {}


def _league():
    """Every player-game of the season (nfl/data/league_credit_v2.pkl, recap.py keeps it fresh), read once per export."""
    if "lg" not in _C:
        L = pd.read_pickle(NFL / "data/league_credit_v2.pkl")
        L["grp"] = ["DEF" if s == "D" else GRP.get(p, "OTHER") for p, s in zip(L.pos, L.side)]
        _C["lg"] = L
    return _C["lg"]


def _success(P):
    """Successful plays (EPA above zero) by player and game: the passer on dropbacks, the target, the runner."""
    if "sr" not in _C:
        d = P[P.db]; q = d.passer_player_id.where(d.passer_player_id.notna(), d.rusher_player_id)
        parts = [pd.DataFrame({"game_id": x.game_id, "pid": p, "ok": x.succ.astype(int), "m": 1})
                 for x, p in ((d, q), (d, d.receiver_player_id), (P[~P.db], P[~P.db].rusher_player_id))]
        _C["sr"] = pd.concat(parts).dropna(subset=["pid"]).groupby(["game_id", "pid"], as_index=False)[["ok", "m"]].sum()
    return _C["sr"]


def clock_t(q, gsr):
    return 3600 - gsr if q < 5 else 3600 + 600 - gsr


# ---------------------------------------------------------------- plays
def fumbler(x, text):
    """recap.ptitle names the team in possession on every lost fumble. On a punt the returner's team is the one that lost it."""
    who_ = s_(getattr(x, "fumbled_1_team", None))
    return text.replace(f"{x.posteam} fumble lost", f"{who_} fumble lost") if text and x.fumble_lost == 1 and x.play_type in ("punt", "field_goal") and who_ and who_ != x.posteam else text


def title(M, x):
    """recap.ptitle, with words for the plays the graphic never lists (it prints those as the feed's type code)."""
    t = fumbler(x, M["ptitle"](x, True))
    if t != str(x.play_type).upper(): return t
    qb = M["nm_"](x.passer_player_name) if s_(x.passer_player_name) else ""
    if x.two_point_attempt == 1: return "Two-point try"
    if isinstance(x.extra_point_result, str): return "Extra point " + {"good": "good", "failed": "missed", "blocked": "blocked"}.get(x.extra_point_result, x.extra_point_result)
    return {"pass": f"{qb} incomplete" if qb else "Incomplete pass", "run": "Run", "qb_kneel": "Kneel-down", "qb_spike": "Spike", "field_goal": "Field goal try"}.get(x.play_type, "Play")


def play_rows(M):
    """Every play of the game in order, with the situation, the win chance before it, and what the replay counts it for."""
    g = M["g"]; vals = PR.values(g).set_index("play_id")
    out, ix = [], {}
    fd = g.fixed_drive.ffill()
    for x, dr in zip(g.itertuples(), fd):
        d = s_(x.desc) or ""
        if not d or d == "GAME" or d.startswith(("END ", "Timeout", "TV ")) or not s_(x.play_type): continue
        ix[int(x.play_id)] = len(out)
        o = dict(t=r(clock_t(x.qtr, x.game_seconds_remaining), 0), q=int(x.qtr), clock=str(x.time), pos=s_(x.posteam), wp=r(x.home_wp_h, 4),
                 wpa=r(x.home_wpa_h, 4), epa=r(x.epa_h), hs=int(x.total_home_score), as_=int(x.total_away_score), desc=d[:320], id=int(x.play_id),
                 tt=title(M, x), ty=x.play_type, dn=None if pd.isna(x.down) else int(x.down), tg=None if pd.isna(x.ydstogo) else int(x.ydstogo),
                 yl=None if pd.isna(x.yardline_100) else int(x.yardline_100), yds=None if pd.isna(x.yards_gained) else int(x.yards_gained), dr=int(dr))
        if x.play_id in vals.index:
            v = vals.loc[x.play_id]; o.update(v=r(v.v), u=v.unit)
            if abs(v.luck) > .005: o["lk"] = r(v.luck)
        out.append(o)
    return out, ix


def scoring(M, plays):
    """One row per score, with the try after a touchdown folded in and the score once the try is over."""
    out, ph, pa = [], 0, 0
    g = M["g"].set_index("play_id")
    for i, p in enumerate(plays):
        x = g.loc[p["id"]]
        dh, da = p["hs"] - ph, p["as_"] - pa; ph, pa = p["hs"], p["as_"]
        is_try = isinstance(x.extra_point_result, str) or x.two_point_attempt == 1
        if is_try and out:
            good = dh + da > 0
            out[-1]["try"] = ("kick good" if good else "kick no good") if isinstance(x.extra_point_result, str) else ("two-point try good" if good else "two-point try failed")
            out[-1].update(hs=ph, as_=pa)
        elif dh or da:
            out.append(dict(i=i, team=M["HOME"] if dh else M["AWAY"], pts=dh or da, hs=ph, as_=pa,
                            kind="TD" if (dh or da) >= 6 else "FG" if (dh or da) == 3 else "Safety" if (dh or da) == 2 else ""))
    return out


# ---------------------------------------------------------------- Deserve to win
def _finals(M, least=20):
    """Finals football actually produces (20 or more since 1999) with how often, as recap.replay_grid uses them."""
    G = M["GAMES"]; g0 = G[G.home_score.notna() & G.game_id.isin(M["ASOF"])]
    f = pd.Series(list(zip(g0[["home_score", "away_score"]].max(axis=1).astype(int), g0[["home_score", "away_score"]].min(axis=1).astype(int)))).value_counts()
    f = f[(f.values >= least) & np.array([a != b for a, b in f.index])]
    return np.array([k[0] for k in f.index]), np.array([k[1] for k in f.index]), np.log(f.values)


def possession_draws(g, lk):
    """The possession replay's 20,000 finals (dtw_model.game_dtw, same model, seed and order of draws). Raises unless the
    share of replays won is the posted number, so the squares always add up to the headline."""
    if "dtwm" not in _C: _C["dtwm"] = pickle.load(open(NFL / "data/house_dtw.pkl", "rb"))
    m = _C["dtwm"]; s = dtw_model.last_snaps(g); pr = dtw_model.drive_probs(s, m); n = 20000
    draw = (np.random.default_rng(7).random((n, len(s), 1)) > pr.cumsum(1)[None]).sum(2)
    O = dtw_model.OUTS; val = O[draw]; off = s.posteam.values == g.home_team.iloc[0]
    side = lambda v, ax: (np.where(off, np.clip(v, 0, None), -np.clip(v, None, 0)).sum(ax), np.where(~off, np.clip(v, 0, None), -np.clip(v, None, 0)).sum(ax))
    h, a = side(val, 1); act = O[dtw_model.label(s)]; ah, aa = side(act, 0)
    oh, oa = float(g.home_score.iloc[0] - ah), float(g.away_score.iloc[0] - aa)
    h, a = h + oh, a + oa
    p = float((h > a).mean() + .5 * (h == a).mean())
    if abs(p - lk["home"]) > 6e-4: raise ValueError(f"possession replay gives {p:.4f}, posted {lk['home']:.4f}")
    tie = np.where(h == a)[0]                      # a level replay is a coin flip: every other one goes to the home team
    hw = h > a; hw[tie[::2]] = True
    per = {int(d): dict(xp=r(pr[i, :2] @ O[:2], 2), td=r(pr[i, 0]), fg=r(pr[i, 1]), got=r(act[i], 0)) for i, d in enumerate(s.fixed_drive)}
    return h, a, hw, per, dict(home=r(oh, 0), away=r(oa, 0), ties=r((h == a).mean()))


def deserve(M, lk, pf, era, warn):
    H, A, NICK, RP, g = M["HOME"], M["AWAY"], M["NICK"], M["RP"], M["g"]
    HS, AS, WIN, LOSE = M["HS"], M["AS"], M["WIN"], M["LOSE"]
    out = dict(era=era)
    if era == "poss":
        h, a, hw, per, oth = possession_draws(g, lk); p = lk["home"]; mh, ma = float(h.mean()), float(a.mean())
        out.update(per=per, other=oth, xpts=lk["xpts"], n_poss=lk["n_poss"])
    else:
        h, a = RP["h"], RP["a"]; hw = h - a > 0; p = RP["p"]
        if lk and abs(lk["home"] - p) > 6e-4: warn.append(f"Deserve to win now {p:.4f}, posted {lk['home']:.4f}: the grid adds up to the first")
        mh, ma = (RP["tot"] + RP["m"]) / 2, (RP["tot"] - RP["m"]) / 2
    dw = pf.get("DW")
    dw = float(dw) if dw is not None else ((lk["home"] if lk else p) if WIN == H else 1 - (lk["home"] if lk else p))
    tm = WIN if dw >= .5 else LOSE
    out.update(team=tm, pct=f"{max(dw, 1 - dw) * 100:.0f}%", win=r(dw, 5))
    if era == "poss":
        # possessions already add up to football scores, so nothing is rounded: a level replay (a coin flip) ends on a field
        # goal, and the two totals football cannot reach, 1 and 4, take the point off
        real = lambda v: np.where(np.isin(v, (1, 4)), v - 1, np.maximum(v, 0)).astype(int)
        h_, a_ = real(h), real(a); lvl = h_ == a_
        h_, a_ = h_ + 3 * (lvl & hw), a_ + 3 * (lvl & ~hw); hi, lo, lw = _finals(M, 3)
    else:   # each replay rounded to a final football produces, exactly as recap.replay_grid does it
        hi, lo, lw = _finals(M); rh, ra = np.maximum(h, 0), np.maximum(a, 0)
        up, dn = np.where(hw, rh, ra), np.where(hw, ra, rh)
        gum = np.random.default_rng(11).gumbel(size=(len(rh), len(hi)))
        ix = (lw[None] - ((up[:, None] - hi) ** 2 + (dn[:, None] - lo) ** 2) / (2 * 2.5 ** 2) + gum).argmax(1)
        h_, a_ = np.where(hw, hi[ix], lo[ix]), np.where(hw, lo[ix], hi[ix])
    m_, t_ = h_ - a_, h_ + a_
    rows = [(A, "8+", -99, -8), (A, "4-7", -7, -4), (A, "1-3", -3, -1), (H, "1-3", 1, 3), (H, "4-7", 4, 7), (H, "8+", 8, 99)]
    cols = [("≤20", -9, 20), ("21-30", 21, 30), ("31-40", 31, 40), ("41-50", 41, 50), ("51+", 51, 999)]
    n = len(h_); fav = p >= .5
    fu, fd = (max(mh, 0), max(ma, 0)) if fav else (max(ma, 0), max(mh, 0))
    k = int(np.argmin((fu - hi) ** 2 + (fd - lo) ** 2 - .8 * lw)); mf = (int(hi[k]), int(lo[k])) if fav else (int(lo[k]), int(hi[k]))
    cell = lambda hh, aa: [next(i for i, x in enumerate(rows) if x[2] <= hh - aa <= x[3]), next(j for j, c in enumerate(cols) if c[1] <= hh + aa <= c[2])]
    fin = pd.Series(list(zip(h_.tolist(), a_.tolist()))).value_counts()
    fc = [(k_, cell(*k_), int(c)) for k_, c in fin.items()]
    grid = []
    for i, (t, lab, _, _) in enumerate(rows):
        cs = []
        for j in range(len(cols)):
            mine = [(k_, c) for k_, ij, c in fc if ij == [i, j]]
            cs.append(dict(p=f"{100 * sum(c for _, c in mine) / n:.1f}", top=[[k_[0], k_[1], r(100 * c / n, 1)] for k_, c in mine[:4]], n=len(mine)))
        grid.append(dict(team=t, lab=f"{NICK[t]} by {lab}", cells=cs))
    mg = pd.Series(m_).value_counts().sort_index()
    out.update(cols=[c[0] for c in cols], grid=grid, shade=cell(*mf), box=cell(HS, AS), mf=dict(home=mf[0], away=mf[1]),
               top=[[k_[0], k_[1], r(100 * c / n, 1)] for k_, _, c in fc[:12]], marg=[[int(k_), r(100 * c / n, 2)] for k_, c in mg.items()],
               avg=dict(home=r(mh, 1), away=r(ma, 1)), closer=r(100 * (np.abs(m_) <= 8).mean(), 1), draws=n)
    out["real"] = r(100 * next((c for k_, _, c in fc if k_ == (HS, AS)), 0) / n, 1)
    if era == "play":   # from the real margin to the grade, one step at a time (home minus away)
        q = PR.values(g); sg_ = np.where(q.posteam == H, 1, -1); f = PR.is_fumble(q)
        lk_f, lk_k = float((q.luck * sg_)[f].sum()), float((q.luck * sg_)[~f].sum())
        out["steps"] = dict(real=HS - AS, tries=r(RP["m"] - lk_f - lk_k - (HS - AS), 2), fumbles=r(lk_f, 2), kicks=r(lk_k, 2), grade=r(RP["m"], 2))
        out["n"] = {t: int((q.posteam == t).sum()) for t in (H, A)}; out["sd"] = r(RP["sd"], 1)
    return out


# ---------------------------------------------------------------- drives
def drives(M, per):
    """recap.drive_line's rows, with the start, the snaps and the clock added. Yards are the pass and run yards it prints."""
    g, dr, RM = M["g"], M["dr"], M["RM"]
    d = dr[dr.res.notna()]
    yd = g[g.fixed_drive.notna() & g.play_type.isin(["pass", "run"]) & (g.posteam == g.groupby("fixed_drive").posteam.transform("first"))].groupby("fixed_drive").yards_gained.sum()
    sc = g[g.total_home_score.notna()].groupby("fixed_drive")[["total_home_score", "total_away_score"]].max()
    qf = g[g.fixed_drive.notna()].groupby("fixed_drive").qtr.min()
    words = {"Touchdown": "Touchdown", "Field goal": "Field goal", "Punt": "Punt", "Turnover on downs": "Stopped on 4th down", "Missed field goal": "Missed field goal",
             "Safety": "Safety", "End of half": "End of the half", "Opp touchdown": "Turnover, touchdown the other way", "Turnover": "Turnover"}
    snaps = g[g.down.notna() & g.posteam.notna() & g.play_type.isin(["pass", "run", "punt", "field_goal", "qb_kneel", "qb_spike"])]
    out, ph, pa = [], 0, 0
    for x in d.itertuples():
        lab, code, _ = RM.get(x.res, ("?", "?", 0)); lab = {"Punt": "PUNT", "Downs": "4TH", "Miss FG": "MISS", "Half": "END", "Safety": "SAFETY"}.get(lab, lab)
        if lab == "TO": lab = "INT" if x.to_int == 1 else "FUM" if x.to_fum == 1 else "TO"
        fd = x.fixed_drive; s = snaps[snaps.fixed_drive == fd]; first = g[(g.fixed_drive == fd) & g.down.notna() & (g.posteam == x.team)].iloc[0]
        t0 = clock_t(first.qtr, first.game_seconds_remaining)
        o = dict(d=int(fd), team=x.team, lab=lab, code=code, res="Interception" if lab == "INT" else "Fumble lost" if lab == "FUM" else words.get(x.res, str(x.res)), yds=int(yd.get(fd, 0)), q=int(qf.get(fd, 1)),
                 t0=r(t0, 0), clock=str(first.time), start=None if pd.isna(first.yardline_100) else int(first.yardline_100), n=int(s.play_type.isin(["pass", "run", "qb_kneel", "qb_spike"]).sum()),
                 nums=[], score=None, **({"xp": per[int(fd)]} if int(fd) in per else {}))
        if fd in sc.index:
            h_, a_ = sc.loc[fd]
            if (h_, a_) != (ph, pa): o["score"] = [int(a_), int(h_)]; ph, pa = h_, a_
        out.append(o)
    end = 3600 + (600 if M["OT"] else 0)
    for i, o in enumerate(out): o["t1"] = out[i + 1]["t0"] if i + 1 < len(out) else end
    return out


# ---------------------------------------------------------------- how rare
RCOL = {"UPSET": ("winner_pre", True), "VS. THE SPREAD": ("off_line", False), "COMEBACK": ("winner_low_ingame", True), "BACK-AND-FORTH": ("flips", False),
        "BLOWOUT": ("margin", False), "SHOOTOUT": ("total", False), "DEFENSIVE SLOG": ("total", True)}


def rarity(M):
    GT, out = M["GT"], []
    NK = lambda t: M["TEAMS"].nickname.get(t, t)
    for lab, share, vals, v, low, sent in M["cands"]:
        col, low_ = RCOL[lab]
        big = f"Top {max(1, round(share * 100))}%" if share < .5 else "Typical"
        now = GT[GT.season == GT.season.max()].rename(columns={"as": "pts_a"})
        more = lambda df: int(((df[col] < v - 1e-12) if low_ else (df[col] > v + 1e-12)).sum()) + 1
        t5 = now.sort_values([col, "game_id"], ascending=[low_, True]).head(5)
        out.append(dict(label=lab, big=big, hot=bool(share <= .1), text=sent, col=col, rank=more(GT), n=len(GT), rank_now=more(now), n_now=len(now),
                        top=[dict(id=x.game_id, wk=int(x.game_id.split("_")[1]), a=NK(x.away), h=NK(x.home), as_=int(x.pts_a), hs=int(x.hs),
                                  v=r(getattr(x, col), 4)) for x in t5.itertuples()]))
    return out


# ---------------------------------------------------------------- players and the play-by-play credit behind them
def credit_rows(M, ix, order):
    """credit.py's shares one play at a time: [play, player, EPA, win chance added, unit]. They add up to recap.py's PLY."""
    gp, g = M["gp"], M["g"]
    c = CR.credit(gp.assign(game_id=gp.play_id), M["M"])
    rows = [[ix[int(x.game_id)], order[x.pid], r(x.epa), r(x.wpa, 4), x.side] for x in c.itertuples() if int(x.game_id) in ix]
    st = CR.st_plays(g, M["M"], M["WPM"]["ko_ep"]); mean = M["ST_MEANS"]
    rows += [[ix[int(x.play_id)], order[x.pid], r(x.epa - mean.get(x.role, 0)), r(x.wpa, 4), "S"] for x in st.itertuples() if int(x.play_id) in ix]
    tot = pd.concat([c[["pid", "epa"]], st.assign(epa=st.epa - st.role.map(mean).fillna(0))[["pid", "epa"]]]).groupby("pid").epa.sum()
    gap = (tot.reindex(M["PLY"].index).fillna(0) - M["PLY"].epa).abs().max()
    if gap > 1e-6: raise ValueError(f"play credit does not add up to the player totals (off by {gap:.3f})")
    return sorted(rows)


def _trend(l4, sea, sd, low=False):
    d = (l4 - sea) * (-1 if low else 1)
    return "flat" if not sd or abs(d) < .15 * sd else "up" if d > 0 else "down"


def _dates(M):
    if "gd" not in _C: _C["gd"] = M["GAMES"].set_index("game_id").gameday
    return _C["gd"]


def _last4(x, M):
    return x.assign(gd=x.game_id.map(_dates(M))).sort_values("gd")


def players(M, pids):
    """Each player's game, and his season through it: EPA a game with his rank at the position, last four games."""
    PLY, pts, LG = M["PLY"], M["pts"], _league(); LG = LG[LG.game_id.isin(M["ASOF"]) & (LG.grp != "OTHER")]
    tot = LG.groupby(["grp", "pid"]).epa.sum(); rk = tot.groupby(level=0).rank(ascending=False, method="min"); nn = tot.groupby(level=0).size()
    mine = {k: _last4(v, M) for k, v in LG[LG.pid.isin(pids)].groupby("pid")}
    out = []
    for pid in pids:
        p = PLY.loc[pid]; o = dict(name=p["name"], team=p.team, pos=M["posn"](p), side=p.side, epa=r(p.epa, 2), wpa=r(p.wpa, 4), n=int(p.n), epa_c=r(p.epa_c, 2), imp=r(p.imp, 2),
                                   st=[r(p.st_epa, 2), r(p.st_wpa, 4)] if abs(p.st_epa) + abs(p.st_wpa) > 1e-9 else None)
        try: o["line"] = M["pline"](pid)
        except Exception: o["line"] = ""
        if pid in pts.index and pts.loc[pid, "grp"] != "OTHER": o.update(grp=pts.loc[pid, "grp"], pct=r(pts.loc[pid, "pct"], 0), wpct=r(pts.loc[pid, "wpct"], 0))
        x = mine.get(pid)
        if x is not None and len(x):
            gk = x.grp.mode().iloc[0]; v = x.epa.values
            o["sea"] = dict(g=len(x), epa=r(v.sum(), 1), per=r(v.mean(), 2), rank=int(rk.get((gk, pid), 0)) or None, of=int(nn[gk]), grp=gk, l4=r(v[-4:].mean(), 2),
                            tr=_trend(v[-4:].mean(), v.mean(), v.std(ddof=1) if len(v) > 2 else 0), last=[r(q, 2) for q in v[-10:]])
        out.append(o)
    return out


# ---------------------------------------------------------------- the matchups
def _groups(M):
    """Who is in each row, by the same rules recap.py builds the row with."""
    grp, T = M["grp"], M["TEAMS2"]; out = {"QB": {}, "RB": {}, "WR1": {}, "WR2": {}, "TE": {}}
    for t in T:
        out["QB"][t] = [M["qb"][t].name]
        rb = grp(t, "RB").assign(u=lambda x: x.car + x.tgt).sort_values("u", ascending=False)
        out["RB"][t] = list(rb.index[:2]) if len(rb) >= 2 and rb.u.iloc[1] >= 6 else list(rb.index[:1])
        w = M["wrs"][t]; out["WR1"][t] = list(w.index[:1]); out["WR2"][t] = list(w.index[1:2])
        te = grp(t, "TE").sort_values("tgt", ascending=False)
        out["TE"][t] = list(te.index[:3]) if len(te) >= 2 and te.tgt.iloc[1] >= 2 else list(te.index[:1])
    return out


def _season_unit(M, pos, t, ids):
    """Season EPA a play, success rate, league rank and last four games for the unit in a matchup row. QB and WR rows follow
    the player (rank among regulars at the position); RB and TE rows follow the team's whole position group (rank of 32)."""
    LG, SR = _league(), _success(M["P"])
    grp = pos[:2]; L = LG[LG.game_id.isin(M["ASOF"]) & (LG.grp == grp) & (LG.side == "O")].merge(SR, on=["game_id", "pid"], how="left")
    team = pos in ("RB", "TE"); key = "team" if team else "pid"; me = t if team else ids[0]
    a = L.groupby(key)[["epa", "n", "ok", "m"]].sum()
    if me not in a.index: return None
    if team: q = a
    else:
        tg = {k: sum(1 for x in v) for k, v in _team_games(M).items()}
        mint = L.groupby("pid").team.last().map(tg) * (14 if grp == "QB" else 3); q = a[a.n >= mint.reindex(a.index)]
    e = q.epa / q.n; s = q.ok / q.m; rank = lambda z: int(z.rank(ascending=False, method="min")[me]) if me in z.index else None
    x = _last4(L[L[key] == me].groupby("game_id", as_index=False)[["epa", "n", "ok", "m"]].sum(), M); v = (x.epa / x.n); l4 = x.tail(4)
    ev, sv = a.epa[me] / a.n[me], a.ok[me] / a.m[me]; e4, s4 = l4.epa.sum() / l4.n.sum(), l4.ok.sum() / l4.m.sum()
    return dict(what="team" if team else "player", of=len(q), g=len(x), n=int(a.n[me]), epa=r(ev), epa_rk=rank(e), epa_l4=r(e4), epa_tr=_trend(e4, ev, v.std() if len(v) > 2 else 0),
                sr=r(sv), sr_rk=rank(s), sr_l4=r(s4), sr_tr=_trend(s4, sv, (x.ok / x.m).std() if len(x) > 2 else 0), last=[r(q_, 3) for q_ in v.values[-10:]])


def _team_games(M):
    if ("tg", M["GID"]) not in _C:
        G = M["GAMES"]; g = G[(G.season == 2026) & G.home_score.notna() & G.game_id.isin(M["ASOF"])]
        _C["tg", M["GID"]] = {t: list(g.game_id[(g.home_team == t) | (g.away_team == t)]) for t in set(g.home_team) | set(g.away_team)}
    return _C["tg", M["GID"]]


GLYPH = {"▲": "up", "▼": "down", "▬": "flat"}


def _unit_ctx(M, ph, t):
    """Season rank, last four games and last ten for a whole unit (recap.season_ctx and recap.last4)."""
    rk, _ = M["season_ctx"](ph, t); l4, (ar, _) = M["last4"](ph, t); tg, low = M["SEAS"][ph]
    x = _last4(tg[tg.team == t], M).v.values
    if ph == "SPECIAL TEAMS": sea = float(x.mean())
    else: sea = float(M["_Ps"].groupby("posteam" if ph == "OFFENSE" else "defteam").epa_h.mean()[t])
    return dict(v=r(sea), rank=rk, l4=r(l4), tr=GLYPH.get(ar, "flat"), last=[r(q, 3) for q in x[-10:]])


def _def_success(M, t):
    k = ("dsr", M["GID"])
    if k not in _C:
        P = M["P"][M["P"].game_id.isin(M["ASOF"])]
        a = P.groupby("defteam").succ.mean(); _C[k] = (P.groupby(["defteam", "game_id"]).succ.agg(["sum", "size"]), a, a.rank(method="min"))
    by, a, rk = _C[k]; x = _last4(by.loc[t].reset_index(), M).tail(4)
    l4 = x["sum"].sum() / x["size"].sum(); sd = (by.loc[t]["sum"] / by.loc[t]["size"]).std()
    return dict(sr=r(a[t]), sr_rk=int(rk[t]), sr_l4=r(l4), sr_tr=_trend(l4, a[t], sd, True))


def matchups(M, era, fix_name, order, warn):
    T, H, A, WIN, LOSE, sg, gp = M["TEAMS2"], M["HOME"], M["AWAY"], M["WIN"], M["LOSE"], M["sg"], M["gp"]
    rows = [(p, {t: list(v) for t, v in d.items()}) for p, d in M["rows"]]
    if era == "poss":   # posted with plain EPA allowed and kick EPA (recap.py before Dec 22)
        for p, d in rows:
            for t in T:
                if p == "DEF": d[t][2] = -float(gp[gp.defteam == t].epa_h.sum())
                if p == "ST": d[t][2] = float(M["PST"][M["PST"].team == t].epa.sum())
    # names and stat lines as the graphic prints them, shortened by its own rules
    cell = re.compile(r"<b[^>]*>(.*?)</b><em>(.*?)</em>")
    shown = [cell.findall(x) for x in M["PB"][1:]]
    G, out = _groups(M), []
    for i, (p, d) in enumerate(rows):
        diff = d[WIN][2] - d[LOSE][2]; w = WIN if diff > 0 else LOSE
        o = dict(pos=p, star=i == M["star_i"], edge=f"{abs(diff):.1f}", team=w)
        for k, t in enumerate((WIN, LOSE)):
            nm, ln = shown[i][k] if len(shown[i]) == 2 else (d[t][0], d[t][1])
            u = dict(name=fix_name(nm, t), line=ln, epa=sg(d[t][2]))
            if p in G:
                ids = G[p][t]; mine = M["offp"].loc[ids, "epa"].sum() if ids else 0
                if abs(mine - d[t][2]) > 1e-6: warn.append(f"{p} {t}: group does not match the row"); ids = []
                u["pids"] = [order[x] for x in ids]
                if ids:
                    try: u["sea"] = _season_unit(M, p, t, ids)
                    except Exception as e: warn.append(f"{p} {t} season: {e!r}")
            elif p == "DEF":
                x = gp[gp.defteam == t]; u["game"] = dict(n=len(x), epa=r(x.epa_h.mean()), sr=r(x.succ.mean())); u["sea"] = {**_unit_ctx(M, "DEFENSE", t), **_def_success(M, t)}
            else: u["sea"] = _unit_ctx(M, "SPECIAL TEAMS", t)
            o[t] = u
        out.append(o)
    return out


# ---------------------------------------------------------------- who won it, the verdict
def who(M, pf, era, order, posted):
    """Player of the Game and the three biggest win-chance movers a team. The graphic gives a player half of each play; games
    posted through Week 15 printed the whole play, and keep it."""
    PLY, sg, T = M["PLY"], M["sg"], M["TEAMS2"]; share = 1 if posted and era == "poss" else .5
    pid = M["potg_id"]; wpa = float(M["potg"].wpa); epa = float(M["potg"].epa); f = pf.get("potg")
    if f:
        m = PLY.index[(PLY["name"] == f[0]) & (PLY.team == f[1])]
        if len(m): pid, wpa, epa = m[0], float(f[2]), float(f[3])
    p = PLY.loc[pid]
    stat = M["potg_stat"] if pid == M["potg_id"] else M["pline"](pid)
    pg = dict(p=order[pid], name=p["name"], team=p.team, pos=p.pos, line=stat, pct=sg(wpa * 100 * share, 0) + "%", epa=sg(epa))
    teams = {}
    for t in T:
        x = PLY[(PLY.team == t) & (PLY.index != pid)].sort_values("wpa", key=abs, ascending=False).head(3).sort_values("wpa", ascending=False)
        teams[t] = [dict(p=order[i], name=q["name"], pos=M["posn"](q), line=M["pline"](i), pct=sg(q.wpa * 100 * share, 0) + "%") for i, q in x.iterrows()]
    bl = pf.get("best_in_loss") or ([M["best_loss"]["name"], M["best_loss"].team, float(M["best_loss"].wpa), float(M["best_loss"].epa)] if M["best_loss"] is not None else None)
    return dict(share=share, potg=pg, teams=teams, best_loss=dict(name=bl[0], team=bl[1], pct=sg(bl[2] * 100 * share, 0) + "%", epa=sg(bl[3])) if bl else None)


def verdict(M, pf, era):
    H, A, WIN, NICK, OPP, z0 = M["HOME"], M["AWAY"], M["WIN"], M["NICK"], M["OPP"], M["z0"]
    ctx = {(ph, t): _unit_ctx(M, ph, t) for ph in ("OFFENSE", "DEFENSE", "SPECIAL TEAMS") for t in (A, H)}
    row = lambda ph, t, lab: dict(team=t, lab=f"{NICK[t]} {lab}", ph=ph)
    U = M["RP"]["u"]; units = []
    for t in (A, H):
        v = (z0(U[t, "ball"], 1), f"points for the {NICK[t]}") if era == "play" else (z0(M["offe"][t], 2), f"points a play for the {NICK[t]}")
        units.append(dict(title=f"{NICK[t]} with the ball", team=t, v=v[0], unit=v[1], rows=[row("OFFENSE", t, "offense"), row("DEFENSE", OPP[t], "defense")]))
    d = M["RP"]["st"] if era == "play" else M["ste"][H] - M["ste"][A]; b = H if d >= 0 else A
    units.append(dict(title="Special teams", team=b, v=z0(abs(d), 1), unit=f"points for the {NICK[b]}", rows=[row("SPECIAL TEAMS", t, "special teams") for t in M["TEAMS2"]]))
    return dict(line=pf.get("verdict") or M["auto_head"], units=units, ctx={f"{ph}|{t}": c for (ph, t), c in ctx.items()})


def fixcap(M, text):
    for k in ("big", "flashy", "sw"):
        if M.get(k) is not None and hasattr(M[k], "posteam"): text = fumbler(M[k], text)
    return text


def turning(M, pf, plays, ix, resort):
    """The numbered plays: the graphic's words, with the win chance before and after as it prints them."""
    WIN, rows = M["WIN"], []
    PF = pf.get("turning") if pf.get("swing_ids") == M["SWING_IDS"] or not pf else None
    kp = list(M["kp"].itertuples())
    for n, x in enumerate(kp):
        w, wa = float(x.w), float(x.wa)
        if PF and len(PF) == len(kp):   # the file keeps three decimals of the first number; use them only when ours moved
            if abs(PF[n][2] - w) > 6e-4: w = float(PF[n][2])
            wa = float(PF[n][3])
        after = min(max(w + wa, 0), 1)
        txt = strip(re.search(r'<span class="kq">.*?</span>(.*?)</span><span class="kc">', M["rows_"][n]).group(1))
        txt = fumbler(x, txt)
        rows.append(dict(i=ix.get(int(x.play_id)), q=M["qlab"](x), text=txt, a=f"{w * 100:.0f}%", b=f"{after * 100:.0f}%", team=WIN if wa >= 0 else M["LOSE"]))
    if resort: rows.sort(key=lambda z: z["i"] if z["i"] is not None else 0)
    return dict(title=pf.get("tp_title") or M["tp_title"], rows=rows, cap=fixcap(M, strip(pf.get("tp_cap") or M["tp_cap"])))


def callouts(M, pf, lk, DW):
    """The four callouts. A posted game keeps its own; otherwise Deserve to win is restated with the number on the page."""
    H = [list(h) for h in (pf.get("hero_auto") or M["hero"])[:4]]
    for h in H:
        h[0] = str(h[0]).replace("–", "-"); h[1] = str(h[1]).replace("DESERVE-TO-WIN", "DESERVE TO WIN").replace("RBs EDGE", "RB EDGE")
        if not pf and h[1] == "DESERVE TO WIN": h[0] = f"{DW * 100:.0f}%"
        h[2] = fixcap(M, re.sub(r"(\d)–(\d)", r"\1-\2", strip(h[2])))
    return H


def extras(M, lk, pf, fix_name=lambda n, t: n, posted=False):
    """Everything the page draws. pf is {} for a game posted before the facts were kept (Week 13)."""
    warn = []; pf = pf or {}; old = WEEK13.get(M["GID"])
    if old and not pf: pf = dict(potg=old["potg"], verdict=old["verdict"], hero_auto=old["hero"])
    era = "poss" if lk and "edge_home" not in lk else "play"
    plays, ix = play_rows(M)
    pids = list(M["PLY"].sort_values("imp", ascending=False).index); order = {p: i for i, p in enumerate(pids)}
    D = deserve(M, lk, pf, era, warn)
    dr = drives(M, D.pop("per", {}))
    OT = bool(M["OT"]); T = turning(M, pf, plays, ix, OT and not posted)
    for d in dr: d["nums"] = [n for n, k in enumerate(T["rows"], 1) if k["i"] is not None and plays[k["i"]]["dr"] == d["d"]]   # after the re-sort, so circles and list agree
    out = dict(era=era, posted=bool(posted), kicker=strip(M["kicker"]), deck=strip(pf.get("deck") or M["deck"]), sgm_yes=bool(M["nscore"] <= 1), ot=OT,
               callouts=callouts(M, pf, lk, D["win"]), plays=plays, scores=scoring(M, plays), turning=T, dtw=D, drives=dr, rare=rarity(M), n_gt=len(M["GT"]),
               match=matchups(M, era, fix_name, order, warn), who=who(M, pf, era, order, posted), verdict=verdict(M, pf, era),
               players=players(M, pids), credit=credit_rows(M, ix, order),
               pre=f"{float(pf.get('pre_w', M['pre_w'])) * 100:.0f}%", low=f"{float(pf.get('min_w', M['min_w'])) * 100:.0f}%", start=r(M["START"], 4))
    if old: out["old"] = dict(team=old["dw"][0], pct=f'{old["dw"][1]}%')   # posted on earlier models: the page says so
    if warn: print(M["GID"], "page notes:", *warn, sep="\n  ")
    out["notes"] = warn
    return out
