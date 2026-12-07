"""One row per completed game, 2022-2026: pregame odds, result, drama — the reference set for the rarity meter."""
import pandas as pd, numpy as np
cols = ["game_id", "season", "season_type", "home_team", "away_team", "home_score", "away_score", "vegas_home_wp", "spread_line", "total_home_score", "total_away_score", "desc"]
def rows_for(path, y):
    rows = []
    d = pd.read_csv(path, low_memory=False, usecols=cols)
    for gid, g in d.groupby("game_id"):
        if not g.desc.astype(str).str.contains("END GAME").any(): continue
        g = g[g.vegas_home_wp.notna()]
        if not len(g): continue
        hs, as_ = g.home_score.iloc[0], g.away_score.iloc[0]
        if hs == as_: continue
        hw = g.vegas_home_wp.values; home_won = hs > as_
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
    T = pd.concat([rows_for(f"raw/pbp_{y}.csv.gz", y) for y in range(2022, 2027)], ignore_index=True)
    T.to_pickle("data/game_table.pkl"); print(len(T), T.season.value_counts().sort_index().to_dict())
