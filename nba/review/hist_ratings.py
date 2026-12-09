"""Pregame ratings on eight prior NBA seasons (2017-18 to 2025-26), walk-forward, to tune and compare the house
rating systems on about 9,000 games the models never saw. Needs nba/review/fetch_history.py first.

  python nba/review/hist_ratings.py        -> /tmp/nba-review/hist_ratings.json

Normal seasons for tuning: 2018, 2019, 2022-2026 (season = year it ends). 2020 (bubble) and 2021 (few fans) are
reported apart because home court was different. The 2025-26 season also has ESPN's posted point spread in the
play-by-play file, used as the market baseline.
"""
import sys, pathlib, itertools, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C

NORMAL = [2018, 2019, 2022, 2023, 2024, 2025, 2026]
ALL = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
SKIP_DAYS = 14          # score games from the 15th day of the season on (each team has ~6 games)


def season_end_rating(season):
    g = C.hist_games(season); end = (pd.Timestamp(g.date.max()) + pd.Timedelta(days=1)).date().isoformat()
    r, hca, pace = C.ridge(g, end, lam=1.0, hl=0)
    return r


def walk(season, cfgs, start_day=SKIP_DAYS, extra=None):
    """cfgs: {name: dict(ridge kwargs, sd=..., b2b=..., hca_blend=...)} -> DataFrame of predictions."""
    g = C.hist_games(season); g["b2b_h"], g["b2b_a"] = C.b2b_flags(g)
    d0 = pd.Timestamp(g.date.min()); rows = []
    for d in sorted(g.date.unique()):
        day = (pd.Timestamp(d) - d0).days
        if day < start_day: continue
        today = g[g.date == d]
        out = {"game_id": today.game_id.values, "date": d, "day": day, "home": today.home.values, "away": today.away.values,
               "y": (today.home_score > today.away_score).astype(int).values,
               "margin": (today.home_score - today.away_score).values, "b2b_h": today.b2b_h.values, "b2b_a": today.b2b_a.values}
        for name, cfg in cfgs.items():
            kw = {k: v for k, v in cfg.items() if k not in ("sd", "b2b", "hca_fix", "hca_blend")}
            r, hca, pace = C.ridge(g, d, **kw)
            if "hca_fix" in cfg: hca = cfg["hca_fix"]
            if "hca_blend" in cfg: hca = 0.5 * hca + 0.5 * cfg["hca_blend"]
            m = (r.reindex(today.home).values - r.reindex(today.away).values + hca) * pace / 100
            m = m + cfg.get("b2b", 0) * (today.b2b_a.values.astype(float) - today.b2b_h.values.astype(float))
            out["m_" + name] = m
        rows.append(pd.DataFrame(out))
    v = pd.concat(rows, ignore_index=True); v["season"] = season
    return v


def scores(v, names, sd):
    out = {}
    for n in names:
        p = C.phi(v["m_" + n] / sd[n] if isinstance(sd, dict) else v["m_" + n] / sd)
        out[n] = C.score(p, v.y, v["m_" + n], v.margin)
    return out


def best_sd(v, col):
    grid = np.arange(10.0, 18.01, 0.25)
    ll = [C.logloss(C.phi(v[col] / s), v.y) for s in grid]
    return float(grid[int(np.argmin(ll))])


