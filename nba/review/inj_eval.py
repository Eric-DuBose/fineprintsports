"""Acceptance tests for the NBA injury and availability revision (docs/whitepapers/review/nba-injuries.md).

  python nba/review/inj_eval.py          -> /tmp/nba-inj/eval.json and printed tables

Reads the walk-forward tables from inj_games.py. Development seasons 2017-18 to 2021-22 fit every free number (the
availability multiplier k_t, the rating-adjustment multiplier k_r, the win-chance scale, any cap); test seasons
2022-23 to 2025-26 and this season are scored once with those numbers. The current merged model is the shared rating
plus the Game Score injury cost (INJ_K 0.22, 0.5-point floor, 6-point cap) at the production scale 11.5.

Availability scenarios (inj_games.py): oracle (who actually sat, an upper bound); reportsim1 and reportsim2 (two
simulated morning reports at the listing rates of the Dec 8 and Dec 10 2026 reports, the production-like tests);
proxyq (no report, streak chances only, the production floor); proxy (everyone who missed the previous game is out).
Both models get the same scenario. The cap and multipliers are chosen with oracle availability, scale held at 11.5.
"""
import json, math, pathlib, pickle, sys
import numpy as np, pandas as pd
from scipy.stats import norm
import statsmodels.api as sm

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inj_data as D  # noqa: E402

DEV = [2018, 2019, 2020, 2021, 2022]
TEST = [2023, 2024, 2025, 2026, 2027]
SIGMA = 11.5
START_DAY = 0
W_RAPM = 0.5       # player value = W_RAPM x RAPM + (1 - W_RAPM) x Game Score value (chosen on the development seasons)
SCN = ("oracle", "proxy", "proxyq", "reportsim1", "reportsim2")      # every game from opening night (the Dec 9 review's held-out convention)


def load():
    T = pd.concat([pickle.loads((D.CACHE / f"games_{s}.pkl").read_bytes()) for s in DEV + TEST], ignore_index=True)
    c = [k for k in T if k.startswith(("dt_", "m_z", "cur_"))]
    T[c] = T[c].fillna(0.0)          # opening night of 2017-18: no player values yet (2 games)
    # the blend: the deficits and the rating response are linear in the player values, so the 50/50 value gives the
    # average of the two columns exactly (players.allocate does not depend on the values)
    for scn in SCN:
        T[f"dt_blend_{scn}"] = W_RAPM * T[f"dt_rapm_{scn}"] + (1 - W_RAPM) * T[f"dt_gs_{scn}"]
    T["m_zb"] = W_RAPM * T.m_zr + (1 - W_RAPM) * T.m_zg
    return T


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, B=4000, seed=11):
    d = np.asarray(d, float); rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return [round(float(d.mean()), 5), round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)]


def margin(T, kind, scn, kr, kt, cap=None):
    """Revised margin: rating adjusted by kr, tonight's availability by kt (optionally each team's side capped)."""
    dt = T[f"dt_{kind}_{scn}"].values
    if cap is not None:
        dt = np.clip(dt, -cap, cap)
    return T.m_raw.values - kr * T[f"m_z{kind[0]}"].values + kt * dt


def fit(Tdev, kind, scn, cap=None, sigmas=None):
    """Grid fit of (k_r, k_t, sigma) by log loss on the development seasons."""
    best = None
    for kr in np.arange(0, 1.61, 0.1):
        for kt in np.arange(0, 1.61, 0.05):
            m = margin(Tdev, kind, scn, kr, kt, cap)
            for sd in (np.arange(10.0, 13.01, 0.1) if sigmas is None else sigmas):
                L = ll(norm.cdf(m / sd), Tdev.y.values).mean()
                if best is None or L < best[0]:
                    best = (L, round(kr, 2), round(kt, 2), round(sd, 2))
    return {"logloss": round(best[0], 5), "k_r": float(best[1]), "k_t": float(best[2]), "sigma": float(best[3]), "cap": cap}


