"""The skill grid on the rating card: this season's stats for every skater in a pool, and where one of them ranks as a percentile.

Rates are per 60 minutes in all situations, except the power play (per 60 minutes on it) and the five-on-five results. Expected goals are FP-xG v1, empty-net shots left out
(card_facts.league). Who was on the ice comes from the official shift reports (ratings.this_season). "Zone" is where the play by play puts the event, from the side of the player's team.
What the NHL doesn't publish isn't here: passes that didn't lead to a goal, and forechecking as such.

BLOCKS and ROLES say what goes on the card. Eric chose the stories on Dec 30 2026: how he shoots, how he sets people up, five-on-five against special teams, his share of the team's special-teams time, how he
pressures the puck. "Goals vs. a goalie" leaves out empty-netters, as expected goals do, so the Shooting block adds up. Goals and first assists are in both "Five-on-five" and "Power play" so the two can be read against each other. "Goals he had a point on" is the share of his team's goals scored with him on the ice.
"Forecheck hits" are hits in the
attacking end: Eric wanted only what the player does himself (Dec 30 2026), and of the candidates it held up best (odd and even games agree at 0.88; a takeaway followed by a shot, 0.06). "Linemates' lift" compares what they shoot next to him
with what they shoot away from him (together). Breakouts and neutral-zone entries were tried from the play by play and left out: a player's odd and even games didn't agree (0.09 and 0.13).
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/players"), str(ROOT / "nhl/worth")]
import card_facts as CF   # noqa: E402

LOW = {"pt60", "xga60", "give60", "dgive60", "ogive60", "hitt60", "hqa60", "sa60", "ga60", "pkxa60", "pkga60"}                                     # fewer is better
PP = {"ppg60", "ppa160", "ppix60"}     # ranked among those with a minute or more of power play a game
PK = {"pkxa60", "pkxf60", "pkga60"}    # the same for the penalty kill
PLAIN = {"mine5"}                                          # neither good nor bad
BLOCKS = dict(
    shooting=("Shooting", [("att60", "Shots taken"), ("qual", "Expected score %"), ("ixg60", "Expected goals"), ("gx60", "Goals vs. a goalie"), ("fin", "Goals above expected")]),
    passing=("Setting up teammates", [("a160", "First assists"), ("a260", "Second assists"), ("linexg60", "Linemates' xG"), ("lift60", "Linemates' lift next to him"), ("ptshare", "Goals he had a point on")]),
    five=("Five-on-five", [("g5", "Goals"), ("a5", "First assists"), ("mine5", "Scoring at 5-on-5"), ("xgs", "xG share"), ("evtoi", "Ice time a game")]),
    five_d=("Five-on-five", [("xgs", "xG share"), ("xgf60", "xG for"), ("xga60", "xG against"), ("mine5", "Scoring at 5-on-5"), ("evtoi", "Ice time a game")]),
    pp=("Power play", [("ppg60", "Goals"), ("ppa160", "First assists"), ("ppix60", "Player's expected goals"), ("pptoi", "Ice time a game"), ("ppshare", "Ice time, % of team's")]),
    pk=("Penalty kill", [("pktoi", "Ice time a game"), ("pkshare", "Ice time, % of team's"), ("pkxa60", "Expected goals allowed"), ("pkga60", "Goals allowed"), ("pkxf60", "Expected goals created")]),
    skating=("Skating and shot speed", [("speed", "Top speed, mph"), ("bursts", "Bursts over 20 mph"), ("miles60", "Miles skated (just ES)"), ("oz", "Offensive-zone time"), ("shot", "Average shot, mph")]),
    puck=("Puck pressure", [("otk60", "Offensive-zone takeaways"), ("dtk60", "Defensive-zone takeaways"), ("ogive60", "Offensive-zone giveaways"), ("dgive60", "Defensive-zone giveaways"), ("fhit60", "Forecheck hits")]),
    body=("Body and discipline", [("pd60", "Penalties drawn"), ("pt60", "Penalties taken"), ("blk60", "Blocked shots"), ("hit60", "Hits"), ("hitt60", "Hits taken")]),
    blue=("Blue-line offense", [("att60", "Shots taken"), ("ixg60", "Expected goals"), ("gx60", "Goals vs. a goalie"), ("a160", "First assists"), ("lift60", "Linemates' lift next to him")]),
    own=("Own end", [("hqa60", "Top chances allowed"), ("sa60", "Shots allowed"), ("dtk60", "Defensive-zone takeaways"), ("dgive60", "Defensive-zone giveaways"), ("ga60", "Goals allowed")]))
ROLES = {"power play": "shooting passing five pp skating puck", "penalty kill": "pk puck five body shooting skating", "both units": "shooting passing five pp pk puck", "even strength": "shooting passing five puck body skating",
         "offense first": "blue five_d pp own skating body", "two-way": "blue own five_d unit skating body", "defense first": "own pk five_d body blue skating", "neither": "blue own five_d unit skating body"}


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


def together(D, S, Q):
    """What teammates do with him and without him, from who was on the ice each second. Returns, per skater: his linemates' five-on-five expected goals per 60 above what they produce away from him, his team's share
    of expected goals with him minus without him, and his share of the team's power-play and penalty-kill time. A linemate's rate away from him is pulled toward the average for his position by as much as
    the split between odd and even games says it should be."""
    ids = np.array(sorted(D.player_id[D.G != "G"].unique())); at = {p: i for i, p in enumerate(ids)}; n = len(ids); G = D.drop_duplicates("player_id").set_index("player_id").G.reindex(ids).values
    W, X = np.zeros((2, n, n)), np.zeros((2, n, n)); onf, ona, tf, ta, pp, tpp, pk, tpk = np.zeros((8, n)); S = S[S.player_id.isin(at)]; shifts, shots = dict(tuple(S.groupby("game_id"))), dict(tuple(Q[(Q.own_sk == 5) & (Q.opp_sk == 5)].groupby("game_id")))
    for g, (game, s) in enumerate(sorted(shifts.items())):
        end = int(s.b.max()) + 1; on = {}
        for team, x in s.groupby("pt"):
            who = x.player_id.unique(); row = {p: i for i, p in enumerate(who)}; m = np.zeros((len(who), end + 1), bool)
            for p, a, b in zip(x.player_id, x.a.astype(int), x.b.astype(int)): m[row[p], a + 1:b + 1] = True
            on[team] = (np.array([at[p] for p in who]), m, m.sum(0))
        (_, _, c1), (_, _, c2) = on.values(); five = (c1 == 5) & (c2 == 5)
        for team, (I, m, c) in on.items():
            o = c1 + c2 - c; f = (m & five).astype(np.float32); W[g % 2][np.ix_(I, I)] += f @ f.T; up, down = (c > o) & (o >= 3) & (c <= 5), (o > c) & (c >= 3) & (o <= 5); pp[I] += (m & up).sum(1); tpp[I] += up.sum(); pk[I] += (m & down).sum(1); tpk[I] += down.sum()
            for q in shots[game].itertuples() if game in shots else ():
                i = I[m[:, min(int(q.t), end)]]
                if q.team_id == team:
                    tf[I] += q.v; onf[i] += q.v
                    if q.p1 in at: X[g % 2][at[q.p1], i] += q.v
                else: ta[I] += q.v; ona[i] += q.v
    d = np.diagonal; prior, K = np.zeros(n), np.zeros(n)
    for k in "FD":
        j = np.where(G == k)[0]; T, R = d(W, 0, 1, 2)[:, j], d(X, 0, 1, 2)[:, j]; ok = T.min(0) >= 6000; c = np.corrcoef(R[0][ok] / T[0][ok], R[1][ok] / T[1][ok])[0, 1]; prior[j], K[j] = R.sum() / T.sum(), T[:, ok].mean() * (1 - c) / c
    W, X = W.sum(0), X.sum(0); t, x = np.diag(W).copy(), np.diag(X).copy(); W0, X0 = W * (1 - np.eye(n)), X * (1 - np.eye(n)); rate = (x[:, None] - X0 + (K * prior)[:, None]) / (t[:, None] - W0 + K[:, None])
    with np.errstate(all="ignore"): return pd.DataFrame(dict(lift60=3600 * (X0 - rate * W0).sum(0) / t, rel=100 * (onf / (onf + ona) - (tf - onf) / (tf - onf + ta - ona)), ppshare=100 * pp / tpp, pkshare=100 * pk / tpk), index=ids)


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
    ice = lambda d, own=True: on_ice(d, S, own).reindex(s.index).fillna(0); xf, xa = ice(Q[even]), ice(Q[even], False)
    one = lambda d: d.assign(v=1); at = lambda k, z: n(E[(E.type == k) & (E.zone == z)].p1) / h; ev = s.ev / 3600; e5 = Q[even]; kill = Q[(Q.own_sk > Q.opp_sk) & ~Q.own_pulled.astype(bool)]; short = Q[Q.own_sk < Q.opp_sk]; goal = goal.assign(t=t(goal), v=1); g5 = goal[z == "1551"]
    hit = E[E.type == "hit"]; tg = ice(goal[goal.period <= 4][["game_id", "t", "team_id", "v"]]); lost = E[(E.zone == "D") & (E.type == "giveaway") & (E.situation == 1551) & (E.period <= 4)]; won = E[(E.zone == "O") & (E.type == "takeaway") & (E.situation == 1551) & (E.period <= 4)]
    deep = ice(lost.assign(t=t(lost), v=1)[["game_id", "t", "team_id", "v"]], False) + ice(won.assign(t=t(won), v=1)[["game_id", "t", "team_id", "v"]]); ices = lambda d, own=True: ice(d[["game_id", "t", "team_id", "v"]], own)
    w = together(D, S, Q).reindex(s.index); shots = n(q.p1); a5 = n(g5.p2); mine = n(g5.p1) + a5
    o = pd.DataFrame(dict(att60=shots / h, qual=(100 * s.ixg / shots).where(shots >= 15), lift60=w.lift60, rel=w.rel, ppshare=w.ppshare, pkshare=w.pkshare, g5=n(g5.p1) / ev, a5=a5 / ev, mine5=(100 * mine / (s.goals + a1)).where(s.goals + a1 > 0), g60=s.goals / h, gx60=s.gne / h, ixg60=s.ixg / h, fin=(s.gne - s.ixg) / h, a160=a1 / h, a260=(s.assists - a1) / h,
                          linexg60=(xf - e5.groupby("p1").v.sum().reindex(s.index).fillna(0)) / ev, ptshare=(100 * (s.goals + s.assists) / tg).where(tg >= 5), xgf60=xf / ev, xga60=xa / ev, xgs=100 * xf / (xf + xa),
                          hqa60=ices(one(e5[e5.hq]), False) / ev, sa60=ices(one(e5[e5.on]), False) / ev, ga60=ices(g5, False) / ev, dtk60=at("takeaway", "D"), otk60=at("takeaway", "O"), give60=n(E[E.type == "giveaway"].p1) / h, dgive60=at("giveaway", "D"), ogive60=at("giveaway", "O"), fhit60=at("hit", "O"), evtoi=s.ev / 60 / s.gp,
                          blk60=s.blocks / h, hit60=s.hits / h, hitt60=n(hit.p2) / h, deep60=deep / ev, pd60=n(minor.p2) / h, pt60=n(minor.p1) / h,
                          ppg60=s.ppg / p, ppa160=n(goal[up].p2) / p, ppix60=q[(q.own_sk > q.opp_sk) & ~q.own_pulled.astype(bool)].groupby("p1").xg.sum().reindex(s.index).fillna(0) / p, pptoi=s.pp / 60 / s.gp,
                          pktoi=s.pk / 60 / s.gp, pkxa60=ices(kill, False) / k, pkxf60=ices(short) / k, pkga60=ices(goal[up], False) / k,
                          g=s.goals, a=s.assists, p=s.goals + s.assists, p60=(s.goals + s.assists) / h, ixg=s.ixg, toi=s.toi_sec / 60 / s.gp))
    o.loc[o.pptoi < 1, list(PP)] = np.nan; o.loc[o.pktoi < 1, list(PK)] = np.nan; return o


def skills(D, pool, pid):
    """{stat: (value, percentile, rank)}. The percentile is the share of the others he beats, 1 to 99."""
    T = table(D, pool); out = {}
    for k in T: v = T[k].dropna(); m = v.get(pid); out[k] = None if m is None else (float(m), min(99, max(1, int(100 * ((v > m) if k in LOW else (v < m)).mean()))), int(((v < m) if k in LOW else (v > m)).sum()) + 1, len(v))
    return out, T
