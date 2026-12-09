"""Model 4 review: Deserve to Win shot replay (gamedata.py replay). Writes /tmp/nhl-review/dtw.md.

DTW_H = P(G_H > G_A) + pi_OT P(G_H = G_A), G = Poisson-binomial counts over each team's unblocked non-empty-net shots.
Uses out-of-sample xG for every season (common.oos_shots). Checks:
 1. Monte Carlo (production: 10,000 replays, seed 7) vs the exact Poisson-binomial value.
 2. Replay calibration: where the actual (non-empty-net) goal difference falls in its own replay distribution
    (randomized probability integral transform). Uniform if xG were calibrated and shots independent.
 3. The test that fits a "deserved" measure: does a team's average DTW over one half of its season predict the other
    half (points %, goal share) better than its actual results do? Full seasons 2021-22 to 2025-26.
 4. Calibration against the actual winner, for reference only (not the right test for this measure).
 5. Rebound-aware replay (a rebound cannot happen if the shot before it went in).
 6. Stability: documented xG model vs the all-seasons model production runs (xg_review.py cache).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import numpy as np, pandas as pd
import common as C

sh = C.oos_shots()
res = C.results()
OT_HOME = float(res[res.decision != "REG"].home_win.mean())
ne = sh[~sh.empty_net].sort_values(["game_id", "idx"])

def pmf(p):
    f = np.array([1.0])
    for q in p:
        f = np.convolve(f, [1 - q, q])
    return f

def exact(ph, pa, ot=OT_HOME):
    fh, fa = pmf(ph), pmf(pa)
    joint = np.outer(fh, fa)                     # [i, j] = P(GH=i, GA=j)
    i, j = np.indices(joint.shape)
    return joint[i > j].sum() + ot * joint[i == j].sum(), fh, fa

def mc(ph, pa, n=10000, seed=7, ot=OT_HOME):     # gamedata.py replay, verbatim logic
    rng = np.random.default_rng(seed)
    gh = (rng.random((n, len(ph))) < ph).sum(1); ga = (rng.random((n, len(pa))) < pa).sum(1)
    return float(((gh > ga).sum() + (gh == ga).sum() * ot) / n)

rows = []
rng = np.random.default_rng(11)
for gid, g in ne.groupby("game_id"):
    hm = g.team_id == g.home_id
    ph, pa = g.xg[hm].values, g.xg[~hm].values
    d_ex, fh, fa = exact(ph, pa)
    GH, GA = int(g.goal[hm].sum()), int(g.goal[~hm].sum())
    # distribution of D = GH - GA
    dist = np.convolve(fh, fa[::-1])            # index k -> D = k - (len(fa)-1)
    off = len(fa) - 1
    cdf = np.cumsum(dist)
    k = GH - GA + off
    F_lo = cdf[k - 1] if k - 1 >= 0 else 0.0
    F_hi = cdf[k] if k < len(cdf) else 1.0
    pit = F_lo + rng.random() * (F_hi - F_lo)
    ed = ph.sum() - pa.sum(); vd = np.sum(ph * (1 - ph)) + np.sum(pa * (1 - pa))
    rows.append(dict(game_id=gid, season=g.season.iloc[0], dtw=d_ex, gh=GH, ga=GA, xh=ph.sum(), xa=pa.sum(), pit=pit, z=(GH - GA - ed) / np.sqrt(vd),
                     zh=(GH - ph.sum()) / np.sqrt(np.sum(ph * (1 - ph))), za=(GA - pa.sum()) / np.sqrt(np.sum(pa * (1 - pa)))))
D = pd.DataFrame(rows).set_index("game_id").join(res[["home_win", "decision", "home_id", "away_id"]])
D.to_pickle(C.CACHE / "dtw_exact.pkl")
out = ["# Deserve to Win review", "", __doc__.strip(), "", f"Overtime/shootout home win rate used for replayed ties (all seasons): {OT_HOME:.3f}.", ""]

# 1. Monte Carlo vs exact, 2026-27 games
cur = ne[ne.season == C.CUR]
err, seeds_sd, band_flip = [], [], 0
def band(x):   # recap.verdict_line: names a team only at 57%+; "A coin flip on the shots." names none
    lvl = 2 if max(x, 1 - x) >= .70 else 1 if max(x, 1 - x) >= .57 else 0
    return ("H" if x >= .5 else "A") if lvl else "", lvl
for i, (gid, g) in enumerate(cur.groupby("game_id")):
    hm = g.team_id == g.home_id
    ph, pa = g.xg[hm].values, g.xg[~hm].values
    m_ = mc(ph, pa)
    band_flip += band(m_) != band(D.loc[gid, "dtw"])
    err.append(m_ - D.loc[gid, "dtw"])
    if i < 60:
        seeds_sd.append(np.std([mc(ph, pa, seed=s) for s in range(20)]))
err = np.array(err) * 100
out += ["## 1. Monte Carlo error (2026-27 games)", "",
        f"Production replay (10,000, seed 7) minus exact, in percentage points: mean {err.mean():+.3f}, SD {err.std():.3f}, largest {np.abs(err).max():.2f}. "
        f"{100 * np.mean(np.abs(err) >= 0.5):.1f}% of games are off by half a point or more, so the one-decimal number on the meter (e.g. 61.4%) is not stable in its last digit. "
        f"Across 20 seeds, the SD per game averages {100 * np.mean(seeds_sd):.2f} points (60 games). "
        f"The recap verdict line (coin flip under 57%, 'had the better of it' 57 to 70%, 'carried the play' 70%+, and which team) differs between the Monte Carlo and exact values in {band_flip} of {len(err)} games.", ""]

# 2. replay calibration (PIT)
out += ["## 2. Replay calibration: where the actual goal difference falls (all seasons)", ""]
hist = np.histogram(D.pit, bins=10, range=(0, 1))[0]
out += ["Randomized PIT deciles (each should hold 10% of games): " + ", ".join(f"{100 * h / len(D):.1f}%" for h in hist) + ".",
        f"Standardized goal difference (actual minus expected, over the replay SD): mean {D.z.mean():+.3f}, SD {D.z.std():.3f} (1.000 if the replay spread is right). "
        f"Per team: SD of standardized goals {pd.concat([D.zh, D.za]).std():.3f}.",
        f"Share of games whose actual goal difference lies in the replay's central 80%: {100 * np.mean((D.pit > .1) & (D.pit < .9)):.1f}%.", ""]
bys = D.groupby("season").agg(games=("z", "size"), z_sd=("z", "std"), goals=("gh", lambda s: 0)).reset_index()
bys["goals"] = [int(D[D.season == s][["gh", "ga"]].sum().sum()) for s in bys.season]
bys["xg"] = [float(D[D.season == s][["xh", "xa"]].sum().sum()) for s in bys.season]
bys["season"] = bys.season.map(C.label)
out += [C.md_table(bys, "{:.3f}"), ""]

# 3. predictive validity, team half-seasons
Dr = D.reset_index()
L = pd.concat([pd.DataFrame({"game_id": Dr.game_id, "season": Dr.season, "team": Dr.home_id, "dtw": Dr.dtw, "win": Dr.home_win, "gf": Dr.gh, "ga": Dr.ga, "xf": Dr.xh, "xa": Dr.xa, "dec": Dr.decision}),
               pd.DataFrame({"game_id": Dr.game_id, "season": Dr.season, "team": Dr.away_id, "dtw": 1 - Dr.dtw, "win": 1 - Dr.home_win, "gf": Dr.ga, "ga": Dr.gh, "xf": Dr.xa, "xa": Dr.xh, "dec": Dr.decision})], ignore_index=True)
L["pts"] = (2 * L.win + (1 - L.win) * (L.dec != "REG")) / 2
L = L[L.season < C.CUR].sort_values(["season", "team", "game_id"])
L["k"] = L.groupby(["season", "team"]).cumcount()
recs = []
for (s, t), d in L.groupby(["season", "team"]):
    for split, a, b in (("odd/even", d[d.k % 2 == 0], d[d.k % 2 == 1]), ("first/second half", d[d.k < 41], d[d.k >= 41])):
        recs.append(dict(split=split, dtw=a.dtw.mean(), xs=a.xf.sum() / (a.xf.sum() + a.xa.sum()), pts=a.pts.mean(), win=a.win.mean(),
                         gs=a.gf.sum() / (a.gf.sum() + a.ga.sum()), y_pts=b.pts.mean(), y_gs=b.gf.sum() / (b.gf.sum() + b.ga.sum())))
R = pd.DataFrame(recs)
rng = np.random.default_rng(3)
tab = []
for split in ("odd/even", "first/second half"):
    r = R[R.split == split].reset_index(drop=True)
    for tgt, tl in (("y_pts", "other half points %"), ("y_gs", "other half goal share")):
        for pred, pl in (("dtw", "average Deserve to Win"), ("xs", "xG share"), ("pts", "points %"), ("win", "win %"), ("gs", "goal share")):
            bs = [np.corrcoef(r[pred].values[i], r[tgt].values[i])[0, 1] for i in (rng.integers(0, len(r), len(r)) for _ in range(1000))]
            dbs = [np.corrcoef(r["dtw"].values[i], r[tgt].values[i])[0, 1] - np.corrcoef(r["pts"].values[i], r[tgt].values[i])[0, 1] for i in (rng.integers(0, len(r), len(r)) for _ in range(1000))]
            tab.append(dict(split=split, target=tl, predictor=pl, r=np.corrcoef(r[pred], r[tgt])[0, 1], lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                            dtw_minus_pts=(np.mean(dbs) if pred == "dtw" else np.nan), d_lo=(np.percentile(dbs, 2.5) if pred == "dtw" else np.nan), d_hi=(np.percentile(dbs, 97.5) if pred == "dtw" else np.nan)))
out += ["## 3. Does Deserve to Win predict the rest of the season better than results?", "",
        f"{len(R) // 2} team-seasons (2021-22 to 2025-26). r is the correlation across team-seasons with a 95% bootstrap interval; "
        "dtw_minus_pts is the bootstrap difference between DTW's correlation and points %'s.", "", C.md_table(pd.DataFrame(tab), "{:.3f}"), ""]

# 4. calibration vs actual result (reference)
t = C.cal_table(D.home_win, D.dtw, [0, .2, .35, .5, .65, .8, 1]).reset_index(); t["bin"] = t["bin"].astype(str)
out += ["## 4. Against the actual winner (reference only)", "",
        f"All seasons, {len(D):,} games: Brier {C.brier(D.home_win, D.dtw):.4f} (coin 0.2500, home rate {C.brier(D.home_win, np.full(len(D), D.home_win.mean())):.4f}); "
        f"the side under 50% won {100 * np.mean((D.dtw > .5) != (D.home_win == 1)):.1f}% of games.", "", C.md_table(t, "{:.3f}"), ""]
from sklearn.metrics import roc_auc_score
bys = pd.DataFrame([dict(season=C.label(s_), games=len(d_), brier=C.brier(d_.home_win, d_.dtw), auc=roc_auc_score(d_.home_win, d_.dtw))
                    for s_, d_ in D.groupby("season")])
out += ["By season (reference only):", "", C.md_table(bys, "{:.3f}"), ""]
vb = pd.cut(np.maximum(D.dtw, 1 - D.dtw), [.5, .57, .70, 1.0], include_lowest=True).value_counts(normalize=True).sort_index()
out += ["Verdict bands on the recap (stronger side's DTW, all seasons): " + ", ".join(f"{k}: {100 * v:.1f}%" for k, v in vb.items()) + ".", ""]

# 5. rebound-aware replay, 2026-27
shifts = []
rng = np.random.default_rng(7)
for gid, g in cur.groupby("game_id"):
    vals = {}
    for tm in (g.home_id.iloc[0], g.away_id.iloc[0]):
        s = g[g.team_id == tm].reset_index(drop=True)
        p = s.xg.values
        parent = np.full(len(s), -1)
        for i in range(1, len(s)):
            if s.rebound[i] == 1 and s.prev_type[i] == "shot-on-goal" and s.idx[i - 1] == s.idx[i] - 1:
                parent[i] = i - 1
        B = rng.random((20000, len(p))) < p
        for i in np.where(parent >= 0)[0]:
            B[:, i] &= ~B[:, parent[i]]
        vals[tm] = B.sum(1)
    gh, ga = vals[g.home_id.iloc[0]], vals[g.away_id.iloc[0]]
    alt = ((gh > ga).mean() + (gh == ga).mean() * OT_HOME)
    shifts.append(alt - D.loc[gid, "dtw"])
shifts = 100 * np.array(shifts)
out += ["## 5. Rebound-aware replay (2026-27, 20,000 replays)", "",
        f"Home DTW change: mean {shifts.mean():+.2f} points, mean absolute {np.abs(shifts).mean():.2f}, largest {np.abs(shifts).max():.2f} (includes about 0.4 points of Monte Carlo noise).", ""]

# 6. stability vs the all-seasons xG model production runs
try:
    a = pd.read_pickle(C.CACHE / "xg_allseasons_cur.pkl")
    s_all = C.shots().loc[a["idx"]].assign(xg=a["p_all"])
    s_all = s_all[~s_all.empty_net]
    dd = []
    for gid, g in s_all.groupby("game_id"):
        hm = g.team_id == g.home_id
        dd.append((gid, exact(g.xg[hm].values, g.xg[~hm].values)[0]))
    dd = pd.DataFrame(dd, columns=["game_id", "dtw_prod"]).set_index("game_id").join(D.dtw)
    band6 = lambda x: pd.Series([band(v) for v in x], index=x.index)
    out += ["## 6. Documented vs production xG model (2026-27)", "",
            f"Home DTW, production (all-seasons xG) minus documented (three-season xG): mean {100 * (dd.dtw_prod - dd.dtw).mean():+.2f} points, mean absolute "
            f"{100 * (dd.dtw_prod - dd.dtw).abs().mean():.2f}, largest {100 * (dd.dtw_prod - dd.dtw).abs().max():.2f}. The recap verdict line would change in "
            f"{int((band6(dd.dtw_prod) != band6(dd.dtw)).sum())} of {len(dd)} games.", ""]
except FileNotFoundError:
    out += ["## 6. Run xg_review.py first for the production comparison.", ""]
C.write("dtw.md", "\n".join(out))
