"""Review of model 24: Deserve to Win, possession replay (nfl/dtw_model.py).

    python nfl/review/dtw_review.py        # ~10 min; writes /tmp/nfl-review/dtw_review.json and dtw_games.pkl

1. Walk-forward: for each test season S in 2020-2026 the drive-outcome model is refit on 2016..S-1 (2017..S-1 for 2020
   would leave too few seasons, so 2016 is always the first), then every decided game of S is replayed (5,000 draws).
2. What "deserved" should predict. A deserved margin that only restates the score is useless; one that strips out
   luck should predict a team's future better than the score does. For every team and every cut after k = 3..13 games,
   the season-to-date mean of (a) actual margin, (b) deserved margin (mean replayed margin), (c) DTW minus actual win,
   (d) nflverse EPA margin is compared as a predictor of the team's rest-of-season mean margin and next-game result.
3. Stability: the published number uses 20,000 draws with seed 7; other seeds are compared on 2026.
"""
import json, sys, time
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import load, TMP  # noqa: E402
import dtw_model as DT  # noqa: E402


def game_rows(gp, m, n=5000, seed=7):
    d, info = DT.game_dtw(gp, m, n=n, seed=seed)
    s = DT.last_snaps(gp)
    pr = DT.drive_probs(s, m)
    home = gp.home_team.iloc[0]
    off_home = s.posteam.values == home
    pos = np.clip(DT.OUTS, 0, None); neg = -np.clip(DT.OUTS, None, 0)
    e_off = pr @ pos; e_def = pr @ neg   # expected points to offense / to defense per possession
    act = DT.OUTS[DT.label(s)]
    act_h = np.where(off_home, np.clip(act, 0, None), -np.clip(act, None, 0)).sum()
    act_a = np.where(~off_home, np.clip(act, 0, None), -np.clip(act, None, 0)).sum()
    hs, as_ = gp.home_score.iloc[0], gp.away_score.iloc[0]
    eh = np.where(off_home, e_off, e_def).sum() + (hs - act_h)
    ea = np.where(~off_home, e_off, e_def).sum() + (as_ - act_a)
    return d, float(eh - ea), info


