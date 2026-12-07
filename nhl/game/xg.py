"""FP-xG v0: The Fine Print's own expected-goals model, trained on NHL public play-by-play.

python3 nhl/game/xg.py            -> trains on 2025-26, tests on 2026-27 to date, writes nhl/game/XG_REPORT.md,
                                     then refits on everything and saves nhl/game/data/xg_model.pkl
Unblocked shots only (shots on goal, misses, goals), shootouts excluded. Features describe the shot and the play
right before it; nothing about who shot it (no player talent), so it's a pure shot-quality model.
"""
import gzip, math, pathlib, pickle, sys
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, log_loss

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
SHOTS = {"shot-on-goal", "missed-shot", "goal"}
SHOT_TYPES = ["wrist", "snap", "slap", "backhand", "tip-in", "deflected", "wrap-around", "poke", "bat", "between-legs", "cradle"]
PREV = ["faceoff", "shot-on-goal", "missed-shot", "blocked-shot", "goal", "hit", "giveaway", "takeaway", "other"]


def load(seasons=None):
    fs = sorted(DATA.glob("events_*.csv.gz"))
    ev = pd.concat([pd.read_csv(f, low_memory=False) for f in fs if not seasons or any(s in f.name for s in seasons)])
    return ev


def attack_x(ev):
    """+89 or -89: the net the event owner attacks. From homeTeamDefendingSide, else the period's median shot x."""
    home = ev.team_id == ev.home_id
    side = ev.home_def_side.fillna("")
    home_attacks_right = np.where(side == "left", True, np.where(side == "right", False, np.nan))
    # fallback: median x of home shots in that game-period
    s = ev[ev.type.isin(SHOTS | {"blocked-shot"})].copy()
    s["hx"] = np.where(s.team_id == s.home_id, s.x, -s.x)
    med = s.groupby(["game_id", "period"]).hx.median()
    fb = ev.set_index(["game_id", "period"]).index.map(lambda k: med.get(k, np.nan))
    har = pd.Series(home_attacks_right, index=ev.index).astype(float)
    har = har.fillna(pd.Series(np.asarray(fb) > 0, index=ev.index).astype(float))
    right = np.where(home, har == 1, har == 0)
    return np.where(right, 89.0, -89.0)


def features(ev):
    """Returns the unblocked shots with model features (one row per shot), keeping game context columns."""
    ev = ev.sort_values(["game_id", "idx"]).reset_index(drop=True)
    ev["abs_sec"] = (ev.period - 1) * 1200 + ev.sec
    for c in ("type", "x", "y", "abs_sec", "team_id", "zone"):
        ev["prev_" + c] = ev.groupby("game_id")[c].shift(1)
    ev = ev[ev.type.isin(SHOTS) & (ev.period_type != "SO") & ev.x.notna()].copy()
    nx = attack_x(ev)
    ev["net_x"] = nx
    ev["depth"] = (nx - ev.x) * np.sign(nx)            # feet in front of the goal line (negative = behind)
    ev["lat"] = ev.y * np.sign(nx)                     # lateral, oriented so left/right is from the shooter's view
    ev["dist"] = np.hypot(ev.depth, ev.lat)
    ev["angle"] = np.degrees(np.arctan2(ev.lat.abs(), ev.depth.clip(lower=0.1)))
    sit = ev.situation.astype(str).str.zfill(4)
    a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
    home = ev.team_id == ev.home_id
    ev["own_sk"] = np.where(home, h_s, a_s); ev["opp_sk"] = np.where(home, a_s, h_s)
    ev["empty_net"] = np.where(home, a_g, h_g) == 0
    ev["dt"] = (ev.abs_sec - ev.prev_abs_sec).clip(0, 120).fillna(120)
    ev["prev_same"] = (ev.prev_team_id == ev.team_id).astype(int)
    ev["prev_dist"] = np.hypot(ev.x - ev.prev_x, ev.y - ev.prev_y).fillna(100)
    ev["rebound"] = ((ev.dt <= 3) & ev.prev_type.isin(["shot-on-goal", "missed-shot", "blocked-shot"]) & (ev.prev_same == 1)).astype(int)
    ev["rush"] = ((ev.dt <= 4) & (ev.prev_zone.isin(["N", "D"]))).astype(int)
    ev["speed"] = ev.prev_dist / ev.dt.clip(lower=1)
    for t in SHOT_TYPES: ev["st_" + t] = (ev.shot_type == t).astype(int)
    pt = ev.prev_type.where(ev.prev_type.isin(PREV), "other")
    for t in PREV: ev["pv_" + t] = (pt == t).astype(int)
    ev["goal"] = (ev.type == "goal").astype(int)
    ev["minute"] = ev.abs_sec / 60
    return ev


