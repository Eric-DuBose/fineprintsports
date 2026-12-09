"""Model 25, second pass: checks that need the Player of the Game table from credit_review.py.

    python nfl/review/credit_extra.py     # after qc_sweep.py and credit_review.py; ~3 min; writes /tmp/nfl-review/credit_extra.json

1. Player of the Game by position (positions from the facts files the sweep wrote).
2. Sensitivity of the pick to the exchange rate b (the stale clutch_coef.json value, and +-20%).
3. Punt credit: does the WPA given to punter and returner add up to the play's WPA, with the right sign?
4. Split-half reliability (odd vs even weeks, 2026) of per-play credit: QB EPA per dropback (house vs nflverse EPA),
   receiver EPA per target under credit v1 (full interception) and v2 (incompletion counterfactual).
"""
import json, sys, pickle, collections
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import NFL, TMP  # noqa: E402
import credit as CR  # noqa: E402


def split_half(df, key, val, n_min):
    """Correlation of per-player mean `val` in odd vs even weeks, players with n_min+ plays in each half."""
    df = df.assign(half=np.where(df.week % 2 == 1, "odd", "even"))
    g = df.groupby([key, "half"])[val].agg(["mean", "size"]).unstack()
    g = g[(g[("size", "odd")] >= n_min) & (g[("size", "even")] >= n_min)]
    return {"players": int(len(g)), "r": float(np.corrcoef(g[("mean", "odd")], g[("mean", "even")])[0, 1])}


def main():
    OUT = {}
    S = json.load(open(TMP / "qc_sweep.json"))
    R = pd.read_pickle(TMP / "credit_potg.pkl").set_index("game_id")
    D = pd.read_pickle(NFL / "data/pbp_2026_merged.pkl")
    M = pickle.load(open(NFL / "data/house_models.pkl", "rb"))
    WPM = pickle.load(open(NFL / "data/house_wp.pkl", "rb"))
    ST_MEANS = json.load(open(NFL / "data/st_means.json"))
    SCRIM = D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()
    P = D[SCRIM].copy(); P["db"] = P.qb_dropback == 1

    # 1. position of the pick
    c = collections.Counter()
    for r in S["results"]:
        nm = r["potg"][0]; pos = [t[2] for t in r["top_players"] if t[0] == nm]
        c[pos[0] if pos else "?"] += 1
    OUT["potg_by_position"] = dict(c.most_common())

    # 2. b sensitivity (game tables rebuilt as in credit_review.py)
    b_now = CR.exchange_rate(CR.credit(P, M))
    b_json = json.load(open(NFL / "data/clutch_coef.json"))["b"]
    GM = pd.read_csv(NFL / "raw/games.csv", low_memory=False).set_index("game_id")
    changes = {"clutch_coef.json": 0, "b x 0.8": 0, "b x 1.2": 0, "EPA only (b -> inf)": 0, "WPA only (b -> 0)": 0}
    for gid in R.index:
        g = D[D.game_id == gid].reset_index(drop=True); gp = P[P.game_id == gid]
        PST = CR.st_credit(CR.st_plays(g, M, WPM["ko_ep"]), ST_MEANS).set_index("pid")
        PLY = CR.credit(gp, M).set_index("pid")
        for pid_, r_ in PST.iterrows():
            if pid_ in PLY.index:
                PLY.loc[pid_, ["epa", "wpa", "epa_c"]] += r_[["epa", "wpa", "epa_c"]].values.astype(float); PLY.loc[pid_, "n"] += r_.n
            else:
                PLY.loc[pid_, ["game_id", "team", "epa", "wpa", "epa_c", "n", "side"]] = [gid, r_.team, r_.epa, r_.wpa, r_.epa_c, r_.n, "S"]
        PLY[["epa", "wpa", "epa_c"]] = PLY[["epa", "wpa", "epa_c"]].astype(float)
        win = R.loc[gid, "win"]; base = R.loc[gid, "potg"]
        for k, b in (("clutch_coef.json", b_json), ("b x 0.8", .8 * b_now), ("b x 1.2", 1.2 * b_now), ("EPA only (b -> inf)", 1e9), ("WPA only (b -> 0)", 1e-9)):
            changes[k] += int(CR.pick_potg(PLY, b, win)[0] != base)
    OUT["b_now"] = b_now; OUT["b_clutch_coef_json"] = b_json; OUT["potg_changes_vs_published_rule"] = changes

    # 3. punt WPA bookkeeping
    sp = pd.concat([CR.st_plays(x, M, WPM["ko_ep"]) for _, x in D.groupby("game_id")])
    pun = sp[sp.role.isin(["P", "PR"])]
    play = D.set_index(["game_id", "play_id"])
    rows = []
    for (gid, pl), x in pun.groupby(["game_id", "play_id"]):
        r = play.loc[(gid, pl)]
        w_play_punting = r.wpa_h if pd.notna(r.wpa_h) else 0.0   # offense (punting team) view
        p_ = x[x.role == "P"]; q_ = x[x.role == "PR"]
        w_punter = float(p_.wpa.sum()); w_ret = float(q_.wpa.sum())
        rows.append({"play_wpa_punting": w_play_punting, "punter_wpa": w_punter, "returner_wpa": w_ret,
                     "net_to_punting": w_punter - w_ret})
    U = pd.DataFrame(rows)
    big = U.play_wpa_punting.abs() > .01
    OUT["punts"] = {"punts": int(len(U)), "with_abs_play_wpa_over_1pt": int(big.sum()),
                    "punter_wpa_sign_opposite_play_among_those": int((np.sign(U.punter_wpa) == -np.sign(U.play_wpa_punting))[big & (U.punter_wpa != 0)].sum()),
                    "net_credit_sign_opposite_play_among_those": int((np.sign(U.net_to_punting) == -np.sign(U.play_wpa_punting))[big & (U.net_to_punting != 0)].sum()),
                    "sum_play_wpa_punting": float(U.play_wpa_punting.sum()), "sum_net_credited_to_punting": float(U.net_to_punting.sum()),
                    "mean_abs_gap": float((U.net_to_punting - U.play_wpa_punting).abs().mean())}

    # 4. split-half reliability
    P["week"] = P.week.astype(int)
    db = P[P.db]
    qb = db.assign(pid=np.where(db.passer_player_id.notna(), db.passer_player_id, db.rusher_player_id))
    OUT["reliability"] = {"QB house EPA per dropback": split_half(qb, "pid", "epa_h", 100),
                          "QB nflverse EPA per dropback": split_half(qb[qb.epa.notna()], "pid", "epa", 100),
                          "QB yards per dropback": split_half(qb.assign(y=qb.yards_gained.fillna(0)), "pid", "y", 100)}
    tg = db[db.receiver_player_id.notna()].copy()
    tg["inc_x"] = np.nan
    ints = tg[tg.interception == 1]
    tg.loc[ints.index, "inc_x"] = CR.incompletion_epa(ints, M)
    tg["v1"] = tg.epa_h
    tg["v2"] = np.where(tg.inc_x.notna() & (tg.epa_h < tg.inc_x), tg.inc_x, tg.epa_h)
    for v in ("v1", "v2"):
        OUT["reliability"][f"receiver EPA per target, credit {v}"] = split_half(tg, "receiver_player_id", v, 25)
    OUT["reliability"]["receiver yards per target"] = split_half(tg.assign(y=tg.yards_gained.fillna(0)), "receiver_player_id", "y", 25)
    print(json.dumps(OUT, indent=1, default=str))
    json.dump(OUT, open(TMP / "credit_extra.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
