"""Model 2 review: pregame win chance (nhl/game/pregame.py, shown on the tonight card and used by gotn.py closeness).
Writes /tmp/nhl-review/pregame.md and caches walk-forward probabilities for wp_review.py.

Walk-forward, every season 2021-22 to 2026-27: team ratings use only games before the one predicted (same season),
and each model is refit every 16 games (about one night) on games before the prediction. xG is out of sample
(common.oos_shots). Scored games: both teams have 8+ games and the production model has 100+ training games
(roughly mid-November on). Every model and baseline is scored on exactly the same games.

Models
  prod        the production recipe: rating = 0.6 x 5v5 xG share (season) + 0.4 x last 10; logistic on the home-away
              gap, intercept = home ice, fit on this season's games only, sklearn C = 1.0 (as pregame.fit).
  prod_noC    same, without the L2 penalty (C = 1e6).
  pts_lr      baseline: logistic on the points-percentage gap (same refits).
  goal_lr     baseline: logistic on the goal-share gap.
  pooled      prod features, fit on all earlier games including earlier seasons (no penalty).
  shrunk      5v5 xG share shrunk toward last season's share (regressed halfway to .500), prior weight m xG;
              logistic fit pooled.
  multi       shrunk xG share gap + points-% gap + starter goalie edge (shrunk GSAx per shot, two seasons back),
              fit pooled.
Baselines without fitting: coin flip; home team at the home win rate of all earlier games; better points % (accuracy).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import os, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
import common as C

M_PRIOR = float(os.environ.get("M_PRIOR", "20"))
BLOCK = 16

sh = C.oos_shots()
res = C.results()

# ---------- team-game table ----------
s5 = sh[sh.situation == 1551]
x5 = s5.groupby(["game_id", "team_id"]).xg.sum().unstack(fill_value=0.0) if False else s5.groupby(["game_id", "team_id"]).xg.sum()
xall = sh[~sh.empty_net].groupby(["game_id", "team_id"]).xg.sum()
g = res.reset_index().rename(columns={"game_id": "gid"}) if "game_id" not in res.columns else res.copy()
g = res.copy(); g["gid"] = g.index
g["xh"] = [x5.get((i, h), 0.0) for i, h in zip(g.gid, g.home_id)]
g["xa"] = [x5.get((i, a), 0.0) for i, a in zip(g.gid, g.away_id)]
g["hw"] = g.home_win
g = g.sort_values("gid").reset_index(drop=True)

# starting goalie: goalie in net for the first unblocked shot each team faced
sg = sh[sh.goalie_id.notna()].sort_values(["game_id", "idx"]).groupby(["game_id", "team_id"]).goalie_id.first()   # goalie FACING team_id's shots
g["gk_home"] = [sg.get((i, a), np.nan) for i, a in zip(g.gid, g.away_id)]   # home goalie faces away shots
g["gk_away"] = [sg.get((i, h), np.nan) for i, h in zip(g.gid, g.home_id)]

def long(g):
    a = pd.DataFrame({"gid": g.gid, "season": g.season, "team": g.home_id, "xf": g.xh, "xa": g.xa, "gf": g.hg + (g.sh > g.sa) * (g.decision == "SO"),
                      "ga": g.ag + (g.sa > g.sh) * (g.decision == "SO"), "win": g.hw, "otl": (1 - g.hw) * (g.decision != "REG"), "home": 1})
    b = pd.DataFrame({"gid": g.gid, "season": g.season, "team": g.away_id, "xf": g.xa, "xa": g.xh, "gf": g.ag + (g.sa > g.sh) * (g.decision == "SO"),
                      "ga": g.hg + (g.sh > g.sa) * (g.decision == "SO"), "win": 1 - g.hw, "otl": g.hw * (g.decision != "REG"), "home": 0})
    return pd.concat([a, b]).sort_values(["season", "team", "gid"]).reset_index(drop=True)

L = long(g)
L["pts"] = 2 * L.win + L.otl
grp = L.groupby(["season", "team"])
for c in ("xf", "xa", "gf", "ga", "pts"):
    L["c_" + c] = grp[c].cumsum() - L[c]                                  # before this game
    L["r_" + c] = grp[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum()).fillna(0)
L["n"] = grp.cumcount()
L["sea"] = L.c_xf / (L.c_xf + L.c_xa).replace(0, np.nan)
L["rec"] = L.r_xf / (L.r_xf + L.r_xa).replace(0, np.nan)
L["rating"] = 0.6 * L.sea + 0.4 * L.rec
L["ptsp"] = L.c_pts / (2 * L.n).replace(0, np.nan)
L["gshare"] = L.c_gf / (L.c_gf + L.c_ga).replace(0, np.nan)
# last season's final 5v5 xG share, regressed halfway to .500, as the prior mean
_t = L.groupby(["season", "team"])[["xf", "xa"]].sum()
fin = {k: float(v) for k, v in (_t.xf / (_t.xf + _t.xa)).items()}
prev_season = {s: C.SEASONS[i - 1] for i, s in enumerate(C.SEASONS) if i}
L["prior"] = [0.5 + 0.5 * (fin.get((prev_season.get(s), t), 0.5) - 0.5) for s, t in zip(L.season, L.team)]
L["shrunk"] = (L.c_xf + M_PRIOR * L.prior) / (L.c_xf + L.c_xa + M_PRIOR)

# goalie quality: shrunk GSAx per unblocked shot over everything before this game (this season and last)
shg = sh[sh.goalie_id.notna() & ~sh.empty_net][["game_id", "season", "goalie_id", "xg", "goal"]].copy()
gg = shg.groupby(["goalie_id", "game_id"]).agg(season=("season", "first"), xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size")).reset_index().sort_values(["goalie_id", "game_id"])
gg["c_gsax"] = gg.groupby("goalie_id").apply(lambda d: (d.xga - d.ga).cumsum().shift(1).fillna(0), include_groups=False).reset_index(level=0, drop=True)
gg["c_n"] = gg.groupby("goalie_id").n.transform(lambda s: s.cumsum().shift(1).fillna(0))
K_SHOTS = 1500.0                                                          # shrink to 0 with 1,500 shots of prior weight
gg["q"] = gg.c_gsax / (gg.c_n + K_SHOTS)                                  # goals saved per shot, shrunk
gq = gg.set_index(["game_id", "goalie_id"]).q
g["q_home"] = [gq.get((i, k), 0.0) if k == k else 0.0 for i, k in zip(g.gid, g.gk_home)]
g["q_away"] = [gq.get((i, k), 0.0) if k == k else 0.0 for i, k in zip(g.gid, g.gk_away)]

Lk = L.set_index(["gid", "team"])
for side, col in (("h", "home_id"), ("a", "away_id")):
    sub = Lk.loc[list(zip(g.gid, g[col]))]
    for c in ("rating", "n", "ptsp", "gshare", "shrunk", "sea", "rec"):
        g[f"{c}_{side}"] = sub[c].values
g["gap"] = g.rating_h - g.rating_a
g["pts_gap"] = g.ptsp_h - g.ptsp_a
g["g_gap"] = g.gshare_h - g.gshare_a
g["shr_gap"] = g.shrunk_h - g.shrunk_a
g["gk_gap"] = (g.q_home - g.q_away) * 30                                  # goals per game, about 30 unblocked shots faced
g["ok8"] = (g.n_h >= 8) & (g.n_a >= 8)

# ---------- walk-forward ----------
def lr(X, y, Cc):
    return LogisticRegression(C=Cc, max_iter=1000).fit(X, y)

MODELS = {"prod": (["gap"], 1.0, "season"), "prod_noC": (["gap"], 1e6, "season"), "pts_lr": (["pts_gap"], 1e6, "season"),
          "goal_lr": (["g_gap"], 1e6, "season"), "pooled": (["gap"], 1e6, "pooled"), "shrunk": (["shr_gap"], 1e6, "pooled"),
          "multi": (["shr_gap", "pts_gap", "gk_gap"], 1e6, "pooled"), "multi_nogk": (["shr_gap", "pts_gap"], 1e6, "pooled")}
P = {k: np.full(len(g), np.nan) for k in MODELS}
P["home_rate"] = np.full(len(g), np.nan)
coefs = []
for s in C.SEASONS:
    idx = np.where(g.season == s)[0]
    for b0 in range(0, len(idx), BLOCK):
        blk = idx[b0:b0 + BLOCK]
        first = blk[0]
        before_season = idx[idx < first]
        before_all = np.arange(first)
        P["home_rate"][blk] = g.hw.values[before_all].mean() if len(before_all) else 0.53
        for k, (feats, Cc, pool) in MODELS.items():
            tr = before_season if pool == "season" else before_all
            tr = tr[g.ok8.values[tr]] if pool == "season" else tr[g.ok8.values[tr] | (g[feats].notna().all(axis=1).values[tr] & (g.n_h.values[tr] >= 3) & (g.n_a.values[tr] >= 3))]
            tr = tr[g[feats].notna().all(axis=1).values[tr]]
            if len(tr) < 30: continue
            m = lr(g[feats].values[tr], g.hw.values[tr], Cc)
            Xb = g[feats].values[blk]
            okb = ~np.isnan(Xb).any(axis=1)
            P[k][blk[okb]] = m.predict_proba(Xb[okb])[:, 1]
            if k in ("prod", "prod_noC") and s == C.CUR:
                coefs.append((k, int(first), len(tr), float(m.coef_[0][0]), float(m.intercept_[0])))

ntrain_prod = np.array([np.nan] * len(g))
# number of production training games before each game (same-season, both teams 8+)
for s in C.SEASONS:
    idx = np.where(g.season == s)[0]
    ok = g.ok8.values[idx]
    cum = np.cumsum(ok) - ok
    ntrain_prod[idx] = cum
g["ntrain"] = ntrain_prod
score = g.ok8 & (g.ntrain >= 100) & pd.DataFrame(P).notna().all(axis=1).values
S = g[score].copy()
for k in P: S["p_" + k] = P[k][score.values]
S["p_coin"] = 0.5
S.to_pickle(C.CACHE / "pregame_wf.pkl")
# full-season probabilities for the WP prior (pooled multi model where available, else home rate)
g["p_multi"] = P["multi"]; g["p_prod"] = P["prod"]; g["p_home_rate"] = P["home_rate"]
g[["gid", "season", "p_multi", "p_prod", "p_home_rate"]].to_pickle(C.CACHE / "pregame_all.pkl")

def row(name, p, y):
    return dict(model=name, games=len(y), brier=C.brier(y, p), logloss=C.logloss(y, p), acc=float(np.mean((np.asarray(p) > .5) == y)) if name != "coin" else np.nan)

out = ["# Pregame win chance review", "", __doc__.strip(), ""]
names = ["coin", "home_rate", "pts_lr", "goal_lr", "prod", "prod_noC", "pooled", "shrunk", "multi_nogk", "multi"]
tabs = []
for s in C.SEASONS + ["all"]:
    d = S if s == "all" else S[S.season == s]
    if not len(d): continue
    for n in names:
        r = row(n, d["p_" + n], d.hw.values); r["season"] = "all" if s == "all" else C.label(s); tabs.append(r)
T = pd.DataFrame(tabs)
better = (S.ptsp_h > S.ptsp_a); tie = S.ptsp_h == S.ptsp_a
acc_better = float(((better & (S.hw == 1)) | (~better & ~tie & (S.hw == 0))).sum() / (~tie).sum())
out += ["## Results by season (walk-forward)", "", C.md_table(T[["season", "model", "games", "brier", "logloss", "acc"]], "{:.4f}"), "",
        f"Better points % picks the winner in {100 * acc_better:.1f}% of the {int((~tie).sum())} scored games without a tie in points %.", ""]
# paired bootstrap prod vs baselines (all seasons)
rng = np.random.default_rng(1)
y = S.hw.values
def boot(a, b, n=2000):
    la = -(y * np.log(S["p_" + a]) + (1 - y) * np.log(1 - S["p_" + a])).values
    lb = -(y * np.log(S["p_" + b]) + (1 - y) * np.log(1 - S["p_" + b])).values
    d = la - lb; bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n)]
    return d.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
out += ["## Paired differences in log loss (negative = first model better), all scored games, 2,000 bootstrap resamples", "", "| Comparison | Mean diff | 95% interval |", "|---|---|---|"]
for a, b in [("prod", "home_rate"), ("prod", "pts_lr"), ("prod", "coin"), ("prod_noC", "prod"), ("multi", "prod"), ("multi", "pts_lr"), ("multi", "multi_nogk"), ("shrunk", "pooled"), ("pooled", "prod_noC")]:
    m_, lo, hi = boot(a, b); out.append(f"| {a} vs {b} | {m_:+.4f} | {lo:+.4f} to {hi:+.4f} |")
out.append("")
# calibration of prod and multi
for n in ("prod", "multi"):
    t = C.cal_table(S.hw, S["p_" + n], [0, .35, .4, .45, .5, .55, .6, .65, 1]).reset_index()
    t["bin"] = t["bin"].astype(str)
    out += [f"## Calibration, {n} (all scored games)", "", C.md_table(t, "{:.3f}"), ""]
sl = []
for n in names:
    if n == "coin": continue
    pp = S["p_" + n].clip(1e-4, 1 - 1e-4); lp = np.log(pp / (1 - pp)).values.reshape(-1, 1)
    mm = LogisticRegression(C=1e6).fit(lp, S.hw)
    sl.append(dict(model=n, calibration_slope=mm.coef_[0, 0], intercept=mm.intercept_[0]))
out += ["## Calibration slope (logistic regression of the result on the model's log-odds; 1 is ideal, above 1 means too timid)", "",
        C.md_table(pd.DataFrame(sl), "{:.3f}"), "",
        f"SD of the production rating gap across scored games: {S.gap.std():.4f}. 2026-27 production range: {S[S.season == C.CUR].p_prod.min():.3f} to {S[S.season == C.CUR].p_prod.max():.3f}.", ""]
spread = S[["p_prod", "p_prod_noC", "p_multi"]].describe(percentiles=[.05, .5, .95]).T[["5%", "50%", "95%", "std"]].reset_index()
out += ["## Spread of the probabilities", "", C.md_table(spread, "{:.3f}"), ""]
cf = pd.DataFrame(coefs, columns=["model", "first_game", "n_train", "coef", "intercept"])
if len(cf):
    out += ["## 2026-27 refits: production coefficient with and without the penalty", "",
            C.md_table(cf.groupby("model").agg(first=("first_game", "min"), last=("first_game", "max"), n_last=("n_train", "max"),
                                               coef_first=("coef", "first"), coef_last=("coef", "last"), icpt_last=("intercept", "last")).reset_index(), "{:.3f}"), ""]
C.write("pregame.md", "\n".join(out))
