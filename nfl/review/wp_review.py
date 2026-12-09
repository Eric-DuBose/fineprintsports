"""Review of model 23: FP-WP house win probability (nfl/wp_model.py).

    python nfl/review/wp_review.py          # ~25 min on 4 cores; writes /tmp/nfl-review/wp_review.json

Out of sample only. For each test season S in 2023-2025 every piece is refit without S: the EP model on S-4..S-1
(models.py's window), the kickoff value and FP-WP on 2016..S-1. 2026 (through Week 13) is scored with the deployed
pickles (EP fit 2022-25, FP-WP fit 2016-25), which never saw 2026.
Note: the published wp_validation.json scores 2025 with the deployed EP model, which was fit on 2022-25 and so saw 2025.

Baselines on the same snaps: nflverse wp (no market), nflverse vegas_wp (market-informed), a score-and-clock-only
GBM, FP-WP without the spread terms, a coin flip.
Improvement tested: isotonic recalibration fit on season S-1 (scored by a model trained through S-2), applied to S.
"""
import json, sys, time
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, house_models, house_wp, state_mask, ep_feats, next_score_labels, bin_metrics, TMP, NFL  # noqa: E402
import wp_model as W  # noqa: E402

OUT = {}


def fit_ep(seasons):
    T = pd.concat([next_score_labels(load(y)) for y in seasons]); T = T[state_mask(T)]
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=10.0,
                                       early_stopping=False, random_state=0)   # deployed EP specification since Dec 9 2026
    return m.fit(ep_feats(T), T.ns)


def fit_wp(X, y, feats, mono):
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=1.0,
                                       monotonic_cst=[mono[f] for f in feats], random_state=0)
    return m.fit(X[feats], y)


MONO = dict(zip(W.FEATS, W.MONO))
NOSPREAD = [f for f in W.FEATS if f not in ("spt", "spread")]
SCORE_TIME = ["sd", "dtr", "el", "gsr", "ot"]


def design(P, seasons, E, ko):
    X, y, meta = [], [], []
    for s in seasons:
        p = P[s]; st = p[W.state_rows(p)]
        x, _ = W.feats(st, E, ko)
        lab = W.label(st)
        ok = ~np.isnan(lab)
        X.append(x[ok]); y.append(lab[ok].astype(int))
        meta.append(st[ok][["game_id", "season", "qtr", "game_seconds_remaining", "vegas_wp", "wp", "posteam", "home_team", "season_type"]])
    return pd.concat(X, ignore_index=True), np.concatenate(y), pd.concat(meta, ignore_index=True)


def segs(meta, X):
    q4late = (meta.qtr == 4) & (meta.game_seconds_remaining <= 300)
    return {"all": np.ones(len(meta), bool), "Q1-Q3": (meta.qtr <= 3).values, "Q4": (meta.qtr == 4).values,
            "Q4 last 5 min": q4late.values, "overtime": (meta.qtr >= 5).values}


def evaluate(name, y, preds, meta, X):
    out = {}
    ok = meta.vegas_wp.notna().values & meta.wp.notna().values
    for seg, m in segs(meta, X).items():
        mm = m & ok
        if mm.sum() < 50: continue
        out[seg] = {k: bin_metrics(y[mm], v[mm]) for k, v in preds.items()}
    return out


