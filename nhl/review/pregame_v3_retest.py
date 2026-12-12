"""Dec 12 retest of NHL pregame v3, after the Model Reviewer's BLOCK (docs/whitepapers/review/nhl-pregame-v3-reviewer.md).
Results: docs/whitepapers/review/nhl-pregame-v3-retest.md. Run from the repo root, in order:

    OMP_NUM_THREADS=1 python3 nhl/review/pregame_v3_retest.py build    # out-of-sample xG features, st_m 20/40/60/80 (~1 min)
    OMP_NUM_THREADS=1 python3 nhl/review/pregame_v3_retest.py wf       # walk-forward, 16 variants + v2 harness (~4 min on 4 cores)
    OMP_NUM_THREADS=1 python3 nhl/review/pregame_v3_retest.py report   # selection, test seasons, intervals, Dec 11 slate

Variants: special-teams prior st_m in {20, 40, 60, 80} games x extra penalty on the secondary inputs SEC_K in
{1, 1.5, 2, 3} (pregame_v3.Model). Production-like: trained on confirmed starters and lineups, predicted from projected
ones (pregame_v3.projected_starters, now with the back-to-back backup rule), which is what slate() does. The v2 harness
(5v5 xG rating only, no penalty, actual inputs) is the comparison. Selection on development seasons 2022-23 to 2024-25
only; every variant's test-season numbers are reported. Intervals: 95% bootstrap over game dates.
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("NHL_REVIEW_OUT", "/tmp/nhl-review")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "game"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import pregame_v3 as V

TMP = os.environ["NHL_REVIEW_OUT"] + "/retest"
SE = [20222023, 20232024, 20242025, 20252026, 20262027]
DEV, TEST = [20222023, 20232024, 20242025], [20252026, 20262027]
STM, KS = (20, 40, 60, 80), (1, 1.5, 2, 3)


def build():
    import common as C
    os.makedirs(TMP, exist_ok=True)
    B = V.build(C.oos_shots())
    for m in STM:
        p = dict(V.P); p["st_m"] = float(m)
        V.features_v3(B, p=p).to_pickle(f"{TMP}/F_st{m}.pkl")
        V.features_v3(B, p=p, actual=False).to_pickle(f"{TMP}/Fp_st{m}.pkl")
        print("built st_m", m, flush=True)


def _run(a):
    name, st, feats, c, k, proj = a
    F = pd.read_pickle(f"{TMP}/F_st{st}.pkl"); Fp = pd.read_pickle(f"{TMP}/Fp_st{st}.pkl") if proj else F
    p = np.full(len(F), np.nan); ok = V._train_mask(F, feats)
    X, y, day = F[feats].values.astype(float), F.hw.values, F.day.values
    Xp = Fp[feats].values.astype(float); rows = np.isin(F.season.values, SE)
    for d0 in np.unique(day[rows & F.hw.notna().values]):
        blk = np.where(rows & (day == d0))[0]; tr = ok & (day < d0)
        if tr.sum() < V.MIN_TRAIN: continue
        good = blk[~np.isnan(Xp[blk]).any(axis=1)]
        if len(good): p[good] = V.Model(feats, c, k).fit(X[tr], y[tr]).predict(Xp[good])
    return name, p


def wf():
    jobs = [("v2h", 20, ["xg_gap"], 1e6, 1, False)] + [(f"st{m}_k{k}", m, V.SHIP, V.C, k, True) for m in STM for k in KS]
    with Pool(4) as pool: R = dict(pool.map(_run, jobs))
    F = pd.read_pickle(f"{TMP}/F_st20.pkl")
    pd.DataFrame(R, index=F.index).assign(season=F.season.values, hw=F.hw.values, day=F.day.values).to_pickle(f"{TMP}/preds.pkl")


def _ll(y, p): return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def _lg(p): return np.log(p / (1 - p))


def _boot(diff, days, n=1000, seed=1):
    u = np.unique(days); idx = {d: np.where(days == d)[0] for d in u}; rng = np.random.default_rng(seed)
    return np.percentile([np.concatenate([diff[idx[d]] for d in rng.choice(u, len(u))]).mean() for _ in range(n)], [2.5, 97.5])


def _slope(p, y):
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=1e6).fit(_lg(p).reshape(-1, 1), y).coef_[0][0]


def _slope_ci(p, y, days, n=300, seed=2):
    u = np.unique(days); idx = {d: np.where(days == d)[0] for d in u}; rng = np.random.default_rng(seed)
    return np.percentile([_slope(p[i], y[i]) for i in (np.concatenate([idx[d] for d in rng.choice(u, len(u))]) for _ in range(n))], [2.5, 97.5])


def report():
    D = pd.read_pickle(f"{TMP}/preds.pkl"); D = D[D.hw.notna()]
    cols = [c for c in D.columns if c == "v2h" or c.startswith("st")]; D = D.dropna(subset=cols); y = D.hw.values
    dev = np.isin(D.season, DEV)
    print("## Development-season log loss (selection)\n")
    for c in sorted(cols, key=lambda c: _ll(y[dev], D[c].values[dev]).mean()):
        print(f"- {c}: {_ll(y[dev], D[c].values[dev]).mean():.5f}")
    for s in TEST:
        k = (D.season == s).values; d = D.day.values[k]
        print(f"\n## {s} ({k.sum()} games)\n\n| Variant | Log loss | vs v2 (thousandths) | Calibration slope | SD of logit |\n|---|---|---|---|---|")
        for c in cols:
            p = D[c].values[k]; yy = y[k]; dif = _ll(yy, p) - _ll(yy, D.v2h.values[k]); lo, hi = _boot(dif, d)
            a, b = _slope_ci(p, yy, d)
            print(f"| {c} | {_ll(yy, p).mean():.4f} | {1000 * dif.mean():+.2f} [{1000 * lo:+.2f}, {1000 * hi:+.2f}] | {_slope(p, yy):.2f} [{a:.2f}, {b:.2f}] | {_lg(p).std():.3f} |")


if __name__ == "__main__":
    {"build": build, "wf": wf, "report": report}[sys.argv[1]]()
