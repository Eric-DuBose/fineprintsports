"""One row per completed game, 2022-2026: pregame odds, result, drama — the reference set for the rarity meter.

Win probability is the house model (FP-WP, wp_model.py), the same one the recap's hero callouts and chart use, so
the upset, comeback and back-and-forth lines on a card agree with the rest of it (Dec 9 2026; the table used
nflverse's vegas_home_wp before). Rebuild everything: python nfl/build_game_table.py (about 2 minutes).
refresh.py rebuilds the current season's rows after each rescoring."""
import pathlib, sys
import pandas as pd, numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
EXTRA = ["total_home_score", "total_away_score"]


def scored(y):
    """Season y's play-by-play in game order with the house win probability (home_wp_h)."""
    import wp_model
    from refresh import chrono
    p = pd.read_csv(ROOT / f"raw/pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in wp_model.COLS + EXTRA)
    p = chrono(p)
    return wp_model.apply(p, missing="skip")


def rows_for(p, y, ties=False):
    """p: one season's play-by-play with home_wp_h (scored(), or refresh.score()'s output)."""
    rows = []
    for gid, g in p.groupby("game_id", sort=True):
        if not g.desc.astype(str).str.contains("END GAME").any(): continue
        g = g[g.home_wp_h.notna()]
        if not len(g): continue
        hs, as_ = g.home_score.iloc[0], g.away_score.iloc[0]
        if hs == as_ and not ties: continue   # a tie has no winner, so it stays out of the table
        hw = g.home_wp_h.values; home_won = hs > as_
        ww = hw if home_won else 1 - hw
        diff = (g.total_home_score - g.total_away_score).values; sgn = np.sign(diff[diff != 0])
        rows.append({"game_id": gid, "season": y, "home": g.home_team.iloc[0], "away": g.away_team.iloc[0], "hs": hs, "as": as_,
                     "winner_pre": ww[0], "winner_min": ww.min(), "excite": np.abs(np.diff(hw)).sum(),
                     "off_line": abs((hs - as_) - g.spread_line.iloc[0]), "total": hs + as_, "margin": abs(hs - as_),
                     "lead_changes": int((np.diff(sgn) != 0).sum()) if len(sgn) else 0,
                     "flips": int((np.diff(np.sign(hw[1:] - .5)) != 0).sum()),
                     "winner_low_ingame": ww[1:].min() if len(ww) > 1 else ww[0],
                     "spread": g.spread_line.iloc[0], "home_margin": hs - as_})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    T = pd.concat([rows_for(scored(y), y) for y in range(2022, 2027)], ignore_index=True)
    T.to_pickle(ROOT / "data/game_table.pkl"); print(len(T), T.season.value_counts().sort_index().to_dict())
