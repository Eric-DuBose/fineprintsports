"""In-game win probability before and after the Dec 9 2026 upgrades, on the per-minute states of ingame_check.py.

  before: pregame margin from models.power (no prior, no back-to-back), scaled by SIGMA_LIVE / 13.3 so the curve
          starts at the recap's old pregame chance (fix 7)
  after:  pregame margin from the shared rating (predict.pregame), scaled by SIGMA_LIVE / 11.5 (models.SIGMA), so the
          curve starts at the shared pregame chance. This is production.
  also:   the old margin without any scaling (the curve as it was before fix 7)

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
    unscaled = wp_from(d.assign(pre=d.pre_old), M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=1.0)
    before = wp_from(d.assign(pre=d.pre_old), M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=M.SIGMA_LIVE / C.OLD_RECAP_SD)
    after = wp_from(d, M.SIGMA_LIVE, M.TAU_EXP, M.POSS_VAL, pre_w=M.SIGMA_LIVE / M.SIGMA)
    out[s] = {"states": int(len(d)), "before_fix7_unscaled": C.score(unscaled, d.y), "before_dec9_upgrade": C.score(before, d.y),
              "after_dec9_upgrade": C.score(after, d.y),
              "brier_diff_after_minus_before": C.boot_diff((after - d.y) ** 2, (before - d.y) ** 2),
              "after_matches_production_hwp": float((abs(after - d.hwp)).max())}
C.dump("ingame_prescale", out); print(json.dumps(out, indent=1))
