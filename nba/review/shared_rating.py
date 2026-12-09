"""The recommended shared rating, scored on the held-out seasons and on this season against the three systems as
published. Reads the walk-forward predictions written by hist_ratings.py, hist_tune.py and ratings_compare.py.

  python nba/review/shared_rating.py     -> /tmp/nba-review/shared_rating.json

Recommended ("fade_blend_b2b25" in hist_tune.py): season_sim.ratings as it is (real 70/30 target replaced by the real
margin, fading preseason prior, ridge 8 after the fade, half-life 40, home court = half fitted + half 2.5 per 100),
with the back-to-back term at 2.5 points and the win chance Phi(margin / 11.5).
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C

KEY, SD = "fade_blend_b2b25", 11.5
TEST = [2023, 2024, 2025, 2026]

if __name__ == "__main__":
    res = {}
    t = pd.read_csv(C.TMP / "hist_tune.csv", dtype={"game_id": str}); t = t[t.season.isin(TEST)]
    s = pd.read_csv(C.TMP / "hist_systems.csv", dtype={"game_id": str})[["game_id", "m_card_no_xm"]]
    t = t.merge(s, on="game_id", how="left")
    p_sh = C.phi(t["m_" + KEY] / SD)
    pub = {"recap as published (power, sd 13.3)": C.phi(t.m_prod_recap / 13.3),
           "card as published, no shot data (predict, sd 13.5)": C.phi(t.m_card_no_xm / 13.5),
           "sim as published (sd 13.5, b2b 1.5)": C.phi(t.m_prod_sim / 13.5)}
    res["held_out_2022_23_to_2025_26"] = {"games": len(t), "shared": C.score(p_sh, t.y, t["m_" + KEY], t.margin) | {"ece": round(C.ece(p_sh, t.y), 4)}}
    for k, p in pub.items():
        res["held_out_2022_23_to_2025_26"][k] = C.score(p, t.y) | {"ece": round(C.ece(p, t.y), 4),
                                                                   "brier_diff_shared_minus_this": C.boot_diff((p_sh - t.y) ** 2, (p - t.y) ** 2)}
    res["calibration_shared_held_out"] = C.calib(p_sh, t.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    # this season
    c = pd.read_csv(C.TMP / "hist_tune_current.csv", dtype={"game_id": str})
    v = pd.read_csv(C.TMP / "ratings_walkforward.csv", dtype={"game_id": str}).merge(c[["game_id", "m_" + KEY]], on="game_id")
    v["p_sh"] = C.phi(v["m_" + KEY] / SD)
    for lab, x in (("this season Oct 27 to Dec 8", v), ("this season Nov 10 to Dec 8", v[v.date >= "2026-11-10"])):
        res[lab] = {"shared": C.score(x.p_sh, x.y, x["m_" + KEY], x.margin), "recap": C.score(x.pA, x.y, x.mA, x.margin),
                    "card": C.score(x.pB, x.y, x.mB, x.margin), "sim": C.score(x.pC, x.y, x.mC, x.margin)}
    res["this_season_brier_diff_shared_minus_card"] = C.boot_diff((v.p_sh - v.y) ** 2, (v.pB - v.y) ** 2)
    res["this_season_brier_diff_shared_minus_recap"] = C.boot_diff((v.p_sh - v.y) ** 2, (v.pA - v.y) ** 2)
    res["this_season_calibration_shared"] = C.calib(v.p_sh, v.y)
    C.dump("shared_rating", res); print(json.dumps(res, indent=1))
