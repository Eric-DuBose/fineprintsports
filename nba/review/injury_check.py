"""Injury adjustment review (nba/predict.py injury_cost): does the cached injury report match any player, and what
is the injury cost per missing player worth on real games?

  python nba/review/injury_check.py     -> /tmp/nba-review/injury_check.json

Empirical test on 2025-26 (player box from fetch_history.py): a regular is "missing" when he has played 5+ games for
the team before the date and is absent or DNP that night. His value is predict.py's formula without the 0.22,
max(0, Game Score - 5) x min(1, minutes / 32), from his games before the date. The residual of the walk-forward
rating forecast (hist_ratings.py, recap system) is regressed on the away-minus-home missing value; the slope is the
points per unit that INJ_K = 0.22 assumes.
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
P, M = C.P, C.M

if __name__ == "__main__":
    res = {}
    inj = json.loads((C.NBA / "data/injuries_2026-12-08.json").read_text())
    vals = P.player_values()
    keys = {(t, P.name_key(n)) for n, t in zip(vals.name, vals.team)}
    res["report_2026_12_08"] = {"players": len(inj), "with_id": sum(1 for i in inj if i["id"]),
                                "matched_by_id": sum(1 for i in inj if i["id"] in vals.index),
                                "matched_by_name": sum(1 for i in inj if i["name"] in set(vals.name)),
                                "matched_by_production_now (team and name)": sum(1 for i in inj if (i["team"], P.name_key(i["name"])) in keys),
                                "suspensions": sum(1 for i in inj if "suspen" in i["status"].lower())}
    byname = vals.reset_index().drop_duplicates("name").set_index("name")
    fixed = [dict(i, id=str(byname.loc[i["name"], "player_id"])) if i["name"] in byname.index else i for i in inj]
    out = {}
    for h, a in (("ATL", "BOS"), ("MEM", "SA")):
        ch, rh = P.injury_cost(h, fixed, vals); ca, ra = P.injury_cost(a, fixed, vals)
        out[f"{a} at {h}"] = {"home_cost": round(ch, 1), "away_cost": round(ca, 1), "home_players": rh, "away_players": ra}
    res["dec8_cost_if_matched_by_name"] = out
    # empirical value of a missing regular, 2025-26
    b = pd.read_csv(C.HIST / "player_box_2026.csv", dtype={"game_id": str, "player_id": str})
    g = C.hist_games(2026); dmap = dict(zip(g.game_id, g.date)); b["date"] = b.game_id.map(dmap); b = b[b.date.notna()]
    b["played"] = (~b.dnp.astype(bool)) & (b.MIN.fillna(0) > 0)
    pl = b[b.played].copy()
    pl["gs"] = pl.PTS + .4 * pl.FGM - .7 * pl.FGA - .4 * (pl.FTA - pl.FTM) + .7 * pl.OREB + .3 * pl.DREB + pl.STL + .7 * pl.AST + .7 * pl.BLK - .4 * pl.PF - pl.TO
    pl = pl.sort_values("date")
    team_games = g[["game_id", "date", "home", "away"]]
    miss = {}
    for team in sorted(set(g.home)):
        tg_ = team_games[(team_games.home == team) | (team_games.away == team)].sort_values("date")
        p_ = pl[pl.team == team]
        for x in tg_.itertuples():
            prev = p_[p_.date < x.date].groupby("player_id").agg(gs=("gs", "mean"), mpg=("MIN", "mean"), gp=("gs", "size"))
            prev = prev[prev.gp >= 5]
            here = set(p_[p_.game_id == x.game_id].player_id)
            gone = prev[~prev.index.isin(here)]
            # only players still on the team: played for it within its last 10 games
            recent = set(p_[(p_.date < x.date)].groupby("player_id").date.max().loc[lambda s: s >= (tg_[tg_.date < x.date].date.iloc[-10] if (tg_.date < x.date).sum() >= 10 else "0")].index)
            gone = gone[gone.index.isin(recent)]
            miss[(x.game_id, team)] = float((np.maximum(0, gone.gs - 5) * np.minimum(1, gone.mpg / 32)).sum())
    v = pd.read_csv(C.TMP / "hist_systems.csv", dtype={"game_id": str}); v = v[v.season == 2026]
    v["mh"] = [miss.get((gid, h), 0) for gid, h in zip(v.game_id, v.home)]
    v["ma"] = [miss.get((gid, a), 0) for gid, a in zip(v.game_id, v.away)]
    v = v[v.day >= 14]
    v["res"] = v.margin - v.m_card_no_xm
    X = np.c_[v.ma - v.mh, np.ones(len(v))]; bcoef, *_ = np.linalg.lstsq(X, v.res.values, rcond=None)
    r = v.res.values - X @ bcoef; se = float(np.sqrt(np.linalg.inv(X.T @ X)[0, 0] * r.var()))
    res["empirical_2025_26"] = {"games": len(v), "slope_points_per_unit": round(float(bcoef[0]), 3), "se": round(se, 3), "INJ_K": P.INJ_K,
                                "mean_missing_value_per_team_game": round(float(pd.concat([v.mh, v.ma]).mean()), 2),
                                "share_team_games_with_missing_value": round(float((pd.concat([v.mh, v.ma]) > 0).mean()), 3)}
    for k in (0.0, P.INJ_K, float(bcoef[0])):
        m = v.m_card_no_xm + k * (v.ma - v.mh)
        res["empirical_2025_26"][f"margin_rmse_k={round(k, 3)}"] = round(C.rmse(m, v.margin), 3)
        res["empirical_2025_26"][f"brier_sd13.5_k={round(k, 3)}"] = round(C.brier(C.phi(m / 13.5), v.y), 4)
    e0 = (v.m_card_no_xm - v.margin) ** 2; e1 = (v.m_card_no_xm + P.INJ_K * (v.ma - v.mh) - v.margin) ** 2
    res["empirical_2025_26"]["sq_err_diff_k0.22_minus_k0"] = C.boot_diff(e1, e0)
    C.dump("injury_check", res); print(json.dumps(res, indent=1, default=str))
