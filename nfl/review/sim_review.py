"""Review of model 27: season simulation (nfl/sim.py) and the PR 91 rating carry-over.

    python nfl/review/sim_review.py games       # game-level walk-forward, 2021-2026 (~2 min)
    python nfl/review/sim_review.py playoffs    # playoff-odds calibration at cut weeks, 2021-2025 (~40 min)
    python nfl/review/sim_review.py stability   # seeds, number of simulations, shock sd (~15 min)

Walk-forward only: every game of week w is predicted from ratings fit on games of weeks < w of the same season, plus
last season's carry-over (PR 91). Writes /tmp/nfl-review/sim_<part>.json.

Baselines: the closing point spread turned into a win chance with a normal margin (sd fit on 2011-2020 closing lines),
the no-vig closing moneyline, the home team at its 2011-2020 rate, a coin flip. Ties are left out of win metrics.
"""
import json, math, sys, time, tempfile, os
import numpy as np, pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import games, TMP, NFL, load  # noqa: E402
import sim as S  # noqa: E402

SD_EFF = math.sqrt(S.SD_MARGIN ** 2 + 2 * S.RATING_SD ** 2)   # what run()'s share of simulated wins implies


def ml_prob(h, a):
    f = lambda o: (-o / (-o + 100)) if o < 0 else (100 / (o + 100))
    ph, pa = f(h), f(a)
    return ph / (ph + pa)


def total_for(x, off, dfn, mu, h, a):
    t = 2 * mu + 0.75 * (off[h] + dfn[a] + off[a] + dfn[h])
    if pd.notna(x.wind) and x.roof not in ("dome", "closed"): t -= min(5.0, max(0.0, (x.wind - 12) * .25))
    if pd.notna(x.temp) and x.roof not in ("dome", "closed"): t -= min(3.0, max(0.0, (40 - x.temp) * .08))
    return float(np.clip(t, 34, 60))


def walk(G, season, carry=True, lam=None, carry_share=None, target="points", epa=None):
    """Rows for every finished REG game of the season with house margin, total and the market."""
    g = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna()]
    if carry:
        if carry_share is None: prior = S.prior_ratings(G, season)
        else: prior = S.prior_ratings(G, season) / S.PRIOR_CARRY * carry_share
    else: prior = None
    lam_ = (S.LAM_TEAM if carry else S.PRIOR_LAM) if lam is None else lam
    rows = []
    for w in sorted(g.week.unique()):
        done = g[g.week < w]
        if target == "epa" and epa is not None and len(done):
            done = done.assign(home_score=done.game_id.map(epa).fillna(0) + 0.0, away_score=0.0)
        r, hfa = S.margin_ratings(done, prior, lam_)
        _, _, off, dfn, mu = S.fit(g[g.week < w], prior)
        for x in g[g.week == w].itertuples():
            h, a = S.IX[x.home_team], S.IX[x.away_team]
            neutral = x.location == "Neutral"
            rest = np.clip(float(x.home_rest) - float(x.away_rest), -3, 3) if pd.notna(x.home_rest) and pd.notna(x.away_rest) else 0
            m0 = (0 if neutral else hfa) + r[h] - r[a]
            rows.append({"season": season, "week": int(w), "game_id": x.game_id, "home": x.home_team, "away": x.away_team, "neutral": neutral,
                         "m_norest": m0, "m": m0 + S.REST_PTS * rest, "rest": rest, "hfa": hfa, "t": total_for(x, off, dfn, mu, h, a),
                         "spread": x.spread_line, "total_line": x.total_line, "result": x.result, "total": x.total,
                         "ml": ml_prob(x.home_moneyline, x.away_moneyline) if pd.notna(x.home_moneyline) and pd.notna(x.away_moneyline) else np.nan,
                         "home_qb": x.home_qb_id, "away_qb": x.away_qb_id})
    return pd.DataFrame(rows)


def wmetrics(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"n": int(len(y)), "brier": float(((p - y) ** 2).mean()), "logloss": float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()),
            "accuracy": float(((p > .5) == (y == 1)).mean())}


