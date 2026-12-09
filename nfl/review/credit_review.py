"""Review of model 25: player credit, impact and Player of the Game (nfl/credit.py, as recap.py assembles it).

    python nfl/review/credit_review.py      # run after nfl/review/qc_sweep.py (needs its git-ignored caches); ~5 min

Rebuilds every decided 2026 game's player table exactly as recap.py does (scrimmage credit + special teams folded in),
then checks: how credited EPA and WPA add up against the plays; the exchange rate b; how often the Player of the Game
agrees with simple alternatives; how stable the pick is to b and to the garbage-time weight.
Writes /tmp/nfl-review/credit_review.json.
"""
import json, sys, pickle
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import NFL, TMP  # noqa: E402
import credit as CR  # noqa: E402


def main():
    D = pd.read_pickle(NFL / "data/pbp_2026_merged.pkl")
    M = pickle.load(open(NFL / "data/house_models.pkl", "rb"))
    WPM = pickle.load(open(NFL / "data/house_wp.pkl", "rb"))
    ST_MEANS = json.load(open(NFL / "data/st_means.json"))
    GM = pd.read_csv(NFL / "raw/games.csv", low_memory=False).set_index("game_id")
    SCRIM = D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()
    P = D[SCRIM].copy(); P["db"] = P.qb_dropback == 1
    OUT = {}

    # ---- 1. how credit adds up (season, scrimmage plays)
    LG = CR.credit(P, M)
    off = LG[LG.side == "O"]; de = LG[LG.side == "D"]
    OUT["sums"] = {"play_epa_total": float(P.epa_h.sum()), "credited_offense_epa_total": float(off.epa.sum()),
                   "credited_defense_epa_total": float(de.epa.sum()), "play_wpa_total": float(P.wpa_h.fillna(0).sum()),
                   "credited_offense_wpa_total": float(off.wpa.sum()),
                   "dropbacks_with_target": int((P.db & P.receiver_player_id.notna()).sum()), "plays": int(len(P)),
                   "note": "QB and targeted receiver each get the full play; defenders get -EPA only on plays with EPA < 0"}
    OUT["exchange_rate_b_all_2026"] = CR.exchange_rate(LG)
    OUT["clutch_coef_json_b"] = json.load(open(NFL / "data/clutch_coef.json"))["b"]

    # ---- 2. per game player tables, as recap.py builds them
    dec = [g for g in D.game_id.unique() if g in GM.index and pd.notna(GM.loc[g, "result"]) and GM.loc[g, "result"] != 0]
    rows = []
    for gid in sorted(dec):
        g = D[D.game_id == gid].reset_index(drop=True)
        gp = P[P.game_id == gid]
        hs, as_ = GM.loc[gid, "home_score"], GM.loc[gid, "away_score"]
        win = GM.loc[gid, "home_team"] if hs > as_ else GM.loc[gid, "away_team"]
        PST = CR.st_credit(CR.st_plays(g, M, WPM["ko_ep"]), ST_MEANS).set_index("pid")
        PLY = CR.credit(gp, M).set_index("pid")
        for pid_, r_ in PST.iterrows():
            if pid_ in PLY.index:
                PLY.loc[pid_, ["epa", "wpa", "epa_c"]] += r_[["epa", "wpa", "epa_c"]].values.astype(float); PLY.loc[pid_, "n"] += r_.n
            else:
                PLY.loc[pid_, ["game_id", "team", "epa", "wpa", "epa_c", "n", "side"]] = [gid, r_.team, r_.epa, r_.wpa, r_.epa_c, r_.n, "S"]
        PLY[["epa", "wpa", "epa_c"]] = PLY[["epa", "wpa", "epa_c"]].astype(float)
        b = OUT["exchange_rate_b_all_2026"]
        pick = CR.pick_potg(PLY, b, win)[0]
        W_ = PLY[PLY.team == win]
        # b fit only on games before this one (what a recap built on game night would have used)
        prior_games = [x for x in dec if GM.loc[x, "gameday"] < GM.loc[gid, "gameday"]]
        b_prior = CR.exchange_rate(LG[LG.game_id.isin(prior_games)]) if len(prior_games) > 20 else b
        pick_bprior = CR.pick_potg(PLY, b_prior, win)[0]
        # garbage-time weight 1 (no discount) and 0
        gp1 = gp.copy(); old = CR.GARBAGE_W
        CR.GARBAGE_W = 1.0; P1 = CR.credit(gp1, M).set_index("pid"); CR.GARBAGE_W = old
        ply1 = PLY.copy(); ply1.loc[P1.index.intersection(ply1.index), "epa_c"] = P1.epa_c.reindex(P1.index.intersection(ply1.index))
        pick_g1 = CR.pick_potg(ply1, b, win)[0]
        rows.append({"game_id": gid, "win": win, "potg": pick, "potg_pos_side": PLY.loc[pick, "side"],
                     "potg_epa": PLY.loc[pick, "epa"], "potg_wpa": PLY.loc[pick, "wpa"],
                     "alt_max_wpa_winner": W_.wpa.idxmax(), "alt_max_epa_winner": W_.epa.idxmax(),
                     "alt_max_impact_any": CR.impact(PLY, b).idxmax(),
                     "pick_b_prior": pick_bprior, "pick_garbage_w1": pick_g1, "b_prior": b_prior})
    R = pd.DataFrame(rows); R.to_pickle(TMP / "credit_potg.pkl")
    n = len(R)
    OUT["potg"] = {"games": n,
                   "agrees_with_max_wpa_on_winner": float((R.potg == R.alt_max_wpa_winner).mean()),
                   "agrees_with_max_epa_on_winner": float((R.potg == R.alt_max_epa_winner).mean()),
                   "max_impact_either_side_is_loser": float((R.alt_max_impact_any != R.potg).mean()),
                   "changes_if_b_uses_only_earlier_games": int((R.potg != R.pick_b_prior).sum()),
                   "changes_with_no_garbage_discount": int((R.potg != R.pick_garbage_w1).sum()),
                   "side_counts": R.potg_pos_side.value_counts().to_dict(),
                   "potg_with_nonpositive_epa_or_wpa": int(((R.potg_epa <= 0) | (R.potg_wpa <= 0)).sum()),
                   "b_prior_range": [float(R.b_prior.min()), float(R.b_prior.max())]}
    print(json.dumps(OUT, indent=0, default=str))
    json.dump(OUT, open(TMP / "credit_review.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
