"""In-game win probability and WPA review (models.ingame, models.player_wpa).

  python nba/review/ingame_check.py      -> /tmp/nba-review/ingame_check.json

Two seasons: this one (nba/data, pregame margin walk-forward from predict.pregame, the shared rating the recap uses
since Dec 9 2026) and 2025-26 (ESPN play-by-play from fetch_history.py, run through the production ingame() by swapping
the module tables; pregame margin from the parametric copy of the shared rating, walk-forward, prior = half of
2024-25's final rating). The margin from the rating the recap used before Dec 9 (models.power: no prior, no
back-to-back) is kept as column pre_old for ingame_prescale.py. Scored at one state per game minute (the last play before each
minute mark), so long games do not count more. Baseline: a score-and-time logistic model fitted on the other season.
"""
import sys, pathlib, json, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M = C.M


def run_season(season):
    if season == 2027:
        g = C.current_games(); games_tab = M.GAMES; pl = None
    else:
        pl = pd.read_csv(C.HIST / f"plays_{season}.csv.gz", dtype={"game_id": str, "p1": str, "p2": str}, low_memory=False)
        for c in ("p1", "p2"): pl[c] = pl[c].fillna("")
        g = C.hist_games(season)
        games_tab = g[["game_id", "home", "away", "home_score", "away_score"]].copy()
        games_tab = games_tab[games_tab.game_id.isin(set(pl.game_id))]
    pre, pre_old = {}, {}
    g["b2b_h"], g["b2b_a"] = C.b2b_flags(g)
    if season != 2027:
        from hist_ratings import season_end_rating
        prior = {k: 0.5 * v for k, v in season_end_rating(season - 1).items()}
    for d in sorted(g.date.unique()):
        r, hca, pace = C.ridge(g, d)          # models.power before Dec 9 (lam 8, half-life 40, no prior)
        if season != 2027:
            rs, hs, ps = C.ridge(g, d, prior=prior, lam0=C.SS.LAM, fade_gp=C.SS.FADE_GP, lam_floor=C.SS.LAM_FLOOR)
            hs = 0.5 * hs + 0.5 * C.M.HCA_FIXED
            ps = ps if len(g[g.date < d]) else C.M.PACE_LAST_SEASON
        for x in g[g.date == d].itertuples():
            pre_old[x.game_id] = (r[x.home] - r[x.away] + hca) * pace / 100 if len(g[g.date < d]) else 0.0
            if season == 2027:
                pre[x.game_id] = float(C.P.pregame(x.home, x.away, d)["margin"])
            else:
                pre[x.game_id] = ((rs[x.home] - rs[x.away] + hs) * ps / 100
                                  + C.M.B2B * (float(x.b2b_a) - float(x.b2b_h)))
    old = (M._PL, M.GAMES)
    out, wpa_chk = [], []
    try:
        if pl is not None:
            M._PL, M.GAMES = pl, games_tab
        for gid in games_tab.game_id:
            pm = pre.get(str(gid), 0.0)
            p = M.ingame(gid, pm)
            gg = games_tab.set_index("game_id").loc[gid]
            y = int(gg.home_score > gg.away_score)
            q = p[p.type != "Substitution"]
            q = q.assign(el=[M.elapsed(a, b) for a, b in zip(q.period, q.t)], gid=str(gid), y=y, pre=pm, pre_old=pre_old.get(str(gid), 0.0))
            out.append(q[["gid", "period", "t", "el", "margin", "ftx", "poss", "pre", "pre_old", "hwp", "y"]])
            # WPA bookkeeping: credited WPA by team vs final minus starting WP
            w = M.player_wpa(gid, pm) if pl is None else None
            start = float(p.hwp.iloc[0] - p.dwp.iloc[0])   # where production's curve starts (fix 7: Phi(pm / SIGMA))
            fin = float(p.hwp.iloc[-1])
            cred = p[p.p1.notna() & (p.p1 != "") & (p.type != "Substitution")]
            ch = float(cred[cred.team == gg.home].dwp.sum() - cred[cred.team == gg.away].dwp.sum())
            wpa_chk.append({"gid": str(gid), "start": start, "pub_pre": 0.5 * (1 + math.erf(pm / (M.SIGMA * math.sqrt(2)))),
                            "final": fin, "y": y, "credited_home_minus_away": ch, "total_dwp": float(p.dwp.sum()),
                            "uncredited": float(p.dwp.sum() - cred.dwp.where(cred.team.isin([gg.home, gg.away]), 0).sum()),
                            "last_row_ok": (fin == y)})
    finally:
        M._PL, M.GAMES = old
    return pd.concat(out, ignore_index=True), pd.DataFrame(wpa_chk)


def per_minute(d):
    """One state per game per minute mark: last play at or before minute k (k = 1..48, plus each OT minute)."""
    d = d.sort_values(["gid", "el"], kind="stable"); rows = []
    for gid, x in d.groupby("gid", sort=False):
        el = x.el.values; top = int(math.floor(el.max()))
        marks = np.arange(1, max(48, top) + 1) - 0.001
        idx = np.searchsorted(el, marks, side="right") - 1
        idx = idx[(idx >= 0)]
        rows.append(x.iloc[np.unique(idx)])
    return pd.concat(rows, ignore_index=True)