def epa_margins(seasons):
    """Per game: home net EPA (offense EPA minus EPA allowed, nflverse epa on pass/run plays), a points-scale margin."""
    out = {}
    for y in seasons:
        p = load(y, ["game_id", "posteam", "home_team", "play_type", "epa"])
        p = p[p.play_type.isin(["pass", "run"]) & p.epa.notna()]
        t = p.groupby(["game_id", "posteam"]).epa.sum().unstack()
        for gid, row in t.iterrows():
            home = gid.split("_")[3]
            away = gid.split("_")[2]
            if home in row and away in row: out[gid] = float(row[home] - row[away])
    return out


def part_games():
    G = games()
    OUT = {}
    hist = G[(G.season.between(2011, 2020)) & (G.game_type == "REG") & G.result.notna() & G.spread_line.notna()]
    sd_spread = float((hist.result - hist.spread_line).std())
    home_rate = float((hist[hist.result != 0].result > 0).mean())
    OUT["spread_sd_2011_2020"] = sd_spread; OUT["home_win_rate_2011_2020"] = home_rate
    seasons = list(range(2021, 2027))
    R = pd.concat([walk(G, s) for s in seasons], ignore_index=True)
    R0 = pd.concat([walk(G, s, carry=False) for s in seasons], ignore_index=True)
    R["m_nocarry"] = R0.m.values
    R.to_pickle(TMP / "sim_walk.pkl")
    D = R[(R.result != 0) & R.spread.notna() & R.ml.notna()].copy()
    y = (D.result > 0).astype(float).values
    P = {"house (sim.py, carry-over)": norm.cdf(D.m / SD_EFF), "house before PR 91 (no carry-over)": norm.cdf(D.m_nocarry / SD_EFF),
         "closing spread": norm.cdf(D.spread / sd_spread), "closing moneyline (no vig)": D.ml.values,
         "home team": np.full(len(D), home_rate), "coin flip": np.full(len(D), .5)}
    tab = {}
    for name, p in P.items():
        tab[name] = {"all": wmetrics(np.asarray(p), y)}
        for s in seasons:
            m = (D.season == s).values
            tab[name][str(s)] = wmetrics(np.asarray(p)[m], y[m])
        for lo, hi in ((1, 4), (5, 9), (10, 14), (15, 18)):
            m = D.week.between(lo, hi).values
            tab[name][f"weeks {lo}-{hi}"] = wmetrics(np.asarray(p)[m], y[m])
    OUT["win"] = tab
    for k, v in tab.items(): print(f"{k:40s}", {kk: round(vv, 4) for kk, vv in v["all"].items()})
    # margins and totals
    M = R[R.spread.notna()]
    OUT["margin_rmse"] = {"house": float(np.sqrt(((M.m - M.result) ** 2).mean())), "house no carry": float(np.sqrt(((M.m_nocarry - M.result) ** 2).mean())),
                          "closing spread": float(np.sqrt(((M.spread - M.result) ** 2).mean())), "zero (pick'em)": float(np.sqrt((M.result ** 2).mean())), "n": int(len(M))}
    OUT["margin_rmse_by_season"] = {str(s): {"house": float(np.sqrt(((x.m - x.result) ** 2).mean())), "spread": float(np.sqrt(((x.spread - x.result) ** 2).mean()))}
                                    for s, x in M.groupby("season")}
    T = R[R.total_line.notna()]
    OUT["total_rmse"] = {"house": float(np.sqrt(((T.t - T.total) ** 2).mean())), "closing total": float(np.sqrt(((T.total_line - T.total) ** 2).mean())),
                         "league mean so far": None, "n": int(len(T)), "house_mean_bias": float((T.t - T.total).mean())}
    OUT["residual_sd"] = {"margin vs house": float((M.result - M.m).std()), "margin vs spread": float((M.result - M.spread).std()),
                          "total vs house": float((T.total - T.t).std()), "total vs closing total": float((T.total - T.total_line).std())}
    # does the margin sd grow with the total? (closing lines, 2011-2025, held-out check on 2021-25)
    H = G[(G.season.between(2011, 2025)) & (G.game_type == "REG") & G.result.notna() & G.spread_line.notna() & G.total_line.notna()].copy()
    H["res"] = H.result - H.spread_line
    H["tb"] = pd.qcut(H.total_line, 4)
    OUT["margin_sd_by_total_quartile"] = {str(k): [round(float(v.res.std()), 2), int(len(v))] for k, v in H.groupby("tb", observed=True)}
    tr = H[H.season <= 2020]; te = H[(H.season >= 2021) & (H.result != 0)]
    b = np.polyfit(tr.total_line, (tr.res ** 2), 1)
    sd_t = np.sqrt(np.clip(np.polyval(b, te.total_line), 25, None))
    yy = (te.result > 0).astype(float).values
    OUT["sd_depends_on_total"] = {"fit_var_on_total_2011_2020": b.tolist(), "test_2021_25_const_sd": wmetrics(norm.cdf(te.spread_line / sd_spread), yy),
                                  "test_2021_25_sd_from_total": wmetrics(norm.cdf(te.spread_line / sd_t), yy)}
    # rest: residual of results on rest difference (closing lines already price rest)
    OUT["rest_coef_vs_house_norest"] = float(np.polyfit(R.rest, R.result - R.m_norest, 1)[0])
    OUT["hfa_fitted_end_of_season"] = {str(s): float(x.sort_values("week").hfa.iloc[-1]) for s, x in R.groupby("season")}
    OUT["home_margin_by_season"] = {str(s): float(x.result.mean()) for s, x in G[(G.game_type == "REG") & G.result.notna() & (G.season >= 2011) & (G.location != "Neutral")].groupby("season")}
    print(json.dumps({k: v for k, v in OUT.items() if k not in ("win",)}, indent=0, default=str)[:4000])

    # ---------------- improvements (walk-forward, same games)
    imp = {}
    # 1. market blend: m_b = w*spread + (1-w)*house, w chosen on 2021-23, tested 2024-26
    def ll(p, yv): return wmetrics(np.asarray(p), yv)["logloss"]
    tr_ = D.season <= 2023; te_ = ~tr_
    best = min(np.linspace(0, 1, 21), key=lambda w: ll(norm.cdf((w * D.spread[tr_] + (1 - w) * D.m[tr_]) / SD_EFF), y[tr_]))
    imp["market_blend"] = {"w_spread": float(best), "test_2024_26_house": wmetrics(norm.cdf(D.m[te_] / SD_EFF), y[te_]),
                           "test_2024_26_blend": wmetrics(norm.cdf((best * D.spread[te_] + (1 - best) * D.m[te_]) / SD_EFF), y[te_]),
                           "test_2024_26_spread": wmetrics(norm.cdf(D.spread[te_] / sd_spread), y[te_])}
    # 2. sd: share-of-wins sd (13.3) vs the sd that minimizes log loss on 2021-23
    sd_best = min(np.arange(10, 18.01, .25), key=lambda s: ll(norm.cdf(D.m[tr_] / s), y[tr_]))
    imp["sd_tuned"] = {"sd": float(sd_best), "test_2024_26": wmetrics(norm.cdf(D.m[te_] / sd_best), y[te_])}
    # 3. QB change: starter differs from the team's most frequent starter so far this season
    R2 = R.copy()
    def qb_flags(df):
        fl_h, fl_a = [], []
        for s, x in df.groupby("season", sort=False):
            hist_ = {}
            for w, xw in x.groupby("week", sort=True):
                for r in xw.itertuples():
                    for team, qb, lst in ((r.home, r.home_qb, fl_h), (r.away, r.away_qb, fl_a)):
                        c = hist_.get(team, {})
                        top = max(c, key=c.get) if c else None
                        lst.append((r.Index, 1.0 if (top is not None and qb != top and c[top] >= 3) else 0.0))
                for r in xw.itertuples():
                    for team, qb in ((r.home, r.home_qb), (r.away, r.away_qb)):
                        hist_.setdefault(team, {}); hist_[team][qb] = hist_[team].get(qb, 0) + 1
        return pd.Series(dict(fl_h)), pd.Series(dict(fl_a))
    fh, fa = qb_flags(R2)
    R2["qbd"] = fh.reindex(R2.index).fillna(0) - fa.reindex(R2.index).fillna(0)
    trq = R2[R2.season <= 2023]
    coef = float(np.polyfit(trq.qbd, trq.result - trq.m, 1)[0])
    R2["m_qb"] = R2.m + coef * R2.qbd
    Dq = R2.loc[D.index]
    imp["qb_change"] = {"points_per_backup_start_fit_2021_23": coef, "share_games_flagged": float((R2.qbd != 0).mean()),
                        "test_2024_26_house": wmetrics(norm.cdf(Dq.m[te_] / SD_EFF), y[te_]), "test_2024_26_qb": wmetrics(norm.cdf(Dq.m_qb[te_] / SD_EFF), y[te_]),
                        "margin_rmse_house": float(np.sqrt(((Dq.m[te_] - Dq.result[te_]) ** 2).mean())), "margin_rmse_qb": float(np.sqrt(((Dq.m_qb[te_] - Dq.result[te_]) ** 2).mean()))}
    # 4. EPA rating: same ridge on net EPA margins, blended with the points rating (weight fit on 2021-23)
    em = epa_margins(range(2020, 2027))
    RE = pd.concat([walk(G, s, target="epa", epa=em) for s in seasons], ignore_index=True)
    R["m_epa"] = RE.m.values
    De = R.loc[D.index]
    best_e = min(np.linspace(0, 1, 21), key=lambda w: ll(norm.cdf(((1 - w) * De.m[tr_] + w * De.m_epa[tr_]) / SD_EFF), y[tr_]))
    imp["epa_rating_blend"] = {"w_epa": float(best_e), "test_2024_26_house": wmetrics(norm.cdf(De.m[te_] / SD_EFF), y[te_]),
                               "test_2024_26_blend": wmetrics(norm.cdf(((1 - best_e) * De.m[te_] + best_e * De.m_epa[te_]) / SD_EFF), y[te_]),
                               "margin_rmse_house": float(np.sqrt(((De.m[te_] - De.result[te_]) ** 2).mean())),
                               "margin_rmse_blend": float(np.sqrt((((1 - best_e) * De.m[te_] + best_e * De.m_epa[te_] - De.result[te_]) ** 2).mean()))}
    # 5. carry-over tuning check, leave one season out (PR 91 picked 0.5 and 8 on all of 2021-25 by margin RMSE)
    grid = [(c, l) for c in (0.0, 0.25, 0.5, 0.75) for l in (3.0, 5.0, 8.0, 12.0, 20.0)]
    cache = {}
    for c, l in grid:
        X = pd.concat([walk(G, s, carry=True, lam=l, carry_share=c) for s in range(2021, 2026)], ignore_index=True)
        cache[(c, l)] = X
    loso = []
    for hold in range(2021, 2026):
        def rm(X, sel): return float(np.sqrt(((X.m[sel] - X.result[sel]) ** 2).mean()))
        pick = min(grid, key=lambda k: rm(cache[k], cache[k].season != hold))
        X = cache[pick]; sel = X.season == hold
        loso.append({"held_out": hold, "picked": list(pick), "rmse_picked": rm(X, sel), "rmse_0.5_8": rm(cache[(0.5, 8.0)], cache[(0.5, 8.0)].season == hold)})
    imp["carry_loso"] = loso
    imp["carry_grid_rmse_2021_25"] = {f"{c}/{l}": float(np.sqrt(((cache[(c, l)].m - cache[(c, l)].result) ** 2).mean())) for c, l in grid}
    OUT["improvements"] = imp
    print(json.dumps(imp, indent=0, default=str)[:5000])
    json.dump(OUT, open(TMP / "sim_games.json", "w"), indent=1, default=str)


