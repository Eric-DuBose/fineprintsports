"""How models.shots() gets a shot's distance: from the play text ("24-foot") when present, else from the court
coordinates. Checks how often each is used and how well they agree where both exist.

  python nba/review/distance_check.py     -> /tmp/nba-review/distance_check.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
p = C.M.plays(); s = p[(p.shooting == True) & (p.pts_att >= 2)]
d_txt = s.text.str.extract(r"(\d+)-foot", expand=False).astype(float)
xx, yy = pd.to_numeric(s.x, errors="coerce"), pd.to_numeric(s.y, errors="coerce")
ok = xx.between(0, 50) & yy.between(-5, 94)
d_xy = np.sqrt((xx - 25) ** 2 + yy.clip(lower=0) ** 2)
both = d_txt.notna() & ok
out = {"shots": int(len(s)), "text_distance_missing_share": round(float(d_txt.isna().mean()), 3),
       "coordinates_valid_share": round(float(ok.mean()), 3), "both": int(both.sum()),
       "mean_abs_diff_ft": round(float((d_xy[both] - d_txt[both]).abs().mean()), 2),
       "mean_diff_ft": round(float((d_xy[both] - d_txt[both]).mean()), 2),
       "threes_under_22ft_by_text": int(((s.pts_att == 3) & (d_txt < 22)).sum()),
       "twos_24ft_plus_by_text": int(((s.pts_att == 2) & (d_txt >= 24)).sum())}
C.dump("distance_check", out); print(json.dumps(out, indent=1))
