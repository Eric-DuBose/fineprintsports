"""Review of model 23, v3: the late-game part of FP-WP (nfl/wp_model.py fit_late, predict).

    python nfl/review/wp_late.py            # 2023-2026, ~2 min; writes /tmp/nfl-review/wp_late.json
    python nfl/review/wp_late.py --dev      # 2019-2022, the seasons the setting was chosen on

Every season is scored by pieces that never saw it: EP on the four seasons before (2026: the deployed EP), the full-game
model on 2016 and the late model on 2006 through the season before. Both versions share the EP and the full-game model.
Needs nfl/raw/pbp_2006 to pbp_2026. Intervals: 2,000 bootstrap draws of whole games; negative means v3 is better.
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, house_models, TMP  # noqa: E402
import wp_model as W  # noqa: E402
from wp_review import fit_ep  # noqa: E402


def one(test):
    P = {y: chrono(load(y, W.COLS)) for y in range(W.LATE_FROM, test + 1)}
    E = house_models()["ep"] if test == 2026 else fit_ep(range(test - 4, test))
    T = pd.concat([P[y] for y in range(2016, test)])
    ko = W.kickoff_ep(T, E)
    m = {"wp": W.fit(T, E, ko), "ko_ep": ko}
    v3 = {**m, "late": W.fit_late(pd.concat([P[y] for y in range(W.LATE_FROM, test)]), E, ko)}
    s = P[test][W.state_rows(P[test])]
    X, _, ns = W._feats(s, E, ko); y = W.label(s); ok = ~np.isnan(y) & s.vegas_wp.notna().values
    X, ns, s, y = X[ok], ns[ok], s[ok], y[ok]
    return X.assign(season=test, gid=s.game_id.values, pid=s.play_id.values, qtr=s.qtr.values, y=y, pub=s.vegas_wp.values,
                    old=W.predict(m, X, ns), new=W.predict(v3, X, ns), kneel=W.can_kneel_out(X))


def ll(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def paired(x, a, b, rng):
    d = pd.DataFrame({"g": x.gid, "d": ll(x.y, x[a]) - ll(x.y, x[b])}).groupby("g").d.agg(["sum", "size"]).values
    i = rng.integers(0, len(d), (2000, len(d)))
    return [float(d[:, 0].sum() / d[:, 1].sum())] + [float(v) for v in np.percentile(d[i, 0].sum(1) / d[i, 1].sum(1), [2.5, 97.5])]


def main():
    seasons = range(2019, 2023) if "--dev" in sys.argv else range(2023, 2027)
    with ProcessPoolExecutor(2) as ex: A = pd.concat(list(ex.map(one, seasons)), ignore_index=True)
    A.to_pickle(TMP / f"wp_late_{seasons[0]}.pkl")
    rng = np.random.default_rng(1); q4 = A.qtr == 4; close = A.sd.abs() <= 8
    seg = {"whole game": q4 | True, "12:00 to 10:00": q4 & (A.gsr <= 720) & (A.gsr > 600), "last 10:00": q4 & (A.gsr <= 600),
           "2024-26, last 5:00, one score": q4 & (A.gsr <= 300) & close & (A.season >= 2024),
           "last 5:00, one score": q4 & (A.gsr <= 300) & close, "last 3:00, one score": q4 & (A.gsr <= 180) & close}
    out = {}
    for n, m in seg.items():
        x = A[m]
        out[n] = {"snaps": len(x), "games": int(x.gid.nunique()), **{k: float(ll(x.y, x[k]).mean()) for k in ("old", "new", "pub")},
                  "new_minus_old": paired(x, "new", "old", rng), "new_minus_pub": paired(x, "new", "pub", rng),
                  "by_season": {int(s): paired(x[x.season == s], "new", "old", rng) for s in seasons if (x.season == s).any()}}
        print(n, json.dumps(out[n]))
    k = A[A.kneel]
    out["kneel"] = {"snaps": len(k), "games": int(k.gid.nunique()), "won": float(k.y.mean()), "old": float(k.old.mean())}
    print("kneel", out["kneel"])
    json.dump(out, open(TMP / f"wp_late_{seasons[0]}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
