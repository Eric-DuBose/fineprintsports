"""Train the house EP model, FG make model, and Leverage Index model on nflverse 2022-2025.
EP is a regularized 7-class next-score classifier; the FG make chance is a quadratic logit in distance held flat past
its lowest point (house_models.pkl keys: ep, fg, fg_cap, li, li_base).
Apply all three to 2026 and write data/pbp_2026_house.pkl and data/house_models.pkl (paths relative to this file,
so it runs from any directory: python nfl/models.py)."""
import pathlib, sys
import numpy as np, pandas as pd, pickle
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression

COLS = ["game_id","play_id","season","week","home_team","away_team","posteam","defteam","game_half","qtr","down","ydstogo",
        "yardline_100","goal_to_go","half_seconds_remaining","game_seconds_remaining","posteam_timeouts_remaining",
        "defteam_timeouts_remaining","play_type","touchdown","td_team","field_goal_result","kick_distance","safety",
        "score_differential","ep","wp","wpa","vegas_wp","vegas_home_wp","vegas_home_wpa","home_wp_post","epa","success","pass","rush","qb_kneel","qb_spike",
        "qb_dropback","qb_scramble","sack","interception","fumble","fumble_lost","fumble_out_of_bounds","penalty","penalty_team",
        "penalty_type","penalty_yards","desc","yards_gained","passer_player_name","rusher_player_name","receiver_player_name",
        "passing_yards","rushing_yards","receiving_yards","complete_pass","pass_attempt","rush_attempt","pass_touchdown","rush_touchdown",
        "interception_player_name","sack_player_name","half_sack_1_player_name","half_sack_2_player_name","kicker_player_name",
        "solo_tackle_1_player_name","assist_tackle_1_player_name","tackle_with_assist_1_player_name","fumble_recovery_1_team",
        "replay_or_challenge","replay_or_challenge_result","time","total_home_score","total_away_score","home_score","away_score",
        "spread_line","result","fixed_drive","fixed_drive_result","drive_start_yard_line","special_teams_play","punt_attempt",
        "field_goal_attempt","extra_point_attempt","two_point_attempt","kickoff_attempt","return_yards","play_deleted","aborted_play","posteam_score","posteam_score_post"]

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from refresh import chrono  # noqa: E402

def load(y):
    d = pd.read_csv(ROOT / f"raw/pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in COLS)
    return d

pbp = pd.concat([load(y) for y in range(2022, 2027)], ignore_index=True)
pbp = chrono(pbp)   # game order (quarter and clock), as refresh.py scores it; play_id order mislabels late-logged plays

# ---------- next-score labels ----------
VAL = np.array([7, 3, 2, 0, -2, -3, -7])  # classes 0..6
def label_half(g):
    lab = np.full(len(g), 3)
    nxt = None  # (team, pts)
    pos = g.posteam.values; td = g.td_team.values; fg = g.field_goal_result.values; sf = g.safety.values; dt = g.defteam.values
    off2 = (g.posteam_score_post - g.posteam_score).values == 2   # safety scored by the offense (punt muffed into its own end zone)
    tdflag = g.touchdown.values
    for k in range(len(g) - 1, -1, -1):
        if tdflag[k] == 1 and isinstance(td[k], str): nxt = (td[k], 7)
        elif fg[k] == "made": nxt = (pos[k], 3)
        elif sf[k] == 1 and isinstance(dt[k], str): nxt = (pos[k] if off2[k] else dt[k], 2)
        if nxt and isinstance(pos[k], str):
            team, pts = nxt
            v = pts if team == pos[k] else -pts
            lab[k] = {7:0,3:1,2:2,0:3,-2:4,-3:5,-7:6}[v]
    return pd.Series(lab, index=g.index)

pbp["ns"] = pbp.groupby(["game_id", "game_half"], group_keys=False).apply(label_half)

STATE = pbp.down.notna() & pbp.posteam.notna() & pbp.play_type.isin(["pass","run","punt","field_goal","no_play","qb_kneel","qb_spike"])
def feats(d):
    X = pd.DataFrame({
        "yl": d.yardline_100, "down": d.down, "ytg": d.ydstogo, "lytg": np.log1p(d.ydstogo.clip(lower=1)),
        "g2g": d.goal_to_go.fillna(0), "hsr": d.half_seconds_remaining, "pto": d.posteam_timeouts_remaining, "dto": d.defteam_timeouts_remaining,
        "h2": (d.game_half != "Half1").astype(int)})
    return X

train = pbp[STATE & (pbp.season < 2026)]
# Regularized next-score classifier (candidate B, Dec 9 2026): fewer, larger leaves and an L2 penalty. Against the
# earlier setting (400 trees, leaves of 200, no penalty) it lowers held-out log loss and removes the spikes that gave
# a defensive safety a large chance far from the end zone (nfl/review/upgrades.py ep, docs/whitepapers/nfl-expected-points.md).
ep_m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000,
                                      l2_regularization=10.0, early_stopping=False, categorical_features=None, random_state=0)
