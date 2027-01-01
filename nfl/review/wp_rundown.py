"""Test of model 23, v3.3: a team that can run the clock down and kick is never rated below that plan (wp_model.run_down_value).

    python nfl/review/wp_rundown.py        # 2010 to 2018, ~7 min; /tmp/nfl-review/wp_rundown.pkl

The rule has no fitted setting. It was written after Ravens at Bengals (Dec 31 2026) and a look at 2019 to 2026, where it helped, so
2010 to 2018 is the test. Written and committed before the first run on those seasons; the rule does not change after it.
  Pieces:   as in wp_step_fresh.py, each season left out of every fit it is scored by.
  Primary:  log loss, v3.3 minus v3.2, on every snap the rule covers (can_run_down), 95% interval by game. Passes if all below zero.
  After the first run (-.0046 [-.0085, -.0004]) the Model Reviewer asked for two edge-case fixes: fourth downs that are not the try
  are covered too, and nobody makes a try past 70 yards. So a rerun is not the pre-registered result; "first three downs" is the
  closest to it.
  Second:   the same for tied teams and for teams down 1 or 2; average chance against how often they won.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import fit_ep  # noqa: E402
from wp_late import ll, paired  # noqa: E402


def one(test):
    P = {y: chrono(load(y, W.COLS)) for y in range(W.LATE_FROM, 2026)}
    E = fit_ep(range(test - 4, test)); T = pd.concat([P[y] for y in range(2016, 2026) if y != test]); ko = W.kickoff_ep(T, E)
    L = pd.concat([P[y] for y in P if y != test]); fg = W.make_fg(pd.concat([P[y] for y in range(test - 4, test)]))
    m = {"wp": W.fit(T, E, ko), "ko_ep": ko, "late": W.fit_late(L, E, ko)}; m["late2"] = W.fit_late2(L, m, E, fg)
    s = P[test][W.state_rows(P[test])]; X, _, ns = W._feats(s, E, ko); k = W.can_run_down(s, X); s, X, ns = s[k], X[k], ns[k]
    old = W.predict(m, X, ns); plan = W.run_down_value(m, E, fg, s, X)
    return s[["game_id", "play_id", "down", "yardline_100", "game_seconds_remaining", "play_type"]].assign(
        gid=s.game_id, season=test, sd=X.sd.values, slack=W.kneel_slack(X).values, y=W.label(s), pub=s.vegas_wp, old=old, plan=plan, new=np.maximum(old, plan))


def report(A):
    rng = np.random.default_rng(1); G = A[A.y.notna() & A["pub"].notna()]
    for n, m in {"every covered snap": G.sd <= 0, "first three downs (the pre-registered snaps)": G["down"] < 4, "fourth down, added later": G["down"] == 4, "tied": G.sd == 0, "down 1 or 2": G.sd < 0, "rule raised it": G.new > G.old, "clock can be run out": G.slack <= 0}.items():
        x = G[m]; print(f"{n}: {len(x)} snaps, {x.gid.nunique()} games, won {x.y.mean():.3f}, said " + ", ".join(f"{c} {x[c].mean():.3f}" for c in ("old", "new", "pub")) +
                        "; log loss " + ", ".join(f"{c} {ll(x.y, x[c]).mean():.4f}" for c in ("old", "new", "pub")) + "; new minus old " + str([round(v, 4) for v in paired(x, "new", "old", rng)]))
    print("by season", {int(y): round(paired(x, "new", "old", rng)[0], 4) for y, x in G.groupby("season")})


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex: A = pd.concat(list(ex.map(one, range(2010, 2019))), ignore_index=True)
    A.to_pickle(TMP / "wp_rundown.pkl"); report(A)
