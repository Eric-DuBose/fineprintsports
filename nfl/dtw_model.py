"""NFL Deserve to Win v2: possession replay (the NFL counterpart of our NHL shot replay).  Methods: methods/deserve-to-win.md

Each possession is judged by the situation it reached: the down, distance and field position of its last snap.
A drive-outcome model (trained on 2016-25) turns that snap into chances of a touchdown, a field goal, nothing,
a safety or a defensive touchdown. A replay draws every possession's outcome from those chances; points that did
not come from a possession (kick and punt return touchdowns) are kept as they happened. DTW = share of 20,000
replays each team wins (ties split by a coin flip).

Train/validate:  python nfl/dtw_model.py      writes data/house_dtw.pkl and data/dtw_validation.json
Use:             dtw_model.game_dtw(game_plays, models) -> (dtw_home, details)
"""
import json, pickle, pathlib, sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = pathlib.Path(__file__).resolve().parent
OUTS = np.array([7.0, 3.0, 0.0, -2.0, -7.0])   # TD, FG, nothing, safety (to defense), defensive TD
CLS = {"Touchdown": 0, "Field goal": 1, "Safety": 3, "Opp touchdown": 4}
SNAP = ["pass", "run", "punt", "field_goal", "qb_kneel", "qb_spike"]
COLS = ["game_id", "play_id", "season", "home_team", "away_team", "posteam", "defteam", "game_half", "qtr", "down", "ydstogo", "yardline_100",
        "goal_to_go", "half_seconds_remaining", "game_seconds_remaining", "posteam_timeouts_remaining", "defteam_timeouts_remaining",
        "play_type", "score_differential", "fixed_drive", "fixed_drive_result", "home_score", "away_score", "desc"]


def feats(d):
    ytg = d.ydstogo.astype(float)
    return pd.DataFrame({"yl": d.yardline_100.values, "down": d.down.values, "ytg": ytg.values, "lytg": np.log1p(ytg.clip(lower=1)).values,
                         "g2g": d.goal_to_go.fillna(0).values, "hsr": d.half_seconds_remaining.values, "gsr": d.game_seconds_remaining.values,
                         "sd": d.score_differential.values, "pto": d.posteam_timeouts_remaining.values, "dto": d.defteam_timeouts_remaining.values,
                         "h2": (d.game_half != "Half1").astype(int).values})


def last_snaps(p):
    """One row per possession: its last real snap (kneels and spikes count; penalties with no play do not)."""
    s = p[p.down.notna() & p.posteam.notna() & p.play_type.isin(SNAP) & p.fixed_drive.notna()]
    s = s.assign(_neg=-s.game_seconds_remaining.fillna(-1)).sort_values(["game_id", "qtr", "_neg", "play_id"], kind="stable")
    return s.groupby(["game_id", "fixed_drive"], as_index=False).tail(1).drop(columns="_neg")


def label(s):
    return s.fixed_drive_result.map(CLS).fillna(2).astype(int).values


def drive_probs(s, m):
    return m.predict_proba(feats(s))


def game_dtw(gp, m, n=20000, seed=7):
    """gp: one game's plays. Returns (home DTW, dict of per-team expected points from possessions)."""
    s = last_snaps(gp)
    if not len(s): return .5, {}
    pr = drive_probs(s, m)
    home, away = gp.home_team.iloc[0], gp.away_team.iloc[0]
    rng = np.random.default_rng(seed)
    cum = pr.cumsum(1)
    draw = (rng.random((n, len(s), 1)) > cum[None, :, :]).sum(2)  # class index per replay per possession
    val = OUTS[draw]
    off_home = (s.posteam.values == home)
    # positive outcomes go to the offense; safeties / defensive TDs go to the defense
    h = np.where(off_home, np.clip(val, 0, None), -np.clip(val, None, 0)).sum(1)
    a = np.where(~off_home, np.clip(val, 0, None), -np.clip(val, None, 0)).sum(1)
    # points that did not come from a possession's outcome (return TDs on kicks/punts, 2-pt tries, missed XPs) stay as played
    act = OUTS[label(s)]
    act_h = np.where(off_home, np.clip(act, 0, None), -np.clip(act, None, 0)).sum()
    act_a = np.where(~off_home, np.clip(act, 0, None), -np.clip(act, None, 0)).sum()
    hs, as_ = gp.home_score.iloc[0], gp.away_score.iloc[0]
    h = h + (hs - act_h); a = a + (as_ - act_a)
    dtw = float((h > a).mean() + .5 * (h == a).mean())
    xp = pr @ OUTS
    return dtw, {"xpts": {home: float(np.where(off_home, np.clip(pr[:, :2] @ OUTS[:2], 0, None), 0).sum() + (pr[:, 3:] @ -OUTS[3:] * ~off_home).sum()),
                          away: float(np.where(~off_home, np.clip(pr[:, :2] @ OUTS[:2], 0, None), 0).sum() + (pr[:, 3:] @ -OUTS[3:] * off_home).sum())},
                 "margin_sd": float((h - a).std()), "n_poss": int(len(s)), "drive_xp": xp.tolist()}


def fit(T):
    s = last_snaps(T)
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, random_state=0)
    m.fit(feats(s), label(s))
    return m


def train():
    load = lambda y: pd.read_csv(ROOT / f"raw/pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in COLS)
    P = {y: load(y) for y in range(2016, 2027)}
    out = {}
    for test, tr in ((2025, list(range(2016, 2025))), (2026, list(range(2016, 2026)))):
        m = fit(pd.concat([P[y] for y in tr]))
        rows = []
        for gid, gp in P[test].groupby("game_id"):
            if not gp.desc.astype(str).str.contains("END GAME").any() or gp.home_score.iloc[0] == gp.away_score.iloc[0]: continue
            d, info = game_dtw(gp, m, n=5000)
            rows.append({"game_id": gid, "dtw": d, "home_won": float(gp.home_score.iloc[0] > gp.away_score.iloc[0])})
        R = pd.DataFrame(rows)
        from sklearn.metrics import roc_auc_score
        bins = pd.cut(R.dtw, [0, .2, .35, .5, .65, .8, 1.0001], include_lowest=True)
        tab = R.groupby(bins, observed=True).agg(games=("dtw", "size"), mean=("dtw", "mean"), won=("home_won", "mean")).reset_index()
        out[str(test)] = {"games": len(R), "auc": float(roc_auc_score(R.home_won, R.dtw)), "brier": float(((R.dtw - R.home_won) ** 2).mean()),
                          "lower_dtw_won": float(((R.dtw < .5) == (R.home_won == 1)).mean()),
                          "table": [[str(r.dtw), int(r.games), round(float(r["mean"]), 3), round(float(r.won), 3)] for _, r in tab.iterrows()]}
        print(test, {k: v for k, v in out[str(test)].items() if k != "table"}); print(*out[str(test)]["table"], sep="\n")
        if test == 2026: pickle.dump(m, open(ROOT / "data/house_dtw.pkl", "wb"))
    json.dump(out, open(ROOT / "data/dtw_validation.json", "w"), indent=1)


if __name__ == "__main__":
    train()