def fixed_tiebreak(idx, pct, W, dw, dl, cw, cl, pd_, same_div):
    """sim.tiebreak_order with the one-line fix (sorted() instead of grp.sort(), so the key can read grp)."""
    out = []
    for p in sorted({pct[i] for i in idx}, reverse=True):
        grp = [i for i in idx if pct[i] == p]
        if len(grp) > 1:
            def key(i):
                w = sum(W[i, j] for j in grp if j != i); l = sum(W[j, i] for j in grp if j != i)
                h2h = w / (w + l) if w + l else .5
                dp = dw[i] / (dw[i] + dl[i]) if (dw[i] + dl[i]) else .5
                cp = cw[i] / (cw[i] + cl[i]) if (cw[i] + cl[i]) else .5
                return (-h2h, -(dp if same_div else 0), -cp, -pd_[i], i)
            grp = sorted(grp, key=key)
        out += grp
    return out


def run_cut(G, season, cut, S_=2000, seed=7, variant="current"):
    g = G.copy()
    m = (g.season == season) & (g.game_type == "REG") & (g.week > cut)
    g.loc[m, ["home_score", "away_score", "result", "total"]] = np.nan
    g = g[(g.season <= season) & (g.season >= season - 1)]
    f = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, dir=TMP); g.to_csv(f.name, index=False)
    orig_tb, orig_fit, orig_sd = getattr(S, "tiebreak_order", None), S.fit, S.RATING_SD
    try:   # since Dec 9 2026 sim.py ships the full NFL procedure (no tiebreak_order); "fixed" variants then equal "current"
        if variant != "current" and orig_tb is not None: S.tiebreak_order = fixed_tiebreak
        if variant == "fixed_shock0": S.RATING_SD = 1e-9
        if variant == "fixed_shock3": S.RATING_SD = 3.0
        if variant == "fixed_shock4": S.RATING_SD = 4.0
        if variant == "record_only":
            def zero_fit(done, prior=None):
                r, hfa, off, dfn, mu = orig_fit(done, prior)
                return np.zeros_like(r), hfa, off, dfn, mu
            S.fit = zero_fit
        R = S.run(f.name, season=season, S=S_, seed=seed)
    finally:
        S.fit, S.RATING_SD = orig_fit, orig_sd
        if orig_tb is not None: S.tiebreak_order = orig_tb
        os.unlink(f.name)
    return R


