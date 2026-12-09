"""Review of model 22: house expected points (EP/EPA), field-goal make model, Leverage Index (nfl/models.py, nfl/refresh.py).

    python nfl/review/ep_review.py            # ~6 min; writes /tmp/nfl-review/ep_review.json and prints every table

Out of sample only:
  * the deployed model (nfl/data/house_models.pkl, fit on 2022-25) is scored on 2026 through Week 13;
  * walk-forward refits of the same specification: test season S, trained on S-4..S-1, for S = 2020..2025.
Benchmarks: nflverse's published next-score probabilities (td_prob ... opp_td_prob) and ep, which nflfastR fits on
earlier seasons; a field-position-only baseline (EP by yard line, down and distance cell means from the training seasons).
"""
import json, time, sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, chrono, house_models, state_mask, ep_feats, next_score_labels, mlogloss, VAL, TMP  # noqa: E402
import refresh  # noqa: E402  (nfl/refresh.py: epa_game, feats)

NV = ["td_prob", "fg_prob", "safety_prob", "no_score_prob", "opp_safety_prob", "opp_fg_prob", "opp_td_prob"]
OUT = {}


def fit_ep(T):
    # the deployed specification since Dec 9 2026 (candidate B; before: 400 trees, leaves of 200, no penalty)
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=10.0,
                                       early_stopping=False, random_state=0)
    m.fit(ep_feats(T), T.ns)
    return m


def score_block(S, P, name):
    y = S.ns.values
    ep = P @ VAL
    real = VAL[y]
    return {"model": name, "n": int(len(S)), "logloss": mlogloss(P, y), "rmse_vs_next_score": float(np.sqrt(((ep - real) ** 2).mean())),
            "mean_ep": float(ep.mean()), "mean_next_score": float(real.mean())}


def cal_table(ep, real, edges=(-10, -2, -1, 0, 1, 2, 3, 4, 5, 10)):
    b = pd.cut(ep, edges)
    t = pd.DataFrame({"ep": ep, "real": real, "b": b}).groupby("b", observed=True).agg(n=("ep", "size"), pred=("ep", "mean"), obs=("real", "mean"),
                                                                                       se=("real", lambda x: x.std() / np.sqrt(len(x))))
    return [[str(i), int(r.n), round(r.pred, 3), round(r.obs, 3), round(r.se, 3)] for i, r in t.iterrows()]


