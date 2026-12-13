"""Who plays tonight, and what each skater is worth: the availability layer of the NHL pregame model (v3).

Review and results: docs/whitepapers/review/nhl-injuries.md (script nhl/review/injuries_review.py).

Three pieces, each usable on its own:

1. Skater value with ice time (kind "toi").  The NHL public data has no shift charts, so a skater's defensive value
   can't be measured from who was on the ice for each shot. What the box score does carry is ice time, and coaches hand
   out minutes on their read of the whole player, defense included. value = beta_pos x the skater's ice time per game
   entering the game (this season plus last season at half weight, shrunk toward a replacement level with 10 games of
   prior). beta_pos (forwards, defensemen) is fit on EARLIER seasons only: the within-team-season regression of a
   team's 5v5 xG differential per game on the summed ice-time rates of the 18 skaters who dressed (team-season means
   removed, so only lineup changes identify it). Units: 5v5 xG differential per game. Kind "v3" is the Dec 11 value
   (individual xG + 0.5 x assists per game, offense only); kind "blend" averages the two after scaling each to xG
   differential the same way.

2. Tonight's lineup (project_lineup).  Last game's 18 skaters, minus players reported out, plus players reported
   back, then refilled to last game's forward/defense count from the team's most frequent dressers of the last 10
   games who are not out (a replacement-level call-up when nobody is left). The same function serves production (the
   ESPN injury report, nhl/game/news.py) and the backtest (sim_news: what a report would have said, below).

3. The lineup reference (ref "last10" or "season").  v3 compares tonight's lineup with the team's last-10 regulars.
   The team's xG rating, though, is built from the whole season, including games a star missed. ref "season" compares
   tonight's lineup with the average lineup behind the rating instead (each season game's dressed skaters at their
   current values, plus the usual lineup for the prior's share), so a player who missed half the season is counted
   once, not twice.

Nothing here changes a posted number unless pregame_v3.P selects it (pregame_v3.P["lu_kind"], ["lu_ref"]) or slate()
is given news; the defaults reproduce v3 as posted on Dec 12.
"""
import numpy as np, pandas as pd

REP_TOI = 0.85     # replacement ice time = 0.85 x the position's mean per game in earlier seasons


# ---------- 1. skater values ----------
def toi_rates(sk, p):
    """Adds r_toi (ice time per game, minutes, entering the game) and r_toi_post (after it) to the skater-game table
    from pregame_v3.player_values (sorted by player and time). Same shrinkage as v3's offense value."""
    sk["toi"] = sk.toi_sec / 60.0
    sm = sk.groupby(["season", "isd"]).toi.agg(["sum", "size"])
    seasons = sorted(sk.season.unique())
    rep_s = {}
    for i, s_ in enumerate(seasons):
        prev = sm.loc[[x for x in seasons[:i]] or [s_]].groupby(level="isd").sum()
        for isd in (0, 1):
            rep_s[(s_, isd)] = p.get("pv_rep_toi", REP_TOI) * prev.loc[isd, "sum"] / prev.loc[isd, "size"]
    g = sk.groupby(["player_id", "season"])
    c = g.toi.cumsum() - sk.toi
    tot = g.toi.agg(["sum", "size"])
    lv, lg = tot["sum"].to_dict(), tot["size"].to_dict()
    pk = list(zip(sk.player_id, sk.season - 10001))
    l_v = np.array([lv.get(k, 0.0) for k in pk]); l_g = np.array([lg.get(k, 0) for k in pk])
    mu = np.array([rep_s[(s_, i_)] for s_, i_ in zip(sk.season, sk.isd)])
    w, K = p["pv_w"], p["pv_k"]
    sk["r_toi"] = (c + w * l_v + K * mu) / (sk.c_gp + w * l_g + K)
    sk["r_toi_post"] = (c + sk.toi + w * l_v + K * mu) / (sk.c_gp + 1 + w * l_g + K)
    sk.attrs["rep_toi"] = {isd: rep_s[(seasons[-1], isd)] for isd in (0, 1)}
    return sk


