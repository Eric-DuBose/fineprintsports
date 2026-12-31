"""Fresh test of model 23, v3.2, on seasons its settings and scope were never graded on: 2010 to 2018.

    python nfl/review/wp_step_fresh.py   # ~5 min; /tmp/nfl-review/wp_step_fresh.pkl

Written and committed before the first run (Dec 29 2026). Nothing in wp_model.py changes after it, whatever it says.
  Version:  second late fit when the offense leads, as committed (fit_late2, late_chance).
  Test:     each season is left out of every late, full-game and kick fit. The late models train on the rest of 2006-2025, as the
            live one does; the full-game model on 2016-2025 without the test season; expected points and the make curve on the four
            seasons before it.
  Primary:  log loss in the last 10:00, v3.2 minus v3.1, 95% interval by game. Passes if the whole interval is below zero.
  Second:   the average move over late third downs in range, up 1 to 5. Repaired if v3.2 is closer to zero than v3.1.
  Reported: the version that uses the second fit for every team ("wide"), and fourth downs outside the 35 for a team up 1 to 5.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import fit_ep  # noqa: E402
from wp_late import paired  # noqa: E402
from wp_step import mean_ci  # noqa: E402

SEASONS = range(2010, 2019)


def one(test):
    P = {y: chrono(load(y, W.COLS + ["sack"])) for y in range(W.LATE_FROM, 2026)}
    E = fit_ep(range(test - 4, test)); T = pd.concat([P[y] for y in range(2016, 2026) if y != test]); ko = W.kickoff_ep(T, E)
    L = pd.concat([P[y] for y in P if y != test]); fg = W.make_fg(pd.concat([P[y] for y in range(test - 4, test)]))
    m = {"wp": W.fit(T, E, ko), "ko_ep": ko, "late": W.fit_late(L, E, ko)}
    m2 = {**m, "late2": W.fit_late2(L, m, E, fg)}
    p = P[test]; rows = W.state_rows(p); s = p[rows]; X, _, ns = W._feats(s, E, ko); k = W.is_try(s); sud = W.next_score_wins(p)[rows.values][k]
    d = s[["game_id", "play_id", "qtr", "posteam", "game_seconds_remaining", "yardline_100", "down", "field_goal_result", "sack"]].assign(
        gid=s.game_id, season=test, sd=X.sd.values, y=W.label(s), pub=s.vegas_wp, tried=k)
    keep = W.late_chance
    for c, w in (("v31", m), ("v32", m2), ("wide", m2)):
        if c == "wide": W.late_chance = lambda w, F: np.mean([t.predict_proba(F)[:, 1] for t in w["late2"]], axis=0)
        v = W.predict(w, X, ns); v[k] = W.kick_value(w, E, fg, s[k], sud); d[c] = v
    W.late_chance = keep
    n = d.groupby("gid").shift(-1); same = n.posteam == d.posteam
    for c in ("v31", "v32", "wide", "pub"): d["st_" + c] = np.where(same, n[c], 1 - n[c]) - d[c]
    return d.assign(try_next=same & (n.tried == True))  # noqa: E712


def main():
    with ProcessPoolExecutor(2) as ex: A = pd.concat(list(ex.map(one, SEASONS)), ignore_index=True)
    A.to_pickle(TMP / "wp_step_fresh.pkl"); rng = np.random.default_rng(1); C = ("v31", "v32", "wide", "pub")
    g = A[A.y.notna() & A["pub"].notna()]; left = g.game_seconds_remaining; late, on = (g.qtr == 4) & (left <= 600), (g.qtr == 4) & (left <= 720)
    for n, m in {"PRIMARY last 10:00": late, "last 10:00, leading": late & (g.sd > 0), "last 5:00, one score": (g.qtr == 4) & (left <= 300) & (g.sd.abs() <= 8)}.items():
        x = g[m]; print(n, len(x), {c: [round(v * 1e4, 1) for v in paired(x, c, "v31", rng)] for c in C[1:]}, "x10^-4 against v3.1")
    print("by season", {int(y): round(paired(x, "v32", "v31", rng)[0] * 1e4, 1) for y, x in g[late].groupby("season")})
    up = on & g.sd.between(1, 5) & ~g.tried
    for n, m in {"SECOND third downs in range, up 1 to 5": up & (g.down == 3) & (g.yardline_100 <= 35), "fourth downs outside the 35, up 1 to 5": up & (g.down == 4) & (g.yardline_100 > 35)}.items():
        x = g[m]; print(n, len(x), {c: mean_ci(x, "st_" + c, rng) for c in C}, "try next", {c: round(float(x.loc[x.try_next, "st_" + c].mean()) * 100, 1) for c in C})


if __name__ == "__main__":
    main()
