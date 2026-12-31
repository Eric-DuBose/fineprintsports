"""The skill grid on the rating card: this season's stats for every skater in a pool, and where one of them ranks as a percentile.

Rates are per 60 minutes in all situations, except the power play (per 60 minutes on it) and the five-on-five results. Expected goals are FP-xG v1, empty-net shots left out
(card_facts.league). Who was on the ice comes from the official shift reports (ratings.this_season). "Zone" is where the play by play puts the event, from the side of the player's team.
What the NHL doesn't publish isn't here: passes that didn't lead to a goal, and forechecking as such.

BLOCKS and ROLES say what goes on the card. Eric picked the stats in each block on Dec 30 2026, in his order, then took our three swaps against overlap, and asked for the card to change with the player's job. "Goals he had a point on" is the share of his team's goals scored with him on the ice;
"Deep turnovers forced" counts giveaways by the other team in its own end and his team's takeaways there, at five-on-five with him on the ice. "Own end" and "Penalty kill"
are ours; "Own end" leaves out what "Five-on-five" and "Body" already show on the same card.
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/players"), str(ROOT / "nhl/worth")]
import card_facts as CF   # noqa: E402

LOW = {"pt60", "xga60", "give60", "dgive60", "hitt60", "hqa60", "sa60", "ga60", "pkxa60", "pksa60", "pkga60"}                                     # fewer is better
PP = {"ppg60", "ppa160", "ppix60", "ppxg60"}     # ranked among those with a minute or more of power play a game
PK = {"pkxa60", "pksa60", "pkxf60", "pkga60"}    # the same for the penalty kill
BLOCKS = dict(
    shooting=("Shooting", [("g60", "Goals"), ("ixg60", "Expected goals"), ("fin", "Goals above expected"), ("sog60", "Shots on goal"), ("inner60", "Inner slot shots")]),
    passing=("Passing", [("a160", "First assists"), ("a260", "Second assists"), ("linexg60", "Linemates' expected goals"), ("prim60", "Goals plus first assists"), ("ptshare", "Goals he had a point on")]),
    five=("Five-on-five", [("xgs", "Share of expected goals"), ("xgf60", "Expected goals for"), ("xga60", "Expected goals against"), ("prim5", "Goals plus first assists"), ("shift", "Shift length, seconds")]),
    pp=("Power play", [("ppg60", "Goals"), ("ppa160", "First assists"), ("pptoi", "Ice time a game"), ("ppix60", "His expected goals"), ("ppxg60", "Team expected goals")]),
    pk=("Penalty kill", [("pktoi", "Ice time a game"), ("pkxa60", "Expected goals allowed"), ("pksa60", "Shots allowed"), ("pkxf60", "Expected goals created"), ("pkga60", "Goals allowed")]),
    skating=("Skating, from NHL tracking", [("speed", "Top speed, mph"), ("bursts", "Bursts over 20 mph"), ("shot", "Average shot, mph"), ("miles60", "Miles skated, even strength"), ("oz", "Offensive-zone time")]),
    puck=("Puck pressure", [("otk60", "Offensive-zone takeaways"), ("dtk60", "Defensive-zone takeaways"), ("ntk60", "Neutral-zone takeaways"), ("give60", "Giveaways"), ("deep60", "Deep turnovers forced")]),
    body=("Body and discipline", [("pd60", "Penalties drawn"), ("pt60", "Penalties taken"), ("blk60", "Blocked shots"), ("hit60", "Hits"), ("hitt60", "Hits taken")]),
    blue=("Blue-line offense", [("a160", "First assists"), ("sog60", "Shots on goal"), ("ixg60", "Expected goals"), ("a260", "Second assists"), ("g60", "Goals")]),
    own=("Own end", [("hqa60", "Top chances allowed"), ("sa60", "Shots allowed"), ("dtk60", "Defensive-zone takeaways"), ("dgive60", "Defensive-zone giveaways"), ("ga60", "Goals allowed")]))
ROLES = {"power play": "shooting passing five pp skating puck", "penalty kill": "pk puck five body shooting skating", "both units": "shooting passing five pp pk puck", "even strength": "shooting passing five puck body skating",
         "offense first": "blue five pp own skating body", "two-way": "blue own five unit skating body", "defense first": "own pk five body blue skating", "neither": "blue own five unit skating body"}


def role(T, W, pid):
    """His job. Forwards: which special teams he plays a minute or more a game on. Defensemen: the halves of our offense and defense ratings (W) he is in. Returns the name and six blocks."""
    pp, pk = T.pptoi[pid] >= 1, T.pktoi[pid] >= 1
    if W.G[pid] == "F": k = {(True, False): "power play", (False, True): "penalty kill", (True, True): "both units", (False, False): "even strength"}[bool(pp), bool(pk)]
    else: o, d = (W[c].rank(pct=True)[pid] >= .5 for c in ("offense", "defense")); k = {(True, False): "offense first", (True, True): "two-way", (False, True): "defense first", (False, False): "neither"}[bool(o), bool(d)]
    unit = "pp" if T.pptoi[pid] >= T.pktoi[pid] else "pk"; return k, [BLOCKS[unit if b == "unit" else b] for b in ROLES[k].split()]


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
    s = D.groupby("player_id")[["toi_sec", "goals", "assists", "sog", "ixg", "gne", "hits", "blocks", "ppg", "ev", "pp", "pk", "shifts"]].sum(); s["gp"] = D.groupby("player_id").size(); s = s.loc[pool]; h, p, k = s.toi_sec / 3600, s.pp / 3600, s.pk / 3600
    E = events(); games = set(D.game_id); assert games <= set(E.game_id), "a finished game has no play by play"; E = E[E.game_id.isin(games) & (E.period_type != "SO")]
    n = lambda v: v.value_counts().reindex(s.index).fillna(0); _, sh, _ = CF.league(); q = sh[(sh.season == CF.CUR) & sh.game_id.isin(games)]; goal = E[E.type == "goal"].copy()
    minor = E[(E.type == "penalty") & E.pen_min.isin([2, 4])]; a1 = n(goal.p2); assert (s.assists >= a1).all(), "more first assists than assists"
    z = goal.situation.astype(int).astype(str).str.zfill(4); home = goal.team_id == goal.home_id; own, opp = np.where(home, z.str[2], z.str[1]).astype(int), np.where(home, z.str[1], z.str[2]).astype(int)
    up = (own > opp) & (np.where(home, z.str[3], z.str[0]) == "1")                                                     # a man up with his own goalie in net
    S = B.this_season(); S = S[S.game_id.isin(games)]; S = S.assign(a=(S.period - 1) * 1200 + S.start, b=(S.period - 1) * 1200 + S.end).merge(D[["game_id", "player_id", "team_id"]].rename(columns=dict(team_id="pt")), on=["game_id", "player_id"])[["game_id", "player_id", "pt", "a", "b"]]
    t = lambda d: (d.period - 1) * 1200 + d.sec; Q = q[q.goalie_id.notna() & (q.period <= 4)]; Q = Q.assign(t=t(Q), v=Q.xg)[["game_id", "t", "team_id", "v", "own_sk", "opp_sk", "own_pulled", "p1", "hq", "on"]]; even = (Q.own_sk == 5) & (Q.opp_sk == 5)
    ice = lambda d, own=True: on_ice(d, S, own).reindex(s.index).fillna(0); xf, xa = ice(Q[even]), ice(Q[even], False); px = ice(Q[(Q.own_sk > Q.opp_sk) & ~Q.own_pulled.astype(bool)])
    one = lambda d: d.assign(v=1); at = lambda k, z: n(E[(E.type == k) & (E.zone == z)].p1) / h; ev = s.ev / 3600; e5 = Q[even]; kill = Q[(Q.own_sk > Q.opp_sk) & ~Q.own_pulled.astype(bool)]; short = Q[Q.own_sk < Q.opp_sk]; goal = goal.assign(t=t(goal), v=1); g5 = goal[z == "1551"]
    hit = E[E.type == "hit"]; tg = ice(goal[goal.period <= 4][["game_id", "t", "team_id", "v"]]); lost = E[(E.zone == "D") & (E.type == "giveaway") & (E.situation == 1551) & (E.period <= 4)]; won = E[(E.zone == "O") & (E.type == "takeaway") & (E.situation == 1551) & (E.period <= 4)]
    deep = ice(lost.assign(t=t(lost), v=1)[["game_id", "t", "team_id", "v"]], False) + ice(won.assign(t=t(won), v=1)[["game_id", "t", "team_id", "v"]]); ices = lambda d, own=True: ice(d[["game_id", "t", "team_id", "v"]], own)
    o = pd.DataFrame(dict(g60=s.goals / h, ixg60=s.ixg / h, sog60=s.sog / h, inner60=n(q[q.zone == "Inner slot"].p1) / h, fin=(s.gne - s.ixg) / h, a160=a1 / h, a260=(s.assists - a1) / h, prim60=(s.goals + a1) / h,
                          linexg60=(xf - e5.groupby("p1").v.sum().reindex(s.index).fillna(0)) / ev, ptshare=(100 * (s.goals + s.assists) / tg).where(tg >= 5), xgf60=xf / ev, xga60=xa / ev, xgs=100 * xf / (xf + xa), prim5=(n(g5.p1) + n(g5.p2)) / ev, shift=s.toi_sec / s.shifts,
                          hqa60=ices(one(e5[e5.hq]), False) / ev, sa60=ices(one(e5[e5.on]), False) / ev, ga60=ices(g5, False) / ev, dtk60=at("takeaway", "D"), otk60=at("takeaway", "O"), ntk60=at("takeaway", "N"), give60=n(E[E.type == "giveaway"].p1) / h, dgive60=at("giveaway", "D"),
                          blk60=s.blocks / h, hit60=s.hits / h, hitt60=n(hit.p2) / h, deep60=deep / ev, pd60=n(minor.p2) / h, pt60=n(minor.p1) / h,
                          ppg60=s.ppg / p, ppa160=n(goal[up].p2) / p, ppix60=q[(q.own_sk > q.opp_sk) & ~q.own_pulled.astype(bool)].groupby("p1").xg.sum().reindex(s.index).fillna(0) / p, ppxg60=px / p, pptoi=s.pp / 60 / s.gp,
                          pktoi=s.pk / 60 / s.gp, pkxa60=ices(kill, False) / k, pksa60=ices(one(kill[kill.on]), False) / k, pkxf60=ices(short) / k, pkga60=ices(goal[up], False) / k,
                          g=s.goals, a=s.assists, p=s.goals + s.assists, p60=(s.goals + s.assists) / h, ixg=s.ixg, toi=s.toi_sec / 60 / s.gp))
    o.loc[o.pptoi < 1, list(PP)] = np.nan; o.loc[o.pktoi < 1, list(PK)] = np.nan; return o


def skills(D, pool, pid):
    """{stat: (value, percentile, rank)}. The percentile is the share of the others he beats, 1 to 99."""
    T = table(D, pool); out = {}
    for k in T: v = T[k].dropna(); m = v.get(pid); out[k] = None if m is None else (float(m), min(99, max(1, int(100 * ((v > m) if k in LOW else (v < m)).mean()))), int(((v < m) if k in LOW else (v > m)).sum()) + 1, len(v))
    return out, T
