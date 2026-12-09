"""Deserve to Win sensitivity to the xG model's random seed (context for dtw_review.py section 6).

Refits the documented recipe (xg.fit settings, three prior seasons) with random_state 1 instead of 7 and recomputes the
exact home DTW for every 2026-27 game. The change in the recap verdict line between seeds is the part of the
production-vs-documented difference that seed noise alone would explain. Writes /tmp/nhl-review/dtw_seed.md.
"""
import common as C  # first: sets OMP_NUM_THREADS
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
import xg

sh = C.oos_shots()
tr = sh[sh.season.isin(C.train_seasons(C.CUR))]
mono = [-1 if f == "dist" else 0 for f in xg.FEATS]
m = HistGradientBoostingClassifier(max_iter=800, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=120, l2_regularization=1.0,
                                   monotonic_cst=mono, early_stopping=True, validation_fraction=0.1, n_iter_no_change=40,
                                   random_state=1).fit(tr[xg.FEATS].astype(float), tr.goal)
cur = sh[(sh.season == C.CUR) & ~sh.empty_net].copy()
cur["xg1"] = m.predict_proba(cur[xg.FEATS].astype(float))[:, 1]


def band(x):
    lvl = 2 if max(x, 1 - x) >= .70 else 1 if max(x, 1 - x) >= .57 else 0
    return ("H" if x >= .5 else "A") if lvl else "", lvl


ot = C.results()
ot_home = float(ot.loc[ot.decision != "REG", "home_win"].mean())
rows = []
for gid, g in cur.groupby("game_id"):
    hm = g.team_id == g.home_id
    d7 = C.dtw_exact(g.xg[hm].values, g.xg[~hm].values, ot_home)
    d1 = C.dtw_exact(g.xg1[hm].values, g.xg1[~hm].values, ot_home)
    rows.append((gid, d7, d1, band(d7) != band(d1)))
R = pd.DataFrame(rows, columns=["game_id", "seed7", "seed1", "flip"])
diff = 100 * (R.seed1 - R.seed7)
C.write("dtw_seed.md", "\n".join(["# Deserve to Win: seed sensitivity", "", __doc__.strip(), "",
    f"{len(R)} games. Home DTW, seed 1 minus seed 7: mean {diff.mean():+.2f} points, mean absolute {diff.abs().mean():.2f}, largest {diff.abs().max():.2f}. "
    f"The recap verdict line differs in {int(R.flip.sum())} of {len(R)} games.", ""]))
