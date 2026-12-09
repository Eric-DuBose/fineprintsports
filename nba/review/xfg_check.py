"""Shot quality review: house xFG out of sample, expected points reconciliation, shooter shrinkage, and whether the
shot-quality margin predicts future results (the 70/30 rating target in nba/predict.py).

  python nba/review/xfg_check.py     -> /tmp/nba-review/xfg_check.json, /tmp/nba-review/xm_asof_{2026,2027}.csv

Seasons: 2027 = this season (nba/data), 2026 = 2025-26 from fetch_history.py (ESPN play-by-play, same fields).
Walk-forward: shots on date D are priced with a table built only from shots before D.
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M = C.M
K = 40


def shots_for(plays):
    """Run the production shots() on another season's plays (swap the module cache, then restore it)."""
    pl, sh = M._PL, M._SH
    try:
        M._PL, M._SH = plays, None
        return M.shots().copy()
    finally:
        M._PL, M._SH = pl, sh


def load(season):
    if season == 2027:
        sh = M.shots().copy(); dmap = M.GAMES.set_index("game_id").date_et
        sh["date"] = sh.game_id.map(dmap)
        pb = M.PB[M.PB.FT.notna()].copy(); pb[["ftm", "fta"]] = pb.FT.apply(lambda s: pd.Series(M.mk(s)))
        pb["date"] = pb.game_id.map(dmap)
        g = C.current_games()
    else:
        pl = pd.read_csv(C.HIST / f"plays_{season}.csv.gz", dtype={"game_id": str, "p1": str, "p2": str}, low_memory=False)
        for c in ("p1", "p2"): pl[c] = pl[c].fillna("")
        dmap = pl.drop_duplicates("game_id").set_index("game_id").date
        sh = shots_for(pl); sh["date"] = sh.game_id.map(dmap)
        b = pd.read_csv(C.HIST / f"player_box_{season}.csv", dtype={"game_id": str, "player_id": str})
        pb = b.rename(columns={"FTM": "ftm", "FTA": "fta"}).dropna(subset=["fta"]); pb["date"] = pb.game_id.map(dmap)
        pb = pb[pb.date.notna()]
        g = C.hist_games(season)
    sh = sh[sh.date.notna()]
    return sh, pb, g


def table(train, k=K):
    band = train.groupby("db").made.mean()
    c = train.groupby(["db", "fam"]).made.agg(["sum", "count"]).reset_index()
    c["xfg"] = (c["sum"] + k * c.db.map(band)) / (c["count"] + k)
    return c.set_index(["db", "fam"]).xfg, band


def price(test, tab, band, lg):
    key = list(zip(test.db, test.fam))
    x = np.array([tab.get(kk, band.get(kk[0], lg)) for kk in key], float)
    return x


def walk(sh, start_days=7):
    dates = sorted(sh.date.unique()); out = []
    d0 = pd.Timestamp(dates[0])
    for d in dates:
        if (pd.Timestamp(d) - d0).days < start_days: continue
        tr, te = sh[sh.date < d], sh[sh.date == d].copy()
        tab, band = table(tr); lg = tr.made.mean()
        te["x_house"] = price(te, tab, band, lg)
        te["x_band"] = te.db.map(band).fillna(lg).values
        te["x_league"] = lg
        # same split, 2s and 3s only
        te["x_23"] = te.is3.map(tr.groupby("is3").made.mean()).values
        # shooter shrinkage: logit shift from the shooter's earlier makes above house expectation, k_s shots of prior
        trx = tr.copy(); trx["xh"] = price(trx, tab, band, lg)
        s = trx.groupby("p1").agg(mk=("made", "sum"), ex=("xh", "sum"), n=("made", "size"))
        for ks in (100, 300):
            adj = ((s.mk - s.ex) / (s.n + ks)).reindex(te.p1).fillna(0).values
            te[f"x_shooter{ks}"] = np.clip(te.x_house + adj, .01, .99)
        out.append(te)
    return pd.concat(out)


