"""Review of model 23, v3.2: the late model's second fit (wp_model.fit_late2).

    python nfl/review/wp_step.py         # 2019-2026, ~5 min; per-snap results in /tmp/nfl-review/wp_step.pkl, summary in wp_step.json

Every season is scored by pieces that never saw it. The settings were picked among 14 on 2019-22, so 2023-26 is the check.
Using it only when the offense leads was decided after the check: the full version was even on 2023-26 (-.0007 [-.0021, +.0007]).
The balance test: a win chance that is right does not move on average over all third downs, good and bad together. A mean
below zero says the chance before the snap was too high. It needs no outside model.
"""
import json, os
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np, pandas as pd

import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, house_models, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import fit_ep  # noqa: E402
from wp_late import ll, paired  # noqa: E402

SEASONS = range(2019, 2027)


def one(test):
    P = {y: chrono(load(y, W.COLS + ["sack"])) for y in range(W.LATE_FROM, test + 1)}
    E = house_models()["ep"] if test == 2026 else fit_ep(range(test - 4, test))
    T = pd.concat([P[y] for y in range(2016, test)]); ko = W.kickoff_ep(T, E); L = pd.concat([P[y] for y in range(W.LATE_FROM, test)])
    fg = W.make_fg(pd.concat([P[y] for y in range(test - 4, test)]))
    m = {"wp": W.fit(T, E, ko), "ko_ep": ko, "late": W.fit_late(L, E, ko)}
    m2 = {**m, "late2": W.fit_late2(L, m, E, fg)}
    p = P[test]; rows = W.state_rows(p); s = p[rows]; X, _, ns = W._feats(s, E, ko); k = W.is_try(s); sud = W.next_score_wins(p)[rows.values][k]
    d = s[["game_id", "play_id", "qtr", "posteam", "game_seconds_remaining", "yardline_100", "down", "field_goal_result", "sack"]].assign(
        gid=s.game_id, season=test, sd=X.sd.values, y=W.label(s), pub=s.vegas_wp, tried=k)
    for c, w in (("v31", m), ("v32", m2)):
        v = W.predict(w, X, ns); v[k] = W.kick_value(w, E, fg, s[k], sud); d[c] = v
    n = d.groupby("gid").shift(-1); same = n.posteam == d.posteam
    for c in ("v31", "v32", "pub"): d["st_" + c] = np.where(same, n[c], 1 - n[c]) - d[c]
    return d.assign(try_next=same & (n.tried == True))  # noqa: E712


def mean_ci(x, c, rng):
    q = x.groupby("gid")[c].agg(["sum", "size"]).values; b = q[rng.integers(0, len(q), (2000, len(q)))]
    r = b[..., 0].sum(1) / b[..., 1].sum(1)
    return [round(float(v) * 100, 1) for v in (x[c].mean(), *np.percentile(r, [2.5, 97.5]))]


def main():
    with ProcessPoolExecutor(2) as ex: A = pd.concat(list(ex.map(one, SEASONS)), ignore_index=True)
    A.to_pickle(TMP / "wp_step.pkl"); report(A)


def report(A):
    rng = np.random.default_rng(1); G = A[A.y.notna() & A["pub"].notna()]; out = {}
    made = A.field_goal_result == "made"
    for c in ("v31", "v32"): print("made kicks that lower the kicker's own chance by over a point", c, int((A["st_" + c] < -.01)[made].sum()), "of", int(made.sum()))
    for era, e in {"2019-22 (picked here)": G.season <= 2022, "2023-26 (check)": G.season >= 2023, "2019-26": G.season > 0}.items():
        g = G[e]; left = g.game_seconds_remaining; late = (g.qtr == 4) & (left <= 600); on = (g.qtr == 4) & (left <= 720)
        for n, m in {"every snap": g.y >= 0, "last 10:00": late, "last 5:00, one score": (g.qtr == 4) & (left <= 300) & (g.sd.abs() <= 8)}.items():
            x = g[m]; o = {"snaps": len(x), **{c: round(float(ll(x.y, x[c]).mean()), 4) for c in ("v31", "v32", "pub")}, "v32_minus_v31": paired(x, "v32", "v31", rng)}
            out[f"{era}, {n}"] = o; print(era, n, json.dumps(o))
        third = on & (g.down == 3) & (g.yardline_100 <= 35) & ~g.tried
        for n, m in {"up 1 to 5": g.sd.between(1, 5), "up 6 to 8": g.sd.between(6, 8), "tied": g.sd == 0, "down 1 to 8": g.sd.between(-8, -1)}.items():
            x = g[third & m]; o = {"snaps": len(x), **{c: mean_ci(x, "st_" + c, rng) for c in ("v31", "v32", "pub")}}
            x = x[x.try_next]; o["when a try is next"] = {c: round(float(x["st_" + c].mean()) * 100, 1) for c in ("v31", "v32", "pub")}
            out[f"{era}, balance, late third downs in range, {n}"] = o; print(era, n, json.dumps(o))
    json.dump(out, open(TMP / "wp_step.json", "w"), indent=1)


if __name__ == "__main__":
    main()
