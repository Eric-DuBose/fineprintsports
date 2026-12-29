"""Review of model 23, v3.1: field goal tries priced from what a make and a miss would leave (wp_model.kick_value).

    python nfl/review/wp_kicks.py        # 2019-2026, ~5 min; per-snap results in /tmp/nfl-review/wp_kicks.pkl, summary in wp_kicks.json

Every season is scored by pieces that never saw it (as in wp_late.py), with the make curve fit on the four seasons before.
v3 and v3.1 share every fitted piece; only the snaps where a field goal was tried differ. Two questions: is v3.1 more
accurate on those snaps, and how often does a team's own score still lower its chance. Nothing here was tuned.
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, house_models, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import fit_ep  # noqa: E402
from wp_late import ll, paired  # noqa: E402

SEASONS = range(2019, 2027)
COLS = W.COLS + ["touchdown", "td_team"]


def make_model(p):
    f = p[(p.field_goal_attempt == 1) & p.kick_distance.notna()]
    m = LogisticRegression().fit(np.c_[f.kick_distance, f.kick_distance ** 2], (f.field_goal_result == "made").astype(int))
    b1, b2 = m.coef_[0]
    return W.make_curve(m, float(-b1 / (2 * b2)) if b2 > 0 else np.inf, W.long_curve(p))


def one(test):
    P = {y: chrono(load(y, COLS)) for y in range(W.LATE_FROM, test + 1)}
    E = house_models()["ep"] if test == 2026 else fit_ep(range(test - 4, test))
    T = pd.concat([P[y] for y in range(2016, test)]); ko = W.kickoff_ep(T, E)
    m = {"wp": W.fit(T, E, ko), "ko_ep": ko, "late": W.fit_late(pd.concat([P[y] for y in range(W.LATE_FROM, test)]), E, ko)}
    fg = make_model(pd.concat([P[y] for y in range(test - 4, test)]))
    p = P[test]; rows = W.state_rows(p); s = p[rows]
    X, _, ns = W._feats(s, E, ko); v3 = W.predict(m, X, ns); new = v3.copy(); k = W.is_try(s)
    new[k] = W.kick_value(m, E, fg, s[k], W.next_score_wins(p)[rows.values][k])
    keep = ["game_id", "play_id", "qtr", "posteam", "game_seconds_remaining", "yardline_100", "down", "kick_distance", "touchdown", "td_team", "field_goal_result"]
    d = s[keep].assign(gid=s.game_id, season=test, sd=X.sd.values, y=W.label(s), pub=s.vegas_wp, v3=v3, new=new, tried=k, make=fg(s.yardline_100.fillna(75).values + 18.0))
    n = d.groupby("gid").shift(-1); same = n.posteam == d.posteam
    for c in ("v3", "new", "sd"): d["next_" + c] = np.where(same, n[c], (1 if c != "sd" else 0) - n[c])
    return d


def main():
    with ProcessPoolExecutor(2) as ex: A = pd.concat(list(ex.map(one, SEASONS)), ignore_index=True)
    A.to_pickle(TMP / "wp_kicks.pkl")
    rng = np.random.default_rng(1); G = A[A.y.notna() & A["pub"].notna()]; left = G.game_seconds_remaining
    seg = {"every snap": G.y.notna(), "tries": G.tried, "tries, Q1 to Q3": G.tried & (G.qtr <= 3), "tries, last 10:00": G.tried & (G.qtr == 4) & (left <= 600),
           "tries, last 5 seconds, tied or down 1 or 2": G.tried & (G.qtr == 4) & (left <= 5) & G.sd.between(-2, 0), "tries, overtime": G.tried & (G.qtr >= 5)}
    out = {}
    for n, m in seg.items():
        x = G[m]
        out[n] = {"snaps": len(x), "games": int(x.gid.nunique()), "won": float(x.y.mean()), **{f"said_{c}": float(x[c].mean()) for c in ("v3", "new", "pub")},
                  **{c: float(ll(x.y, x[c]).mean()) for c in ("v3", "new", "pub")}, "new_minus_v3": paired(x, "new", "v3", rng), "new_minus_pub": paired(x, "new", "pub", rng)}
        print(n, json.dumps(out[n]))
    x = G[G.tried]; out["tries by season"] = {int(s): paired(x[x.season == s], "new", "v3", rng) for s in SEASONS}
    print("by season", out["tries by season"])
    for lo, hi in ((0, 54), (55, 59), (60, 62), (63, 80)):
        x = A[A.tried & (A.yardline_100 + 18).between(lo, hi)]
        out[f"make chance, {lo} to {hi} yards"] = {"tries": len(x), "said": float(x.make.mean()), "made": float((x.field_goal_result == "made").mean())}
        print(lo, hi, out[f"make chance, {lo} to {hi} yards"])
        x = x[x.y.notna() & x["pub"].notna()]; print("   new minus v3", paired(x, "new", "v3", rng))
    B = A[A.next_new.notna()]; made = B.field_goal_result == "made"
    td = (B.touchdown == 1) & (B.td_team == B.posteam) & (B.next_sd - B.sd >= 7)
    for n, m in (("made field goals", made), ("touchdowns worth 7 or 8", td)):
        out[f"own score lowers the chance: {n}"] = {f"{c}, over {t} points": int((B["next_" + c] - B[c] < -t / 100)[m].sum()) for c in ("v3", "new") for t in (1, 5)} | {"scores": int(m.sum())}
        print(n, out[f"own score lowers the chance: {n}"])
    json.dump(out, open(TMP / "wp_kicks.json", "w"), indent=1)


if __name__ == "__main__":
    main()