ep_m.fit(feats(train), train.ns)
print("EP train rows", len(train))

pbp["ep_h"] = np.nan
pbp.loc[STATE, "ep_h"] = ep_m.predict_proba(feats(pbp[STATE])) @ VAL

# ---------- EPA ----------
def epa_game(g):
    g = g.copy(); out = np.full(len(g), np.nan)
    idx = np.where(g.ep_h.notna().values)[0]
    ep = g.ep_h.values; pos = g.posteam.values; half = g.game_half.values
    for n, k in enumerate(idx):
        r = g.iloc[k]
        if r.touchdown == 1 and isinstance(r.td_team, str):
            end = 7 if r.td_team == r.posteam else -7
        elif r.field_goal_result == "made": end = 3
        elif r.safety == 1: end = 2 if r.posteam_score_post - r.posteam_score == 2 else -2
        else:
            j = idx[n + 1] if n + 1 < len(idx) else None
            if j is None or half[j] != half[k]: end = 0
            else: end = ep[j] if pos[j] == pos[k] else -ep[j]
        out[k] = end - ep[k]
    return pd.Series(out, index=g.index)

cur = pbp.season == 2026
pbp["epa_h"] = np.nan
pbp.loc[cur, "epa_h"] = pbp[cur].groupby("game_id", group_keys=False).apply(epa_game)
m = cur & pbp.epa_h.notna() & pbp.epa.notna() & pbp.play_type.isin(["pass","run"])
print("corr house vs nflverse EPA (2026 pass/run):", round(np.corrcoef(pbp.loc[m,"epa_h"], pbp.loc[m,"epa"])[0,1], 4),
      "mean house", round(pbp.loc[m,"epa_h"].mean(),3), "mean nflverse", round(pbp.loc[m,"epa"].mean(),3))
m2 = STATE & cur & pbp.ep.notna()
print("corr house vs nflverse EP:", round(np.corrcoef(pbp.loc[m2,"ep_h"], pbp.loc[m2,"ep"])[0,1], 4))

# ---------- FG make model ----------
fg = pbp[(pbp.field_goal_attempt == 1) & pbp.kick_distance.notna() & (pbp.season < 2026)]
fg_m = LogisticRegression().fit(np.c_[fg.kick_distance, fg.kick_distance**2], (fg.field_goal_result == "made").astype(int))
# The quadratic logit bottoms out and turns up past its lowest point (about 79 yards). Distances past that point are
# scored at it, so the make chance never rises with distance; every attempt on record is shorter, so none changes.
b1, b2 = fg_m.coef_[0]
fg_cap = float(-b1 / (2 * b2)) if b2 > 0 else float("inf")
def xmake(d):
    d = np.minimum(np.asarray(d, float), fg_cap)
    return fg_m.predict_proba(np.c_[d, d ** 2])[:, 1]
pbp["fg_xmake"] = np.nan
fa = pbp.field_goal_attempt == 1
pbp.loc[fa, "fg_xmake"] = xmake(pbp.loc[fa, "kick_distance"].fillna(40))
for dist in (30, 41, 54, 65): print("xFG", dist, round(float(xmake([dist])[0]), 3))
print("FG curve held flat past", round(fg_cap, 1), "yards")

# ---------- Leverage Index: expected |WPA| from pre-snap state ----------
def lfeats(d):
    return pd.DataFrame({"wp": d.wp, "gsr": d.game_seconds_remaining, "sd": d.score_differential, "down": d.down,
                         "ytg": d.ydstogo, "yl": d.yardline_100, "pto": d.posteam_timeouts_remaining, "dto": d.defteam_timeouts_remaining})
lt = pbp[STATE & pbp.wpa.notna() & pbp.wp.notna() & (pbp.season < 2026) & pbp.play_type.isin(["pass","run"])]
li_m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, min_samples_leaf=300, random_state=0)
li_m.fit(lfeats(lt), lt.wpa.abs())
base = li_m.predict(lfeats(lt)).mean()
la = STATE & pbp.wp.notna()
pbp["li"] = np.nan
pbp.loc[la, "li"] = li_m.predict(lfeats(pbp[la])) / base
print("LI base |WPA|", round(base, 4))

pbp[cur].to_pickle(ROOT / "data/pbp_2026_house.pkl")
pickle.dump({"ep": ep_m, "fg": fg_m, "fg_cap": fg_cap, "li": li_m, "li_base": base}, open(ROOT / "data/house_models.pkl", "wb"))
print("done")