def lineup_betas(sk, L):
    """{season: (beta_F, beta_D, beta_off)}: 5v5 xG differential per game per minute of forward / defense ice-time
    rate, and per unit of v3 offense value, each fit on the seasons BEFORE that season (within team-season, no
    intercept). The first season in the data has no earlier season and borrows its own fit (it is never scored)."""
    dz = sk[["gid", "team_id", "season", "isd", "r_toi", "v"]].copy()
    dz["tF"] = dz.r_toi * (1 - dz.isd); dz["tD"] = dz.r_toi * dz.isd
    T = dz.groupby(["gid", "team_id"]).agg(season=("season", "first"), tF=("tF", "sum"), tD=("tD", "sum"),
                                            off=("v", "sum"), n=("v", "size")).reset_index()
    y = L.assign(y=L.x5 - L.x5_a).set_index(["gid", "team"]).y
    ok = L.set_index(["gid", "team"]).done
    T["y"] = y.reindex(list(zip(T.gid, T.team_id))).values
    T = T[(T.n == 18) & ok.reindex(list(zip(T.gid, T.team_id))).fillna(False).values.astype(bool)]
    for c in ("y", "tF", "tD", "off"):
        T[c] = T[c] - T.groupby(["season", "team_id"])[c].transform("mean")
    out = {}
    seasons = sorted(set(sk.season))
    for s in seasons:
        tr = T[T.season < s] if (T.season < s).any() else T[T.season == s]
        X = tr[["tF", "tD"]].values
        bF, bD = np.linalg.lstsq(X, tr.y.values, rcond=None)[0]
        bo = float((tr.off * tr.y).sum() / (tr.off ** 2).sum())
        out[s] = (max(float(bF), 0.0), max(float(bD), 0.0), max(bo, 0.0))
    return out


def values(sk, p, betas):
    """Adds val (entering the game) and val_post (after it) for the value kind p['lu_kind'] ('v3', 'toi', 'blend')."""
    kind = p.get("lu_kind", "v3")
    if kind == "v3":
        sk["val_in"], sk["val_post"] = sk.v, sk.v_post
        return sk
    b = np.array([betas[s] for s in sk.season])
    bt = np.where(sk.isd == 1, b[:, 1], b[:, 0])
    t_in, t_post = bt * sk.r_toi, bt * sk.r_toi_post
    if kind == "toi":
        sk["val_in"], sk["val_post"] = t_in, t_post
    elif kind == "blend":
        sk["val_in"] = 0.5 * t_in + 0.5 * b[:, 2] * sk.v
        sk["val_post"] = 0.5 * t_post + 0.5 * b[:, 2] * sk.v_post
    else:
        raise ValueError(f"availability: unknown value kind {kind!r}")
    return sk


def replacement(sk, p, betas):
    """Value of a skater with no NHL history (a call-up), by position (0 forward, 1 defense), latest season."""
    kind = p.get("lu_kind", "v3")
    s = max(betas)
    bF, bD, bo = betas[s]
    off = sk.attrs["rep"]
    if kind == "v3": return dict(off)
    tr = sk.attrs["rep_toi"]
    toi = {0: bF * tr[0], 1: bD * tr[1]}
    return toi if kind == "toi" else {i: 0.5 * toi[i] + 0.5 * bo * off[i] for i in (0, 1)}


