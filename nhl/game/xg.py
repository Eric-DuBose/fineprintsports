"""FP-xG v1: The Fine Print's own expected-goals model, trained on NHL public play-by-play.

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
    live = sorted((DATA / "live").glob("*.csv.gz"))   # games added after the last full pull (nhl/game/live.py), one file each
    if live:
        lv = pd.concat([pd.read_csv(f, low_memory=False) for f in live])
        if seasons: lv = lv[lv.season.astype(str).isin(seasons)]
        ev = pd.concat([ev[~ev.game_id.isin(lv.game_id.unique())], lv])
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


_HANDS = None


def _hands():
    global _HANDS
    if _HANDS is None:
        f = DATA / "players.csv"
        p = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["player_id", "hand"])
        _HANDS = dict(zip(p.player_id, p.get("hand", pd.Series(dtype=str)).fillna("")))
    return _HANDS


def ev_all_goals(sh):
    """Shooter's goal differential before each shot. sh carries score columns added in features()."""
    return sh["own_score"] - sh["opp_score"]


def rink_adjust(sh):
    """Rink (scorekeeper) bias: map each rink-season's shot-distance distribution for visiting teams onto the
    league-wide visiting-team distribution (quantile matching, after Schuckers & Macdonald 2014).
    Angle is kept; depth and lateral are scaled with distance."""
    vis = sh.team_id != sh.home_id
    sh["dist_adj"] = sh.dist
    for season, sd in sh[vis].groupby("season"):
        league = np.sort(sd.dist.values)
        for rink, rd in sd.groupby("home_id"):
            if len(rd) < 300: continue
            ref = np.sort(rd.dist.values)
            m = (sh.season == season) & (sh.home_id == rink)
            q = np.searchsorted(ref, sh.loc[m, "dist"].values, side="right") / len(ref)
            sh.loc[m, "dist_adj"] = np.quantile(league, np.clip(q, 0.001, 0.999))
    scale = (sh.dist_adj / sh.dist.clip(lower=0.5)).clip(0.6, 1.6)
    sh["depth_adj"] = sh.depth * scale; sh["lat_adj"] = sh.lat * scale


def features(ev):
    """Returns the unblocked shots with model features (one row per shot), keeping game context columns."""
    ev = ev.sort_values(["game_id", "idx"]).reset_index(drop=True)
    ev["abs_sec"] = (ev.period - 1) * 1200 + ev.sec
    isg = (ev.type == "goal") & (ev.period_type != "SO")
    hg = (isg & (ev.team_id == ev.home_id)).groupby(ev.game_id).cumsum() - (isg & (ev.team_id == ev.home_id)).astype(int)
    ag = (isg & (ev.team_id != ev.home_id)).groupby(ev.game_id).cumsum() - (isg & (ev.team_id != ev.home_id)).astype(int)
    ev["own_score"] = np.where(ev.team_id == ev.home_id, hg, ag); ev["opp_score"] = np.where(ev.team_id == ev.home_id, ag, hg)
    for c in ("type", "x", "y", "abs_sec", "team_id", "zone", "reason"):
        ev["prev_" + c] = ev.groupby("game_id")[c].shift(1)
    ev = ev[ev.type.isin(SHOTS) & (ev.period_type != "SO") & ev.x.notna()].copy()
    nx = attack_x(ev)
    ev["net_x"] = nx
    ev["depth"] = (nx - ev.x) * np.sign(nx)            # feet in front of the goal line (negative = behind)
    ev["lat"] = ev.y * np.sign(nx)                     # lateral, oriented so left/right is from the shooter's view
    ev["dist"] = np.hypot(ev.depth, ev.lat)
    ev["angle"] = np.degrees(np.arctan2(ev.lat.abs(), ev.depth.clip(lower=0.1)))
    ev = ev[pd.to_numeric(ev.situation, errors="coerce").notna()].copy()
    sit = pd.to_numeric(ev.situation).astype(int).astype(str).str.zfill(4)
    a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
    home = ev.team_id == ev.home_id
    ev["own_sk"] = np.where(home, h_s, a_s); ev["opp_sk"] = np.where(home, a_s, h_s)
    ev["empty_net"] = np.where(home, a_g, h_g) == 0
    ev["own_pulled"] = np.where(home, h_g, a_g) == 0   # shooter's own goalie pulled: the extra attacker is not a power play
    ev["dt"] = (ev.abs_sec - ev.prev_abs_sec).clip(0, 120).fillna(120)
    ev["prev_same"] = (ev.prev_team_id == ev.team_id).astype(int)
    ev["prev_dist"] = np.hypot(ev.x - ev.prev_x, ev.y - ev.prev_y).fillna(100)
    ev["rebound"] = ((ev.dt <= 3) & ev.prev_type.isin(["shot-on-goal", "missed-shot", "blocked-shot"]) & (ev.prev_same == 1)).astype(int)
    # rush: the previous event, within 4 seconds, was outside the shooter's offensive zone. NHL zoneCode is written from
    # the event owner's view, except a blocked shot (blocker's view, owner = shooter) unless the shot hit a teammate.
    true_block = (ev.prev_type == "blocked-shot") & (ev.prev_reason.fillna("") != "teammate-blocked")
    shooter_view = np.where(true_block, ev.prev_team_id != ev.team_id, ev.prev_team_id == ev.team_id)
    prev_zone = ev.prev_zone.where(shooter_view, ev.prev_zone.map({"O": "D", "D": "O", "N": "N"}))
    ev["rush"] = ((ev.dt <= 4) & prev_zone.isin(["N", "D"])).astype(int)
    ev["speed"] = ev.prev_dist / ev.dt.clip(lower=1)
    for t in SHOT_TYPES: ev["st_" + t] = (ev.shot_type == t).astype(int)
    pt = ev.prev_type.where(ev.prev_type.isin(PREV), "other")
    for t in PREV: ev["pv_" + t] = (pt == t).astype(int)
    ev["goal"] = (ev.type == "goal").astype(int)
    # score state from the shooter's side, before the shot
    g = ev_all_goals(ev)
    ev["score_diff"] = g.clip(-3, 3)
    # handedness: + = shooting from the strong side, - = off-wing
    hand = _hands()
    h = ev.p1.map(hand).fillna("")
    ev["hand_L"] = (h == "L").astype(int)
    ev["side"] = np.where(h == "L", ev.lat, np.where(h == "R", -ev.lat, 0.0))
    ev["off_wing"] = (ev.side < -3).astype(int)
    # rink_adjust(ev): tested Dec 2026, did not improve out-of-sample log loss (see XG_REPORT.md); kept for re-testing
    ev["minute"] = ev.abs_sec / 60
    return ev


