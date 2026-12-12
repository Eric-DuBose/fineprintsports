"""Starting quarterbacks as nflverse games.csv listed them at 10 AM ET on the Wednesday of each game week, the time the
Tuesday standings and Wednesday preview are built. The production-like backtest (nfl/review/injuries.py, --listing wed)
predicts each week with these listings instead of the starters who played.

    git clone https://github.com/nflverse/nfldata.git /tmp/nfldata          # full history, about 56,000 commits
    python nfl/review/wed_listings.py --repo /tmp/nfldata                  # -> nfl/review/wed_listings.csv
    python nfl/review/wed_listings.py --snap-dir DIR                       # from saved snapshots named <season>_<week>.csv

Method (Model Reviewer, Dec 12 2026): for every regular-season week from 2020, the last commit to data/games.csv before
15:00 UTC on the Wednesday on or before the week's first game. The quarterback columns did not exist in 2020, so 2020
weeks have no listing (the production-like test then has no listed starter, as a 2020 run would have had).
Data: nflverse nfldata (CC-BY-4.0).
"""
import argparse, datetime as dt, io, pathlib, subprocess
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "wed_listings.csv"


def wednesday(first):
    return first - dt.timedelta(days=(first.weekday() - 2) % 7)


def build(games, repo=None, snap_dir=None, first_season=2020, today=None):
    G = games[(games.season >= first_season) & (games.game_type == "REG")]
    rows = []
    for (s, w), x in G.groupby(["season", "week"]):
        first = pd.to_datetime(x.gameday).min().date()
        if today and first > today: continue
        wed = wednesday(first); commit = ""
        if snap_dir:
            f = pathlib.Path(snap_dir) / f"{s}_{int(w):02d}.csv"
            if not f.exists(): continue
            W = pd.read_csv(f, low_memory=False)
        else:
            commit = subprocess.run(["git", "-C", repo, "rev-list", "-1", f"--before={wed}T15:00:00Z", "HEAD", "--", "data/games.csv"],
                                    capture_output=True, text=True).stdout.strip()
            W = pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", repo, "show", f"{commit}:data/games.csv"], capture_output=True).stdout), low_memory=False)
        for c in ("home_qb_id", "away_qb_id"):
            if c not in W: W[c] = np.nan
        W = W[(W.season == s) & (W.week == w)].set_index("game_id")
        for gid in x.game_id:
            h, a = (W.loc[gid, "home_qb_id"], W.loc[gid, "away_qb_id"]) if gid in W.index else (np.nan, np.nan)
            rows.append({"game_id": gid, "season": int(s), "week": int(w), "wednesday": str(wed), "commit": commit[:10],
                         "home_qb_id": h, "away_qb_id": a})
    return pd.DataFrame(rows)


def load(path=OUT):
    """{game_id: (home_qb_id, away_qb_id)} as listed on the Wednesday (NaN when nothing was listed)."""
    W = pd.read_csv(path)
    return {g: (h, a) for g, h, a in zip(W.game_id, W.home_qb_id, W.away_qb_id)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo"); ap.add_argument("--snap-dir")
    ap.add_argument("--games", default=str(HERE.parent / "raw/games.csv"))
    a = ap.parse_args()
    G = pd.read_csv(a.games, low_memory=False)
    D = build(G, a.repo, a.snap_dir, today=dt.date.today())
    D.to_csv(OUT, index=False)
    print(len(D), "games;", int(D.home_qb_id.notna().sum()), "with a listed home starter ->", OUT)
