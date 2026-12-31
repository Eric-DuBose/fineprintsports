"""The skill grid on the rating card: this season's stats for every skater in a pool, and where one of them ranks as a percentile.

Rates are per 60 minutes in all situations, except the power play (per 60 minutes on it) and the five-on-five results. Expected goals are FP-xG v1, empty-net shots left out
(card_facts.league). Who was on the ice comes from the official shift reports (ratings.this_season). "Zone" is where the play by play puts the event, from the side of the player's team.
What the NHL doesn't publish isn't here: passes that didn't lead to a goal, and forechecking as such. "setup" counts first assists on goals scored from high-quality chances.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/players"), str(ROOT / "nhl/worth")]
import card_facts as CF   # noqa: E402

LOW = {"pt60", "xga60"}                                     # fewer is better
PP = {"ppg60", "ppa160", "ppix60", "ppxg60"}     # ranked among those with a minute or more of power play a game


def events():
    cols = ["game_id", "season", "period", "sec", "type", "p1", "p2", "period_type", "pen_min", "zone", "situation", "team_id", "home_id"]
    GD = CF.GD; E = pd.read_csv(GD / f"events_{CF.CUR}.csv.gz", usecols=cols); L = [pd.read_csv(f, usecols=cols) for f in sorted((GD / "live").glob("*.csv.gz"))]
    if L: V = pd.concat(L); V = V[V.season == CF.CUR]; E = pd.concat([E[~E.game_id.isin(V.game_id.unique())], V])
    return E


def on_ice(q, S, own=True):
    """Skaters on the ice at each event: one row a player. q has game_id, t, team_id and v (what to add up). own=False: the other team's players."""
    q = q.reset_index(drop=True); m = q.assign(e=q.index).merge(S, on="game_id"); m = m[(m.a < m.t) & (m.b >= m.t)]; same = m.pt.values == m.team_id.values
    return m[same if own else ~same].drop_duplicates(["e", "player_id"]).groupby("player_id").v.sum()


def table(D, pool):
    """One row a player. D: this season's player-games with ev and pp seconds (ratings.C.D); pool: the ids to rank."""
    import ratings as B
    s = D.groupby("player_id")[["toi_sec", "goals", "assists", "sog", "ixg", "gne", "hits", "blocks", "ppg", "ev", "pp"]].sum(); s["gp"] = D.groupby("player_id").size(); s = s.loc[pool]; h, p = s.toi_sec / 3600, s.pp / 3600
    E = events(); games = set(D.game_id); assert games <= set(E.game_id), "a finished game has no play by play"; E = E[E.game_id.isin(games) & (E.period_type != "SO")]
    n = lambda v: v.value_counts().reindex(s.index).fillna(0); _, sh, _ = CF.league(); q = sh[(sh.season == CF.CUR) & sh.game_id.isin(games)]; goal = E[E.type == "goal"].copy()
    minor = E[(E.type == "penalty") & E.pen_min.isin([2, 4])]; a1 = n(goal.p2); assert (s.assists >= a1).all(), "more first assists than assists"
    z = goal.situation.astype(int).astype(str).str.zfill(4); home = goal.team_id == goal.home_id; own, opp = np.where(home, z.str[2], z.str[1]).astype(int), np.where(home, z.str[1], z.str[2]).astype(int)
    up = (own > opp) & (np.where(home, z.str[3], z.str[0]) == "1")                                                     # a man up with his own goalie in net
    hq = goal.merge(q[q.goal.astype(bool) & q.hq][["game_id", "period", "sec", "p1"]].drop_duplicates(), on=["game_id", "period", "sec", "p1"])
    S = B.this_season(); S = S[S.game_id.isin(games)]; S = S.assign(a=(S.period - 1) * 1200 + S.start, b=(S.period - 1) * 1200 + S.end).merge(D[["game_id", "player_id", "team_id"]].rename(columns=dict(team_id="pt")), on=["game_id", "player_id"])[["game_id", "player_id", "pt", "a", "b"]]
    t = lambda d: (d.period - 1) * 1200 + d.sec; Q = q[q.goalie_id.notna() & (q.period <= 4)]; Q = Q.assign(t=t(Q), v=Q.xg)[["game_id", "t", "team_id", "v", "own_sk", "opp_sk", "own_pulled"]]; even = (Q.own_sk == 5) & (Q.opp_sk == 5)
    ice = lambda d, own=True: on_ice(d, S, own).reindex(s.index).fillna(0); xf, xa = ice(Q[even]), ice(Q[even], False); px = ice(Q[(Q.own_sk > Q.opp_sk) & ~Q.own_pulled.astype(bool)])
    give = E[(E.type == "giveaway") & (E.zone == "D") & (E.situation.astype(float) == 1551) & (E.period <= 4)]; give = ice(give.assign(t=t(give), v=1)[["game_id", "t", "team_id", "v"]], False)
    deep = lambda k: n(E[(E.type == k) & (E.zone == "O")].p1) / h; ev = s.ev / 3600
    o = pd.DataFrame(dict(g60=s.goals / h, ixg60=s.ixg / h, sog60=s.sog / h, hq60=n(q[q.hq].p1) / h, fin=(s.gne - s.ixg) / h, a160=a1 / h, a260=(s.assists - a1) / h, xgf60=xf / ev, xga60=xa / ev, xgs=100 * xf / (xf + xa),
                          tk60=n(E[E.type == "takeaway"].p1) / h, blk60=s.blocks / h, hit60=s.hits / h, pd60=n(minor.p2) / h, pt60=n(minor.p1) / h,
                          ppg60=s.ppg / p, ppa160=n(goal[up].p2) / p, ppix60=q[(q.own_sk > q.opp_sk) & ~q.own_pulled.astype(bool)].groupby("p1").xg.sum().reindex(s.index).fillna(0) / p,
                          ppxg60=px / p, pptoi=s.pp / 60 / s.gp, otk60=deep("takeaway"), ohit60=deep("hit"), force60=give / ev, setup60=n(hq.p2) / h,
                          g=s.goals, a=s.assists, p=s.goals + s.assists, p60=(s.goals + s.assists) / h, ixg=s.ixg, toi=s.toi_sec / 60 / s.gp))
    o.loc[o.pptoi < 1, list(PP & set(o))] = np.nan; return o


def skills(D, pool, pid):
    """{stat: (value, percentile, rank)}. The percentile is the share of the others he beats, 1 to 99."""
    T = table(D, pool); out = {}
    for k in T: v = T[k].dropna(); m = v.get(pid); out[k] = None if m is None else (float(m), min(99, max(1, int(100 * ((v > m) if k in LOW else (v < m)).mean()))), int(((v < m) if k in LOW else (v > m)).sum()) + 1, len(v))
    return out, T