if __name__ == "__main__":
    res = {}
    end_r = {s: season_end_rating(s) for s in [2017 + 0] if False}
    priors = {}
    for s in ALL:
        if s - 1 >= 2018:
            r = season_end_rating(s - 1); priors[s] = {k: 0.5 * v for k, v in r.items()}
    # ---- 1. grid over ridge lambda and half-life (real-margin target, no prior), normal seasons
    grid = {f"lam{l}_hl{h}": {"lam": l, "hl": h} for l, h in itertools.product((2, 4, 8, 16, 32), (20, 40, 80, 0))}
    V = pd.concat([walk(s, grid) for s in NORMAL], ignore_index=True)
    V.to_csv(C.TMP / "hist_grid.csv", index=False)
    g_ll = {}
    for n in grid:
        g_ll[n] = {"logloss@13.3": round(C.logloss(C.phi(V["m_" + n] / 13.3), V.y), 4),
                   "margin_rmse": round(C.rmse(V["m_" + n], V.margin), 3), "best_sd": best_sd(V, "m_" + n)}
    res["grid_normal_seasons"] = {"games": len(V), "results": g_ll}
    # ---- 2. the production systems (no shot-quality data before 2025-26, so card = power + b2b here)
    sysc = {"recap": {"lam": 8, "hl": 40},                                   # models.power, no b2b
            "card_no_xm": {"lam": 8, "hl": 40, "b2b": 1.5},                  # predict without shot quality
            "fixed_prior": {"lam": 8, "hl": 40, "b2b": 1.5, "fade_gp": 0, "lam0": 6, "lam_floor": 6},
            "sim": {"lam": 8, "hl": 40, "b2b": 1.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "hca_blend": 2.5}}
    SV = []
    for s in ALL:
        if s not in priors: continue
        cf = {}
        for k, c in sysc.items():
            c = dict(c)
            if "fade_gp" in c: c["prior"] = priors[s]
            cf[k] = c
        SV.append(walk(s, cf, start_day=0))
    SV = pd.concat(SV, ignore_index=True); SV.to_csv(C.TMP / "hist_systems.csv", index=False)
    sd = {"recap": C.OLD_RECAP_SD, "card_no_xm": C.OLD_CARD_SD, "fixed_prior": C.OLD_CARD_SD, "sim": C.OLD_CARD_SD}   # as published before Dec 9
    normal = SV[SV.season.isin(NORMAL)]
    res["systems_normal_all_days"] = {"games": len(normal), "scores": scores(normal, sysc, sd)}
    later = normal[normal.day >= SKIP_DAYS]
    res["systems_normal_from_day14"] = {"games": len(later), "scores": scores(later, sysc, sd)}
    early = normal[normal.day < 28]
    res["systems_normal_first_4_weeks"] = {"games": len(early), "scores": scores(early, sysc, sd)}
    res["systems_by_season"] = {int(s): {"games": int(len(x)), "brier": {k: round(C.brier(C.phi(x["m_" + k] / sd[k]), x.y), 4) for k in sysc},
                                         "home_win": round(float(x.y.mean()), 3)} for s, x in SV.groupby("season")}
    res["systems_by_month_normal"] = {}
    for lab, lo, hi in (("days 0-13", 0, 14), ("days 14-41", 14, 42), ("days 42-83", 42, 84), ("days 84+", 84, 999)):
        x = normal[(normal.day >= lo) & (normal.day < hi)]
        res["systems_by_month_normal"][lab] = {"games": len(x)} | {k: round(C.brier(C.phi(x["m_" + k] / sd[k]), x.y), 4) for k in sysc}
    for a_, b_ in (("sim", "recap"), ("sim", "card_no_xm"), ("card_no_xm", "recap"), ("fixed_prior", "sim")):
        la = (C.phi(normal["m_" + a_] / sd[a_]) - normal.y) ** 2; lb = (C.phi(normal["m_" + b_] / sd[b_]) - normal.y) ** 2
        res[f"brier_diff_{a_}_minus_{b_}"] = C.boot_diff(la, lb)
    # calibration of the sim-style system with its own sd, and slope of margin on forecast
    p = C.phi(normal.m_sim / sd["sim"]); res["calibration_sim_normal"] = C.calib(p, normal.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    res["ece"] = {k: round(C.ece(C.phi(normal["m_" + k] / sd[k]), normal.y), 4) for k in sysc}
    for k in sysc:
        b = np.polyfit(normal["m_" + k], normal.margin, 1); res.setdefault("margin_slope", {})[k] = [round(float(b[0]), 3), round(float(b[1]), 2)]
        res.setdefault("best_sd", {})[k] = best_sd(normal, "m_" + k)
        res.setdefault("resid_sd", {})[k] = round(float((normal.margin - normal["m_" + k]).std()), 2)
    # ---- 3. back-to-back and rest: residual of the recap system on b2b flags
    x = later.copy(); x["res"] = x.margin - x.m_recap
    X = np.c_[x.b2b_h.astype(float), x.b2b_a.astype(float), np.ones(len(x))]
    b, *_ = np.linalg.lstsq(X, x.res.values, rcond=None)
    rs = x.res.values - X @ b; cov = np.linalg.inv(X.T @ X) * rs.var()
    res["b2b_effect_points"] = {"home_on_b2b": [round(b[0], 2), round(float(np.sqrt(cov[0, 0])), 2)],
                                "away_on_b2b": [round(b[1], 2), round(float(np.sqrt(cov[1, 1])), 2)],
                                "n_home_b2b": int(x.b2b_h.sum()), "n_away_b2b": int(x.b2b_a.sum()), "games": len(x)}
    # ---- 4. home court by season (fitted on the full season)
    res["hca_by_season_pts"] = {}
    for s in ALL:
        g = C.hist_games(s); end = (pd.Timestamp(g.date.max()) + pd.Timedelta(days=1)).date().isoformat()
        r, h, pace = C.ridge(g, end, lam=1, hl=0); res["hca_by_season_pts"][s] = round(h * pace / 100, 2)
    # ---- 5. the market, 2025-26 (ESPN's posted spread in the play-by-play file)
    pl = pd.read_csv(C.HIST / "plays_2026.csv.gz", usecols=["game_id", "home_spread", "spread_ok"], dtype={"game_id": str}).drop_duplicates("game_id")
    v26 = SV[SV.season == 2026].merge(pl, on="game_id", how="inner"); v26 = v26[v26.spread_ok == True]
    out = {"games": len(v26)}
    sdm = best_sd(v26.assign(m_mkt=v26.home_spread), "m_mkt")
    out["market"] = C.score(C.phi(v26.home_spread / sdm), v26.y, v26.home_spread, v26.margin) | {"sd_fit": sdm}
    for k in sysc:
        out[k] = C.score(C.phi(v26["m_" + k] / sd[k]), v26.y, v26["m_" + k], v26.margin)
    v26b = v26[v26.day >= SKIP_DAYS]
    out["from_day14"] = {"games": len(v26b), "market": C.score(C.phi(v26b.home_spread / sdm), v26b.y, v26b.home_spread, v26b.margin),
                         "sim": C.score(C.phi(v26b.m_sim / sd["sim"]), v26b.y, v26b.m_sim, v26b.margin),
                         "recap": C.score(C.phi(v26b.m_recap / sd["recap"]), v26b.y, v26b.m_recap, v26b.margin)}
    out["corr_sim_vs_market"] = round(float(np.corrcoef(v26.m_sim, v26.home_spread)[0, 1]), 3)
    res["market_2025_26"] = out
    v26.to_csv(C.TMP / "hist_2026_with_market.csv", index=False)
    C.dump("hist_ratings", res)
    print(json.dumps(res, indent=1, default=str))
