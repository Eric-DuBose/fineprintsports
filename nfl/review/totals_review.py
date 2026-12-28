"""Expected totals and score picks: choose the settings, fit the coefficients, test on unseen seasons.

    python nfl/review/totals_review.py nfl/raw/games.csv

Every week is predicted from earlier weeks and last season only, with no weather (the schedule file has no forecast, so
the Wednesday preview has none). Settings are chosen on 2013-18 and never on the test seasons, 2019-26. For each season
the coefficients come from earlier seasons, then all of them are scaled by the slope of real totals on this same model's
earlier unseen predictions (it is below 1: the raw fit is too spread out). The old model is rebuilt from its formula.
Backup quarterbacks use the actual starters; a Wednesday run has the listed ones, so the gain is also shown without them.
"""
import os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")   # small matrices: threads only slow it down
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import sim as S, weekly as W

DEV, TEST = (2013, 2018), (2019, 2026)
CSV = sys.argv[1] if len(sys.argv) > 1 else "nfl/raw/games.csv"
G = pd.read_csv(CSV, low_memory=False)
for c in ("home_team", "away_team"): G[c] = G[c].replace({"OAK": "LV", "SD": "LAC", "STL": "LA"})
R = G[(G.game_type == "REG") & G.home_score.notna() & (G.season >= 2010)].copy()
LAST = int(R.season.max())
WEEKS = [(s, w, R[(R.season == s) & (R.week < w)], R[(R.season == s) & (R.week == w)]) for s in range(2010, LAST + 1) for w in sorted(R[R.season == s].week.unique())]


def inputs(lam, carry, league, upto=LAST):
    return pd.concat([S.total_inputs(G, s, d, l, lam, carry, league) for s, w, d, l in WEEKS if s <= upto]).reindex(D.index)


def old_total(s, d, l):
    _, _, off, dfn, mu = S.fit(d, S.prior_ratings(G, s))
    h, a = l.home_team.map(S.IX).to_numpy(int), l.away_team.map(S.IX).to_numpy(int)
    return pd.Series(np.clip(2 * mu + .75 * (off[h] + dfn[a] + off[a] + dfn[h]), 34, 60), index=l.index)


D = R[["season", "week", "game_id"]].copy(); D["T"] = R.home_score + R.away_score; D["M"] = R.home_score - R.away_score
D["hs"], D["as_"], D["spread"], D["market"] = R.home_score, R.away_score, R.spread_line, R.total_line
D["old"] = pd.concat([old_total(s, d, l) for s, w, d, l in WEEKS])
D["m"] = pd.concat([pd.Series(S.expected_margins(G, s, d, l, None)["m"], index=l.index) for s, w, d, l in WEEKS])
between = lambda r: D.season.between(*r)


def ols(X, y):
    return np.linalg.lstsq(np.c_[np.ones(len(X)), X], y, rcond=None)[0]


def walk(X, cols=("rate", "roof", "qb"), upto=LAST):
    """Predictions for 2013 on. raw: coefficients from earlier seasons. The scale starts once three seasons of raw predictions exist."""
    X = X.fillna(0.0)   # seasons past `upto` are never used
    A, y = X[list(cols)].to_numpy(), (D["T"] - X.base).to_numpy(); raw = pd.Series(np.nan, index=D.index); out = raw.copy(); K = 1.0
    for s in range(2013, upto + 2):
        tr, te = (D.season < s).to_numpy(), ((D.season == s) & (s <= upto)).to_numpy()
        b = ols(A[tr], y[tr]); mid = y[tr].mean(); f = lambda q: b[0] + A[q] @ b[1:]
        past = between((2013, s - 1)).to_numpy()
        if s >= 2016: K = float(np.polyfit((raw - X.base)[past], y[past], 1)[0])
        if te.any(): raw[te] = X.base[te] + f(te); out[te] = (X.base[te] + mid + K * (f(te) - mid)).clip(34, 60)
    return out, dict(b0=round(mid + K * (b[0] - mid), 2), b=np.round(K * b[1:], 2).tolist(), scale=round(K, 2))   # last pass: fitted on every season before `upto + 1`