def main():
    t0 = time.time()
    P = {y: next_score_labels(load(y)) for y in range(2016, 2027)}
    S_ = {y: P[y][state_mask(P[y])] for y in P}
    M = house_models()

    # ---- 0. label order: models.py labels in feed (play_id) order; how many 2022-25 training labels change in game order?
    diff = 0; tot = 0
    for y in range(2022, 2026):
        a = next_score_labels(load(y), "play_id")[["game_id", "play_id", "ns"]]
        b = P[y][["game_id", "play_id", "ns"]]
        m = a.merge(b, on=["game_id", "play_id"], suffixes=("_feed", "_game"))
        st = m.merge(S_[y][["game_id", "play_id"]], on=["game_id", "play_id"])
        diff += int((st.ns_feed != st.ns_game).sum()); tot += len(st)
    OUT["label_order"] = {"state_rows_2022_25": tot, "labels_changed_by_game_order": diff}
    print("labels that change when the 2022-25 training plays are put in game order:", diff, "of", tot)

    # ---- 1. deployed model on 2026 (held out), vs nflverse probabilities
    s = S_[2026]
    ok = s[NV].notna().all(1).values
    s = s[ok]
    Ph = M["ep"].predict_proba(ep_feats(s))
    Pn = s[NV].values / s[NV].values.sum(1, keepdims=True)
    OUT["deployed_2026"] = [score_block(s, Ph, "house (deployed, fit 2022-25)"), score_block(s, Pn, "nflverse")]
    # field-position-only baseline: cell means from 2022-25 by (yard line bucket of 5, down)
    T = pd.concat([S_[y] for y in range(2022, 2026)])
    key = lambda d: (d.yardline_100 // 5).astype(int).astype(str) + "_" + d.down.astype(int).astype(str)
    cm = T.groupby(key(T)).ns.value_counts(normalize=True).unstack(fill_value=0).reindex(columns=range(7), fill_value=0)
    Pb = cm.reindex(key(s)).fillna(1 / 7).values
    OUT["deployed_2026"].append(score_block(s, Pb, "field position and down only (2022-25 cell means)"))
    for r in OUT["deployed_2026"]: print(r)
    epH, epN = Ph @ VAL, s.ep.values
    real = VAL[s.ns.values]
    OUT["cal_2026_house"] = cal_table(epH, real); OUT["cal_2026_nflverse_ep_column"] = cal_table(epN, real)
    OUT["cal_2026_nflverse"] = cal_table(Pn @ VAL, real)   # nflverse next-score probabilities x point values
    OUT["nflverse_ep_column_vs_probs_mean_abs"] = float(np.abs(epN - Pn @ VAL).mean())
    OUT["corr_ep_house_nflverse_2026"] = float(np.corrcoef(epH, Pn @ VAL)[0, 1])
    OUT["mean_abs_ep_gap_2026"] = float(np.abs(epH - Pn @ VAL).mean())
    print("calibration house", *OUT["cal_2026_house"], sep="\n  ")
    print("calibration nflverse", *OUT["cal_2026_nflverse"], sep="\n  ")

    # ---- 2. walk-forward refits
    wf = []
    for test in range(2020, 2026):
        T = pd.concat([S_[y] for y in range(test - 4, test)])
        m = fit_ep(T)
        s = S_[test]; ok = s[NV].notna().all(1).values; s = s[ok]
        r = score_block(s, m.predict_proba(ep_feats(s)), "house spec"); r["season"] = test
        rn = score_block(s, s[NV].values / s[NV].values.sum(1, keepdims=True), "nflverse"); rn["season"] = test
        wf += [r, rn]
        print(test, round(r["logloss"], 4), round(rn["logloss"], 4), round(r["rmse_vs_next_score"], 3), round(rn["rmse_vs_next_score"], 3))
    OUT["walk_forward"] = wf

    # ---- 3. monotonicity in field position (deployed model)
    rows = []
    for h2, hsr in ((0, 1800), (0, 600), (0, 120), (0, 30), (1, 1800), (1, 120), (1, 30)):
        for down in (1, 2, 3, 4):
            for ytg in (1, 5, 10):
                yl = np.arange(1, 100)
                yl = yl[yl >= ytg]
                X = pd.DataFrame({"yl": yl, "down": down, "ytg": ytg, "lytg": np.log1p(ytg), "g2g": (yl <= 10) & (yl == ytg),
                                  "hsr": hsr, "pto": 3, "dto": 3, "h2": h2}).astype(float)
                ep = M["ep"].predict_proba(X) @ VAL
                d = np.diff(ep)  # should be <= 0: farther from the end zone is worth less
                rows.append({"h2": h2, "hsr": hsr, "down": down, "ytg": ytg, "violations": int((d > 0.05).sum()), "max_rise": float(d.max()),
                             "worst_yl": int(yl[1:][d.argmax()])})
    R = pd.DataFrame(rows)
    OUT["monotone"] = {"grid_curves": len(R), "curves_with_rise_over_0.05": int((R.violations > 0).sum()),
                       "steps_with_rise_over_0.05": int(R.violations.sum()), "max_rise": float(R.max_rise.max()),
                       "worst": R.sort_values("max_rise", ascending=False).head(8).to_dict("records")}
    print("monotone", {k: v for k, v in OUT["monotone"].items() if k != "worst"}); print(pd.DataFrame(OUT["monotone"]["worst"]))
    # EP at own 1 vs own 10, 1st and 10, end of first half (the QC-hold situation)
    X = pd.DataFrame({"yl": [99, 95, 90, 80, 75], "down": 1, "ytg": 10, "lytg": np.log1p(10), "g2g": 0, "hsr": 25, "pto": 0, "dto": 3, "h2": 0}).astype(float)
    OUT["own_goal_end_half"] = dict(zip(["own 1", "own 5", "own 10", "own 20", "own 25"], (M["ep"].predict_proba(X) @ VAL).round(3).tolist()))
    print("1st and 10, 25 s left in half:", OUT["own_goal_end_half"])

    # ---- 4. EPA on 2026 exactly as refresh.score() builds it
    p = chrono(load(2026))
    st = state_mask(p)
    p["ep_h"] = np.nan
    p.loc[st, "ep_h"] = M["ep"].predict_proba(refresh.feats(p[st])) @ VAL
    p["epa_h"] = p.groupby("game_id", group_keys=False).apply(refresh.epa_game)
    pr = p[p.play_type.isin(["pass", "run"]) & p.epa_h.notna() & p.epa.notna()]
    OUT["epa_2026"] = {"plays": int(len(pr)), "corr": float(np.corrcoef(pr.epa_h, pr.epa)[0, 1]), "mean_house": float(pr.epa_h.mean()),
                       "mean_nflverse": float(pr.epa.mean()), "rmse_gap": float(np.sqrt(((pr.epa_h - pr.epa) ** 2).mean()))}
    tg = pr.groupby(["game_id", "posteam"]).agg(h=("epa_h", "sum"), n=("epa", "sum"))
    OUT["epa_2026"]["team_game_corr"] = float(np.corrcoef(tg.h, tg.n)[0, 1])
    OUT["epa_2026"]["team_game_mean_abs_gap"] = float((tg.h - tg.n).abs().mean())
    # sum identity: within a possession run (same offense, same half, no score), EPA telescopes
    # safeties on punts: posteam is the punting team, so a safety there scores for posteam (epa_game always charges -2)
    sp = p[(p.safety == 1)]
    OUT["safety_rows_2026"] = int(len(sp)); OUT["safety_on_punts_2016_26"] = int(sum(((load(y).safety == 1) & (load(y).play_type == "punt")).sum() for y in range(2016, 2027)))
    print("EPA 2026", OUT["epa_2026"], "safeties on punts 2016-26:", OUT["safety_on_punts_2016_26"])
    # QC disagreement cases: end-of-half own-territory snaps
    pr = pr.assign(gap=pr.epa_h - pr.epa)
    big = pr.reindex(pr.gap.abs().sort_values(ascending=False).index).head(10)
    OUT["epa_biggest_gaps"] = big[["game_id", "qtr", "time", "down", "ydstogo", "yardline_100", "half_seconds_remaining", "epa_h", "epa", "desc"]].astype(str).values.tolist()
    print(big[["game_id", "qtr", "time", "down", "ydstogo", "yardline_100", "epa_h", "epa"]])

    # ---- 5. field goals
    fgr = {}
    allfg = pd.concat([load(y)[["season", "field_goal_attempt", "kick_distance", "field_goal_result", "extra_point_attempt", "extra_point_result"]] for y in range(2016, 2027)])
    fa = allfg[allfg.field_goal_attempt == 1]
    fgr["missing_distance_2016_26"] = int(fa.kick_distance.isna().sum()); fgr["attempts_2016_26"] = int(len(fa))
    fgr["rate_by_season"] = fa.assign(m=fa.field_goal_result == "made").groupby("season").m.mean().round(4).to_dict()
    xp = allfg[allfg.extra_point_attempt == 1]
    fgr["xp_rate_by_season"] = xp.assign(g=xp.extra_point_result == "good").groupby("season").g.mean().round(4).to_dict()
    te = fa[fa.season == 2026].dropna(subset=["kick_distance"])
    yte = (te.field_goal_result == "made").astype(int).values
    d = te.kick_distance.values
    p_dep = M["fg"].predict_proba(np.c_[d, d ** 2])[:, 1]
    res = {"deployed quadratic (2022-25)": p_dep}
    tr = fa[fa.season.between(2022, 2025)].dropna(subset=["kick_distance"])
    ytr = (tr.field_goal_result == "made").astype(int)
    lin = LogisticRegression().fit(np.c_[tr.kick_distance], ytr)
    res["linear in distance (2022-25)"] = lin.predict_proba(np.c_[d])[:, 1]
    tr2 = fa[fa.season.between(2024, 2025)].dropna(subset=["kick_distance"])
    q2 = LogisticRegression().fit(np.c_[tr2.kick_distance, tr2.kick_distance ** 2], (tr2.field_goal_result == "made").astype(int))
    res["quadratic, last 2 seasons only"] = q2.predict_proba(np.c_[d, d ** 2])[:, 1]
    res["constant rate (2022-25)"] = np.full(len(d), ytr.mean())
    fgr["test_2026"] = {k: {"brier": float(((v - yte) ** 2).mean()), "logloss": float(-(yte * np.log(v) + (1 - yte) * np.log(1 - v)).mean()), "mean_pred": float(v.mean())}
                        for k, v in res.items()}
    fgr["test_2026_n"] = int(len(te)); fgr["test_2026_made"] = float(yte.mean())
    bands = pd.cut(d, [0, 30, 40, 50, 55, 60, 70])
    fgr["cal_2026"] = [[str(b), int((bands == b).sum()), round(float(p_dep[bands == b].mean()), 3), round(float(yte[bands == b].mean()), 3)]
                       for b in bands.categories if (bands == b).sum()]
    fgr["coef"] = [float(M["fg"].intercept_[0])] + M["fg"].coef_[0].tolist()
    fgr["deployed_at"] = {x: float(M["fg"].predict_proba([[x, x * x]])[0, 1]) for x in (30, 41, 50, 54, 60, 65, 70)}
    OUT["fg"] = fgr
    print(json.dumps({k: v for k, v in fgr.items() if k not in ("rate_by_season",)}, indent=0)[:2500])

    # ---- 6. leverage index base (models.py): LI is computed into the play table but nothing on a graphic reads it
    OUT["li_base"] = float(M["li_base"])
    json.dump(OUT, open(TMP / "ep_review.json", "w"), indent=1, default=str)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
