"""Pull the latest nflverse data and score it with the house models.

Usage: python nfl/refresh.py            (download + score 2026 + update the rarity table)
       python nfl/refresh.py --no-download

Writes (all under nfl/, raw/ is git-ignored):
  raw/pbp_2026.csv.gz, raw/games.csv, raw/rosters/rosters_2026.csv
  raw/avail/  injuries, snap counts, weekly rosters (2025-26) and player stats (2026) for sim.py's player availability
              (sim.run also pulls them itself when they are missing or more than 6 hours old; a failed
              download keeps the earlier copy)
  data/pbp_2026_house.pkl    2026 plays with house EP/EPA, FG make prob, leverage index
  data/game_table.pkl        2026 rows rebuilt from the house win probability; 2022-25 rows kept as they are
                             (python nfl/build_game_table.py rebuilds every season)
The house models themselves (data/house_models.pkl) are trained once by models.py on 2022-25 and only applied here.
"""
import argparse, pathlib, pickle, subprocess, sys, tempfile, shutil
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw"
REL = "https://github.com/nflverse/nflverse-data/releases/download"
SEASON = 2026


def get(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["curl", "-sfL", "--retry", "3", "-o", str(dest), url])
    return r.returncode == 0 and dest.exists() and dest.stat().st_size > 1000


def download():
    ok = get(f"{REL}/pbp/play_by_play_{SEASON}.csv.gz", RAW / f"pbp_{SEASON}.csv.gz")
    ok &= get(f"{REL}/rosters/roster_{SEASON}.csv", RAW / f"rosters/rosters_{SEASON}.csv")
    if not get("https://github.com/nflverse/nfldata/raw/master/data/games.csv", RAW / "games.csv"):
        tmp = pathlib.Path(tempfile.mkdtemp())  # raw.githubusercontent blocked: fall back to git
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/nflverse/nfldata.git", str(tmp / "nd")], check=True)
        shutil.copy(tmp / "nd/data/games.csv", RAW / "games.csv")
    import availability   # injuries, snap counts, weekly rosters, player stats for sim.py's player availability
    st = availability.ensure(SEASON, max_age_h=0)   # a failed download keeps the earlier copy (swap on success)
    if st["failed"]:
        print("WARNING availability files failed:", ", ".join(st["failed"]),
              "(earlier copies kept: " + (", ".join(f"{f} {st['age_h'][f]:.0f}h old" for f in st["failed"] if f in st["age_h"]) or "none") + ")")
    if not ok:
        sys.exit("nflverse download failed")


sys.path.insert(0, str(ROOT))
VAL = np.array([7, 3, 2, 0, -2, -3, -7])


def feats(d):
    return pd.DataFrame({
        "yl": d.yardline_100, "down": d.down, "ytg": d.ydstogo, "lytg": np.log1p(d.ydstogo.clip(lower=1)),
        "g2g": d.goal_to_go.fillna(0), "hsr": d.half_seconds_remaining, "pto": d.posteam_timeouts_remaining,
        "dto": d.defteam_timeouts_remaining, "h2": (d.game_half != "Half1").astype(int)})


def lfeats(d):
    return pd.DataFrame({"wp": d.wp, "gsr": d.game_seconds_remaining, "sd": d.score_differential, "down": d.down,
                         "ytg": d.ydstogo, "yl": d.yardline_100, "pto": d.posteam_timeouts_remaining, "dto": d.defteam_timeouts_remaining})


def epa_game(g):
    out = np.full(len(g), np.nan)
    idx = np.where(g.ep_h.notna().values)[0]
    ep = g.ep_h.values; pos = g.posteam.values; half = g.game_half.values
    for n, k in enumerate(idx):
        r = g.iloc[k]
        if r.touchdown == 1 and isinstance(r.td_team, str): end = 7 if r.td_team == r.posteam else -7
        elif r.field_goal_result == "made": end = 3
        elif r.safety == 1: end = 2 if r.posteam_score_post - r.posteam_score == 2 else -2   # punt muffed into own end zone: punting team scores
        else:
            j = idx[n + 1] if n + 1 < len(idx) else None
            end = 0 if j is None or half[j] != half[k] else (ep[j] if pos[j] == pos[k] else -ep[j])
        out[k] = end - ep[k]
    return pd.Series(out, index=g.index)


def chrono(p):
    """Game order. play_id is the feed's entry order, and a play logged late (e.g. 2026_06_NYJ_NE, 7:31 Q4, entered after
    the 7:14 snap) would otherwise get the wrong next snap and a wrong EPA. Sort by quarter and clock; play_id breaks ties."""
    return (p.assign(_neg=-p.game_seconds_remaining.fillna(-1)).sort_values(["game_id", "qtr", "_neg", "play_id"], kind="stable")
             .drop(columns="_neg").reset_index(drop=True))


def score():
    import models_cols
    M = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))
    p = pd.read_csv(RAW / f"pbp_{SEASON}.csv.gz", low_memory=False, usecols=lambda c: c in models_cols.COLS)
    p = chrono(p)
    state = p.down.notna() & p.posteam.notna() & p.play_type.isin(["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"])
    p["ep_h"] = np.nan
    p.loc[state, "ep_h"] = M["ep"].predict_proba(feats(p[state])) @ VAL
    p["epa_h"] = p.groupby("game_id", group_keys=False).apply(epa_game)
    fa = p.field_goal_attempt == 1
    p["fg_xmake"] = np.nan
    kd = np.minimum(p.loc[fa, "kick_distance"].fillna(40).astype(float), M.get("fg_cap", np.inf))   # flat past the curve's low point
    p.loc[fa, "fg_xmake"] = M["fg"].predict_proba(np.c_[kd, kd ** 2])[:, 1]
    la = state & p.wp.notna()
    p["li"] = np.nan
    p.loc[la, "li"] = M["li"].predict(lfeats(p[la])) / M["li_base"]
    import wp_model
    wp_model.apply(p, missing="skip")  # house win probability (wp_h, home_wp_h, home_wpa_h, wpa_h)
    for gid in p.attrs.get("no_spread", []):   # never scored as a pick'em: recap.py holds these games
        print(f"WARNING {gid}: no pregame spread, no house win probability; its recap will be held")
    p.to_pickle(ROOT / "data/pbp_2026_house.pkl")
    print("scored", p.game_id.nunique(), "games,", len(p), "plays")
    return p


def game_table(p=None):
    """Rebuild this season's rows of data/game_table.pkl from the house win probability (p: score()'s output)."""
    import build_game_table as bgt
    old = pd.read_pickle(ROOT / "data/game_table.pkl")
    new = bgt.rows_for(p if p is not None else pd.read_pickle(ROOT / "data/pbp_2026_house.pkl"), SEASON)
    T = pd.concat([old[old.season != SEASON], new], ignore_index=True)
    T.to_pickle(ROOT / "data/game_table.pkl")
    print("rarity table:", len(T), "games")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    if not a.no_download: download()
    game_table(score())