# ---------- 2. tonight's lineup ----------
def project_lineup(last, recent, out=(), back=(), pos=None, fill="freq"):
    """Tonight's 18 skaters. last: last game's dressed skaters; recent: the team's last (up to) 10 lineups, oldest
    first; out: players reported out; back: players reported back. pos {player: 1 for defense, 0 forward}.
    fill "freq": holes go to the most frequent recent dressers who are not out; "rep": holes are valued at
    replacement level (a healthy scratch or call-up), never a regular who may himself be a day-to-day scratch.
    Returns (ids, n_replacement): ids may be shorter than last when nobody is left to dress (call-ups, valued at
    replacement level, n_replacement of them)."""
    pos = pos or {}
    out, back = set(out), [b for b in back if b not in set(out)]
    cnt, seen = {}, {}
    for i, lu in enumerate(recent):
        for pl in lu:
            cnt[pl] = cnt.get(pl, 0) + 1; seen[pl] = i
    want = {0: sum(1 for pl in last if pos.get(pl, 0) == 0), 1: sum(1 for pl in last if pos.get(pl, 0) == 1)}
    keep = [pl for pl in last if pl not in out]
    for pl in back:
        if pl not in keep: keep.append(pl)
    order = lambda pl: (cnt.get(pl, 0), seen.get(pl, -1))     # most frequent, then most recent
    reps = 0
    for grp in (0, 1):
        mine = [pl for pl in keep if pos.get(pl, 0) == grp]
        while len(mine) > want[grp]:                          # a player came back: the least used regular sits
            drop = min((pl for pl in mine if pl not in back), key=order, default=None) or min(mine, key=order)
            mine.remove(drop); keep.remove(drop)
        if len(mine) < want[grp] and fill == "rep":         # holes valued at replacement level
            reps += want[grp] - len(mine)
        elif len(mine) < want[grp]:
            pool = sorted((pl for pl in cnt if pos.get(pl, 0) == grp and pl not in out and pl not in keep), key=order, reverse=True)
            add = pool[:want[grp] - len(mine)]
            keep += add
            reps += want[grp] - len(mine) - len(add)
    return keep, reps


def sim_news(LU, SC, G):
    """What an injury report would have said before each past game, for the production-like backtest.
    Returns {(gid, team): (out, back, goalies_out)}:
      out    skaters who dressed for the team earlier this season, are not dressed tonight and are NOT on tonight's
             scratch list (the NHL lists healthy and day-to-day scratches; players on injured reserve are off the
             roster and unlisted): the absences an injury report names.
      back   skaters who missed the team's previous game without being listed as a scratch there (injured), and dress
             tonight: a report shows them activated.
      goalies_out  goalies of the team's last 10 starts who don't dress tonight and are not listed as scratches.
    Healthy scratches and day-to-day decisions made at the morning skate stay unknown, as they would at 11 AM.
    Approximation, stated in the review: a player sent to the minors also counts as 'out' here."""
    dressed = {k: set(d.player_id) for k, d in LU[LU.pos != "G"].groupby(["game_id", "team_id"])}
    gdress = {k: set(d.player_id) for k, d in LU[LU.pos == "G"].groupby(["game_id", "team_id"])}
    st = LU[(LU.pos == "G") & (LU.starter == 1)]
    starter = dict(zip(zip(st.game_id, st.team_id), st.player_id))
    scr = {k: set(d.player_id) for k, d in SC.groupby(["game_id", "team_id"])}
    out = {}
    rows = pd.concat([G[["gid", "season", "t", "h"]].rename(columns={"h": "team"}), G[["gid", "season", "t", "a"]].rename(columns={"a": "team"})])
    for (season, team), d in rows.sort_values("t").groupby(["season", "team"]):
        before, prev, starts = set(), None, []
        for gid in d.gid:
            k = (gid, team)
            if k not in dressed:            # not played yet
                continue
            tonight, sc = dressed[k], scr.get(k, set())
            o = {pl for pl in before if pl not in tonight and pl not in sc}
            b = set()
            if prev is not None:
                pk = (prev, team)
                b = {pl for pl in tonight if pl in before and pl not in dressed[pk] and pl not in scr.get(pk, set())}
            go = {g_ for g_ in set(starts[-10:]) if g_ not in gdress.get(k, set()) and g_ not in sc}
            out[k] = (o, b, go)
            before |= tonight; prev = gid
            if k in starter: starts.append(starter[k])
    return out