def calib(p, y):
    lp = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    X = sm.add_constant(lp); r = sm.Logit(y, X).fit(disp=0)
    ci = np.asarray(r.conf_int())
    # reliability bins (deciles of predicted chance), bins with 100+ games
    b = np.minimum((p * 10).astype(int), 9); rel = []
    for k in range(10):
        m = b == k
        if m.sum() >= 100:
            rel.append({"bin": f"{k/10:.1f}-{(k+1)/10:.1f}", "n": int(m.sum()), "pred": round(float(p[m].mean()), 3),
                        "actual": round(float(y[m].mean()), 3), "off_pts": round(100 * float(y[m].mean() - p[m].mean()), 1)})
    return {"slope": round(float(r.params[1]), 3), "slope_ci": [round(float(ci[1, 0]), 3), round(float(ci[1, 1]), 3)],
            "intercept": round(float(r.params[0]), 3), "intercept_ci": [round(float(ci[0, 0]), 3), round(float(ci[0, 1]), 3)],
            "bins_100": rel, "max_bin_off_pts": max([abs(x["off_pts"]) for x in rel], default=0.0)}


def compare(T, m_new, sd_new, m_old, sd_old=SIGMA):
    y = T.y.values; pn, po = norm.cdf(m_new / sd_new), norm.cdf(m_old / sd_old)
    return {"n": int(len(T)),
            "logloss_new": round(float(ll(pn, y).mean()), 5), "logloss_old": round(float(ll(po, y).mean()), 5),
            "logloss_diff": boot(ll(pn, y) - ll(po, y)),
            "brier_new": round(float(((pn - y) ** 2).mean()), 5), "brier_old": round(float(((po - y) ** 2).mean()), 5),
            "brier_diff": boot((pn - y) ** 2 - (po - y) ** 2),
            "rmse_new": round(float(np.sqrt(((m_new - T.margin) ** 2).mean())), 3),
            "rmse_old": round(float(np.sqrt(((m_old - T.margin) ** 2).mean())), 3),
            "sq_err_diff": boot((m_new - T.margin) ** 2 - (m_old - T.margin) ** 2)}


