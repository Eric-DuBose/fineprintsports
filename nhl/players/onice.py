"""Expected goals for and against while each skater was on the ice at five-on-five, one row per player per game (data/onice_<season>.csv.gz).

python3 nhl/players/onice.py                 this season, from the committed shift reports (about 20 seconds)
python3 nhl/players/onice.py --past DIR      earlier seasons, from DIR/shifts_<season>.csv.gz (the raw shifts are too big for this repo)

Both goalies in net, no shootout. Expected goals are the card's own (card_facts.league), so the numbers agree. A team's play is in here as well as his own.
"""
import pathlib, sys
from multiprocessing import Pool
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "worth")]
import ratings as B   # noqa: E402  stints(): who was on the ice and what happened


def season(f, sh, L, ev):
    g, dur, P, C, X, *_ = B.stints(f, sh, L, ev); k = (C[:, :2] == 5).all(1); out = []
    for s in (0, 1):                                                           # home, away
        r, c = np.where(P[k][:, 6 * s:6 * s + 6] > 0)
        out.append(pd.DataFrame(dict(game_id=g[k][r], player_id=P[k][r, 6 * s + c], ev=dur[k][r], xgf=X[k][r, s], xga5=X[k][r, 1 - s])))
    return pd.concat(out).groupby(["game_id", "player_id"], as_index=False).sum().round(3)


def build(files):
    L, sh, _ = B.CF.league(); L = L.drop(columns=["ev", "xgf", "xga5"], errors="ignore"); ev = B.xg.load(); of = lambda d, s: d[d.season == s]
    with Pool(4) as p: T = p.starmap(season, [(f, of(sh, s), of(L, s), of(ev, s)) for s, f in files.items()], chunksize=1)
    for s, t in zip(files, T):
        t.to_csv(HERE / "data" / f"onice_{s}.csv.gz", index=False, compression=dict(method="gzip", mtime=0)); print(f"{s}: {t.game_id.nunique()} games, {t.xgf.sum() / t.ev.sum() * 3600:.2f} expected goals per 60")


if __name__ == "__main__":
    d = pathlib.Path(sys.argv[2]) if "--past" in sys.argv else None
    build({s: d / f"shifts_{s}.csv.gz" for s in B.SEASONS[:-1]} if d else {B.CUR: B.this_season()})
