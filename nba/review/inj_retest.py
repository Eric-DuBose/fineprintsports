"""Retest of NBA model 14 v3 after the Model Reviewer's Dec 12 2026 BLOCK (docs/whitepapers/review/nba-injuries.md,
"Response to the reviewer"). Production-like inputs are the headline: ten simulated morning reports per game.

  INJ_LISTING=v2 INJ_DRAWS=10 INJ_SUFFIX=_v2  python nba/review/inj_games.py 2018 ... 2027   (roster as reviewed)
  ... INJ_MINUTES=season INJ_SUFFIX=_v2s                                                       (roster: minutes this season)
  ... INJ_MINUTES=season INJ_DROP=N INJ_SUFFIX=_v2s_dN                                         (and long absences dropped)
  python nba/review/inj_retest.py [suffix ...]                    -> /tmp/nba-inj/retest.json and printed tables

A configuration is (table suffix, value weight on the plus-minus w, Out rule "rs" (Out = 1) or "rsq" (Out after 5+
missed games = 0.86), floor on each team's gap (none / tonight / both), K_R, K_T, cap). K_R and K_T are fitted on the
development seasons 2017-18 to 2021-22 by the log loss averaged over the ten draws, at the production scale 11.5;
test seasons 2022-23 to this season are scored once. The current merged model (rating plus the Dec 9 Game Score cost)
gets the same ten draws (its rule: Out 1, Day-To-Day half). Differences are new minus current per game, averaged over
draws, with 95% bootstrap intervals over games; negative is better.
"""
import json, pathlib, pickle, sys
import numpy as np, pandas as pd
from scipy.stats import norm
import statsmodels.api as sm

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inj_data as D  # noqa: E402

DEV = [2018, 2019, 2020, 2021, 2022]
TEST = [2023, 2024, 2025, 2026, 2027]
SIGMA = 11.5
NDR = 10
HOME_RATE = 0.575    # development seasons' home win rate (set by the caller from the tables)
KR_GRID = np.round(np.arange(0.0, 1.61, 0.05), 2)
KT_GRID = np.round(np.arange(0.0, 1.41, 0.05), 2)


def load(suffix):
    T = pd.concat([pickle.loads((D.CACHE / f"games_{s}{suffix}.pkl").read_bytes()) for s in DEV + TEST], ignore_index=True)
    c = [k for k in T if k.startswith(("dt_", "m_z", "cur_", "gh_", "ga_"))]
    T[c] = T[c].fillna(0.0)
    return T.sort_values(["date", "game_id"]).reset_index(drop=True)


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, B=4000, seed=11):
    d = np.asarray(d, float); rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return [round(float(d.mean()), 5), round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)]


class Cfg(dict):
    """w: plus-minus share of the value; out: 'rs' or 'rsq'; floor: None, 'tonight' or 'both'; kr, kt, cap."""
    def __init__(self, w=0.5, out="rs", floor=None, kr=1.3, kt=0.9, cap=12.0, name=""):
        super().__init__(w=w, out=out, floor=floor, kr=kr, kt=kt, cap=cap, name=name)


def gaps(T, c, j):
    """Home and away team gaps (points, before K_T) for draw j, with the value weight and floor of the config."""
    w = c["w"]; scn = f"{c['out']}{j}" if not str(j).isalpha() else j
    gh = w * T[f"gh_rapm_{scn}"].values + (1 - w) * T[f"gh_gs_{scn}"].values
    ga = w * T[f"ga_rapm_{scn}"].values + (1 - w) * T[f"ga_gs_{scn}"].values
    if c["floor"] in ("tonight", "both"):
        gh, ga = np.minimum(gh, 0), np.minimum(ga, 0)
    return gh, ga


def mz(T, c):
    w = c["w"]
    if c["floor"] == "both":
        key = {0.5: "m_zbF", 0.0: "m_zgF", 1.0: "m_zrF"}[w]
        return T[key].values
    return w * T.m_zr.values + (1 - w) * T.m_zg.values


def margins(T, c, kr=None, kt=None, draws=None):
    """(draws, games) margins of the revised model."""
    kr = c["kr"] if kr is None else kr; kt = c["kt"] if kt is None else kt
    base = T.m_raw.values - kr * mz(T, c)
    out = []
    for j in (draws or range(1, NDR + 1)):
        gh, ga = gaps(T, c, j)
        d = gh - ga
        out.append(base + kt * (np.clip(d, -c["cap"], c["cap"]) if c["cap"] else d))
    return np.array(out)