FEATS = (["dist", "angle", "depth", "lat", "own_sk", "opp_sk", "empty_net", "dt", "prev_same", "prev_dist", "rebound", "rush", "speed", "period"]
         + ["st_" + t for t in SHOT_TYPES] + ["pv_" + t for t in PREV])


def fit(df):
    m = HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=80,
                                       l2_regularization=1.0, random_state=7)
    m.fit(df[FEATS].astype(float), df.goal)
    return m


def predict(m, df):
    return m.predict_proba(df[FEATS].astype(float))[:, 1]


def main():
    sh = features(load())
    tr, te = sh[sh.season == 20252026], sh[sh.season == 20262027]
    m = fit(tr)
    p = predict(m, te)
    auc, ll = roc_auc_score(te.goal, p), log_loss(te.goal, p)
    base = log_loss(te.goal, np.full(len(te), tr.goal.mean()))
    bins = pd.cut(p, [0, .02, .05, .1, .15, .2, .3, .5, 1])
    cal = pd.DataFrame({"pred": p, "goal": te.goal.values, "bin": bins}).groupby("bin", observed=True).agg(shots=("goal", "size"), predicted=("pred", "mean"), actual=("goal", "mean"))
    # team totals vs goals (season to date)
    te = te.assign(xg=p)
    team = te.groupby("team_id").agg(xg=("xg", "sum"), goals=("goal", "sum"))
    r = np.corrcoef(team.xg, team.goals)[0, 1]
    rep = ["# FP-xG v0: validation", "",
           f"Trained on {len(tr):,} unblocked shots from 2025-26; tested on {len(te):,} from 2026-27 (season to date), which the model never saw.", "",
           "| Metric | FP-xG v0 | Baseline (league shooting %) |", "|---|---|---|",
           f"| AUC (ranking goals above non-goals) | {auc:.3f} | 0.500 |",
           f"| Log loss (lower is better) | {ll:.4f} | {base:.4f} |",
           f"| Total xG vs actual goals | {p.sum():.0f} vs {te.goal.sum()} | |",
           f"| Team xG vs team goals, correlation | {r:.2f} | |", "",
           "Public models land around AUC 0.76-0.78 on unblocked shots; MoneyPuck's own CSVs can be scored on the same shots as a next step.", "",
           "## Calibration (shots we call X% go in about X% of the time)", "", "| Predicted range | Shots | Predicted | Actual |", "|---|---|---|---|"]
    rep += [f"| {b} | {int(row.shots):,} | {row.predicted:.3f} | {row.actual:.3f} |" for b, row in cal.iterrows()]
    rep += ["", "Features: distance, angle, depth and lateral position, shot type, skaters each side, empty net, previous event (type, seconds since, distance, same team), rebound, rush, puck speed between events, period.",
            "Not yet: shooter handedness (off-wing), rink scorekeeper bias, shooter talent. Data: NHL."]
    (ROOT / "XG_REPORT.md").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    full = fit(sh)
    pickle.dump(full, open(DATA / "xg_model.pkl", "wb"))


if __name__ == "__main__":
    main()