def main():
    t0 = time.time()
    P = {y: load(y, DT.COLS + ["season_type", "week", "epa", "play_type"]) for y in range(2016, 2027)}
    rows = []
    stab = {}
    for test in range(2020, 2027):
        m = DT.fit(pd.concat([P[y] for y in range(2016, test)]))
        for gid, gp in P[test].groupby("game_id"):
            if not gp.desc.astype(str).str.contains("END GAME").any(): continue
            hs, as_ = gp.home_score.iloc[0], gp.away_score.iloc[0]
            d, dm, info = game_rows(gp, m)
            e = gp[gp.play_type.isin(["pass", "run"]) & gp.epa.notna()]
            epa_m = e[e.posteam == gp.home_team.iloc[0]].epa.sum() - e[e.posteam == gp.away_team.iloc[0]].epa.sum()
            rows.append({"season": test, "game_id": gid, "week": int(gp.week.iloc[0]), "type": gp.season_type.iloc[0], "home": gp.home_team.iloc[0],
                         "away": gp.away_team.iloc[0], "margin": hs - as_, "dtw": d, "dmargin": dm, "epa_m": epa_m, "n_poss": info["n_poss"]})
            if test == 2026 and len(stab) < 60:
                stab[gid] = [DT.game_dtw(gp, m, n=20000, seed=s)[0] for s in (7, 1, 2, 3)]
        print(test, f"{time.time() - t0:.0f}s", flush=True)
    G = pd.DataFrame(rows); G.to_pickle(TMP / "dtw_games.pkl")
    OUT = {}
    from sklearn.metrics import roc_auc_score
    dec = G[G.margin != 0]
    y = (dec.margin > 0).astype(float)
    OUT["descriptive"] = {str(s): {"games": int(len(x)), "auc_vs_result": float(roc_auc_score(x.margin > 0, x.dtw)),
                                   "brier_vs_result": float(((x.dtw - (x.margin > 0)) ** 2).mean()),
                                   "deserving_team_lost": float(((x.dtw > .5) != (x.margin > 0)).mean()),
                                   "corr_dmargin_margin": float(np.corrcoef(x.dmargin, x.margin)[0, 1])} for s, x in dec.groupby("season")}
    OUT["stability_seeds_2026"] = {"games": len(stab), "max_range": float(max(max(v) - min(v) for v in stab.values())),
                                   "mean_range": float(np.mean([max(v) - min(v) for v in stab.values()]))}
    # ---- predictive test (regular season only)
    reg = G[G.type == "REG"]
    tg = pd.concat([reg.assign(team=reg.home, opp=reg.away, mar=reg.margin, dmar=reg.dmargin, dw=reg.dtw, em=reg.epa_m),
                    reg.assign(team=reg.away, opp=reg.home, mar=-reg.margin, dmar=-reg.dmargin, dw=1 - reg.dtw, em=-reg.epa_m)])
    tg["win"] = np.sign(tg.mar) * .5 + .5
    tg = tg.sort_values(["season", "team", "week"])
    pr = []
    for (s, t), x in tg.groupby(["season", "team"]):
        x = x.reset_index(drop=True)
        for k in range(3, min(14, len(x) - 1)):
            past, fut = x.iloc[:k], x.iloc[k:]
            pr.append({"season": s, "team": t, "k": k, "act": past.mar.mean(), "des": past.dmar.mean(), "epa": past.em.mean(),
                       "luck": (past.win - past.dw).mean(), "wins": past.win.mean(), "dwins": past.dw.mean(),
                       "fut": fut.mar.mean(), "fut_win": fut.win.mean(), "next": x.mar.iloc[k], "next_win": x.win.iloc[k]})
    Q = pd.DataFrame(pr); Q.to_pickle(TMP / "dtw_predict.pkl")
    pred = {}
    for col in ("act", "des", "epa", "wins", "dwins"):
        pred[col] = {"corr_rest_of_season_margin": float(np.corrcoef(Q[col], Q.fut)[0, 1]), "corr_next_game_margin": float(np.corrcoef(Q[col], Q.next)[0, 1]),
                     "corr_rest_of_season_win_pct": float(np.corrcoef(Q[col], Q.fut_win)[0, 1])}
    # out of sample: fit on 2020-2023 cuts, test on 2024-2026 cuts, rest-of-season margin
    import statsmodels.api as sm
    tr, te = Q[Q.season <= 2023], Q[Q.season >= 2024]
    oos = {}
    for name, cols in (("actual margin", ["act"]), ("deserved margin", ["des"]), ("EPA margin", ["epa"]), ("actual + deserved", ["act", "des"]),
                       ("actual + EPA", ["act", "epa"]), ("actual + deserved + EPA", ["act", "des", "epa"]), ("wins", ["wins"]), ("deserved wins", ["dwins"])):
        fit = sm.WLS(tr.fut, sm.add_constant(tr[cols]), weights=1.0).fit()
        p = fit.predict(sm.add_constant(te[cols]))
        oos[name] = {"rmse_rest_of_season_margin_2024_26": float(np.sqrt(((p - te.fut) ** 2).mean())), "coef": fit.params.round(3).to_dict()}
    oos["constant"] = {"rmse_rest_of_season_margin_2024_26": float(np.sqrt(((tr.fut.mean() - te.fut) ** 2).mean()))}
    # by cut size
    byk = {}
    for k, x in Q.groupby(pd.cut(Q.k, [2, 5, 9, 13])):
        byk[str(k)] = {c: float(np.corrcoef(x[c], x.fut)[0, 1]) for c in ("act", "des", "epa")}
    OUT["predictive"] = {"n_cuts": int(len(Q)), "correlations": pred, "out_of_sample": oos, "by_games_played": byk}
    print(json.dumps(OUT, indent=0, default=str)[:6000])
    json.dump(OUT, open(TMP / "dtw_review.json", "w"), indent=1, default=str)
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
