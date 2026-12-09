"""Fitted home-court term of models.power by date this season (penalty 0.1, so close to unpenalized), and what the
recap's pregame function returns on opening night.

  python nba/review/hca_path.py     -> /tmp/nba-review/hca_path.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import common as C
M = C.M
dates = sorted(M.GAMES.date_et.unique())
out = {"opening_night": {}}
r, h, p = M.power(dates[0]); out["opening_night"] = {"hca": h, "pace": None if np.isnan(p) else p,
                                                       "pregame_wp_is_nan": bool(np.isnan(M.pregame_wp(M.GAMES.home.iloc[0], M.GAMES.away.iloc[0], (r, h, p))[0]))}
path = {}
for d in dates[1:]:
    r, h, p = M.power(d); path[d] = round(h * p / 100, 2)
out["hca_points_by_date"] = path
vals = list(path.values())
out["range_first_14_dates"] = [min(vals[:14]), max(vals[:14])]
out["last"] = vals[-1]
C.dump("hca_path", out); print(json.dumps(out, indent=1))