def zone_cal(v, col):
    return {z: {"n": int(len(x)), "pred": round(float(x[col].mean()), 3), "actual": round(float(x.made.mean()), 3),
                "logloss": round(C.logloss(x[col], x.made), 4)} for z, x in v.groupby("db")}


def xm_asof(sh, pb, g):
    """Shot-quality margin per game with the table and FT% as of the end of that game's date (what the nightly cache sees)."""
    rows = []
    for d in sorted(sh.date.unique()):
        tr = sh[sh.date <= d]; tab, band = table(tr); lg = tr.made.mean()
        te = sh[sh.date == d].copy(); te["xpts"] = price(te, tab, band, lg) * te.pts_att
        f = pb[pb.date <= d].groupby("player_id")[["ftm", "fta"]].sum(); lgft = f.ftm.sum() / f.fta.sum()
        ftp = (f.ftm + 20 * lgft) / (f.fta + 20)
        pt = pb[pb.date == d].copy(); pt["xft"] = pt.fta * pt.player_id.map(ftp).fillna(lgft)
        a = te.groupby(["game_id", "team"]).xpts.sum().add(pt.groupby(["game_id", "team"]).xft.sum(), fill_value=0)
        rows.append(a)
    a = pd.concat(rows).rename("xp").reset_index()
    h = g[["game_id", "home", "away"]].merge(a, left_on=["game_id", "home"], right_on=["game_id", "team"]).merge(
        a, left_on=["game_id", "away"], right_on=["game_id", "team"], suffixes=("_h", "_a"))
    h["xm"] = h.xp_h - h.xp_a
    return h[["game_id", "xm"]]


def reconcile(season, sh, pb):
    tab, band = table(sh); lg = sh.made.mean()
    sh = sh.copy(); sh["x"] = price(sh, tab, band, lg)
    f = pb.groupby("player_id")[["ftm", "fta"]].sum(); lgft = f.ftm.sum() / f.fta.sum()
    ftp = (f.ftm + 20 * lgft) / (f.fta + 20)
    return {"shots": int(len(sh)), "actual_shot_pts": int((sh.made * sh.pts_att).sum()), "expected_shot_pts": round(float((sh.x * sh.pts_att).sum()), 1),
            "actual_ft": int(f.ftm.sum()), "expected_ft": round(float((f.fta * ftp).sum()), 1),
            "in_sample_logloss": round(C.logloss(sh.x, sh.made), 4)}


def predictive(g, xm, label):
    """Does shot-quality margin predict future margins? Walk-forward ridge ratings with target mix w (0 = real margin only,
    1 = shot quality only), next-day log loss and margin RMSE with each mix's best sd."""
    g = g.merge(xm, on="game_id", how="left", suffixes=("_old", "")) if "xm" in g else g.merge(xm, on="game_id", how="left")
    if "xm_old" in g: g = g.drop(columns="xm_old")
    dates = sorted(g.date.unique()); d0 = pd.Timestamp(dates[0]); res = {}
    preds = {w: [] for w in (0, .15, .3, .5, .7, 1.0)}; ys, ms = [], []
    for d in dates:
        if (pd.Timestamp(d) - d0).days < 14: continue
        te = g[g.date == d]
        for w in preds:
            r, hca, pace = C.ridge(g, d, w_shot=w)
            preds[w].append((r.reindex(te.home).values - r.reindex(te.away).values + hca) * pace / 100)
        ys.append((te.home_score > te.away_score).values); ms.append((te.home_score - te.away_score).values)
    y, mm = np.concatenate(ys), np.concatenate(ms)
    for w, v in preds.items():
        m = np.concatenate(v)
        grid = np.arange(9, 16.01, .25); ll = [C.logloss(C.phi(m / s), y) for s in grid]; s = grid[int(np.argmin(ll))]
        res[f"w={w}"] = {"logloss_best_sd": round(min(ll), 4), "sd": float(s), "logloss_sd13.5": round(C.logloss(C.phi(m / 13.5), y), 4),
                         "brier_sd13.5": round(C.brier(C.phi(m / 13.5), y), 4), "margin_rmse": round(C.rmse(m, mm), 3)}
    res["games"] = int(len(y))
    # paired: w=0.3 vs w=0 squared margin errors
    e0 = (np.concatenate(preds[0]) - mm) ** 2; e3 = (np.concatenate(preds[.3]) - mm) ** 2
    res["sq_err_diff_w0.3_minus_w0"] = C.boot_diff(e3, e0)
    return res