def ci(gain, seed=1):
    """Mean paired gain with a 95% interval, resampling whole weeks."""
    wk = pd.factorize(D.loc[gain.index].season * 100 + D.loc[gain.index].week)[0]; n = wk.max() + 1
    s, c = np.bincount(wk, gain), np.bincount(wk); i = np.random.default_rng(seed).integers(0, n, (10000, n)); x = s[i].sum(1) / c[i].sum(1)
    return f"{gain.mean():+.3f} [{np.percentile(x, 2.5):+.3f}, {np.percentile(x, 97.5):+.3f}]"


mse = lambda p, r: float(((D["T"] - p)[between(r)] ** 2).mean())
def slope(p, r):
    q = between(r); x, y = p[q], D["T"][q]; b = np.polyfit(x, y, 1); se = (y - np.polyval(b, x)).std() / x.std() / len(x) ** .5
    return f"{b[0]:.2f} [{b[0] - 1.96 * se:.2f}, {b[0] + 1.96 * se:.2f}]"


print("== settings, squared error on 2013-18")
# a ridge solution is linear in the start it is pulled toward, so two carries give every carry exactly
LAMS, CARRY, LEAGUE = (8, 15, 25), (0, .2, .35, .5, .65), (0, 20, 40, 80)
r0 = {l: inputs(l, 0, 0, DEV[1]) for l in LAMS}; r1 = {l: inputs(l, 1, 0, DEV[1]).rate for l in LAMS}; base = {g: inputs(15, 0, g, DEV[1]).base for g in LEAGUE}
grid = {(l, c, g): mse(walk(r0[l].assign(base=base[g], rate=r0[l].rate + c * (r1[l] - r0[l].rate)), upto=DEV[1])[0], DEV) for l in LAMS for c in CARRY for g in LEAGUE}
best = min(grid, key=grid.get)
for k in sorted(grid, key=grid.get)[:6]: print("  ridge %g, carry %g, league games %g: %.2f" % (*k, grid[k]))
X = inputs(*best); new, _ = walk(X); noqb, _ = walk(X, ("rate", "roof"))
print("chosen", best, "| old model", round(mse(D.old, DEV), 2))
print(f"production coefficients, fitted on 2010-{LAST - 1}:", walk(X, upto=LAST - 1)[1])

print("\n== expected totals on unseen seasons, 2019-26:", int(between(TEST).sum()), "games")
for nm, p in (("old", D.old), ("new", new), ("new, no quarterback input", noqb), ("betting total", D.market)):
    sd = p[between(TEST)].groupby(D.season).std().mean()
    print(f"  {nm:26s} RMSE {mse(p, TEST) ** .5:.3f}  avg miss {(D['T'] - p)[between(TEST)].abs().mean():.3f}  spread within a season {sd:.2f}  slope {slope(p, TEST)}  bias {(D['T'] - p)[between(TEST)].mean():+.2f}")
for nm, p in (("new", new), ("no quarterback input", noqb)):
    print(f"  squared-error gain over old, {nm}: {ci(((D['T'] - D.old) ** 2 - (D['T'] - p) ** 2)[between(TEST)])}")
for s in range(TEST[0], LAST + 1):
    print(f"  {s}: gain {mse(D.old, (s, s)) - mse(new, (s, s)):+.1f}  slope {slope(new, (s, s))}  bias {ci((D['T'] - new)[between((s, s))])}")
prev = X.copy()   # stand-in for a Wednesday listing: whoever started the team's last game
for s, w, d, l in WEEKS:
    if s < TEST[0] or not len(d): continue
    x = pd.concat([d[["week", f"{z}_team", f"{z}_qb_id"]].set_axis(["w", "t", "q"], axis=1) for z in ("home", "away")]).sort_values("w").groupby("t").q.last()
    prev.loc[l.index, "qb"] = S.total_inputs(G, s, d, l.assign(home_qb_id=l.home_team.map(x), away_qb_id=l.away_team.map(x)), *best).qb
