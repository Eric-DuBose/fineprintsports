"""Game Score as a measure: how stable a player's average is (odd vs even games) and how it relates to the scoreboard
(single-game Game Score against the player's plus-minus). The formula check itself is in box_checks.py.

  python nba/review/gamescore_check.py     -> /tmp/nba-review/gamescore_check.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M = C.M
pb = M.PB[~M.PB.dnp.astype(bool)].copy()
for c in ("MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO"):
    pb[c] = pd.to_numeric(pb[c], errors="coerce")
pb = pb.dropna(subset=["MIN", "PTS", "FG", "FT"])
pb["gs"] = pb.apply(M.game_score, axis=1)
pb["pm"] = pd.to_numeric(pb["+/-"].astype(str).str.replace("+", "", regex=False), errors="coerce")
pb["date"] = pb.game_id.map(M.GAMES.set_index("game_id").date_et)
pb = pb.sort_values("date"); pb["k"] = pb.groupby("player_id").cumcount()
reg = pb.groupby("player_id").filter(lambda d: len(d) >= 10 and d.MIN.mean() >= 20)
a = reg[reg.k % 2 == 0].groupby("player_id").gs.mean(); b = reg[reg.k % 2 == 1].groupby("player_id").gs.mean()
pts_a = reg[reg.k % 2 == 0].groupby("player_id").PTS.mean(); pts_b = reg[reg.k % 2 == 1].groupby("player_id").PTS.mean()
out = {"players": int(a.size), "split_half_corr_game_score": round(float(np.corrcoef(a, b)[0, 1]), 3),
       "split_half_corr_points": round(float(np.corrcoef(pts_a, pts_b)[0, 1]), 3),
       "corr_game_score_vs_plus_minus_single_game": round(float(pb[["gs", "pm"]].dropna().corr().iloc[0, 1]), 3),
       "corr_points_vs_plus_minus_single_game": round(float(pb[["PTS", "pm"]].dropna().corr().iloc[0, 1]), 3),
       "player_games": int(len(pb)),
       "gs_median_player_game": round(float(pb.gs.median()), 1),
       "gs_p90_player_game": round(float(pb.gs.quantile(0.9)), 1),
       "gs_median_starter_20min_plus": round(float(pb[pb.MIN >= 20].gs.median()), 1)}
C.dump("gamescore_check", out); print(json.dumps(out, indent=1))