def main():
    T = load()
    Tdev, Ttest = T[T.season.isin(DEV)], T[T.season.isin(TEST)]
    out = {"games": {int(s): int((T.season == s).sum()) for s in DEV + TEST}}
    # 1. fits on the development seasons
    fits = {}
    for kind in ("rapm", "gs", "blend"):
        for scn in ("oracle", "proxy", "proxyq"):
            fits[f"{kind}_{scn}"] = fit(Tdev, kind, scn)
    blend_w = {}
    for w in (0.0, 0.25, 0.5, 0.75, 1.0):
        X = Tdev.assign(dt_w_oracle=w * Tdev.dt_rapm_oracle + (1 - w) * Tdev.dt_gs_oracle, m_zw=w * Tdev.m_zr + (1 - w) * Tdev.m_zg)
        blend_w[str(w)] = fit(X, "w", "oracle", 12, sigmas=(SIGMA,))
    out["dev_blend_weight_rapm"] = blend_w
    caps = {}
    for cap in (4, 6, 8, 10, 12, None):          # win-chance scale held at production's 11.5 (models.SIGMA)
        caps[str(cap)] = fit(Tdev, "blend", "oracle", cap, sigmas=(SIGMA,))
    out["dev_cap_fits_oracle"] = caps
    best_cap = min(caps.values(), key=lambda f: f["logloss"])
    fits["gs_oracle_capped"] = fit(Tdev, "gs", "oracle", best_cap["cap"], sigmas=(SIGMA,))
    fits["rapm_oracle_capped"] = fit(Tdev, "rapm", "oracle", best_cap["cap"], sigmas=(SIGMA,))
    # the current merged model and the plain rating on the development seasons, for reference
    for nm, m in [(f"current_{k}", T.m_raw + T[f"cur_{k}"]) for k in ("oracle", "proxy", "proxyq", "reportsim1", "reportsim2")] + [("no_injuries", T.m_raw)]:
        mm = m[T.season.isin(DEV)].values
        grid = np.arange(10.0, 14.01, 0.1)
        L = [ll(norm.cdf(mm / s), Tdev.y.values).mean() for s in grid]
        fits[nm] = {"logloss_at_11.5": round(float(ll(norm.cdf(mm / SIGMA), Tdev.y.values).mean()), 5),
                    "best_sigma": round(float(grid[int(np.argmin(L))]), 2), "logloss_best": round(float(min(L)), 5)}
    out["dev_fits"] = fits
    print(json.dumps(fits, indent=1)); print(json.dumps(caps, indent=1))
    # 2. chosen: values, multipliers, scale and cap fitted with the oracle availability (the points a correctly known
    # absence is worth); the production-like test then feeds it pregame-knowable availability
    F = best_cap; kr, kt, sd, cap = F["k_r"], F["k_t"], F["sigma"], F["cap"]
    Fg = fits["gs_oracle_capped"]
    Fr = fits["rapm_oracle_capped"]
    out["chosen"] = {"value": f"blend {W_RAPM} RAPM", "k_r": kr, "k_t": kt, "sigma": sd, "cap": cap}
    # stability: leave one development season out
    loso = {}
    for s_ in DEV:
        loso[s_] = fit(Tdev[Tdev.season != s_], "blend", "oracle", cap, sigmas=(SIGMA,))
    out["stability_leave_one_dev_season_out"] = loso
    # market: does ESPN's line move with the same availability? spread ~ m_raw + adjusted rating + availability
    Y = T[T.spread.notna()]
    for scn in ("oracle", "proxyq"):
        inj = kt * np.clip(Y[f"dt_blend_{scn}"], -cap, cap) - kr * Y.m_zb
        X = sm.add_constant(np.c_[Y.m_raw, inj])
        r = sm.OLS(Y.spread.values, X).fit()
        X2 = sm.add_constant(np.c_[Y.m_raw, Y[f"cur_{scn}"]])
        r2 = sm.OLS(Y.spread.values, X2).fit()
        out[f"market_regression_{scn}"] = {"spread_per_point_of_our_availability_term": [round(float(r.params[2]), 3), round(float(r.bse[2]), 3)],
                                           "spread_per_point_of_current_injury_cost": [round(float(r2.params[2]), 3), round(float(r2.bse[2]), 3)],
                                           "n": int(len(Y))}
    # 3. test seasons, each separately and pooled
    res = {}
    for scn in SCN:
        rs = {}
        for s in TEST + ["pooled_2023_2026", "pooled_all_test"]:
            X = Ttest[Ttest.season == s] if isinstance(s, int) else (Ttest[Ttest.season < 2027] if s == "pooled_2023_2026" else Ttest)
            m_new = margin(X, "blend", scn, kr, kt, cap)
            m_old = (X.m_raw + X[f"cur_{scn}"]).values
            r = compare(X, m_new, sd, m_old)
            r["vs_no_injuries"] = compare(X, m_new, sd, X.m_raw.values)["logloss_diff"]
            r["current_vs_no_injuries"] = compare(X, m_old, SIGMA, X.m_raw.values)["logloss_diff"]
            r["vs_current_at_dev_sigma"] = compare(X, m_new, sd, m_old, fits[f"current_{scn}"]["best_sigma"])["logloss_diff"]
            r["ablation_rating_only"] = compare(X, margin(X, "blend", scn, kr, 0.0, cap), sd, m_old)["logloss_diff"]
            r["ablation_tonight_only"] = compare(X, margin(X, "blend", scn, 0.0, kt, cap), sd, m_old)["logloss_diff"]
            r["ablation_no_cap"] = compare(X, margin(X, "blend", scn, kr, kt, None), sd, m_new, sd)["logloss_diff"]
            m_g = margin(X, "gs", scn, Fg["k_r"], Fg["k_t"], cap); m_r = margin(X, "rapm", scn, Fr["k_r"], Fr["k_t"], cap)
            r["gs_framework_vs_current"] = compare(X, m_g, Fg["sigma"], m_old)["logloss_diff"]
            r["rapm_framework_vs_current"] = compare(X, m_r, Fr["sigma"], m_old)["logloss_diff"]
            r["blend_vs_gs_framework"] = compare(X, m_new, sd, m_g, Fg["sigma"])["logloss_diff"]
            r["blend_vs_rapm_framework"] = compare(X, m_new, sd, m_r, Fr["sigma"])["logloss_diff"]
            r["rapm_vs_gs_framework"] = compare(X, m_r, Fr["sigma"], m_g, Fg["sigma"])["logloss_diff"]
            r["calibration_new"] = calib(norm.cdf(m_new / sd), X.y.values)
            r["calibration_old"] = calib(norm.cdf(m_old / SIGMA), X.y.values)
            if X.spread.notna().sum() > 100:
                Y = X[X.spread.notna()]
                mk = Y.spread.values
                sdm = 12.0
                pm = norm.cdf(mk / sdm)
                pn = norm.cdf(margin(Y, "blend", scn, kr, kt, cap) / sd)
                po = norm.cdf((Y.m_raw + Y[f"cur_{scn}"]).values / SIGMA)
                r["market"] = {"n": int(len(Y)), "logloss_market_sd12": round(float(ll(pm, Y.y.values).mean()), 5),
                               "logloss_new": round(float(ll(pn, Y.y.values).mean()), 5),
                               "logloss_old": round(float(ll(po, Y.y.values).mean()), 5),
                               "rmse_market": round(float(np.sqrt(((mk - Y.margin) ** 2).mean())), 3),
                               "new_minus_market": boot(ll(pn, Y.y.values) - ll(pm, Y.y.values)),
                               "sd_logit_new": round(float(np.std(np.log(pn / (1 - pn)))), 3),
                               "sd_logit_market": round(float(np.std(np.log(pm / (1 - pm)))), 3)}
            rs[str(s)] = r
        res[scn] = rs
    out["test"] = res
    # 4. swings: each new input at its 1st and 99th percentile this season, on an even game
    cur = T[T.season == 2027]
    sw = {}
    cl = (lambda x: np.clip(x, -cap, cap)) if cap else (lambda x: x)
    for nm, x in (("availability_tonight_proxyq", kt * cl(cur.dt_blend_proxyq)), ("availability_tonight_oracle", kt * cl(cur.dt_blend_oracle)),
                  ("availability_tonight_reportsim1", kt * cl(cur.dt_blend_reportsim1)),
                  ("rating_adjustment", -kr * cur.m_zb), ("availability_plus_rating_reportsim1", kt * cl(cur.dt_blend_reportsim1) - kr * cur.m_zb),
                  ("current_injury_cost_oracle", cur.cur_oracle), ("current_injury_cost_proxyq", cur.cur_proxyq)):
        lo, hi = np.percentile(x, [1, 99])
        s_ = sd if not nm.startswith("current") else SIGMA
        sw[nm] = {"p1_points": round(float(lo), 2), "p99_points": round(float(hi), 2),
                  "p1_win_pts": round(100 * (norm.cdf(lo / s_) - 0.5), 1), "p99_win_pts": round(100 * (norm.cdf(hi / s_) - 0.5), 1),
                  "max_abs_points": round(float(np.abs(x).max()), 2)}
    out["swings_2026_27"] = sw
    (D.CACHE / "eval.json").write_text(json.dumps(out, indent=1, default=str))
    return out


if __name__ == "__main__":
    o = main()
    for scn in SCN:
        print("==", scn)
        for s, r in o["test"][scn].items():
            print(s, r["n"], "LL new", r["logloss_new"], "old", r["logloss_old"], "diff", r["logloss_diff"], "rmse", r["rmse_new"], r["rmse_old"],
                  "slope", r["calibration_new"]["slope"], r["calibration_new"]["slope_ci"], "int", r["calibration_new"]["intercept"])
            print("    vs none", r["vs_no_injuries"], "cur vs none", r["current_vs_no_injuries"], "rating only", r["ablation_rating_only"],
                  "tonight only", r["ablation_tonight_only"], "gsfw vs cur", r["gs_framework_vs_current"], "rapm vs gsfw", r["rapm_vs_gs_framework"],
                  "blend vs rapm", r["blend_vs_rapm_framework"])
            if "market" in r:
                print("    market", r["market"])
    print(json.dumps(o["swings_2026_27"], indent=1)); print(o["chosen"])
    print(json.dumps({k: o[k] for k in o if k.startswith(("market_regression", "stability"))}, indent=1))
