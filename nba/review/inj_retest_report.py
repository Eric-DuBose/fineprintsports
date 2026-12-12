"""Scores for the Dec 12 response to the Model Reviewer (docs/whitepapers/review/nba-injuries.md). Needs the tables
inj_retest.py describes. Every K is fitted on the development seasons with production-like inputs (ten simulated
reports, draw-averaged); test seasons are scored once.

  python nba/review/inj_retest_report.py SUFFIX W   (SUFFIX: the revised roster's tables, _v2s; W: the value's
                                                     plus-minus share, 0 = Game Score only, the shipped value)
                                                     -> /tmp/nba-inj/retest_report.json
"""
import json, sys
import numpy as np
from scipy.stats import norm
import statsmodels.api as sm

import inj_retest as R
import inj_data as D

SUF = sys.argv[1] if len(sys.argv) > 1 else "_v2s"
W = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
out = {}
Ta = R.load("_v2"); Tr = R.load(SUF) if SUF != "_v2" else Ta
assert (Ta.game_id.values == Tr.game_id.values).all()
dev_a, dev_r = Ta[Ta.season.isin(R.DEV)], Tr[Tr.season.isin(R.DEV)]
test_a, test_r = Ta[Ta.season.isin(R.TEST)], Tr[Tr.season.isin(R.TEST)]
R.HOME_RATE = float(dev_r.y.mean())


def fitted(T, **kw):
    c = R.Cfg(**kw); f = R.fit(T, c); c.update(kr=f["kr"], kt=f["kt"]); c["dev_logloss"] = f["dev_logloss"]; return c


A = R.Cfg(w=0.5, out="rs", kr=1.3, kt=0.9, name="v3 as reviewed (K 1.3/0.9, Out 1, roster as reviewed)")
B = fitted(dev_a, w=0.5, out="rs", name="v3, K refit production-like")
C = fitted(dev_r, w=W, out="rsq", name=f"v3 revised ({SUF}, value w={W}, Out 0.86 after 5+ missed, K refit)")
Dg = fitted(dev_r, w=0.5 if W == 0.0 else 0.0, out="rsq", name="the other value (blend or Game Score only), own K")
Dr = fitted(dev_r, w=1.0, out="rsq", name="plus-minus only, same framework, own K")
out["configs"] = {k: dict(v) for k, v in dict(A=A, B=B, C=C, Dg=Dg, Dr=Dr).items()}
print(json.dumps(out["configs"], indent=1), flush=True)

for k, c, T in (("A", A, test_a), ("B", B, test_a), ("C", C, test_r), ("Dg", Dg, test_r)):
    out[f"score_{k}"] = R.score(T, c); R.show(c["name"], out[f"score_{k}"])

# streaks only (no report) and oracle, revised model against the current one
for scn in ("proxyq", "oracle"):
    y = test_r.y.values
    Mn = R.margins(test_r, C, draws=[scn]); Mo = R.old_margins(test_r, draws=[scn])
    d = R.avg_ll(Mn, y) - R.avg_ll(Mo, y); res = {}
    for g, m in [(s, test_r.season.values == s) for s in R.TEST] + [("all_test", np.ones(len(y), bool))]:
        res[str(g)] = R.boot(d[m])
    out[f"C_vs_current_{scn}"] = res; print("C vs current,", scn, res, flush=True)

# paired comparisons on the same games (draw-averaged)
def pair(T1, c1, T2, c2):
    y = T1.y.values
    d = R.avg_ll(R.margins(T1, c1), y) - R.avg_ll(R.margins(T2, c2), y); res = {}
    for g, m in [(s, T1.season.values == s) for s in R.TEST] + [("all_test", np.ones(len(y), bool))]:
        res[str(g)] = R.boot(d[m])
    return res


out["B_minus_A"] = pair(test_a, B, test_a, A); print("B - A", out["B_minus_A"])
out["C_minus_A"] = pair(test_r, C, test_a, A); print("C - A", out["C_minus_A"])
out["C_minus_B"] = pair(test_r, C, test_a, B); print("C - B", out["C_minus_B"])
out["C_minus_Dg"] = pair(test_r, C, test_r, Dg); print("C - the other value", out["C_minus_Dg"])
out["C_minus_RAPMonly"] = pair(test_r, C, test_r, Dr); print("C - RAPM only", out["C_minus_RAPMonly"])
Cq1 = R.Cfg(**{k: C[k] for k in ("w", "floor", "kr", "kt", "cap")}, out="rs")
out["C_minus_C_with_Out1"] = pair(test_r, C, test_r, Cq1); print("Out 0.86 vs Out 1 (same K)", out["C_minus_C_with_Out1"])
Cnc = R.Cfg(**{k: C[k] for k in ("w", "out", "floor", "kr", "kt")}, cap=None)
out["C_nocap_minus_C"] = pair(test_r, Cnc, test_r, C); print("no cap - cap", out["C_nocap_minus_C"], flush=True)

