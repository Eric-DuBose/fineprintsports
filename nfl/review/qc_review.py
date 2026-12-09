"""Review of model 26: the recap QC gate (nfl/qc.py) and the season sweep (nfl/validate.py).

    python nfl/review/qc_review.py      # run after nfl/review/qc_sweep.py; ~1 min; writes /tmp/nfl-review/qc_review.json

Reads the sweep results and the git-ignored merged play-by-play cache that recap.py builds, then measures how close
each decided 2026 game came to each numeric QC threshold, so the paper can say which checks bind and which cannot fail.
"""
import json, sys
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import NFL, TMP  # noqa: E402


def main():
    S = json.load(open(TMP / "qc_sweep.json"))
    D = pd.read_pickle(NFL / "data/pbp_2026_merged.pkl")
    SCRIM = D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()
    P = D[SCRIM]
    ids = [r["game_id"] for r in S["results"]]
    out = {"sweep": {k: v for k, v in S.items() if k != "results"}}

    # check 3a: house vs nflverse EPA per passer / rusher / receiver; score = how far past each threshold
    rows = []
    for gid in ids:
        gp = P[(P.game_id == gid) & P.epa.notna()]
        for col in ("passer_player_id", "rusher_player_id", "receiver_player_id"):
            for pid, x in gp[gp[col].notna()].groupby(col):
                h, n = x.epa_h.sum(), x.epa.sum(); d = abs(h - n)
                fail = (d > 6 and d > .5 * max(abs(h), abs(n))) or (np.sign(h) != np.sign(n) and abs(h) > 3 and abs(n) > 3)
                rows.append({"game_id": gid, "role": col.split("_")[0], "pid": pid, "house": h, "nflverse": n, "gap": d, "fail": fail})
    A = pd.DataFrame(rows)
    A.to_pickle(TMP / "qc_epa_gaps.pkl")
    out["check_3a"] = {"player_lines": len(A), "fails": int(A.fail.sum()),
                       "lines_gap_over_4": int((A.gap > 4).sum()), "lines_gap_over_5": int((A.gap > 5).sum()),
                       "lines_gap_over_6": int((A.gap > 6).sum()),
                       "games_with_a_gap_over_4": int(A[A.gap > 4].game_id.nunique()),
                       "gap_quantiles": {q: float(A.gap.quantile(q)) for q in (.5, .9, .99)},
                       "largest": A.sort_values("gap", ascending=False).head(8)[["game_id", "role", "pid", "house", "nflverse", "gap", "fail"]].round(2).values.tolist(),
                       "house_minus_nflverse_mean_per_line": float((A.house - A.nflverse).mean())}
    # check 4: team EPA
    te = P[P.game_id.isin(ids)].groupby(["game_id", "posteam"]).epa_h.sum()
    out["check_4_team_epa"] = {"max_abs": float(te.abs().max()), "threshold": 60}
    # check 5: WP points per game (series length) and model WP at the last scrimmage snap
    n_wp = D[D.game_id.isin(ids) & D.home_wp_h.notna()].groupby("game_id").size()
    last = D[D.game_id.isin(ids) & D.home_wp_h.notna()].groupby("game_id").agg(gsr=("game_seconds_remaining", "last"), qtr=("qtr", "last"))
    out["check_5_last_state"] = {"max_seconds_left_at_last_wp_state_regulation_games": float(last[last.qtr <= 4].gsr.max()),
                                 "games_last_state_over_120s_left": int(((last.qtr <= 4) & (last.gsr > 120)).sum()),
                                 "overtime_games": int((last.qtr >= 5).sum())}
    out["check_5_wp_points"] = {"min_points": int(n_wp.min()), "threshold": 60,
                                "note": "recap.py 205 appends the exact final result to the series, so the 'ends at the result' test cannot fail"}
    # check 8: DTW
    R = pd.DataFrame(S["results"])
    out["check_8_dtw"] = {"winners_dtw_under_0.05": int((R.DW < .05).sum()), "winners_dtw_under_0.5": int((R.DW < .5).sum()),
                          "min": float(R.DW.min())}
    # warnings
    out["warnings"] = [(r["game_id"], r["warns"]) for r in S["results"] if r["warns"]]
    print(json.dumps(out, indent=1, default=str))
    json.dump(out, open(TMP / "qc_review.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
