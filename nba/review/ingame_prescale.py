"""Does starting the in-game curve at the published pregame chance cost accuracy? Scales the pregame margin by
SIGMA_LIVE / SIGMA (16 / 13.3) so that the curve at the tip equals Phi(margin / 13.3), the recap's pregame number.
Reads the per-minute states written by ingame_check.py.

  python nba/review/ingame_prescale.py
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd
import common as C
from ingame_check import wp_from
M = C.M
out = {}
for s in (2027, 2026):
    d = pd.read_csv(C.TMP / f"ingame_minutes_{s}.csv")
    a = wp_from(d, M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=1.0)
    b = wp_from(d, M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=M.SIGMA_LIVE / M.SIGMA)
    out[s] = {"production": C.score(a, d.y), "pregame_scaled_to_match": C.score(b, d.y), "brier_diff_scaled_minus_prod": C.boot_diff((b - d.y) ** 2, (a - d.y) ** 2)}
C.dump("ingame_prescale", out); print(json.dumps(out, indent=1))