def _holes(last, today, pos, n):
    """Positions (0 forward, 1 defense) of the n replacement-level holes in today's projected lineup."""
    if not n: return []
    short = [g_ for g_ in (0, 1) for _ in range(max(0, sum(pos.get(pl, 0) == g_ for pl in last) - sum(pos.get(pl, 0) == g_ for pl in today)))]
    return (short + [0] * n)[:n]


# ---------- 3. lineup inputs ----------
def lineup_inputs(L, sk, p, rep, lineups=None, mode="actual", news=None):
    """Per team-game: lu (tonight's lineup value), lu_ref (the reference it is compared with), miss (regulars out).
    mode: 'actual' (who dressed, for finished games), 'last' (last game's lineup for every game: production through
    Dec 12), 'news' (who dressed is ignored for every game). Any game without a lineup is projected with
    project_lineup when news[(gid, team)] = (out, back, ...) is given, else as the last lineup.
    lineups {(gid, team): [ids]} overrides everything for a game (a confirmed lineup).
    p['lu_ref']: 'last10' (v3: last-10 regulars weighted by how often each dressed, scaled to 18) or 'season'."""
    dressed = {k: list(d.player_id) for k, d in sk.groupby(["gid", "team_id"])}
    vin = dict(zip(zip(sk.gid, sk.player_id), sk.val_in))
    vpost = dict(zip(zip(sk.gid, sk.player_id), sk.val_post))
    pos = dict(zip(sk.player_id, sk.isd))
    ref_kind, m_ref = p.get("lu_ref", "last10"), p.get("lu_ref_m", 5.0)
    lu, lue, miss = {}, {}, {}
    for team, d in L.sort_values("t").groupby("team"):
        hist, latest, season, scnt, ngames = [], {}, None, {}, 0
        for r in d.itertuples():
            if r.season != season:
                hist, season, scnt, ngames = [], r.season, {}, 0
            key = (r.gid, team)
            val = lambda pl: vin.get((r.gid, pl), latest.get(pl, rep[pos.get(pl, 0)]))
            today, nrep = (lineups or {}).get(key), 0
            if today is None and mode == "actual":
                today = dressed.get(key)
            if today is None and hist:
                if news and key in news:              # in 'actual' mode only games not played yet get here
                    o, b = news[key][0], news[key][1]
                    today, nrep = project_lineup(hist[-1], hist[-10:], o, b, pos, p.get("lu_fill", "freq"))
                else:
                    today = hist[-1]
            if today is not None:
                lu[key] = sum(val(pl) for pl in today) + (sum(rep[g_] for g_ in _holes(hist[-1], today, pos, nrep)) if nrep else 0.0)
            if hist:
                last10 = hist[-10:]; k = len(last10)
                cnt = {}
                for h in last10:
                    for pl in h: cnt[pl] = cnt.get(pl, 0) + 1
                wsum = sum(c / k for c in cnt.values())
                exp = sum(c / k * val(pl) for pl, c in cnt.items()) * 18 / max(wsum, 1)
                if ref_kind == "season" and ngames:
                    seas = sum(c * val(pl) for pl, c in scnt.items()) / ngames     # average season lineup, current values
                    exp = (ngames * seas + m_ref * exp) / (ngames + m_ref)
                lue[key] = exp
                if today is not None:
                    tset = set(today)
                    miss[key] = sum(1 for pl, c in cnt.items() if c >= 0.8 * k and pl not in tset)
            if key in dressed and r.done:
                hist.append(dressed[key]); ngames += 1
                for pl in dressed[key]:
                    latest[pl] = vpost[(r.gid, pl)]; scnt[pl] = scnt.get(pl, 0) + 1
    return lu, lue, miss

