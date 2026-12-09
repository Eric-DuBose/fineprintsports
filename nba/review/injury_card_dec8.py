"""The Dec 8 tonight card as published against the card production makes now (shared rating, back-to-backs, injuries
matched by name, from the same cached injury report).

  python nba/review/injury_card_dec8.py      -> /tmp/nba-review/injury_card_dec8.json

As published: predict.ratings before Dec 9 (70/30 shot-quality target, sd 13.5, back-to-back 1.5) and no injury cost,
because no report entry matched a player id. Rebuilt here with the parametric copy in common.py.
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C
P, M = C.P, C.M
d = "2026-12-08"
g = C.current_games()
r, hca, pace = C.ridge(g, d, w_shot=C.OLD_W_SHOT)
out = {}
for h, a in (("ATL", "BOS"), ("MEM", "SA")):
    b2b = [t for t in (h, a) if M.back_to_back(t, d)]
    m_old = (r[h] - r[a] + hca) * pace / 100 + C.OLD_B2B * ((a in b2b) - (h in b2b))
    now = P.pregame(h, a, d)
    out[f"{a} at {h}"] = {"published_p_home": round(float(C.phi(m_old / C.OLD_CARD_SD)), 3),
                          "now_p_home": round(float(now["p_home"]), 3), "now_margin_home": round(float(now["margin"]), 1),
                          "now_score": f"{now['score_home']}-{now['score_away']}", "back_to_back": b2b,
                          "inj_pts_home": round(float(now["inj_pts_home"]), 1), "inj_pts_away": round(float(now["inj_pts_away"]), 1),
                          "inj_home": now["inj_home"], "inj_away": now["inj_away"]}
C.dump("injury_card_dec8", out); print(json.dumps(out, indent=1, default=float))
