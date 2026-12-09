"""What the Dec 8 tonight card would have said if the injury report had matched players (by name).

  python nba/review/injury_card_dec8.py
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C
P = C.P
inj = json.loads((C.NBA / "data/injuries_2026-12-08.json").read_text())
vals = P.player_values(); byname = vals.reset_index().drop_duplicates("name").set_index("name")
fixed = [dict(i, id=str(byname.loc[i["name"], "player_id"])) if i["name"] in byname.index else i for i in inj]
d = "2026-12-08"; r = P.ratings(d); prof = P.profile(d)
out = {}
for h, a in (("ATL", "BOS"), ("MEM", "SA")):
    as_pub = P.predict(h, a, d, rating=r, prof=prof, inj=inj, vals=vals)
    named = P.predict(h, a, d, rating=r, prof=prof, inj=fixed, vals=vals)
    print(f"{a} at {h}: published home {as_pub['p_home']:.3f} ({as_pub['score_home']}-{as_pub['score_away']}), "
          f"with injuries matched home {named['p_home']:.3f} ({named['score_home']}-{named['score_away']}), "
          f"injury points home {named['inj_pts_home']:.1f} away {named['inj_pts_away']:.1f}")
    out[f"{a} at {h}"] = {"published_p_home": round(as_pub["p_home"], 3), "matched_p_home": round(named["p_home"], 3),
                          "inj_pts_home": round(named["inj_pts_home"], 1), "inj_pts_away": round(named["inj_pts_away"], 1)}
C.dump("injury_card_dec8", out)