def split_half(g, xm):
    """Correlation of a team's first-half average (real margin, shot-quality margin) with its second-half real margin."""
    g = g.drop(columns=[c for c in ("xm",) if c in g]).merge(xm, on="game_id")
    rows = []
    for r in g.itertuples():
        rows.append((r.home, r.date, r.home_score - r.away_score, r.xm)); rows.append((r.away, r.date, r.away_score - r.home_score, -r.xm))
    t = pd.DataFrame(rows, columns=["team", "date", "m", "xm"]).sort_values("date")
    t["k"] = t.groupby("team").cumcount(); n = t.groupby("team").k.transform("max") + 1
    a, b = t[t.k < n / 2].groupby("team")[["m", "xm"]].mean(), t[t.k >= n / 2].groupby("team").m.mean()
    return {"teams": int(len(a)), "corr_first_real_vs_second_real": round(float(np.corrcoef(a.m, b)[0, 1]), 3),
            "corr_first_shotq_vs_second_real": round(float(np.corrcoef(a.xm, b)[0, 1]), 3),
            "corr_first_70_30_vs_second_real": round(float(np.corrcoef(.7 * a.m + .3 * a.xm, b)[0, 1]), 3)}


if __name__ == "__main__":
    res = {}
    for season in (2027, 2026):
        sh, pb, g = load(season)
        v = walk(sh)
        r = {"shots_scored": int(len(v))}
        for col in ("x_house", "x_shooter100", "x_shooter300", "x_band", "x_23", "x_league"):
            r[col] = {"logloss": round(C.logloss(v[col], v.made), 4), "brier": round(C.brier(v[col], v.made), 4)}
        r["by_zone_house"] = zone_cal(v, "x_house")
        r["calibration_house"] = C.calib(v.x_house, v.made, edges=(0, .2, .3, .4, .5, .6, .7, 1.0001))
        r["by_zone_band"] = {z: x["logloss"] for z, x in zone_cal(v, "x_band").items()}
        r["reconcile_full_season"] = reconcile(season, sh, pb)
        xm = xm_asof(sh, pb, g); xm.to_csv(C.TMP / f"xm_asof_{season}.csv", index=False)
        if season == 2027:
            cached = C.current_games()[["game_id", "xm"]].merge(xm, on="game_id", suffixes=("_cache", "_asof"))
            r["cache_vs_asof"] = {"games": int(len(cached)), "mean_abs_diff": round(float((cached.xm_cache - cached.xm_asof).abs().mean()), 2),
                                  "max_abs_diff": round(float((cached.xm_cache - cached.xm_asof).abs().max()), 2),
                                  "missing_in_cache": int(C.current_games().xm.isna().sum())}
            # reproduce the production function on three games with the full-season table
            for gid in list(g.game_id[:3]):
                e = M.expected_points(gid); gg = M.GAMES.set_index("game_id").loc[gid]
                r.setdefault("prod_xm_full_table", {})[gid] = round(e[gg.home]["xpts"] - e[gg.away]["xpts"], 2)
        r["predictive_asof_xm"] = predictive(g.copy(), xm, season)
        r["split_half"] = split_half(g.copy(), xm)
        res[str(season)] = r
        print(season, json.dumps(r, indent=1, default=str))
    C.dump("xfg_check", res)