# 2024-25: ablations for C (against the current model) and realized coefficients by season
abl = {}
for nm, kr, kt in (("refit_only", C["kr"], 0.0), ("tonight_only", 0.0, C["kt"]), ("both", C["kr"], C["kt"]), ("neither", 0.0, 0.0)):
    y = test_r.y.values; Mn = R.margins(test_r, C, kr=kr, kt=kt); Mo = R.old_margins(test_r)
    d = R.avg_ll(Mn, y) - R.avg_ll(Mo, y)
    abl[nm] = {str(s): R.boot(d[test_r.season.values == s]) for s in R.TEST}
out["ablation_C"] = abl; print("ablation", json.dumps(abl), flush=True)
coef = {}
Tall = R.load(SUF)
for s in range(2018, 2028):
    X = Tall[Tall.season == s]
    gh, ga = R.gaps(X, C, 1)
    r = sm.OLS(X.margin.values - X.m_raw.values, np.c_[-R.mz(X, C), np.clip(gh - ga, -12, 12)]).fit()
    coef[s] = {"refit": [round(float(r.params[0]), 2), round(float(r.bse[0]), 2)],
               "tonight": [round(float(r.params[1]), 2), round(float(r.bse[1]), 2)]}
out["realized_coefficients_draw1"] = coef; print("coef", coef, flush=True)

# stability: leave one development season out; free scale on dev
loso = {}
for s in R.DEV:
    f = R.fit(dev_r[dev_r.season != s], C); loso[s] = (f["kr"], f["kt"])
out["leave_one_dev_season_out"] = loso
yv = dev_r.y.values; Mdev = R.margins(dev_r, C)
grid = np.arange(10.5, 13.01, 0.1)
Ls = [R.avg_ll(Mdev, yv, sd).mean() for sd in grid]
out["dev_best_sigma"] = round(float(grid[int(np.argmin(Ls))]), 1)
print("loso", loso, "best dev sigma", out["dev_best_sigma"], flush=True)

# swings this season (item 3), pooled over draws, on an even game
X = test_r[test_r.season == 2027]
ton, both = [], []
for j in range(1, R.NDR + 1):
    gh, ga = R.gaps(X, C, j); t = C["kt"] * np.clip(gh - ga, -12, 12); ton.append(t); both.append(t - C["kr"] * R.mz(X, C))
ton, both = np.concatenate(ton), np.concatenate(both); refit = -C["kr"] * R.mz(X, C)
sw = {}
for nm, x in (("tonight", ton), ("refit", refit), ("both", both)):
    lo, hi = np.percentile(x, [1, 99])
    sw[nm] = [round(float(lo), 2), round(float(hi), 2), round(100 * (norm.cdf(lo / 11.5) - .5), 1), round(100 * (norm.cdf(hi / 11.5) - .5), 1)]
out["swings_2026_27"] = sw; print("swings", sw)
gh, ga = R.gaps(test_r, C, 1)
out["max_team_pair_gap_test"] = round(float(np.abs(gh - ga).max()), 2)

# market: points of ESPN's closing spread per point of the availability term (draw 1 and streaks only)
Y = test_r[test_r.spread.notna()]; Ya = Tall[Tall.spread.notna()]
mk = {}
for scn in (1, "proxyq"):
    gh, ga = R.gaps(Ya, C, scn)
    term = C["kt"] * np.clip(gh - ga, -12, 12) - C["kr"] * R.mz(Ya, C)
    r = sm.OLS(Ya.spread.values, sm.add_constant(np.c_[Ya.m_raw, term])).fit()
    mk[str(scn)] = [round(float(r.params[2]), 3), round(float(r.bse[2]), 3), int(len(Ya))]
out["market_slope"] = mk; print("market slope", mk)
(D.CACHE / f"retest_report{SUF}_w{W}.json").write_text(json.dumps(out, indent=1, default=str))