def old_margins(T, draws=None):
    out = []
    for j in (draws or range(1, NDR + 1)):
        k = {1: "reportsim1", 2: "reportsim2"}.get(j, f"rs{j}") if isinstance(j, int) else j
        out.append(T.m_raw.values + T[f"cur_{k}"].values)
    return np.array(out)


def avg_ll(M_, y, sd=SIGMA):
    return ll(norm.cdf(M_ / sd), y[None, :]).mean(0)          # per game, averaged over draws


def fit(Tdev, c, sd=SIGMA):
    """K_R, K_T minimizing the draw-averaged development log loss (grid), scale held at sd."""
    y = Tdev.y.values; best = None
    G = [gaps(Tdev, c, j) for j in range(1, NDR + 1)]
    for kr in KR_GRID:
        base = Tdev.m_raw.values - kr * mz(Tdev, c)
        for kt in KT_GRID:
            L = 0.0
            for gh, ga in G:
                d = gh - ga
                m = base + kt * (np.clip(d, -c["cap"], c["cap"]) if c["cap"] else d)
                L += ll(norm.cdf(m / sd), y).mean()
            L /= NDR
            if best is None or L < best[0]:
                best = (L, float(kr), float(kt))
    return {"dev_logloss": round(best[0], 5), "kr": best[1], "kt": best[2]}


def calib(p, y):
    lp = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    r = sm.Logit(y, sm.add_constant(lp)).fit(disp=0); ci = np.asarray(r.conf_int())
    b = np.minimum((p * 10).astype(int), 9); worst, worst_n, bin_noise_ok = 0.0, 0, True
    for k in range(10):
        m = b == k
        if m.sum() >= 100:
            off = float(y[m].mean() - p[m].mean())
            se = float(np.sqrt(p[m].mean() * (1 - p[m].mean()) / m.sum()))
            if abs(off) > abs(worst):
                worst, worst_n = off, int(m.sum())
            if abs(off) > 1.96 * se:
                bin_noise_ok = False
    sl, sl_ci, ic, ic_ci = float(r.params[1]), ci[1], float(r.params[0]), ci[0]
    slope_ok = bool(sl_ci[0] <= 1 <= sl_ci[1])
    return {"slope": round(sl, 3), "slope_ci": [round(float(sl_ci[0]), 3), round(float(sl_ci[1]), 3)],
            "intercept": round(ic, 3), "intercept_ci": [round(float(ic_ci[0]), 3), round(float(ic_ci[1]), 3)],
            "worst_bin_pts": round(100 * worst, 1), "worst_bin_n": worst_n,
            # current rule (definition of done item 2): slope interval contains 1, |intercept| <= 0.10, no 100+ bin
            # off by more than 5 points
            "pass_current_rule": bool(slope_ok and abs(ic) <= 0.10 and abs(worst) <= 0.05),
            # noise-aware version put to Eric: slope interval contains 1 and intercept interval contains 0 (bins: each
            # 100+ bin within its own 95% binomial band, reported separately)
            "pass_noise_aware": bool(slope_ok and ic_ci[0] <= 0 <= ic_ci[1]),
            # item 2 as Eric amended it on Dec 12 2026: slope interval contains 1, intercept interval contains 0, and
            # no 100+ game bin off by more than 5 points (the bin rule unchanged; Model Reviewer N5)
            "pass_amended": bool(slope_ok and ic_ci[0] <= 0 <= ic_ci[1] and abs(worst) <= 0.05),
            "bins_within_noise": bin_noise_ok}


