"""Model 1 review: FP-xG (nhl/game/xg.py). Writes /tmp/nhl-review/xg.md. Run from the repo root.

Part 1 uses the cached out-of-sample xG (common.oos_shots; forward-chained from 2024-25, nearest-other-seasons before).
Part 2 refits xg.fit variants (single-threaded; about 10 minutes): the window and seed checks, the model production
actually runs (all seasons, see gamedata.py:86 and live.py:117), and feature improvements tested forward on 2025-26
and 2026-27 (each trained on the three seasons before).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import numpy as np, pandas as pd, time
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
import common as C, xg

sh = C.oos_shots()
out = ["# FP-xG review", "", __doc__.strip(), ""]
FWD = [20242025, 20252026, 20262027]

def mets(y, p):
    return dict(shots=len(y), goals=int(np.sum(y)), xg=float(np.sum(p)), auc=roc_auc_score(y, p), logloss=C.logloss(y, p), brier=C.brier(y, p))

# ---------- Part 1a: season metrics and baselines ----------
rows = []
for s in C.SEASONS:
    d = sh[sh.season == s]
    tr = sh[sh.season.isin(C.train_seasons(s))]
    base_rate = tr.goal.mean()
    lr = LogisticRegression(max_iter=1000).fit(np.c_[tr.dist, tr.angle, np.log1p(tr.dist)], tr.goal)
    p_lr = lr.predict_proba(np.c_[d.dist, d.angle, np.log1p(d.dist)])[:, 1]
    m = mets(d.goal.values, d.xg.values)
    rows.append(dict(season=C.label(s), scheme="forward" if s in FWD else "nearest seasons", **m,
                     ratio=m["xg"] / m["goals"], auc_distangle=roc_auc_score(d.goal, p_lr), ll_distangle=C.logloss(d.goal, p_lr),
                     ll_baserate=C.logloss(d.goal, np.full(len(d), base_rate))))
T = pd.DataFrame(rows)
out += ["## Out-of-sample accuracy by season", "", C.md_table(T, "{:.4f}"), ""]

# ---------- Part 1b: calibration slices (forward-chained seasons only) ----------
F = sh[sh.season.isin(FWD)].copy()
F["dist_bin"] = pd.cut(F.dist, [0, 10, 20, 30, 40, 60, 200], include_lowest=True).astype(str)
F["state"] = np.where(F.empty_net, "empty net", np.where((F.own_sk == 1) & (F.opp_sk == 0), "penalty shot",
             np.where(F.own_sk > F.opp_sk, "more skaters", np.where(F.own_sk < F.opp_sk, "fewer skaters", "even"))))
F["stype"] = F.shot_type.fillna("unknown").where(F.shot_type.isin(["wrist", "snap", "slap", "backhand", "tip-in", "deflected", "wrap-around"]), "other")
def slice_tab(col):
    t = F.groupby(col).agg(shots=("goal", "size"), goals=("goal", "sum"), xg=("xg", "sum")).reset_index()
    t["goals_per_xg"] = t.goals / t.xg
    # 95% interval for goals/xG from Poisson-binomial variance
    var = F.groupby(col).xg.apply(lambda p: float(np.sum(p * (1 - p)))).values
    t["lo"] = (t.xg - 1.96 * np.sqrt(var)) / t.xg; t["hi"] = (t.xg + 1.96 * np.sqrt(var)) / t.xg
    t["goals"] = t.goals.astype(int)
    return t
out += ["## Calibration slices, 2024-25 to 2026-27 (forward-chained)", "",
        "goals_per_xg is actual goals over predicted; lo and hi bound the ratio a perfectly calibrated model would show 95% of the time.", ""]
for col, lab in (("dist_bin", "Distance (feet)"), ("stype", "Shot type"), ("state", "Manpower"), ("rebound", "Rebound flag"), ("rush", "Rush flag (as coded)"), ("period", "Period")):
    out += [f"### {lab}", "", C.md_table(slice_tab(col).rename(columns={col: lab}), "{:.3f}"), ""]
cal = C.cal_table(F.goal, F.xg, [0, .02, .05, .1, .15, .2, .3, .5, 1]).reset_index(); cal["bin"] = cal["bin"].astype(str)
out += ["### By predicted probability", "", C.md_table(cal, "{:.3f}"), ""]

# ---------- Part 1c: team level: reliability and prediction of future goals ----------
nonen = sh[~sh.empty_net]
res = C.results()
def team_games(d5=False):
    s = nonen[nonen.situation == 1551] if d5 else nonen
    gx = s.groupby(["game_id", "team_id"]).agg(xf=("xg", "sum"), gf=("goal", "sum"))
    att = C.events()
    att = att[att.type.isin(["shot-on-goal", "missed-shot", "goal", "blocked-shot"]) & (att.period_type != "SO")]
    if d5: att = att[att.situation == 1551]
    cf = att.groupby(["game_id", "team_id"]).size().rename("cf")
    gx = gx.join(cf, how="outer").fillna(0).reset_index()
    tot = gx.groupby("game_id")[["xf", "gf", "cf"]].transform("sum")
    gx["xa"], gx["ga"], gx["ca"] = tot.xf - gx.xf, tot.gf - gx.gf, tot.cf - gx.cf
    gx["season"] = res.season.reindex(gx.game_id).values
    gx["pts"] = 0.0
    r = res.reindex(gx.game_id)
    home = (r.home_id.values == gx.team_id.values)
    win = np.where(home, r.home_win.values, 1 - r.home_win.values)
    gx["pts"] = 2 * win + (1 - win) * (r.decision.values != "REG")
    return gx.sort_values(["season", "team_id", "game_id"])
rel_rows = []
for d5, lab in ((True, "5v5"), (False, "all situations, no empty net")):
    tg = team_games(d5)
    tg = tg[tg.season < C.CUR]
    tg["k"] = tg.groupby(["season", "team_id"]).cumcount()
    def share(d, f, a): return d[f].sum() / (d[f].sum() + d[a].sum())
    recs = []
    for (s, t), d in tg.groupby(["season", "team_id"]):
        odd, even = d[d.k % 2 == 1], d[d.k % 2 == 0]
        h1, h2 = d[d.k < 41], d[d.k >= 41]
        recs.append(dict(xs_o=share(odd, "xf", "xa"), xs_e=share(even, "xf", "xa"), gs_o=share(odd, "gf", "ga"), gs_e=share(even, "gf", "ga"),
                         cs_o=share(odd, "cf", "ca"), cs_e=share(even, "cf", "ca"),
                         xs_1=share(h1, "xf", "xa"), gs_1=share(h1, "gf", "ga"), cs_1=share(h1, "cf", "ca"), gs_2=share(h2, "gf", "ga"),
                         p_1=h1.pts.mean() / 2, p_2=h2.pts.mean() / 2))
    R = pd.DataFrame(recs)
    rng = np.random.default_rng(3)
    def ci(a, b, n=2000):
        v = [np.corrcoef(R[a].values[i], R[b].values[i])[0, 1] for i in (rng.integers(0, len(R), len(R)) for _ in range(n))]
        return np.percentile(v, 2.5), np.percentile(v, 97.5)
    for name, a, b in (("xG share, odd vs even games", "xs_o", "xs_e"), ("goal share, odd vs even games", "gs_o", "gs_e"),
                       ("shot-attempt share, odd vs even games", "cs_o", "cs_e"),
                       ("first-half xG share -> second-half goal share", "xs_1", "gs_2"), ("first-half goal share -> second-half goal share", "gs_1", "gs_2"),
                       ("first-half attempt share -> second-half goal share", "cs_1", "gs_2"), ("first-half xG share -> second-half points %", "xs_1", "p_2"),
                       ("first-half points % -> second-half points %", "p_1", "p_2")):
        lo, hi = ci(a, b)
        rel_rows.append(dict(scope=lab, measure=name, team_seasons=len(R), r=np.corrcoef(R[a], R[b])[0, 1], lo=lo, hi=hi))
out += ["## Team level, 2021-22 to 2025-26 (160 team-seasons)", "",
        "Split-half reliability (odd vs even games) and prediction of the second half of the season (games 42 to 82) from the first 41. "
        "r is the Pearson correlation across team-seasons, with a 95% bootstrap interval.", "", C.md_table(pd.DataFrame(rel_rows), "{:.3f}"), ""]
C.write("xg.md", "\n".join(out))   # part 1 saved; part 2 appends

# ---------- Part 2: refits ----------
def fit_feats(df, feats, seed=7, lgb=False):
    if lgb:
        import lightgbm
        m = lightgbm.LGBMClassifier(n_estimators=600, learning_rate=0.03, num_leaves=31, min_child_samples=120, reg_lambda=1.0,
                                    subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=seed, verbose=-1, n_jobs=1)
        return m.fit(df[feats].astype(float), df.goal)
    mono = [-1 if f == "dist" else 0 for f in feats]
    m = HistGradientBoostingClassifier(max_iter=800, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=120, l2_regularization=1.0,
                                       monotonic_cst=mono, early_stopping=True, validation_fraction=0.1, n_iter_no_change=40, random_state=seed)
    return m.fit(df[feats].astype(float), df.goal)

S = C.shots().copy()
pz = C.prev_zone_shooter_view(S)
S["rush_fix"] = ((S.dt <= 4) & pz.isin(["N", "D"])).astype(int)
for z in ("O", "N", "D"): S["pz_" + z] = (pz == z).astype(int)
S["xa_pulled"] = ((S.own_sk > S.opp_sk) & ~S.empty_net & (S.own_sk - S.opp_sk == 1) & (S.own_sk == 6)).astype(int)
base = list(xg.FEATS)
VARIANTS = {
    "v1 as shipped": (base, {}),
    "rush flag fixed": ([f if f != "rush" else "rush_fix" for f in base], {}),
    "rush fixed + shooter-view previous zone": ([f if f != "rush" else "rush_fix" for f in base] + ["pz_O", "pz_N", "pz_D"], {}),
    "no score state": ([f for f in base if f != "score_diff"], {}),
    "LightGBM, same features": (base, {"lgb": True}),
}
t0 = time.time(); vrows = []; preds = {}
for name, (feats, kw) in VARIANTS.items():
    ys, ps = [], []
    for s in (20252026, 20262027):
        tr = S[S.season.isin(C.train_seasons(s))]; te = S[S.season == s]
        m = fit_feats(tr, feats, **kw); p = m.predict_proba(te[feats].astype(float))[:, 1]
        ys.append(te.goal.values); ps.append(p)
        preds[(name, s)] = p
    y, p = np.concatenate(ys), np.concatenate(ps)
    vrows.append(dict(variant=name, **{k: v for k, v in mets(y, p).items() if k in ("shots", "auc", "logloss", "brier")}))
    print(f"  variant {name}: {time.time() - t0:.0f}s", flush=True)
V = pd.DataFrame(vrows)
V["d_logloss_x1000"] = 1000 * (V.logloss - V.logloss.iloc[0])
# paired bootstrap for each variant vs shipped, by game
yall = np.concatenate([S[S.season == s].goal.values for s in (20252026, 20262027)])
gid = np.concatenate([S[S.season == s].game_id.values for s in (20252026, 20262027)])
def ll_vec(p): p = np.clip(p, 1e-12, 1 - 1e-12); return -(yall * np.log(p) + (1 - yall) * np.log(1 - p))
base_ll = ll_vec(np.concatenate([preds[("v1 as shipped", s)] for s in (20252026, 20262027)]))
ug, inv = np.unique(gid, return_inverse=True)
rng = np.random.default_rng(5)
cis = []
for name in VARIANTS:
    d = ll_vec(np.concatenate([preds[(name, s)] for s in (20252026, 20262027)])) - base_ll
    gsum = np.bincount(inv, d); gcnt = np.bincount(inv)
    bs = []
    for _ in range(1000):
        k = rng.integers(0, len(ug), len(ug)); bs.append(gsum[k].sum() / gcnt[k].sum())
    cis.append(f"{1000 * np.percentile(bs, 2.5):+.3f} to {1000 * np.percentile(bs, 97.5):+.3f}")
V["95% interval (x1000, by game)"] = cis
out += ["## Feature and learner variants (trained on the three prior seasons, scored on 2025-26 and 2026-27)", "", C.md_table(V, "{:.4f}"), ""]
C.write("xg.md", "\n".join(out))

# window, seed, and the production (all-seasons) model on 2026-27
te = S[S.season == C.CUR]
ref = sh[sh.season == C.CUR].xg.values                         # shipped recipe, out of sample
wrows = []
for lab, seas in (("2 seasons (2024-26)", [20242025, 20252026]), ("3 seasons (2023-26), documented", [20232024, 20242025, 20252026]),
                  ("4 seasons (2022-26)", [20222023, 20232024, 20242025, 20252026]), ("all 5 prior seasons (2021-26)", C.SEASONS[:-1])):
    m = fit_feats(S[S.season.isin(seas)], base); p = m.predict_proba(te[base].astype(float))[:, 1]
    wrows.append(dict(training=lab, **{k: v for k, v in mets(te.goal.values, p).items() if k in ("auc", "logloss", "xg")}))
    print("  window", lab, flush=True)
out += ["## Training window, scored on 2026-27", "", C.md_table(pd.DataFrame(wrows), "{:.4f}"), ""]
seed_p = []
for seed in (1, 2, 3):
    m = fit_feats(S[S.season.isin(C.train_seasons(C.CUR))], base, seed=seed); seed_p.append(m.predict_proba(te[base].astype(float))[:, 1])
seed_p = np.array([ref] + seed_p)
gx = pd.DataFrame(seed_p.T, index=te.index).assign(game_id=te.game_id.values, team_id=te.team_id.values).groupby(["game_id", "team_id"]).sum()
out += ["## Seed stability (2026-27, four seeds of the documented recipe)", "",
        f"Per shot: mean SD across seeds {seed_p.std(0).mean():.4f} (mean xG per shot {ref.mean():.4f}). Per team-game xG: mean SD {gx.std(1).mean():.3f}, largest {gx.std(1).max():.3f}. "
        f"Season log loss by seed: {', '.join(f'{C.logloss(te.goal, p):.4f}' for p in seed_p)}.", ""]
# production as actually run: all seasons including the current one (game itself excluded in production; in-sample here)
m_all = fit_feats(S, base); p_all = m_all.predict_proba(te[base].astype(float))[:, 1]
d = pd.DataFrame({"doc": ref, "prod": p_all, "game_id": te.game_id.values, "team_id": te.team_id.values, "en": te.empty_net.values})
d = d[~d.en]
gg = d.groupby(["game_id", "team_id"])[["doc", "prod"]].sum()
gd = gg.reset_index(); 
both = gd.groupby("game_id")
xg_lead_flip = 0; n_g = 0
for gid_, q in both:
    if len(q) == 2:
        n_g += 1; xg_lead_flip += np.sign(q.doc.iloc[0] - q.doc.iloc[1]) != np.sign(q["prod"].iloc[0] - q["prod"].iloc[1])
out += ["## The model production runs vs the documented model (2026-27, no empty net)", "",
        "gamedata.py:86 and live.py:117 fit xg.fit on every season in the data (2021-22 to date, about 600,000 shots), not the documented three-season window.",
        f"Per team-game xG, production minus documented: mean {np.mean(gg['prod'] - gg.doc):+.3f}, mean absolute {np.mean(np.abs(gg['prod'] - gg.doc)):.3f}, "
        f"largest {np.max(np.abs(gg['prod'] - gg.doc)):.3f}. The team with more xG differs in {xg_lead_flip} of {n_g} games.", ""]
pd.to_pickle(dict(p_all=p_all, idx=te.index), C.CACHE / "xg_allseasons_cur.pkl")
C.write("xg.md", "\n".join(out))

# finishing model (kept separate from xG): shooter goals vs xG in prior seasons, shrunk, as a log-odds offset
def finishing(test_season, k):
    hist = sh[sh.season.isin(C.train_seasons(test_season)) & ~sh.empty_net]
    f = hist.groupby("p1").agg(g=("goal", "sum"), x=("xg", "sum"))
    ratio = (f.g + k) / (f.x + k)
    t = sh[(sh.season == test_season)]
    off = np.log(t.p1.map(ratio).fillna(1.0).clip(0.5, 2.0))
    p = 1 / (1 + np.exp(-(np.log(t.xg / (1 - t.xg)) + off)))
    p = np.where(t.empty_net, t.xg, p)
    return C.logloss(t.goal, t.xg), C.logloss(t.goal, p)
frows = []
for k in (10, 25, 50, 100, 200):
    a, b = finishing(20252026, k); c, e = finishing(20262027, k)
    frows.append(dict(prior_xg=k, ll_2025_26=b, gain_2025_26_x1000=1000 * (a - b), ll_2026_27=e, gain_2026_27_x1000=1000 * (c - e)))
out += ["## Finishing model (separate from xG): shooter's prior goals over xG, shrunk with k xG of league-average prior", "",
        "Offset on the log-odds scale, clipped to a factor of 0.5 to 2. Gain is the drop in shot-level log loss, times 1,000.", "",
        C.md_table(pd.DataFrame(frows), "{:.4f}"), ""]
C.write("xg.md", "\n".join(out))