def part_playoffs():
    import sim_seeding as SS
    G = games()
    rows = []
    t0 = time.time()
    for season in range(2021, 2026):
        A = SS.actual_seeds(G, season)
        field = set(A) | {v[1] for v in A.values() if isinstance(v, tuple)}
        divw = {t for t, v in A.items()}  # #1 seeds and wild-card hosts are the division winners
        one = {t for t, v in A.items() if v == 1}
        for cut in (4, 8, 12, 15):
            for variant in VARIANTS:
                R = run_cut(G, season, cut, variant=variant)
                for t, v in R["teams"].items():
                    rows.append({"season": season, "cut": cut, "variant": variant, "team": t, "p_playoffs": v["playoffs"], "p_div": v["division"],
                                 "p_seed1": v["seed1"], "made": t in field, "won_div": t in divw, "seed1": t in one})
            print(season, cut, f"{time.time() - t0:.0f}s", flush=True)
    suf = "_current" if VARIANTS == ("current",) else ""
    Rr = pd.DataFrame(rows); Rr.to_pickle(TMP / f"sim_playoffs{suf}.pkl")
    OUT = {}
    for var, x in Rr.groupby("variant"):
        o = {}
        for col, yc in (("p_playoffs", "made"), ("p_div", "won_div"), ("p_seed1", "seed1")):
            o[col] = {"all": wmetrics(x[col].values, x[yc].values.astype(float))}
            for cut, xc in x.groupby("cut"):
                o[col][f"after week {cut}"] = wmetrics(xc[col].values, xc[yc].values.astype(float))
            b = pd.cut(x[col], [-.001, .02, .1, .3, .5, .7, .9, .98, 1.0])
            o[col]["calibration"] = [[str(k), int(len(v)), round(float(v[col].mean()), 3), round(float(v[yc].mean()), 3)] for k, v in x.groupby(b, observed=True)]
        OUT[var] = o
        print(var, {c: {k: round(v, 4) for k, v in o[c]["all"].items()} for c in o})
    json.dump(OUT, open(TMP / f"sim_playoffs{suf}.json", "w"), indent=1, default=str)


