"""Shared helpers for the Dec 2026 NFL model review (nfl/review/*.py).

Nothing here writes into the repo. Season play-by-play is read from nfl/raw/pbp_<YEAR>.csv.gz (nflverse release
files, git-ignored) and cached as pickles in /tmp/nfl-review/ so each review script loads in seconds.

    python nfl/review/common.py          # builds the cache for 2012-2026
"""
import pathlib, pickle, sys
import numpy as np, pandas as pd

REPO = pathlib.Path(__file__).resolve().parents[2]
NFL = REPO / "nfl"
RAW = NFL / "raw"
TMP = pathlib.Path("/tmp/nfl-review")
TMP.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(NFL))

import models_cols  # noqa: E402

VAL = np.array([7, 3, 2, 0, -2, -3, -7])
EXTRA = ["season_type", "week", "no_score_prob", "opp_fg_prob", "opp_safety_prob", "opp_td_prob", "fg_prob", "safety_prob", "td_prob",
         "home_wp", "away_wp", "passer_player_id", "rusher_player_id", "receiver_player_id", "interception_player_id", "sack_player_id",
         "half_sack_1_player_id", "half_sack_2_player_id", "solo_tackle_1_player_id", "solo_tackle_2_player_id", "assist_tackle_1_player_id",
         "assist_tackle_2_player_id", "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id", "pass_defense_1_player_id",
         "kicker_player_id", "punter_player_id", "punt_returner_player_id", "kickoff_returner_player_id", "fumbled_1_player_id",
         "return_team", "yards_after_catch", "fixed_drive", "fixed_drive_result", "drive", "two_point_conv_result", "timeout",
         "defensive_two_point_conv", "end_clock_time", "posteam_type", "total", "total_line", "div_game", "roof", "location", "result",
         "extra_point_attempt", "first_down"]
COLS = sorted(set(models_cols.COLS) | set(EXTRA))


def load(y, cols=None):
    f = TMP / f"pbp_{y}.pkl"
    d = None
    if f.exists():
        try: d = pd.read_pickle(f)
        except ModuleNotFoundError: d = None   # a cache written where pyarrow was installed; rebuilt below without it
    if d is None:
        d = pd.read_csv(RAW / f"pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in COLS)
        d.to_pickle(f)
    return d if cols is None else d[list(dict.fromkeys(c for c in cols if c in d.columns))]


def chrono(p):
    """Same game order as nfl/refresh.py chrono()."""
    return (p.assign(_neg=-p.game_seconds_remaining.fillna(-1)).sort_values(["game_id", "qtr", "_neg", "play_id"], kind="stable")
             .drop(columns="_neg").reset_index(drop=True))


def games():
    return pd.read_csv(RAW / "games.csv", low_memory=False)


def house_models():
    return pickle.load(open(NFL / "data/house_models.pkl", "rb"))


def house_wp():
    return pickle.load(open(NFL / "data/house_wp.pkl", "rb"))


STATE_TYPES = ["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"]


def state_mask(p):
    """models.py / refresh.py EP state rows."""
    return p.down.notna() & p.posteam.notna() & p.play_type.isin(STATE_TYPES)


def ep_feats(d):
    """Identical to refresh.feats (house EP features)."""
    return pd.DataFrame({
        "yl": d.yardline_100, "down": d.down, "ytg": d.ydstogo, "lytg": np.log1p(d.ydstogo.clip(lower=1)),
        "g2g": d.goal_to_go.fillna(0), "hsr": d.half_seconds_remaining, "pto": d.posteam_timeouts_remaining,
        "dto": d.defteam_timeouts_remaining, "h2": (d.game_half != "Half1").astype(int)})


def next_score_labels(p, order="chrono"):
    """models.py label_half(), applied in game order (order='chrono') or feed order (order='play_id', as models.py does)."""
    p = chrono(p) if order == "chrono" else p.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    lab = np.full(len(p), 3)
    pos = p.posteam.values; td = p.td_team.values; fg = p.field_goal_result.values; sf = p.safety.values; dt = p.defteam.values
    tdf = p.touchdown.values
    key = (p.game_id + "|" + p.game_half.astype(str)).values
    nxt = None; cur = None
    for k in range(len(p) - 1, -1, -1):
        if key[k] != cur: cur = key[k]; nxt = None
        if tdf[k] == 1 and isinstance(td[k], str): nxt = (td[k], 7)
        elif fg[k] == "made": nxt = (pos[k], 3)
        elif sf[k] == 1 and isinstance(dt[k], str): nxt = (dt[k], 2)
        if nxt and isinstance(pos[k], str):
            team, pts = nxt
            v = pts if team == pos[k] else -pts
            lab[k] = {7: 0, 3: 1, 2: 2, 0: 3, -2: 4, -3: 5, -7: 6}[v]
    p["ns"] = lab
    return p


def mlogloss(P, y):
    P = np.clip(P, 1e-12, 1)
    return float(-np.log(P[np.arange(len(y)), y]).mean())


def bin_metrics(y, w, bins=10):
    y = np.asarray(y, float); w = np.clip(np.asarray(w, float), 1e-6, 1 - 1e-6)
    from sklearn.metrics import roc_auc_score
    b = np.clip((w * bins).astype(int), 0, bins - 1)
    cal = [(float(w[b == i].mean()), float(y[b == i].mean()), int((b == i).sum())) for i in range(bins) if (b == i).any()]
    return {"brier": float(((w - y) ** 2).mean()), "logloss": float(-(y * np.log(w) + (1 - y) * np.log(1 - w)).mean()),
            "auc": float(roc_auc_score(y, w)) if len(set(y)) > 1 else float("nan"), "n": int(len(y)), "cal": cal,
            "ece": float(sum(abs(a - o) * n for a, o, n in cal) / max(len(y), 1))}


def fmt_cal(cal):
    return "\n".join(f"| {a:.3f} | {o:.3f} | {n:,} |" for a, o, n in cal)


if __name__ == "__main__":
    for y in range(2012, 2027):
        d = load(y); print(y, d.shape)