def main():
    t0 = time.time()
    P = {y: chrono(load(y)) for y in range(2016, 2027)}
    res = {}
    for test in (2023, 2024, 2025, 2026):
        if test == 2026:
            E = house_models()["ep"]; WP = house_wp(); ko = WP["ko_ep"]
            Xtr, ytr, _ = design(P, range(2016, 2026), E, ko)
            m_full = WP["wp"]
        else:
            E = fit_ep(range(test - 4, test))
            Ttr = pd.concat([P[y] for y in range(2016, test)]); ko = W.kickoff_ep(Ttr, E)
            Xtr, ytr, _ = design(P, range(2016, test), E, ko)
            m_full = fit_wp(Xtr, ytr, W.FEATS, MONO)
        Xte, yte, meta = design(P, [test], E, ko)
        preds = {"FP-WP": m_full.predict_proba(Xte[W.FEATS])[:, 1]}
        m_ns = fit_wp(Xtr, ytr, NOSPREAD, MONO); preds["FP-WP without spread"] = m_ns.predict_proba(Xte[NOSPREAD])[:, 1]
        m_st = fit_wp(Xtr, ytr, SCORE_TIME, MONO); preds["score and clock only"] = m_st.predict_proba(Xte[SCORE_TIME])[:, 1]
        preds["nflverse wp"] = meta.wp.values
        preds["nflverse vegas_wp"] = meta.vegas_wp.values
        preds["coin flip"] = np.full(len(yte), .5)
        # isotonic recalibration: model trained through test-2 scores test-1; isotonic map fit there, applied to test
        prev = test - 1
        Xp, yp, _ = design(P, [prev], E, ko)
        Xtr2, ytr2, _ = design(P, range(2016, prev), E, ko)
        m_prev = fit_wp(Xtr2, ytr2, W.FEATS, MONO)
        iso = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(m_prev.predict_proba(Xp[W.FEATS])[:, 1], yp)
        preds["FP-WP + isotonic (fit on S-1)"] = iso.predict(preds["FP-WP"])
        # late-game only isotonic (Q4 and OT)
        late_p = (Xp.gsr.values <= 900) | (Xp.ot.values == 1)
        iso_l = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(m_prev.predict_proba(Xp[W.FEATS])[late_p][:, 1], yp[late_p])
        late = (Xte.gsr.values <= 900) | (Xte.ot.values == 1)
        preds["FP-WP + late-game isotonic"] = np.where(late, iso_l.predict(preds["FP-WP"]), preds["FP-WP"])
        res[str(test)] = evaluate(test, yte, preds, meta, Xte)
        a = res[str(test)]["all"]
        print(test, {k: (round(v["brier"], 4), round(v["logloss"], 4), round(v["auc"], 4)) for k, v in a.items()}, f"{time.time() - t0:.0f}s", flush=True)
        # opening kickoff: house vs vegas
        first = meta.groupby("game_id").head(1).index
        OUT.setdefault("opening_gap_vs_vegas", {})[str(test)] = float(np.abs(preds["FP-WP"][first] - meta.vegas_wp.values[first]).mean())
        # overtime under the 2022+ playoff / 2025+ regular-season rules
        if test >= 2025:
            ot = (meta.qtr >= 5).values
            OUT.setdefault("ot_states", {})[str(test)] = {"n": int(ot.sum()), "games": int(meta[ot].game_id.nunique()),
                                                          "house_brier": float(((preds["FP-WP"][ot] - yte[ot]) ** 2).mean()),
                                                          "nflverse_vegas_brier": float(((meta.vegas_wp.values[ot] - yte[ot]) ** 2).mean())}
    OUT["by_season"] = res

    # ---- sanity on 2026 with the deployed pipeline (wp_model.apply), nothing written to the repo
    p = P[2026].copy()
    W.apply(p)
    chk = []
    for gid, g in p.groupby("game_id"):
        v = g.home_wp_h.dropna()
        if not len(v): continue
        fin = g.home_score.iloc[0] - g.away_score.iloc[0]
        done = g.desc.astype(str).str.contains("END GAME").any()
        chk.append({"game_id": gid, "done": done, "first": v.iloc[0], "sum_wpa": g.home_wpa_h.sum(), "final": 1.0 if fin > 0 else 0.0 if fin < 0 else .5,
                    "min": v.min(), "max": v.max(), "n": len(v)})
    C = pd.DataFrame(chk)
    C["telescoping_err"] = (C.first + C.sum_wpa - C.final).abs()
    OUT["sanity_2026"] = {"games": int(len(C)), "games_not_marked_END_GAME": int((~C.done).sum()), "max_telescoping_error_done_games": float(C[C.done].telescoping_err.max()),
                          "min_wp": float(C["min"].min()), "max_wp": float(C["max"].max()),
                          "home_plus_away": "home_wp_h is defined as 1 - offense wp when the away team has the ball, so the pair sums to 1 by construction"}
    # sensitivity to a missing spread (live feed without a line falls back to 0 = pick'em in wp_model.feats)
    q = P[2026][W.state_rows(P[2026])]
    E = house_models()["ep"]; WP = house_wp()
    x1, _ = W.feats(q, E, WP["ko_ep"]); q0 = q.assign(spread_line=np.nan); x0, _ = W.feats(q0, E, WP["ko_ep"])
    w1 = WP["wp"].predict_proba(x1)[:, 1]; w0 = WP["wp"].predict_proba(x0)[:, 1]
    first = pd.Series(np.arange(len(q)), index=q.index).groupby(q.game_id.values).first().values
    OUT["missing_spread"] = {"mean_abs_shift_opening": float(np.abs(w1[first] - w0[first]).mean()), "max_abs_shift_opening": float(np.abs(w1[first] - w0[first]).max()),
                             "mean_abs_shift_all": float(np.abs(w1 - w0).mean())}
    print("sanity", OUT["sanity_2026"], "missing spread", OUT["missing_spread"])
    json.dump(OUT, open(TMP / "wp_review.json", "w"), indent=1, default=str)
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
