"""Box-score models: Hollinger Game Score, player box vs team box totals, possessions, and Four Factors in points.

  python nba/review/box_checks.py     -> /tmp/nba-review/box_checks.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M = C.M
FF = ["efg", "tovr", "orbr", "ftr"]


def hollinger(pts, fgm, fga, ftm, fta, orb, drb, stl, ast, blk, pf, tov):
    """Hollinger's Game Score as published (ESPN, 2000s): PTS + 0.4 FG - 0.7 FGA - 0.4 (FTA - FT) + 0.7 ORB + 0.3 DRB
    + STL + 0.7 AST + 0.7 BLK - 0.4 PF - TOV."""
    return pts + .4 * fgm - .7 * fga - .4 * (fta - ftm) + .7 * orb + .3 * drb + stl + .7 * ast + .7 * blk - .4 * pf - tov


def ff_fit(h):
    X = np.c_[[h[f] - h[f + "_a"] for f in FF]].T; X1 = np.c_[X, np.ones(len(h))]
    b, *_ = np.linalg.lstsq(X1, h.net.values, rcond=None)
    pred = X1 @ b; r2 = 1 - ((h.net - pred) ** 2).sum() / ((h.net - h.net.mean()) ** 2).sum()
    return dict(zip(FF + ["intercept"], np.round(b, 1))), round(float(r2), 3), h.net.values - pred


def hist_ff(season):
    g = C.hist_games(season)
    out = []
    for s, o in (("h", "a"), ("a", "h")):
        d = pd.DataFrame({"game_id": g.game_id, "efg": (g[f"fgm_{s}"] + .5 * g[f"tpm_{s}"]) / g[f"fga_{s}"],
                          "tovr": g[f"tov_{s}"] / (g[f"fga_{s}"] + .44 * g[f"fta_{s}"] + g[f"tov_{s}"]),
                          "orbr": g[f"orb_{s}"] / (g[f"orb_{s}"] + g[f"drb_{o}"]), "ftr": g[f"ftm_{s}"] / g[f"fga_{s}"]})
        out.append(d)
    h = out[0].merge(out[1], on="game_id", suffixes=("", "_a")).merge(g[["game_id", "net"]], on="game_id")
    return h.dropna()


if __name__ == "__main__":
    res = {}
    pb = M.PB[~M.PB.dnp.astype(bool)].copy()
    for c in ("MIN", "PTS", "OREB", "DREB", "REB", "STL", "AST", "BLK", "PF", "TO"):
        pb[c] = pd.to_numeric(pb[c], errors="coerce")
    pb = pb.dropna(subset=["PTS", "FG", "FT"])
    pb[["fgm", "fga"]] = pb.FG.apply(lambda s: pd.Series(M.mk(s))); pb[["ftm", "fta"]] = pb.FT.apply(lambda s: pd.Series(M.mk(s)))
    pb[["tpm", "tpa"]] = pb["3PT"].apply(lambda s: pd.Series(M.mk(s)))
    pb["gs_house"] = pb.apply(M.game_score, axis=1)
    pb["gs_ref"] = hollinger(pb.PTS, pb.fgm, pb.fga, pb.ftm, pb.fta, pb.OREB, pb.DREB, pb.STL, pb.AST, pb.BLK, pb.PF, pb.TO)
    res["game_score"] = {"player_games": int(len(pb)), "max_abs_diff_vs_hollinger": float((pb.gs_house - pb.gs_ref).abs().max()),
                         "pts_equals_2fg_plus_3_plus_ft": int((pb.PTS == 2 * pb.fgm + pb.tpm + pb.ftm).sum()),
                         "reb_equals_oreb_plus_dreb": int((pb.REB == pb.OREB + pb.DREB).sum()),
                         "pctiles": {q: round(float(pb.gs_house.quantile(q / 100)), 1) for q in (50, 90, 99)},
                         "season_max": round(float(pb.gs_house.max()), 1),
                         "top10_cutoff": round(float(pb.gs_house.nlargest(10).min()), 1)}
    # textbook example: 30 pts, 11-20 FG, 6-8 FT, 2 OREB, 8 DREB, 2 STL, 5 AST, 1 BLK, 3 PF, 3 TO
    res["game_score"]["worked_example"] = round(float(hollinger(30, 11, 20, 6, 8, 2, 8, 2, 5, 1, 3, 3)), 2)
    # player sums vs team box
    tb = M.tg().set_index(["game_id", "team"])
    sums = pb.groupby(["game_id", "team"])[["PTS", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "OREB", "DREB"]].sum()
    j = sums.join(tb[["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb"]], rsuffix="_t")
    res["player_vs_team_totals"] = {"team_games": int(len(j))} | {
        k: int((j[a] != j[b]).sum()) for k, a, b in (("pts", "PTS", "pts"), ("fgm", "fgm", "fgm_t"), ("fga", "fga", "fga_t"), ("3pm", "tpm", "tpm_t"),
                                                    ("fta", "fta", "fta_t"), ("ftm", "ftm", "ftm_t"), ("oreb_mismatch_team_rebounds_expected", "OREB", "orb"))}
    # possessions: both teams get the same count; check range
    t = M.tg(); res["possessions"] = {"min": round(float(t.poss.min()), 1), "max": round(float(t.poss.max()), 1), "mean": round(float(t.poss.mean()), 1),
                                      "ot_games_mean": round(float(t[t.game_id.isin(M.GAMES[M.GAMES.home_lines.str.count(r"\|") >= 4].game_id)].poss.mean()), 1)}
    # Four Factors: production weights, fit quality, stability across halves and seasons
    h = t[t.home].merge(t[~t.home][["game_id"] + FF], on="game_id", suffixes=("", "_a"))
    w, r2, resid = ff_fit(h)
    res["four_factors_this_season"] = {"games": len(h), "weights_per100": w, "r2": r2, "resid_sd_per100": round(float(resid.std()), 2),
                                       "production_weights": {k: round(float(v), 1) for k, v in M.ff_weights().items()}}
    hs = h.sort_values("date"); a, b = hs.iloc[: len(hs) // 2], hs.iloc[len(hs) // 2:]
    res["four_factors_split_halves"] = {"first": ff_fit(a)[0], "second": ff_fit(b)[0]}
    res["four_factors_by_season"] = {}
    for s in (2019, 2022, 2023, 2024, 2025, 2026):
        w_, r2_, _ = ff_fit(hist_ff(s)); res["four_factors_by_season"][s] = {"weights": w_, "r2": r2_}
    # points reconciliation for one game: factor points + intercept + residual = margin
    g0 = M.GAMES.game_id.iloc[-1]; gg = M.GAMES.set_index("game_id").loc[g0]
    fp = M.four_factor_points(g0, gg.home)
    res["four_factors_example"] = {"game": g0, "factor_points_home": {k: round(v, 2) for k, v in fp.items()}, "sum": round(sum(fp.values()), 2),
                                   "actual_margin": int(gg.home_score - gg.away_score)}
    # how much of each game's margin the four factor points explain (sum of factor points vs margin), this season
    wts = M.ff_weights(); diffs = []
    for r in h.itertuples():
        s = sum(wts[f] * (getattr(r, f) - getattr(r, f + "_a")) * r.poss / 100 for f in FF)
        diffs.append((s, r.pts - r.pts_o))
    d = np.array(diffs); res["four_factors_sum_vs_margin"] = {"mean_abs_gap_pts": round(float(np.abs(d[:, 0] - d[:, 1]).mean()), 2),
                                                              "p90_abs_gap_pts": round(float(np.percentile(np.abs(d[:, 0] - d[:, 1]), 90)), 2)}
    C.dump("box_checks", res); print(json.dumps(res, indent=1, default=str))