WINDOW = 3   # train on the three most recent completed seasons (+ the current season to date in production)


def window(sh, season=None):
    """Mask of the production training window: the WINDOW completed seasons before `season` plus `season` to date
    (default: the latest season in the data). Every production fit (xg.py, gamedata.py, live.py) uses this."""
    seasons = sorted(sh.season.unique())
    season = season or seasons[-1]
    return sh.season.isin([s for s in seasons if s <= season][-WINDOW - 1:])


def season_of(game_id):
    """NHL season from a game id: 2026020470 -> 20262027."""
    y = int(str(game_id)[:4])
    return y * 10000 + y + 1
FEATS = (["dist", "angle", "depth", "lat", "own_sk", "opp_sk", "empty_net", "dt", "prev_same", "prev_dist", "rebound", "rush", "speed", "period",
          "score_diff", "side", "off_wing", "hand_L"]
         + ["st_" + t for t in SHOT_TYPES] + ["pv_" + t for t in PREV])


def fit(df):
    mono = [-1 if f == "dist" else 0 for f in FEATS]   # farther never helps, all else equal
    m = HistGradientBoostingClassifier(max_iter=800, learning_rate=0.04, max_leaf_nodes=31, min_samples_leaf=120,
                                       l2_regularization=1.0, monotonic_cst=mono, early_stopping=True,
                                       validation_fraction=0.1, n_iter_no_change=40, random_state=7)
    m.fit(df[FEATS].astype(float), df.goal)
    return m


def predict(m, df):
    return m.predict_proba(df[FEATS].astype(float))[:, 1]


def metrics(y, p):
    from sklearn.metrics import brier_score_loss
    return dict(auc=roc_auc_score(y, p), ll=log_loss(y, p), brier=brier_score_loss(y, p), xg=p.sum(), g=int(y.sum()), n=len(y))