def part_stability():
    G = games(); OUT = {}
    base = None; res = {}
    for seed in (1, 2, 3, 4, 5):
        R = S.run(str(NFL / "raw/games.csv"), season=2026, S=10000, seed=seed)
        res[seed] = R
    teams = list(res[1]["teams"])
    def spread_of(key):
        a = np.array([[res[s]["teams"][t][key] for t in teams] for s in res])
        return float((a.max(0) - a.min(0)).max())
    OUT["seeds_1_5_S10000_max_range"] = {k: spread_of(k) for k in ("playoffs", "division", "seed1", "sb", "proj_mean")}
    # projected record (rounded mean) changes across seeds
    OUT["proj_w_changes"] = int(sum(len({res[s]["teams"][t]["proj_w"] for s in res}) > 1 for t in teams))
    # game-level: modeled line (median margin, rounded to .5), win chance, most likely score
    gm = {s: {g["game_id"]: g for g in res[s]["games"]} for s in res}
    ids = list(gm[1])
    OUT["line_changes_across_seeds"] = int(sum(len({round(gm[s][i]["margin_med"] * 2) / 2 for s in res}) > 1 for i in ids))
    OUT["score_changes_across_seeds"] = int(sum(len({tuple(gm[s][i]["score"]) for s in res}) > 1 for i in ids))
    OUT["games_left"] = len(ids)
    OUT["win_chance_max_range"] = float(max(max(gm[s][i]["p_home"] for s in res) - min(gm[s][i]["p_home"] for s in res) for i in ids))
    # 2,000 (the CLI default) vs 10,000
    R2 = S.run(str(NFL / "raw/games.csv"), season=2026, S=2000, seed=7); R10 = S.run(str(NFL / "raw/games.csv"), season=2026, S=10000, seed=7)
    OUT["S2000_vs_S10000_max_abs_playoffs"] = float(max(abs(R2["teams"][t]["playoffs"] - R10["teams"][t]["playoffs"]) for t in teams))
    # what the h2h fix changes today (2026 after Week 13); after Dec 9 2026 sim.py has no tiebreak_order and this is 0
    orig = getattr(S, "tiebreak_order", None)
    if orig is not None: S.tiebreak_order = fixed_tiebreak
    Rf = S.run(str(NFL / "raw/games.csv"), season=2026, S=10000, seed=7)
    if orig is not None: S.tiebreak_order = orig
    diffs = {t: {k: round(Rf["teams"][t][k] - R10["teams"][t][k], 4) for k in ("playoffs", "division", "seed1", "sb")} for t in teams}
    OUT["h2h_fix_2026_now"] = {"max_abs": {k: float(max(abs(d[k]) for d in diffs.values())) for k in ("playoffs", "division", "seed1", "sb")},
                               "largest": sorted(((t, d) for t, d in diffs.items()), key=lambda kv: -max(abs(v) for v in kv[1].values()))[:6],
                               "current": {t: {k: round(R10["teams"][t][k], 4) for k in ("playoffs", "division", "seed1")} for t, _ in
                                           sorted(((t, d) for t, d in diffs.items()), key=lambda kv: -max(abs(v) for v in kv[1].values()))[:6]}}
    # shock sd and margin sd sensitivity on today's odds
    for name, sdm, sh in (("margin sd 12", 12.0, 2.0), ("margin sd 14", 14.0, 2.0), ("shock 0", 13.0, 1e-9), ("shock 3", 13.0, 3.0)):
        S.SD_MARGIN, S.RATING_SD = sdm, sh
        Rx = S.run(str(NFL / "raw/games.csv"), season=2026, S=10000, seed=7)
        OUT[f"sens_{name}"] = {k: float(max(abs(Rx["teams"][t][k] - R10["teams"][t][k]) for t in teams)) for k in ("playoffs", "seed1", "sb")}
    S.SD_MARGIN, S.RATING_SD = 13.0, 2.0
    print(json.dumps(OUT, indent=0, default=str))
    json.dump(OUT, open(TMP / "sim_stability.json", "w"), indent=1, default=str)


VARIANTS = ("current", "fixed", "fixed_shock0", "fixed_shock3", "fixed_shock4", "record_only")
if "--current-only" in sys.argv:   # python nfl/review/sim_review.py playoffs --current-only  (the shipped code only)
    VARIANTS = ("current",)

if __name__ == "__main__":
    {"games": part_games, "playoffs": part_playoffs, "stability": part_stability}[sys.argv[1]]()
