"""House NFL win probability (FP-WP), Dec 2026.  Methods: methods/nfl-house-win-probability.md

Train:   python nfl/wp_model.py train      fits on 2016-25, validates on 2025 (fit 2016-24) and 2026 (fit 2016-25),
                                           writes data/house_wp.pkl and data/wp_validation.json
Apply:   import wp_model; wp_model.apply(pbp)  adds wp_h (offense, pre-snap), home_wp_h, home_wpa_h, wpa_h

Features, from the team with the ball (on kickoffs nflverse lists the receiving team):
  sd       score differential                    esd   sd + house EP of the snap (expected score differential)
  gsr/hsr  game / half seconds remaining         h2, ot  second half, overtime
  dtr      sd / exp(-4 * elapsed share)  (nflfastR's diff-time ratio)
  spt      pregame spread for the offense * exp(-4 * elapsed share)   (market prior that fades with the clock)
  down, ytg, yl, pto, dto, rko (offense receives the 2nd-half kickoff), ko (kickoff state)
Monotone constraints: win chance never goes down as sd, esd, dtr or spt go up.
"""
import json, pickle, sys, pathlib
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = pathlib.Path(__file__).resolve().parent
VAL = np.array([7, 3, 2, 0, -2, -3, -7])
FEATS = ["sd", "esd", "dtr", "spt", "spread", "el", "gsr", "hsr", "h2", "ot", "down", "ytg", "yl", "pto", "dto", "rko", "ko"]
MONO = [1 if f in ("sd", "esd", "dtr", "spt", "spread") else 0 for f in FEATS]
SCRIM = ["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"]
COLS = ["game_id", "play_id", "season", "home_team", "away_team", "posteam", "defteam", "game_half", "qtr", "down", "ydstogo",
        "yardline_100", "goal_to_go", "half_seconds_remaining", "game_seconds_remaining", "posteam_timeouts_remaining",
        "defteam_timeouts_remaining", "play_type", "score_differential", "posteam_score", "defteam_score", "spread_line", "home_opening_kickoff",
        "kickoff_attempt", "home_score", "away_score", "result", "vegas_wp", "vegas_home_wp", "desc"]


def state_rows(p):
    return p.posteam.notna() & ((p.down.notna() & p.play_type.isin(SCRIM)) | (p.kickoff_attempt == 1))


def feats(p, ep_m, ko_ep):
    ko = (p.kickoff_attempt == 1).astype(int).values
    yl = np.where(ko == 1, 75, p.yardline_100.fillna(75)); down = np.where(ko == 1, 1, p.down.fillna(1)); ytg = np.where(ko == 1, 10, p.ydstogo.fillna(10))
    hsr = p.half_seconds_remaining.fillna(0).values.astype(float); h2 = (p.game_half != "Half1").astype(int).values
    X = pd.DataFrame({"yl": yl, "down": down, "ytg": ytg, "lytg": np.log1p(np.clip(ytg, 1, None)),
                      "g2g": np.where(ko == 1, 0, p.goal_to_go.fillna(0)), "hsr": hsr, "pto": p.posteam_timeouts_remaining.values,
                      "dto": p.defteam_timeouts_remaining.values, "h2": h2})
    ep = np.where(ko == 1, ko_ep, ep_m.predict_proba(X) @ VAL)
    # score_differential is missing on kickoffs in nflverse: rebuild it from the running score
    sd = (p.posteam_score - p.defteam_score).values.astype(float)
    sd = np.where(np.isnan(sd), p.score_differential.values, sd)
    gsr = p.game_seconds_remaining.fillna(0).values.astype(float)
    ot = (p.qtr >= 5).astype(int).values
    el = np.where(ot == 1, 1.0, 1 - gsr / 3600)
    home = (p.posteam == p.home_team).values
    spread = np.where(home, p.spread_line.fillna(0), -p.spread_line.fillna(0))
    rko = np.where(h2 == 1, 0, (home & (p.home_opening_kickoff == 0)) | (~home & (p.home_opening_kickoff == 1))).astype(int)
    return pd.DataFrame({"sd": sd, "esd": sd + ep, "dtr": sd / np.exp(-4 * el), "spt": spread * np.exp(-4 * el), "spread": spread, "el": el, "gsr": gsr, "hsr": hsr,
                         "h2": h2, "ot": ot, "down": down, "ytg": ytg, "yl": yl, "pto": X.pto, "dto": X.dto, "rko": rko, "ko": ko}), ep


def label(p):
    r = p.home_score - p.away_score
    home = p.posteam == p.home_team
    return np.where(r == 0, np.nan, np.where(home, r > 0, r < 0).astype(float))


def fit(p, ep_m, ko_ep):
    s = p[state_rows(p)]
    X, _ = feats(s, ep_m, ko_ep); y = label(s); ok = ~np.isnan(y)
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=1.0,
                                       monotonic_cst=MONO, random_state=0)
    m.fit(X[ok], y[ok].astype(int))
    return m