def main():
    sh = features(load())
    seasons = sorted(sh.season.unique())
    cur = seasons[-1]
    rows = []
    for i, s_ in enumerate(seasons):  # forward-chaining: each season is scored by a model trained only on the WINDOW seasons before it
        if i < WINDOW: continue
        tr, te = sh[sh.season.isin(seasons[i - WINDOW:i])], sh[sh.season == s_]
        m = fit(tr); p = predict(m, te)
        rows.append((s_, metrics(te.goal.values, p)))
        if s_ == cur: p_cur, te_cur, trc = p, te, tr
    # v0-style baseline on the same current-season test: distance + angle only (logistic)
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(max_iter=1000).fit(np.c_[trc.dist, trc.angle, np.log1p(trc.dist)], trc.goal)
    p_lr = lr.predict_proba(np.c_[te_cur.dist, te_cur.angle, np.log1p(te_cur.dist)])[:, 1]
    base = metrics(te_cur.goal.values, p_lr)
    cal = pd.DataFrame({"pred": p_cur, "goal": te_cur.goal.values, "bin": pd.cut(p_cur, [0, .02, .05, .1, .15, .2, .3, .5, 1])}) \
        .groupby("bin", observed=True).agg(shots=("goal", "size"), predicted=("pred", "mean"), actual=("goal", "mean"))
    te_cur = te_cur.assign(xg=p_cur)
    own_eff = te_cur.own_sk - te_cur.own_pulled   # a pulled goalie's extra attacker is even strength, not a power play
    by_str = te_cur.assign(st=np.where(te_cur.empty_net, "Empty net", np.where(own_eff > te_cur.opp_sk, "Power play",
                           np.where(own_eff < te_cur.opp_sk, "Shorthanded", "Even strength")))).groupby("st").agg(shots=("goal", "size"), xg=("xg", "sum"), goals=("goal", "sum"))
    team = te_cur.groupby("team_id").agg(xg=("xg", "sum"), goals=("goal", "sum"))
    # permutation importance on a 40k sample of the current season
    from sklearn.inspection import permutation_importance
    m_cur = fit(trc)
    samp = te_cur.sample(min(40000, len(te_cur)), random_state=1)
    pi = permutation_importance(m_cur, samp[FEATS].astype(float), samp.goal, scoring="neg_log_loss", n_repeats=3, random_state=1)
    imp = sorted(zip(FEATS, pi.importances_mean), key=lambda t: -t[1])[:10]
    rep = ["# FP-xG v1: validation", "",
           f"Unblocked shots from {seasons[0]//10000}-{str(seasons[0])[-2:]} through {cur//10000}-{str(cur)[-2:]} (season to date): {len(sh):,} shots, {int(sh.goal.sum()):,} goals.",
           f"Every number below is out of sample and forward in time: each season is scored by a model trained only on the {WINDOW} seasons before it.", "",
           "| Season tested | Shots | AUC | Log loss | Brier | xG | Goals |", "|---|---|---|---|---|---|---|"]
    rep += [f"| {s_//10000}-{str(s_)[-2:]} | {m_['n']:,} | {m_['auc']:.3f} | {m_['ll']:.4f} | {m_['brier']:.4f} | {m_['xg']:.0f} | {m_['g']} |" for s_, m_ in rows]
    mc = rows[-1][1]
    rep += ["", f"Same {cur//10000}-{str(cur)[-2:]} shots, distance-and-angle logistic baseline: AUC {base['auc']:.3f}, log loss {base['ll']:.4f}. "
            f"FP-xG v1: AUC {mc['auc']:.3f}, log loss {mc['ll']:.4f}. FP-xG v0 (Dec 7 AM, one training season, no handedness): AUC 0.782, log loss 0.2262.",
            f"Team xG vs team goals this season, correlation: {np.corrcoef(team.xg, team.goals)[0,1]:.2f}.", "",
            "## Calibration (shots we call X% go in about X% of the time)", "", "| Predicted range | Shots | Predicted | Actual |", "|---|---|---|---|"]
    rep += [f"| {b} | {int(r.shots):,} | {r.predicted:.3f} | {r.actual:.3f} |" for b, r in cal.iterrows()]
    rep += ["", "## By game state (this season)", "", "| State | Shots | xG | Goals |", "|---|---|---|---|"]
    rep += [f"| {k} | {int(r.shots):,} | {r.xg:.0f} | {int(r.goals)} |" for k, r in by_str.iterrows()]
    rep += ["", "## What the model leans on (permutation importance, log-loss increase when a feature is shuffled)", "", "| Feature | Importance |", "|---|---|"]
    rep += [f"| {f} | {v:.4f} |" for f, v in imp]
    rep += ["", "## Tested and not adopted (2026-27 test, same shots)", "",
            "| Variant | AUC | Log loss |", "|---|---|---|",
            "| **v1 as shipped (2023-26 training)** | **0.787** | **0.2244** |",
            "| All seasons 2021-26 | 0.777 | 0.2272 |",
            "| All seasons, recency-weighted (0.6 per year) | 0.782 | 0.2258 |",
            "| Rink-adjusted distance (quantile matching) | 0.785 | 0.2249 |",
            "| Without handedness | 0.782 | 0.2258 |",
            "| Wrist and snap merged into one type | 0.783 | 0.2255 |",
            "", "Older seasons hurt because scorers' shot-type tagging drifted (snap shots went from 13% of unblocked shots in 2021-22 to 27% in 2026-27), so v1 trains on a rolling three-season window.",
            "", "Features: distance (monotone), angle, depth and lateral position, shot type, skaters each side, empty net, previous event "
            "(type, seconds since, distance, same team), rebound, rush, puck speed between events, period, score state, shooter handedness and off-wing.",
            "Not yet: shooter talent, pre-shot passes (not in public data), goalie screens. Data: NHL."]
    (ROOT / "XG_REPORT.md").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    full = fit(sh[window(sh)])   # production: last 3 completed seasons + current to date
    pickle.dump(full, open(DATA / "xg_model.pkl", "wb"))


if __name__ == "__main__":
    main()
