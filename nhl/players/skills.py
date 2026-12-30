"""Fifteen skill stats for every skater this season, for the rating card: {id: values} plus where each one ranks as a percentile at his position.

Rates are per 60 minutes in all situations unless the name says otherwise. Expected goals are FP-xG v1 with empty-net shots left out (card_facts.league). Shots, goals and
penalties come from the play by play, the committed season file plus the day files in data/live. Five-on-five numbers stop at the last shift report on file (nhl/players/onice.py).
"""
import pathlib, sys
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/players")]
import card_facts as CF   # noqa: E402

LOW = {"pt60", "xga60"}                                     # fewer is better


def events(cols):
    GD = CF.GD; E = pd.read_csv(GD / f"events_{CF.CUR}.csv.gz", usecols=cols); L = [pd.read_csv(f, usecols=cols) for f in sorted((GD / "live").glob("*.csv.gz"))]
    if L: V = pd.concat(L); V = V[V.season == CF.CUR]; E = pd.concat([E[~E.game_id.isin(V.game_id.unique())], V])
    return E


def table(group):
    """One row a player: his value for each stat, for players at the position with 10 or more games."""
    L, sh, _ = CF.league(); L = L[L.season == CF.CUR]; games = set(L.game_id); L = L[L.group == group]; g = L.groupby("player_id")
    s = g[["toi_sec", "goals", "assists", "sog", "ixg", "gne", "hits", "blocks", "xgf", "xga5", "ev"]].sum(); s["gp"] = g.size(); h = s.toi_sec / 3600
    E = events(["game_id", "season", "type", "p1", "p2", "period_type", "pen_min"]); assert games <= set(E.game_id), "a finished game has no play by play"
    E = E[E.game_id.isin(games) & (E.period_type != "SO")]; n = lambda v: v.value_counts().reindex(s.index).fillna(0); q = sh[sh.season == CF.CUR]
    minor = E[(E.type == "penalty") & E.pen_min.isin([2, 4])]; a1 = n(E[E.type == "goal"].p2); assert (s.assists >= a1).all(), "more first assists than assists"
    o = pd.DataFrame(dict(g60=s.goals / h, ixg60=s.ixg / h, sog60=s.sog / h, hq60=n(q[q.hq].p1) / h, fin=(s.gne - s.ixg) / h, a160=a1 / h, a260=(s.assists - a1) / h,
                          xgf60=s.xgf / s.ev * 3600, xga60=s.xga5 / s.ev * 3600, xgs=100 * s.xgf / (s.xgf + s.xga5),
                          tk60=n(E[E.type == "takeaway"].p1) / h, blk60=s.blocks / h, hit60=s.hits / h, pd60=n(minor.p2) / h, pt60=n(minor.p1) / h))
    return o[s.gp >= CF.MIN_NOW]


def skills(pid, group):
    """({stat: (value, percentile)}, players ranked). The percentile is the share of the others he beats, 1 to 99."""
    T = table(group); out = {}
    for k in T: v = T[k].dropna(); m = v[pid]; out[k] = (float(m), min(99, max(1, int(100 * ((v > m) if k in LOW else (v < m)).mean()))))
    return out, len(T)


if __name__ == "__main__":
    pid = CF.find(sys.argv[1]); print(skills(pid, CF.league()[0].query("player_id == @pid").group.iloc[-1]))