swap = new.copy()
for s in range(TEST[0], LAST + 1):   # same fitted weights, only the quarterback input changes
    q = between((s, s)); wt = walk(X, upto=s - 1)[1]["b"][2]; swap[q] = (new + wt * (prev.qb - X.qb))[q].clip(34, 60)
print("  squared-error gain over old, last game's starter as the listing:", ci(((D["T"] - D.old) ** 2 - (D["T"] - swap) ** 2)[between(TEST)]))
bare, _ = walk(X, ("rate",)); print("  squared-error gain over old, scoring ratings only (no roof, no quarterback):", ci(((D["T"] - D.old) ** 2 - (D["T"] - bare) ** 2)[between(TEST)]))

print("\n== score picks")
pair, team, n = W.score_freq(CSV)
P = [(w, l) for w in range(10, 60) for l in range(w)]; w_, l_ = np.array(P).T
LF = np.log([(pair.get(p, 0) + 2 * n * team.get(p[0], 1e-4) * team.get(p[1], 1e-4)) / (3 * n) for p in P])


def picks(q, t, width=None):
    """width: the new rule. None: the old one (margin give 1.5, total give 3)."""
    m, t = D.m[q].abs().to_numpy()[:, None], t[q].to_numpy()[:, None]
    if width is None: sc = LF - ((w_ - l_) - np.maximum(m, .5)) ** 2 / 4.5 - ((w_ + l_) - t) ** 2 / 18
    else: sc = np.where(np.abs((w_ - l_) - np.maximum(np.round(m * 2) / 2, .5)) <= .5, 0, -1e9) + LF - ((w_ + l_) - t) ** 2 / (2 * width ** 2)
    i = sc.argmax(1); return w_[i], l_[i]


def miss(q, a, b):
    home = (D.m[q] > 0).to_numpy()
    return pd.Series((np.abs(np.where(home, a, b) - D.hs[q]) + np.abs(np.where(home, b, a) - D.as_[q])) / 2, index=D.index[q])


def show(nm, q, a, b):
    x = D[q].assign(p=[f"{i}-{j}" for i, j in zip(a, b)]); by = x.groupby(["season", "week"]).p
    pm = np.where(x.m > 0, a - b, b - a); line = np.round(x.m * 2) / 2; c = x.M - x.spread; side = np.sign(pm - x.spread); ok = (side != 0) & (c != 0)
    print(f"  {nm:24s} miss per team {miss(q, a, b).mean():.3f}  most common pick {by.agg(lambda s: s.value_counts().iloc[0] / len(s)).mean():.0%} of a week  different scores {(by.nunique() / by.size()).mean():.0%}"
          f"  margin 3 or 4 {np.isin(a - b, [3, 4]).mean():.0%}  on the closing line {(pm == x.spread).mean():.1%}  against our own line's side {(side * np.sign(line - x.spread) == -1).mean():.1%}  spread record {(np.sign(c) == side)[ok].mean():.1%}")


dq = (between(DEV) & (D.M != 0)).to_numpy(); tq = (between(TEST) & (D.M != 0)).to_numpy()
wd = {x: miss(dq, *picks(dq, new, x)).mean() for x in (.5, .75, 1, 1.5, 2, 2.5, 3, 4, 5, 7, 10)}
print("  give on the total, miss per team on 2013-18:", {k: round(v, 4) for k, v in wd.items()}, "-> chosen", min(wd, key=wd.get))
W0 = min(wd, key=wd.get)
show("old", tq, *picks(tq, D.old)); show("old rule, new totals", tq, *picks(tq, new)); show("new rule, old totals", tq, *picks(tq, D.old, W0)); show("new", tq, *picks(tq, new, W0))
x = D[tq]; show("real finals", tq, np.maximum(x.hs, x.as_).astype(int).to_numpy(), np.minimum(x.hs, x.as_).astype(int).to_numpy())
print("  miss per team, gain:", ci(miss(tq, *picks(tq, D.old)) - miss(tq, *picks(tq, new, W0))))
