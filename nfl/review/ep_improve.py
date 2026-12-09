"""Improvements tested for model 22 (house EP). Train 2022-25 (the deployed window), test on 2026 through Week 13.

    python nfl/review/ep_improve.py        # ~15 min single-threaded; writes /tmp/nfl-review/ep_improve.json

Candidates:
  A  deployed specification (HistGradientBoostingClassifier, 7 next-score classes), refit here for a like-for-like test
  B  same classifier, heavier regularization (l2 10, min leaf 1000, 200 trees, no early-stopping split)
  C  gradient-boosted regression of the next-score value with EP forced to fall as the offense moves away from the
     end zone (monotone in yards to go to the end zone) and to rise with the half clock... only the yard-line constraint is used
  D  A, then isotonic smoothing of EP along the yard line within each (down, distance bucket, half, clock bucket) cell
Measured: next-score RMSE, calibration, monotone violations on a fixed grid, the share of 2026 snaps with an implausible
defensive-safety probability, EPA agreement with nflverse, and the two passer totals the QC gate held in 2026.
"""
import json, sys, time
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, state_mask, ep_feats, next_score_labels, mlogloss, VAL, TMP  # noqa: E402
import refresh  # noqa: E402


class EPReg:
    """Wraps a regressor so .ep(X) gives expected points."""
    def __init__(self, m): self.m = m
    def ep(self, X): return self.m.predict(X)


class EPCls:
    def __init__(self, m): self.m = m
    def ep(self, X): return self.m.predict_proba(X) @ VAL


def grid():
    rows = []
    for h2, hsr in ((0, 1800), (0, 600), (0, 120), (0, 30), (1, 1800), (1, 120), (1, 30)):
        for down in (1, 2, 3, 4):
            for ytg in (1, 5, 10):
                for pto in (3, 1):
                    yl = np.arange(max(ytg, 1), 100)
                    rows.append(pd.DataFrame({"yl": yl, "down": down, "ytg": ytg, "lytg": np.log1p(ytg), "g2g": ((yl <= 10) & (yl == ytg)).astype(int),
                                              "hsr": hsr, "pto": pto, "dto": 3, "h2": h2, "curve": len(rows)}).astype(float))
    return pd.concat(rows, ignore_index=True)


def monotone_stats(model, G):
    ep = model.ep(G.drop(columns="curve"))
    d = pd.Series(ep).groupby(G.curve.values).diff().values
    d = d[~np.isnan(d)]
    return {"steps_rise_over_0.05": int((d > 0.05).sum()), "steps": int(len(d)), "max_rise": float(d.max())}


def epa_for(p, model):
    p = p.copy(); st = state_mask(p)
    p["ep_h"] = np.nan
    p.loc[st, "ep_h"] = model.ep(refresh.feats(p[st]))
    p["epa_h"] = p.groupby("game_id", group_keys=False).apply(refresh.epa_game)
    return p


def main():
    t0 = time.time()
    T = pd.concat([next_score_labels(load(y)) for y in range(2022, 2026)], ignore_index=True); T = T[state_mask(T)]
    te = next_score_labels(load(2026)); S = te[state_mask(te)]
    X, y = ep_feats(T), T.ns.values
    Xs, ys = ep_feats(S), S.ns.values
    real = VAL[ys]
    models = {}
    models["A deployed spec"] = EPCls(HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, random_state=0).fit(X, y))
    models["B regularized classifier"] = EPCls(HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000,
                                                                               l2_regularization=10.0, early_stopping=False, random_state=0).fit(X, y))
    mono = [-1 if c == "yl" else 0 for c in X.columns]
    models["C monotone EP regression"] = EPReg(HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200,
                                                                             monotonic_cst=mono, random_state=0).fit(X, VAL[y]))
    print("fit", f"{time.time() - t0:.0f}s", flush=True)
    G = grid()
    p26 = chrono(load(2026))
    OUT = {}
    for name, m in models.items():
        ep = m.ep(Xs)
        r = {"rmse_next_score_2026": float(np.sqrt(((ep - real) ** 2).mean())), "mean_ep": float(ep.mean()), "mean_real": float(real.mean()),
             "monotone": monotone_stats(m, G)}
        if isinstance(m, EPCls):
            P = m.m.predict_proba(Xs)
            r["logloss_2026"] = mlogloss(P, ys)
            r["snaps_def_safety_prob_over_0.10_outside_own_20"] = int(((P[:, 4] > .10) & (S.yardline_100.values < 80)).sum())
        q = epa_for(p26, m)
        pr = q[q.play_type.isin(["pass", "run"]) & q.epa_h.notna() & q.epa.notna()]
        r["epa_corr_nflverse"] = float(np.corrcoef(pr.epa_h, pr.epa)[0, 1])
        r["plays_gap_over_3"] = int(((pr.epa_h - pr.epa).abs() > 3).sum())
        # the two 2026 QC holds
        for gid, who in (("2026_09_LA_WAS", "J.Daniels"), ("2026_12_CHI_DET", "C.Williams")):
            x = pr[(pr.game_id == gid) & (pr.passer_player_name == who)]
            r[f"{gid} {who} house vs nflverse"] = [round(float(x.epa_h.sum()), 1), round(float(x.epa.sum()), 1)]
        OUT[name] = r
        print(name, json.dumps(r), f"{time.time() - t0:.0f}s", flush=True)
    json.dump(OUT, open(TMP / "ep_improve.json", "w"), indent=1)


if __name__ == "__main__":
    main()