def score(T, c, label=""):
    """Test-season scores of a configuration against the current model, the plain rating and simple baselines."""
    y = T.y.values; out = {}
    Mn, Mo = margins(T, c), old_margins(T)
    Ln, Lo = avg_ll(Mn, y), avg_ll(Mo, y)
    Pn, Po = norm.cdf(Mn / SIGMA).mean(0), norm.cdf(Mo / SIGMA).mean(0)
    p_plain = norm.cdf(T.m_raw.values / SIGMA)
    groups = [(s, T.season.values == s) for s in TEST] + [("2023-2026", np.isin(T.season.values, TEST[:-1])),
                                                          ("all_test", np.isin(T.season.values, TEST))]
    for g, m in groups:
        if not m.any():
            continue
        r = {"n": int(m.sum()), "ll_new": round(float(Ln[m].mean()), 5), "ll_current": round(float(Lo[m].mean()), 5),
             "diff_vs_current": boot(Ln[m] - Lo[m]),
             "per_draw_diff": [round(float((ll(norm.cdf(Mn[j][m] / SIGMA), y[m]) - ll(norm.cdf(Mo[j][m] / SIGMA), y[m])).mean()), 4)
                               for j in range(NDR)],
             "diff_vs_plain_rating": boot(Ln[m] - ll(p_plain[m], y[m])),
             "brier_new": round(float(((Pn[m] - y[m]) ** 2).mean()), 5), "brier_current": round(float(((Po[m] - y[m]) ** 2).mean()), 5),
             "brier_diff": boot(((norm.cdf(Mn[:, m] / SIGMA) - y[m]) ** 2).mean(0) - ((norm.cdf(Mo[:, m] / SIGMA) - y[m]) ** 2).mean(0)),
             "rmse_new": round(float(np.sqrt(((Mn[:, m] - T.margin.values[m]) ** 2).mean())), 3),
             "rmse_current": round(float(np.sqrt(((Mo[:, m] - T.margin.values[m]) ** 2).mean())), 3),
             "baselines_ll": {"coin": 0.69315, "home_team": round(float(ll(np.full(m.sum(), HOME_RATE), y[m]).mean()), 5),
                              "plain_rating": round(float(ll(p_plain[m], y[m]).mean()), 5)},
             "calibration_new": calib(Pn[m], y[m]), "calibration_current": calib(Po[m], y[m])}
        sp = T.spread.values[m]; k = ~np.isnan(sp)
        if k.sum() > 100:
            pm = norm.cdf(sp[k] / 12.0)
            r["market_sd12"] = {"n": int(k.sum()), "ll_market": round(float(ll(pm, y[m][k]).mean()), 5),
                                "ll_new": round(float(Ln[m][k].mean()), 5), "new_minus_market": boot(Ln[m][k] - ll(pm, y[m][k])),
                                "sd_logit_new": round(float(np.std(np.log(Pn[m][k] / (1 - Pn[m][k])))), 3),
                                "sd_logit_market": round(float(np.std(np.log(pm / (1 - pm)))), 3)}
        r["draws_excluding_a_loss"] = int(sum(boot(ll(norm.cdf(Mn[j][m] / SIGMA), y[m]) - ll(norm.cdf(Mo[j][m] / SIGMA), y[m]), B=1500)[2] < 0
                                              for j in range(NDR)))
        out[str(g)] = r
    return out


def paired(T, c1, c2):
    """Per test season and pooled: config c1 minus c2, draw-averaged log loss."""
    y = T.y.values
    d = avg_ll(margins(T, c1), y) - avg_ll(margins(T, c2), y)
    res = {}
    for g, m in [(s, T.season.values == s) for s in TEST] + [("all_test", np.isin(T.season.values, TEST)),
                                                             ("dev", np.isin(T.season.values, DEV))]:
        res[str(g)] = boot(d[m])
    return res


def show(nm, sc):
    print(f"--- {nm}")
    for g, r in sc.items():
        c = r["calibration_new"]
        print(f"  {g:9s} n={r['n']:5d} new {r['ll_new']:.4f} cur {r['ll_current']:.4f} diff {r['diff_vs_current']} "
              f"draws<0 {r['draws_excluding_a_loss']}/10 | slope {c['slope']} {c['slope_ci']} int {c['intercept']} {c['intercept_ci']} "
              f"bin {c['worst_bin_pts']} rule {c['pass_current_rule']} noise {c['pass_noise_aware']}")


if __name__ == "__main__":
    sufs = sys.argv[1:] or ["_v2"]
    out = {}
    for suf in sufs:
        T = load(suf); Tdev, Ttest = T[T.season.isin(DEV)], T[T.season.isin(TEST)]
        o = {"suffix": suf, "dev_home_win_rate": round(float(Tdev.y.mean()), 4)}
        fits = {}
        for w in (0.5, 0.0, 1.0):
            for outr in ("rs", "rsq"):
                for fl in (None, "tonight", "both"):
                    c = Cfg(w=w, out=outr, floor=fl)
                    f = fit(Tdev, c); fits[f"w{w}_{outr}_{fl}"] = f
                    print(suf, f"w{w}_{outr}_{fl}", f, flush=True)
        o["dev_fits"] = fits
        out[suf] = o
    (D.CACHE / f"retest_fits{'_'.join(sufs)}.json").write_text(json.dumps(out, indent=1))
