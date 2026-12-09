"""Compact in-game tables for the whitepaper: Brier by stage of the game for the house model and the score-and-time
baseline (fitted on the other season), from the per-minute states written by ingame_check.py.

  python nba/review/ingame_tables.py     -> /tmp/nba-review/ingame_tables.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd
import common as C
from ingame_check import baseline_fit, baseline_pred

D = {s: pd.read_csv(C.TMP / f"ingame_minutes_{s}.csv") for s in (2027, 2026)}
out = {}
for s, o in ((2027, 2026), (2026, 2027)):
    d = D[s].assign(p_base=baseline_pred(baseline_fit(D[o]), D[s]))
    d["stage"] = pd.cut(d.el, [0, 12, 24, 36, 43, 47, 48.0001, 99], labels=["Q1", "Q2", "Q3", "Q4 first 7 min", "Q4 min 43-47", "last minute", "OT"])
    out[s] = {str(k): {"states": int(len(x)), "house": round(C.brier(x.hwp, x.y), 4), "baseline": round(C.brier(x.p_base, x.y), 4),
                       "house_mean_pred": round(float(x.hwp.mean()), 3), "home_win_rate": round(float(x.y.mean()), 3)}
              for k, x in d.groupby("stage", observed=True)}
C.dump("ingame_tables", out); print(json.dumps(out, indent=1))
