"""Candidate shared rating for every NBA pregame number, tuned on 2017-18, 2018-19, 2021-22 and tested on 2022-23 to
2025-26 (walk-forward inside each season, sd fitted on the tuning seasons only). Needs fetch_history.py.

  python nba/review/hist_tune.py      -> /tmp/nba-review/hist_tune.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
from hist_ratings import walk, season_end_rating

TUNE, TEST = [2018, 2019, 2022], [2023, 2024, 2025, 2026]
CFG = {
    "prod_sim":        {"lam": 8, "hl": 40, "b2b": 1.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "hca_blend": 2.5, "prior": True},
    "prod_recap":      {"lam": 8, "hl": 40},
    "fade_b2b25":      {"lam": 8, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "prior": True},
    "fade_floor4":     {"lam": 4, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 25, "lam_floor": 4, "prior": True},
    "fixed4_hl40":     {"lam": 4, "hl": 40, "b2b": 2.5, "lam0": 4, "fade_gp": 0, "lam_floor": 4, "prior": True},
    "fixed6_hl40":     {"lam": 6, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 0, "lam_floor": 6, "prior": True},
    "fixed6_hl80":     {"lam": 6, "hl": 80, "b2b": 2.5, "lam0": 6, "fade_gp": 0, "lam_floor": 6, "prior": True},
    "fixed8_hl80":     {"lam": 8, "hl": 80, "b2b": 2.5, "lam0": 8, "fade_gp": 0, "lam_floor": 8, "prior": True},
    "fixed6_hl40_hca2": {"lam": 6, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 0, "lam_floor": 6, "prior": True, "hca_fix": 2.0},
    "fade_hca2":       {"lam": 8, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "prior": True, "hca_fix": 2.0},
    "fade_blend_b2b25": {"lam": 8, "hl": 40, "b2b": 2.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "hca_blend": 2.5, "prior": True},
    "fade_blend_hl80": {"lam": 8, "hl": 80, "b2b": 2.5, "lam0": 6, "fade_gp": 25, "lam_floor": 8, "hca_blend": 2.5, "prior": True},
}
PROD_SD = {"prod_sim": 13.5, "prod_recap": 13.3}


def fit_sd(v, col):
    grid = np.arange(8, 16.01, .1); ll = [C.logloss(C.phi(v[col] / s), v.y) for s in grid]
    return round(float(grid[int(np.argmin(ll))]), 1)


if __name__ == "__main__":
    pri = {s: {k: 0.5 * x for k, x in season_end_rating(s - 1).items()} for s in TUNE + TEST}
    V = []
    for s in TUNE + TEST:
        cf = {}
        for k, c in CFG.items():
            c = dict(c)
            if c.pop("prior", False): c["prior"] = pri[s]
            cf[k] = c
        V.append(walk(s, cf, start_day=0))
    V = pd.concat(V, ignore_index=True); V.to_csv(C.TMP / "hist_tune.csv", index=False)
    tr, te = V[V.season.isin(TUNE)], V[V.season.isin(TEST)]
    res = {"tune_games": len(tr), "test_games": len(te), "configs": {}}
    for k in CFG:
        sd = fit_sd(tr, "m_" + k); p = C.phi(te["m_" + k] / sd)
        b = np.polyfit(te["m_" + k], te.margin, 1)
        res["configs"][k] = {"sd_fit_on_tune": sd, **C.score(p, te.y, te["m_" + k], te.margin), "ece": round(C.ece(p, te.y), 4),
                             "margin_slope": round(float(b[0]), 3)}
        if k in PROD_SD:
            res["configs"][k]["as_published_sd"] = C.score(C.phi(te["m_" + k] / PROD_SD[k]), te.y)
    best = min(res["configs"], key=lambda k: res["configs"][k]["logloss"])
    res["best"] = best
    sdb = res["configs"][best]["sd_fit_on_tune"]
    pb_, pp = C.phi(te["m_" + best] / sdb), C.phi(te.m_prod_sim / 13.5)
    res["brier_diff_best_minus_prod_sim_published"] = C.boot_diff((pb_ - te.y) ** 2, (pp - te.y) ** 2)
    pr = C.phi(te.m_prod_recap / 13.3)
    res["brier_diff_best_minus_prod_recap_published"] = C.boot_diff((pb_ - te.y) ** 2, (pr - te.y) ** 2)
    res["calibration_best_test"] = C.calib(pb_, te.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    res["calibration_prod_sim_test"] = C.calib(pp, te.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    # Platt on top of the best (fit on tune, apply on test)
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(C=1e6).fit(tr[["m_" + best]].values, tr.y.values)
    pl = lr.predict_proba(te[["m_" + best]].values)[:, 1]
    res["platt_on_best"] = C.score(pl, te.y) | {"coef_per_point": round(float(lr.coef_[0][0]), 4), "intercept": round(float(lr.intercept_[0]), 4)}
    # market on 2025-26 vs best
    pl26 = pd.read_csv(C.HIST / "plays_2026.csv.gz", usecols=["game_id", "home_spread", "spread_ok"], dtype={"game_id": str}).drop_duplicates("game_id")
    v26 = te[te.season == 2026].merge(pl26, on="game_id"); v26 = v26[v26.spread_ok == True]
    res["market_2025_26"] = {"games": len(v26), "market_sd12": C.score(C.phi(v26.home_spread / 12.0), v26.y, v26.home_spread, v26.margin),
                             best: C.score(C.phi(v26["m_" + best] / sdb), v26.y, v26["m_" + best], v26.margin),
                             "prod_sim": C.score(C.phi(v26.m_prod_sim / 13.5), v26.y, v26.m_prod_sim, v26.margin)}
    # this season (2026-27), same configs and the sd fitted on the tuning seasons; prior = the production file
    cf = {}
    for k, c in CFG.items():
        c = dict(c)
        if c.pop("prior", False): c["prior"] = C.prior_2025_26()
        cf[k] = c
    cur = walk(2027, cf, start_day=7); cur.to_csv(C.TMP / "hist_tune_current.csv", index=False)
    res["this_season"] = {"games": len(cur)}
    for k in CFG:
        sd = res["configs"][k]["sd_fit_on_tune"]
        res["this_season"][k] = {"all": C.score(C.phi(cur["m_" + k] / sd), cur.y, cur["m_" + k], cur.margin)["brier"],
                                 "from_nov10": C.score(C.phi(cur[cur.date >= "2026-11-10"]["m_" + k] / sd), cur[cur.date >= "2026-11-10"].y)["brier"]}
    C.dump("hist_tune", res); print(json.dumps(res, indent=1, default=str))