def kickoff_ep(p, ep_m):
    """Average house EP the receiving team has on its first snap after a non-onside kickoff (touchbacks included)."""
    from refresh import feats as ef
    p = p.reset_index(drop=True)
    ko = p.index[(p.kickoff_attempt == 1) & p.posteam.notna()]
    nxt = []
    for i in ko:
        j = i + 1
        while j < len(p) and j < i + 4 and not (p.loc[j, "down"] == 1 and p.loc[j, "game_id"] == p.loc[i, "game_id"]): j += 1
        if j < len(p) and p.loc[j, "down"] == 1 and p.loc[j, "posteam"] == p.loc[i, "posteam"]: nxt.append(j)
    q = p.loc[nxt]
    return float((ep_m.predict_proba(ef(q)) @ VAL).mean())


class NoSpread(ValueError):
    """A game has no pregame spread in the play-by-play or in raw/games.csv."""


def apply(p, models=None, missing="raise"):
    """Adds wp_h, home_wp_h (pre-snap), home_wpa_h, wpa_h (offense's view) for every play. In place; returns p.
    The pregame spread is a model input. A game with no spread in the feed or in raw/games.csv is never scored as a
    pick'em (spread 0): missing="raise" raises NoSpread; missing="skip" leaves that game's win probability empty
    (recap.py then refuses to build it) and lists it in p.attrs["no_spread"], so one game cannot stop the others."""
    W = models or pickle.load(open(ROOT / "data/house_wp.pkl", "rb"))
    E = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))["ep"]
    # p must already be in game order (refresh.chrono)
    if p.spread_line.isna().any() and (ROOT / "raw/games.csv").exists():   # live feed builds can lack the line
        gl = pd.read_csv(ROOT / "raw/games.csv").set_index("game_id").spread_line
        p["spread_line"] = p.spread_line.fillna(p.game_id.map(gl))
    bad = sorted(p.loc[p.spread_line.isna(), "game_id"].unique())
    if bad and missing == "raise":
        raise NoSpread(f"FP-WP: no pregame spread for {bad}")
    p.attrs["no_spread"] = bad
    s = state_rows(p) & ~p.game_id.isin(bad)
    p["wp_h"] = np.nan
    if s.any():
        X, _ = feats(p[s], E, W["ko_ep"])
        p.loc[s, "wp_h"] = W["wp"].predict_proba(X)[:, 1]
    home = p.posteam == p.home_team
    p["home_wp_h"] = np.where(home, p.wp_h, 1 - p.wp_h)
    p.loc[~s, "home_wp_h"] = np.nan
    p["home_wpa_h"] = 0.0
    for gid, g in p.groupby("game_id", sort=False):
        idx = g.index[g.home_wp_h.notna()]
        if not len(idx): continue
        final = g.home_score.iloc[0] - g.away_score.iloc[0]
        done = g.desc.astype(str).str.contains("END GAME").any()
        end = (1.0 if final > 0 else 0.0 if final < 0 else .5) if done else g.loc[idx[-1], "home_wp_h"]
        v = g.loc[idx, "home_wp_h"].values
        p.loc[idx, "home_wpa_h"] = np.append(v[1:], end) - v
    p["wpa_h"] = np.where(home, p.home_wpa_h, -p.home_wpa_h)
    return p


def metrics(y, w):
    y = np.asarray(y, float); w = np.clip(np.asarray(w, float), 1e-6, 1 - 1e-6)
    from sklearn.metrics import roc_auc_score
    bins = np.clip((w * 10).astype(int), 0, 9)
    cal = [[float(w[bins == b].mean()), float(y[bins == b].mean()), int((bins == b).sum())] for b in range(10) if (bins == b).any()]
    return {"brier": float(((w - y) ** 2).mean()), "logloss": float(-(y * np.log(w) + (1 - y) * np.log(1 - w)).mean()),
            "auc": float(roc_auc_score(y, w)), "calibration": cal, "n": int(len(y))}


def train():
    sys.path.insert(0, str(ROOT))
    E = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))["ep"]
    load = lambda y: pd.read_csv(ROOT / f"raw/pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in COLS)
    from refresh import chrono
    P = {y: chrono(load(y)) for y in range(2016, 2027)}
    out = {}
    for test, tr in ((2025, list(range(2016, 2025))), (2026, list(range(2016, 2026)))):
        T = pd.concat([P[y] for y in tr]); ko_ep = kickoff_ep(T, E)
        m = fit(T, E, ko_ep)
        s = P[test][state_rows(P[test])]
        X, _ = feats(s, E, ko_ep); y = label(s); ok = ~np.isnan(y) & s.vegas_wp.notna().values
        house = m.predict_proba(X[ok])[:, 1]
        out[str(test)] = {"house": metrics(y[ok], house), "nflverse_vegas": metrics(y[ok], s.vegas_wp.values[ok]),
                          "start_of_game_mean_abs_gap_vs_vegas": float(np.abs(house - s.vegas_wp.values[ok])[X[ok].gsr.values >= 3590].mean()),
                          "trained_on": tr}
        print(test, {k: round(v, 4) for k, v in out[str(test)]["house"].items() if k != "calibration"},
              "vegas", {k: round(v, 4) for k, v in out[str(test)]["nflverse_vegas"].items() if k != "calibration"})
        if test == 2026:
            pickle.dump({"wp": m, "ko_ep": ko_ep, "feats": FEATS}, open(ROOT / "data/house_wp.pkl", "wb"))
            out["ko_ep"] = ko_ep
    json.dump(out, open(ROOT / "data/wp_validation.json", "w"), indent=1)


if __name__ == "__main__":
    train()