def wp_from(d, sigma, tau_exp, poss_val, pre_w=1.0):
    t = d.t.values; tau = np.maximum(t, 1) / 2880
    pv = poss_val * np.sqrt(np.clip(t / 24, 0, 1))
    mu = d.margin.values + d.ftx.values + d.poss.values * pv + pre_w * d.pre.values * tau
    hw = C.phi(mu / (sigma * tau ** tau_exp))
    end = t <= 0
    hw[end] = np.where(d.margin.values[end] > 0, 1, np.where(d.margin.values[end] < 0, 0, .5))
    return hw


def state_bins(d, col):
    d = d.assign(tb=pd.cut(d.el, [0, 12, 24, 36, 43, 47, 48.0001, 99], labels=["Q1", "Q2", "Q3", "Q4 12-5 min", "Q4 5-1 min", "last minute", "OT"]),
                 wb=pd.cut(d[col], [-.001, .1, .3, .5, .7, .9, 1.0001], labels=["0-10", "10-30", "30-50", "50-70", "70-90", "90-100"]))
    out = {}
    for (tb, wb), x in d.groupby(["tb", "wb"], observed=True):
        if len(x) >= 30:
            out[f"{tb} | {wb}"] = {"n": int(len(x)), "pred": round(float(x[col].mean()), 3), "actual": round(float(x.y.mean()), 3)}
    return out


def baseline_fit(d):
    """Score-and-time logistic model: P(home win) = logistic(a*margin/sqrt(minutes left + 1) + b*margin + c)."""
    from sklearn.linear_model import LogisticRegression
    X = np.c_[d.margin / np.sqrt(d.t / 60 + 1), d.margin]
    return LogisticRegression(C=1e6, max_iter=1000).fit(X, d.y)


def baseline_pred(m, d):
    return m.predict_proba(np.c_[d.margin / np.sqrt(d.t / 60 + 1), d.margin])[:, 1]


if __name__ == "__main__":
    res = {}
    D, W = {}, {}
    for s in (2027, 2026):
        d, w = run_season(s); D[s] = per_minute(d); W[s] = w
        D[s].to_csv(C.TMP / f"ingame_minutes_{s}.csv", index=False)
    for s, other in ((2027, 2026), (2026, 2027)):
        d = D[s]; base = baseline_fit(D[other])
        d = d.assign(p_base=baseline_pred(base, d), p_house0=wp_from(d, M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=0))
        r = {"games": int(d.gid.nunique()), "states": int(len(d)),
             "house": C.score(d.hwp, d.y) | {"ece": round(C.ece(d.hwp, d.y), 4)},
             "house_without_pregame": C.score(d.p_house0, d.y),
             "score_time_logistic_fit_on_other_season": C.score(d.p_base, d.y) | {"ece": round(C.ece(d.p_base, d.y), 4)},
             "brier_diff_house_minus_baseline": C.boot_diff((d.hwp - d.y) ** 2, (d.p_base - d.y) ** 2),
             "calibration_house": C.calib(d.hwp, d.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001)),
             "by_state": state_bins(d, "hwp")}
        late = d[d.el > 43]
        r["last_5_minutes"] = {"states": int(len(late)), "house": C.score(late.hwp, late.y), "baseline": C.score(late.p_base, late.y)}
        # refit sigma / tau exponent / possession value on the other season, test here
        o = D[other]; best = None
        for sg in (12, 13, 14, 15, 16, 17, 18):
            for te in (.4, .45, .5, .55):
                for pv in (.3, .55, .8):
                    ll = C.logloss(wp_from(o, sg, te, pv), o.y)
                    if best is None or ll < best[0]: best = (ll, sg, te, pv)
        p_ref = wp_from(d, *best[1:])
        r["refit_on_other_season"] = {"sigma": best[1], "tau_exp": best[2], "poss_val": best[3], **C.score(p_ref, d.y)}
        res[str(s)] = r
    # WPA bookkeeping (this season)
    w = W[2027]
    res["wpa_bookkeeping_2027"] = {
        "games": int(len(w)), "last_row_equals_result": int(w.last_row_ok.sum()),
        "start_vs_published_pregame_mean_abs_pts": round(100 * float((w.start - w.pub_pre).abs().mean()), 2),
        "start_vs_published_pregame_max_abs_pts": round(100 * float((w.start - w.pub_pre).abs().max()), 2),
        "sum_dwp_equals_final_minus_start_max_err": round(float((w.total_dwp - (w.final - w.start)).abs().max()), 6),
        "uncredited_share_mean_abs": round(float((w.uncredited.abs() / (w.total_dwp.abs() + 1e-9)).median()), 3),
        "uncredited_mean_abs_pts": round(100 * float(w.uncredited.abs().mean()), 2),
        "uncredited_max_abs_pts": round(100 * float(w.uncredited.abs().max()), 2)}
    C.dump("ingame_check", res); print(json.dumps(res, indent=1))
