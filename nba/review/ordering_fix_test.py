"""Two tests. (1) The score columns on some rows are wrong (on free-throw rows the home score often shows the away
team's earlier score), so a second variant rebuilds the running score from the scoring plays themselves
(team and points of every scoring row) and checks the rebuilt final against the box score.
(2) Test of the proposed fix for same-clock play order in models.ingame(): inside one clock reading, order rows by the
running total score (scores never go down), keeping file order otherwise. Applied by pre-sorting the plays table, so
production code runs unchanged.

  python nba/review/ordering_fix_test.py     -> /tmp/nba-review/ordering_fix_test.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M = C.M


def stats():
    back, tot_abs, big = 0, [], []
    for gid in M.GAMES.game_id:
        p = M.ingame(gid, 0.0)
        back += int((np.diff((p.home_score + p.away_score).values) < 0).any())
        tot_abs.append(p.dwp.abs().sum()); big.append(p.dwp.abs().max())
    return {"games_with_score_going_backwards": back, "mean_total_abs_wp_movement": round(float(np.mean(tot_abs)), 3),
            "games_with_a_single_play_over_50pts": int((np.array(big) > .5).sum())}


if __name__ == "__main__":
    res = {"production_order": stats()}
    pl = M.plays().copy(); pl["_f"] = range(len(pl))
    pl["_t"] = [M.secs_left(a, b) for a, b in zip(pl.period, pl.clock)]
    pl["_s"] = pl.home_score + pl.away_score
    fixed = pl.sort_values(["game_id", "period", "_t", "_s", "_f"], ascending=[True, True, False, True, True], kind="stable")
    old = M._PL
    try:
        M._PL = fixed.drop(columns=["_f", "_t", "_s"]).reset_index(drop=True)
        res["score_ordered_within_clock"] = stats()
    finally:
        M._PL = old
    # rebuild running scores from scoring plays (file order kept)
    G = M.GAMES.set_index("game_id"); rb = pl.drop(columns=["_f", "_t", "_s"]).copy()
    hs = rb.home_score.copy(); as_ = rb.away_score.copy(); ok = 0; bad = []
    for gid, idx in rb.groupby("game_id").groups.items():
        x = rb.loc[idx]; g = G.loc[gid]
        v = pd.to_numeric(x.value, errors="coerce").fillna(0) * (x.scoring.astype(str) == "True")
        h = (v * (x.team == g.home)).cumsum(); a = (v * (x.team == g.away)).cumsum()
        hs.loc[idx], as_.loc[idx] = h.values, a.values
        if h.iloc[-1] == g.home_score and a.iloc[-1] == g.away_score: ok += 1
        else: bad.append(gid)
    rb["home_score"], rb["away_score"] = hs.astype(int), as_.astype(int)
    try:
        M._PL = rb
        res["scores_rebuilt_from_scoring_plays"] = stats() | {"rebuilt_final_matches_box": ok, "still_mismatched": bad}
    finally:
        M._PL = old
    C.dump("ordering_fix_test", res); print(json.dumps(res, indent=1))
