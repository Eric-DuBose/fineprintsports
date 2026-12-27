"""Builds the player worth model's data files. worth.py reads them; nothing here is needed to look a player up.

python3 nhl/worth/worth.py --build                  refresh this season from the committed shift reports
python3 nhl/worth/backtest.py --learn DIR             relearn every weight from six seasons of shifts (DIR/shifts_<season>.csv.gz; kept out of the repo)

One idea runs through the file: a skater is rated from what happened to expected goals while he was on the ice, given who else was on
the ice (ridge regression). The ridge pulls each player toward what his box score and ice time say he should be, and the weights of that
box-score line, the strength of the pull and the memory are all picked by how well they predict the NEXT period.
Paper: docs/whitepapers/nhl-player-worth.md. Data: NHL.
"""
import functools, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
from multiprocessing import Pool
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.linalg import cho_factor, cho_solve

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/players"), str(ROOT / "nhl/game")]
import card_facts as CF, xg   # noqa: E402

DATA = pathlib.Path(__file__).parent / "data"
SEASONS = [20212022, 20222023, 20232024, 20242025, 20252026, 20262027]; CUR = SEASONS[-1]
# (rated on the play before, tested on the games from, through). The first pair splits 2021-22, so that 2022-23 can be tested too.
PAIRS = [("2022-01-01", "2022-01", "2022-06"), ("2022-09-01", "2022-09", "2023-06"), ("2023-09-01", "2023-09", "2024-06"),
         ("2024-09-01", "2024-09", "2025-06"), ("2025-09-01", "2025-09", "2026-06"), ("2026-09-01", "2026-09", "2026-12")]
REF = "2026-09-01"                         # the committed past is stored as it stood on this day
NC = 15                                    # columns that are not players: 6 seasons, home, trailing/leading by 1 or 2+, zone the shift began in, 5-on-3, 4-on-3
BOX = .5                                   # box-score counts lose half their weight a year; .3 and .7 predicted no better
OFF = ["ix5", "g5", "a1", "assists", "giv", "evt", "ppt", "pkt", "unk", "age", "age2"]
DEF = ["evt", "pkt", "ppt", "blocks", "tak", "giv", "hits", "ix5", "unk", "age", "age2"]
OVER = {"a1": "toi_sec", "assists": "toi_sec", "pt": "toi_sec", "pd": "toi_sec", "ixp": "pp"}   # what a count is divided by; 5v5 time unless named
CNT = ["ev", "pp", "pk", "ix5", "g5", "a1", "assists", "goals", "ixg", "gne", "hits", "blocks", "tak", "giv", "pt", "pd", "ixp", "toi_sec"]
ROLE, NEW = (5, .8), 20                    # a short record leans on 5 games in 80% of an average role; "how little we have seen of him" halves at 20 games. Neither matters to the score (paper)
XG60 = 2.9                                 # expected goals a goalie faces a game, the league average since 2021-22
day = lambda m: pd.Timestamp(m + "-01")
span = lambda i: (day(PAIRS[i][1]), day(PAIRS[i][2]) + pd.offsets.MonthEnd(1) + pd.Timedelta(days=1))


# ---------- 1. who was on the ice, and what happened ----------

def this_season():
    """This season's shifts from the official time-on-ice reports: the holiday pull and the shadow test's daily pull, each game once."""
    return pd.concat([pd.read_csv(f) for f in [ROOT / f"nhl/holiday/data/shifts_{CUR}.csv.gz", *sorted((ROOT / "nhl/shadow/data/shifts").glob("*.csv.gz"))]]).drop_duplicates(["game_id", "player_id", "period", "start"])


def stints(f, sh, L, ev):
    """Every stretch of play with the same players on the ice: length, skaters, score, zone it began in, expected goals and goals for each side.

    An event at second t belongs to the stretch that ends at t. Empty-net shots carry no expected goals."""
    S = f if isinstance(f, pd.DataFrame) else pd.read_csv(f); S = S[(S.period <= 4) & (S.end > S.start)].drop_duplicates(["game_id", "player_id", "period", "start"])
    E = ev[ev.type.isin(["faceoff", "goal"]) & (ev.period_type != "SO") & (ev.period <= 4)]
    SG, LG, EG, HG = ({g: d for g, d in x.groupby("game_id")} for x in (S, L, E, sh[sh.period <= 4]))
    out = []
    for g in sorted(set(SG) & set(LG) & set(EG)):
        l = LG[g].set_index("player_id"); d = SG[g]; d = d[d.player_id.isin(l.index)]; h = l.home_id.iloc[0]
        ids = np.array(sorted(d.player_id.unique())); a, b = (((d.period - 1) * 1200 + d[c].clip(0, 1200)).values for c in ("start", "end"))
        T = int(b.max()); M = np.zeros((len(ids), T + 1), np.int16); ix = np.searchsorted(ids, d.player_id.values)
        np.add.at(M, (ix, a), 1); np.add.at(M, (ix, b), -1); on = M.cumsum(1)[:, :T] > 0
        e = EG[g]; et = ((e.period - 1) * 1200 + e.sec).values; goal = e.type.values == "goal"; eh = e.team_id.values == h
        cut = np.zeros(T, bool); cut[::1200] = True; cut[1:] |= (on[:, 1:] != on[:, :-1]).any(0); cut[et[et < T]] = True
        st = np.where(cut)[0]; n = len(st); seg = cut.cumsum() - 1; ons = on[:, st]; X = np.zeros((n, 4), np.float32); q = HG.get(g)
        if q is not None:
            j = seg[np.clip(((q.period - 1) * 1200 + q.sec).values - 1, 0, T - 1)]; away = (q.team_id != h).values * 1
            np.add.at(X, (j, away), q.xg.values * ~q.empty_net.values.astype(bool)); np.add.at(X, (j, 2 + away), q.goal.values)
        sd = ((et[goal][None] <= st[:, None]) * np.where(eh[goal], 1, -1)).sum(1); zone = np.zeros(n, int); face = ~goal & (et < T)
        zone[seg[et[face]]] = e.zone.map({"O": 1, "D": -1}).fillna(0).values[face] * np.where(eh[face], 1, -1)
        home, net = l.team_id.reindex(ids).values == h, l.pos.reindex(ids).values == "G"
        P = np.zeros((n, 12), np.int32); C = np.zeros((n, 4), np.int8)
        for i in range(n):
            o = ons[:, i]; hp, ap = ids[o & home & ~net], ids[o & ~home & ~net]; C[i] = len(hp), len(ap), (o & home & net).sum(), (o & ~home & net).sum()
            if max(len(hp), len(ap)) <= 6: P[i, :len(hp)] = hp; P[i, 6:6 + len(ap)] = ap
        ok = (C[:, 2:] == 1).all(1) & (C[:, :2].max(1) <= 6)               # both goalies in net
        out.append([np.full(n, g)[ok], np.diff(np.r_[st, T])[ok], P[ok], C[ok, :2], X[ok], np.clip(sd, -2, 2)[ok], zone[ok]])
    return [np.concatenate(c) for c in zip(*out)]


def minutes(Z):
    """Seconds each skater played at 5v5, on the power play and on the penalty kill in each game."""
    g, dur, P, C, *_ = Z; out = []
    for s in (0, 1):
        me, op = C[:, s], C[:, 1 - s]; k = np.select([(me == 5) & (op == 5), (me > op) & (op >= 3), (me < op) & (me >= 3)], [0, 1, 2], 3)
        p = P[:, 6 * s:6 * s + 6]; m = (p > 0) & (k < 3)[:, None]; r = np.repeat(np.arange(len(g)), 6).reshape(-1, 6)[m]
        out.append(pd.DataFrame(dict(game_id=g[r], player_id=p[m], k=k[r], d=dur[r])))
    t = pd.concat(out).groupby(["game_id", "player_id", "k"]).d.sum().unstack(fill_value=0).reindex(columns=range(3), fill_value=0); t.columns = ["ev", "pp", "pk"]; return t


def equations(Z, season, ids, when):
    """The regression's sums, month by month: {"ev" or "st": {month: (X'WX, X'W xG, X'W goals)}}. Two rows a stretch at 5v5, one per attacking team."""
    g, dur, P, C, X, sd, zone = Z; n = len(ids); mon = when.reindex(g).values.astype("datetime64[M]").astype(str); out = {"ev": {}, "st": {}}
    for kind in out:
        for m in np.unique(mon):
            A = bx = bg = 0
            for s in (0, 1):
                me, op = C[:, s], C[:, 1 - s]; i = np.where((mon == m) & ((me == 5) & (op == 5) if kind == "ev" else (me > op) & (op >= 3)))[0]; sign = 1 - 2 * s
                ctl = np.zeros((len(i), NC)); ctl[:, SEASONS.index(season)] = 1; ctl[:, 6] = s == 0
                for j, v in enumerate((-2, -1, 1, 2)): ctl[:, 7 + j] = sd[i] * sign == v
                ctl[:, 11], ctl[:, 12], ctl[:, 13], ctl[:, 14] = zone[i] * sign == 1, zone[i] * sign == -1, (me[i] == 5) & (op[i] == 3), (me[i] == 4) & (op[i] == 3)
                def who(side):
                    p = P[i, 6 * side:6 * side + 6]; k = p > 0
                    return sp.csr_matrix((np.ones(k.sum()), (np.where(k)[0], np.searchsorted(ids, p[k]))), shape=(len(i), n))
                R = sp.hstack([who(s), who(1 - s), sp.csr_matrix(ctl)]).tocsr(); w = dur[i].astype(float)
                A = A + R.T @ R.multiply(w[:, None]).tocsr(); bx = bx + R.T @ (3600. * X[i, s]); bg = bg + R.T @ (3600. * X[i, 2 + s])
            out[kind][m] = (sp.csr_matrix(A), bx, bg)
    return out


# ---------- 2. everything the ratings read ----------

class Data: pass                           # D player-games, N regression sums by month, ids skaters, G their position, gids goalies, born, league schedule
C = Data()


def births(ids):
    """Birth dates. 746 players who left the league before this season have none on file; they get the typical one of players with nearby NHL
    ids, which are handed out in draft order (within a year for 82% of the players we can check). Leaving them blank would tell the model who was about to retire."""
    b = pd.read_csv(CF.PD / "bios.csv", parse_dates=["birth_date"]).set_index("player_id").birth_date.dropna().sort_index()
    y = pd.Series((b - pd.Timestamp("1970-01-01")).dt.days.values, b.index); med = y.rolling(15, center=True, min_periods=3).median(); ids = np.asarray(ids)
    out = np.where(ids < b.index[0], med.iloc[0] - (b.index[0] - ids) * 8 / 5600 * 365.25, np.interp(ids, b.index.values, med.values))   # older than the file: 8 years per 5,600 ids
    out = pd.Series(out, ids); k = out.index.isin(y.index); out[k] = y.reindex(out.index[k]).values
    return pd.Timestamp("1970-01-01") + pd.to_timedelta(out.round(), unit="D")


def load(shifts=None):
    """Fill C. shifts: {season: file} to count from scratch; None reads the committed past and counts this season only."""
    L, sh, _ = CF.league(); L = L.drop(columns=["ev", "xgf", "xga5"], errors="ignore"); ev = xg.load();   # the card's on-ice columns share a name with ours
    files = shifts or {CUR: this_season()}; of = lambda d, s: d[d.season == s]
    with Pool(4) as p: Z = dict(zip(files, p.starmap(stints, [(f, of(sh, s), of(L, s), of(ev, s)) for s, f in files.items()], chunksize=1)))
    mins = pd.concat([minutes(z) for z in Z.values()])
    if not shifts: b = np.load(DATA / "past.npz"); mins = pd.concat([pd.DataFrame({k: b[k] for k in ("ev", "pp", "pk")}, pd.MultiIndex.from_arrays([b["game_id"], b["player_id"]], names=["game_id", "player_id"])), mins])
    key = lambda d, who, name: d.groupby(["game_id", who]).agg(**name).rename_axis(["game_id", "player_id"])
    p = ev[(ev.type == "penalty") & ev.pen_min.isin([2, 4]) & (ev.period_type != "SO") & ~ev.pen_desc.fillna("").str.contains("misconduct|bench|too-many|unsuccessful-challenge")].assign(u=lambda x: x.pen_min / 2)
    five = sh[(sh.own_sk == 5) & (sh.opp_sk == 5) & ~sh.own_pulled.astype(bool)]; a = ev[(ev.type == "goal") & (ev.period_type != "SO")]
    D = L.set_index(["game_id", "player_id"]).join(mins)
    for t in (key(p, "p1", dict(pt=("u", "sum"))), key(p, "p2", dict(pd=("u", "sum"))), key(five, "p1", dict(ix5=("xg", "sum"), g5=("goal", "sum"))), key(sh[sh.own_sk > sh.opp_sk], "p1", dict(ixp=("xg", "sum"))),
              key(a, "p2", dict(a1=("type", "size"))), *(key(ev[ev.type == t], "p1", {c: ("type", "size")}) for t, c in (("takeaway", "tak"), ("giveaway", "giv")))): D = D.join(t)
    D["seen"] = D.ev.notna(); D[CNT] = D[CNT].fillna(0); D = D.reset_index(); D["day"] = pd.to_datetime(D.date)
    D["G"] = np.where(D.pos == "G", "G", np.where(D.pos == "D", "D", "F")); D["fin"] = D.gne - D.ixg
    C.D, C.sk, C.gk = D, D[D.G != "G"], D[D.G == "G"]; C.ids = np.array(sorted(C.sk.player_id.unique())); C.gids = np.array(sorted(C.gk.player_id.unique()))
    C.G = C.sk.groupby("player_id").G.agg(lambda x: x.mode()[0]).reindex(C.ids).values; C.born = births(np.array(sorted(D.player_id.unique()))); n = len(C.ids)
    C.rounds = {k: d.drop_duplicates(["game_id", "team_id"]).groupby("day").size() / 32 for k, d in (("gp", C.sk[C.sk.seen]), ("starter", C.gk))}   # one round = every team plays once
    when = D.drop_duplicates("game_id").set_index("game_id").day
    with Pool(4) as p: eq = p.starmap(equations, [(z, s, C.ids, when) for s, z in Z.items()])
    C.N = {k: {m: v for e in eq for m, v in e[k].items()} for k in ("ev", "st")}; C.base = None
    if not shifts:                                                         # the past, stored for the ids of the day: place it in today's columns
        old = np.searchsorted(C.ids, b["ids"]); m = len(old); at = np.r_[old, n + old, 2 * n + np.arange(NC)]; C.base = {}
        for k in ("ev", "st"):
            r, c, v = (b[f"{k}_{x}"] for x in ("row", "col", "val")); r = np.cumsum(r.astype(np.int64)); A = sp.csr_matrix((v.astype(float), (at[r], at[c])), (2 * n + NC,) * 2)
            if k == "ev": O = sp.triu(A[:n, :n]); A = A + sp.block_array([[None, None, sp.csr_matrix((n, NC))], [sp.csr_matrix((n, n)), O, None], [None, None, sp.csr_matrix((NC, NC))]]).tocsr()   # the defense block repeats the offense block
            A = A + sp.triu(A, 1).T; y = np.zeros(2 * n + NC); y[at] = b[k + "_b"]; C.base[k] = (float(b[k + "_phi"]), A, y)
    C.facts = {s: ice_facts(s, z) for s, z in Z.items()}; clear(); return C


def clear():
    for f in (past, sums, gsums, target, rapm_grid, shrink_loss, fin_loss): f.cache_clear()


def total(kind, months, weight=lambda m: 1.):
    A = bx = bg = 0
    for m in months: a, x, g = C.N[kind][m]; w = weight(m); A, bx, bg = A + a * w, bx + x * w, bg + g * w
    return A, bx, bg


@functools.lru_cache(None)
def past(kind, on, phi):
    """The sums of every game before a day, a game's weight falling by phi a year."""
    t = pd.Timestamp(on); A, bx, _ = total(kind, [m for m in C.N[kind] if day(m) < t], lambda m: phi ** (((t - day(m)).days - 15) / 365.25))
    if C.base:
        p, A0, b0 = C.base[kind]; assert abs(p - phi) < 1e-9, "the stored past was summed with another memory: relearn"
        w = phi ** ((t - pd.Timestamp(REF)).days / 365.25); A, bx = A + A0 * w, bx + b0 * w
    return sp.csr_matrix(A), bx


@functools.lru_cache(None)
def target(kind, i): return total(kind, [m for m in C.N[kind] if PAIRS[i][1] <= m <= PAIRS[i][2]])


def after(d, i): a, b = span(i); return d[(d.day >= a) & (d.day < b)]


def faded(d, cols, on, phi, ids):
    d = d[d.day < on]; w = (phi ** ((pd.Timestamp(on) - d.day).dt.days / 365.25)).values
    s = d[cols].mul(w, axis=0).assign(gp=w).groupby(d.player_id.values).sum().reindex(ids).fillna(0); c = "starter" if "starter" in cols else "gp"; q = C.rounds[c]; q = q[q.index < on]
    s["share"] = s[c] / (q * phi ** ((pd.Timestamp(on) - q.index).days / 365.25)).sum(); s["share"] = s.share.clip(0, 1.05)
    s["age"] = ((pd.Timestamp(on) - C.born.reindex(ids)).dt.days / 365.25).values; return s


@functools.lru_cache(None)
def sums(on, phi): return faded(C.sk[C.sk.seen], CNT, on, phi, C.ids)


@functools.lru_cache(None)
def gsums(on, phi): return faded(C.gk, ["gsae", "xga", "starter"], on, phi, C.gids)


# ---------- 3. ratings from play before a day, given learned weights Q ----------

def rate(on, c, K, phi=BOX):
    """Per hour, pulled toward the position's average as if he had played K average minutes more."""
    s = sums(on, phi); e = OVER.get(c, "ev"); v = np.zeros(len(C.ids))
    for g in "FD": m = C.G == g; mu = s[c][m].sum() / s[e][m].sum(); v[m] = 3600 * (s[c].values[m] + K[g][c] * 60 * mu) / (s[e].values[m] + K[g][c] * 60)
    return v


def features(on, Q):
    """The box-score line: rates, ice time, how little we have seen of him, and age. In standard deviations from the average minute at his position."""
    s = sums(on, BOX); F = pd.DataFrame({c: rate(on, c, Q["K"]) for c in dict.fromkeys(OFF + DEF) if c not in ("evt", "ppt", "pkt", "unk", "age", "age2")})
    for c, e in (("evt", "ev"), ("ppt", "pp"), ("pkt", "pk")):
        mu = np.select([C.G == g for g in "FD"], [s[e][C.G == g].sum() / s.gp[C.G == g].sum() for g in "FD"]); F[c] = (s[e].values + ROLE[0] * ROLE[1] * mu) / (s.gp.values + ROLE[0]) / 60
    F["unk"] = NEW / (NEW + s.gp.values); F["age"] = (s.age.values - 27) / 5; F["age2"] = F.age ** 2; w = s.ev.values; Z = F.copy()
    for g in "FD": m = C.G == g; mu = np.average(F[m], weights=w[m], axis=0); Z.loc[m] = (F[m] - mu) / np.average((F[m] - mu) ** 2, weights=w[m], axis=0) ** .5
    return Z.clip(-6, 6)


def columns(on, Q):
    """The box-score line as regression columns: one per feature, position and side of the puck."""
    Z = features(on, Q); o = np.zeros(len(C.ids)); return np.array([np.r_[Z[f] * (C.G == g), o] if side else np.r_[o, Z[f] * (C.G == g)] for g in "FD" for side, fs in ((1, OFF), (0, DEF)) for f in fs]).T


def ridge(kind, on, set_, prior, cov=False):
    """Each skater's effect on expected goals for and against per hour, given everyone else on the ice, pulled toward the prior."""
    phi, lo, ld, _ = set_; n = len(C.ids); A, b = past(kind, on, phi); j = np.r_[np.where(A.diagonal()[:2 * n] > 0)[0], 2 * n + np.arange(NC)]
    pen = np.r_[np.full(n, lo), np.full(n, ld), np.ones(NC)][j]; M = A[j][:, j].toarray(); M[np.diag_indices(len(j))] += pen; f = cho_factor(M, check_finite=False)
    x = prior.copy(); x[j[:-NC]] = cho_solve(f, b[j] + pen * np.r_[prior, np.zeros(NC)][j])[:-NC]
    if not cov: return x
    V = cho_solve(f, np.eye(len(j))); at = np.full(2 * n, -1); at[j[:-NC]] = np.arange(len(j) - NC); d = np.r_[np.full(n, 1 / lo), np.full(n, 1 / ld)]; d[at >= 0] = np.diag(V)[at[at >= 0]]
    both = (at[:n] >= 0) & (at[n:] >= 0); c = np.zeros(n); c[both] = V[at[:n][both], at[n:][both]]; return x, d[:n], d[n:], c


def finish(on, Q):
    """Goals above expected per expected goal, pulled toward zero."""
    f = np.zeros(len(C.ids))
    for g in "FD": phi, K = Q["fin"][g]; s = sums(on, phi); f = np.where(C.G == g, (s.gne - s.ixg) / (s.ixg + K), f)
    return f


def touch(kind, on, Q):
    """Columns for goals beyond expected goals while he is on the ice: his own finishing, and his passing (assist rate), forwards and defensemen apart."""
    f = finish(on, Q) * rate(on, "ix5" if kind == "ev" else "ixp", Q["K"]); f = f - np.average(f, weights=sums(on, BOX).ev + 1); a = features(on, Q).assists.values
    return np.array([np.r_[x, 0 * x] for x in (f, a * (C.G == "F"), a * (C.G == "D"))]).T


def usage(on, Q): return features(on, Q)[["evt", "ppt", "pkt", "unk", "age", "age2", "ix5", "assists"]].assign(share=sums(on, .5).share.values, last=sums(on, .05).share.values)


def rates(on, Q, cov=False):
    """Each skater before a day: goals an hour above the average player at his position, part by part, and the role we expect."""
    n = len(C.ids); o = pd.DataFrame(index=pd.Index(C.ids, name="player_id")); o["G"] = C.G; X = np.c_[np.ones(n), usage(on, Q)]
    P = np.where((C.G == "F")[:, None], X @ np.array(Q["role"]["F"]), X @ np.array(Q["role"]["D"]))
    o["ev"], o["pp"], o["pk"], o["toi"], o["share"] = np.clip(P, [.03, 0, 0, .08, .02], [.4, .12, .1, .5, .98]).T     # hours a game, share of games
    for kind, a, b, c in (("ev", "off", "dfn", "touch"), ("st", "ppo", "pkd", "ptouch")):
        r = ridge(kind, on, Q["set"][kind], columns(on, Q) @ np.array(Q["box"][kind]), cov); x = r[0] if cov else r
        o[a], o[b], o[c] = x[:n], -x[n:], touch(kind, on, Q)[:n] @ np.array(Q["touch"][kind])
        if cov: s2 = Q["noise"][kind]; o[f"v_{a}"], o[f"v_{b}"], o[f"c_{kind}"] = s2 * r[1], s2 * r[2], -s2 * r[3]
    o["pen"] = rate(on, "pd", Q["K"]) - rate(on, "pt", Q["K"]); s = sums(on, BOX); o["seen"] = s.gp.values; o["ix"] = rate(on, "ix5", Q["K"])
    for c, h in (("off", "ev"), ("dfn", "ev"), ("touch", "ev"), ("ppo", "pp"), ("ptouch", "pp"), ("pkd", "pk"), ("pen", "toi")):
        for g in "FD": k = C.G == g; o.loc[k, c] -= np.average(o[c][k], weights=s.ev[k].values * o[h][k])                # zero is the average minute at his position
    return o


def goalies(on, Q):
    """Goals saved above expected per expected goal faced: his own record pulled toward zero, plus what his share of the starts says."""
    phi, K, a, b = Q["goalie"]; s = gsums(on, phi); h = gsums(on, .5); v = s.gsae / (s.xga + K) + a + b * (s.share - .4); o = pd.DataFrame(dict(gk=v - np.average(v, weights=h.xga + 1e-9)))
    o["share"] = np.clip(np.c_[np.ones(len(o)), h.share, gsums(on, .05).share, (h.age - 28) / 5] @ np.array(Q["starts"]), .03, .75); o["seen"] = h.gp; o["v_gk"] = 1 / (s.xga + K); return o


# ---------- 4. learning Q from the pairs before `upto` (0 to 6). Nothing later is read. ----------

KS = [25, 50, 100, 200, 400, 800, 1600, 3200, 6400, 12800, 25600]          # minutes of average play mixed in
GRID = {"ev": [(p, a, b, g) for p in (.4, .55, .7, .85) for a in (6e4, 1.2e5, 2e5, 3e5) for b in (4e4, 7e4, 1.2e5) for g in (3e6, 1e7, 3e7)],
        "st": [(p, a, b, g) for p in (.4, .55, .7, .85) for a in (2e4, 4e4, 8e4) for b in (2e4, 4e4, 8e4) for g in (1e6, 3e6, 1e7)]}   # memory a year; pull on offense, defense, box-score line
seen = lambda upto: range(max(upto, 1))
best = lambda grid, loss: min(grid, key=loss)


@functools.lru_cache(None)
def shrink_loss(c, g, i):
    s = sums(PAIRS[i][0], BOX); y = after(C.sk[C.sk.seen], i).groupby("player_id")[CNT].sum().reindex(C.ids).fillna(0); e = OVER.get(c, "ev"); m = C.G == g; a, b, u, v = (x[k].values[m] for x, k in ((s, c), (s, e), (y, c), (y, e)))
    k = v > 0; r = u[k] / v[k] - u.sum() / v.sum(); mu = a.sum() / b.sum(); return {K: (v[k] * (r - ((a + K * 60 * mu) / (b + K * 60) - mu)[k]) ** 2).sum() / (v[k] * r ** 2).sum() for K in KS}


FIN = [(p, K) for p in (.5, .7, .85, 1.) for K in (10, 20, 40, 80, 160, 320)]
GOA = [(p, K) for p in (.5, .7, .85, 1.) for K in (50, 100, 200, 400, 800, 1600)]


@functools.lru_cache(None)
def fin_loss(g, i):
    y = after(C.sk[C.sk.G == g], i).groupby("player_id")[["fin", "ixg"]].sum().reindex(C.ids).fillna(0); k = (y.ixg > 0).values; o = {}
    for p, K in FIN: s = sums(PAIRS[i][0], p); o[p, K] = (y.ixg * (y.fin / y.ixg.clip(lower=1e-9) - ((s.gne - s.ixg) / (s.ixg + K))) ** 2)[k].sum()
    return o


def regress(V, kind, i, goals=False):
    """(M, r) of a regression of pair i's results on the columns V, with the season, home, score and zone columns free."""
    A, bx, bg = target(kind, i); n = len(C.ids); K = V.shape[1]; W = np.zeros((2 * n + NC, K + NC)); W[:2 * n, :K] = V; W[2 * n:, K:] = np.eye(NC); return W.T @ (A @ W), W.T @ ((bg - bx) if goals else bx)


def solve(parts, pen, K): M, r = (sum(x) for x in zip(*parts)); return np.linalg.solve(M + np.diag(np.r_[np.full(K, pen), np.full(NC, 1e-3)]), r)[:K]


def gain(kind, i, beta, goals=False):
    """How much squared error the ratings remove from pair i's 5v5 or special-teams results, at face value (slope 1). In goals squared an hour, times hours. And the slope that would fit best."""
    M, r = regress(beta[:, None], kind, i, goals); c = np.linalg.solve(M[1:, 1:] + 1e-3 * np.eye(NC), np.c_[M[1:, :1], r[1:, None]]); bt, aa = r[0] - M[0, 1:] @ c[:, 1], M[0, 0] - M[0, 1:] @ c[:, 0]
    return (2 * bt - aa) / 3600, bt / aa, aa


@functools.lru_cache(None)
def rapm_grid(kind, i):
    """Every setting scored on pair i. The box-score weights inside are learned from the pairs before it."""
    Q = dict(K=shrinks(i)); on = PAIRS[i][0]; V = columns(on, Q); parts = [regress(columns(PAIRS[j][0], Q), kind, j) for j in seen(i)]; pr = {g: V @ solve(parts, g, V.shape[1]) for g in {s[3] for s in GRID[kind]}}
    return {s: gain(kind, i, ridge(kind, on, s, pr[s[3]]))[0] for s in GRID[kind]}


def shrinks(upto): return {g: {c: best(KS, lambda K: sum(shrink_loss(c, g, i)[K] for i in seen(upto))) for c in ("ix5", "g5", "a1", "assists", "hits", "blocks", "tak", "giv", "pt", "pd", "ixp")} for g in "FD"}


def learn(upto):
    """Every weight the ratings use, from the pairs before `upto`."""
    P = seen(upto); Q = dict(upto=upto, K=shrinks(upto)); Q["fin"] = {g: best(FIN, lambda c: sum(fin_loss(g, i)[c] for i in P)) for g in "FD"}
    Q["set"] = {k: min(GRID[k], key=lambda s: -sum(rapm_grid(k, i)[s] for i in (range(1, upto) if upto > 1 else [0]))) for k in GRID}
    Q["box"] = {k: solve([regress(columns(PAIRS[i][0], Q), k, i) for i in P], Q["set"][k][3], 2 * len(OFF + DEF)).tolist() for k in GRID}
    Q["touch"] = {k: solve([regress(touch(k, PAIRS[i][0], Q), k, i, True) for i in P], 1e-3, 3).tolist() for k in GRID}
    Q["role"] = {}
    for g in "FD":
        X, Y, W = [], [], []
        for i in P:
            y = after(C.sk[C.sk.seen], i); t = y.drop_duplicates(["game_id", "team_id"]).shape[0] / 32; q = y.groupby("player_id")[["ev", "pp", "pk", "toi_sec"]].mean().reindex(C.ids) / 3600; c = y.groupby("player_id").size().reindex(C.ids)
            k = (C.G == g) & c.notna().values & (sums(PAIRS[i][0], BOX).gp.values > 0); X.append(usage(PAIRS[i][0], Q)[k]); Y.append(np.c_[q[k], (c[k] / t).clip(0, 1)]); W.append(c[k])
        X = np.c_[np.ones(sum(map(len, X))), np.vstack(X)]; Y, W = np.vstack(Y), np.concatenate(W); pen = np.diag(np.r_[1e-6, np.full(X.shape[1] - 1, 20.)])
        Q["role"][g] = np.array([np.linalg.solve(X.T @ (X * w[:, None]) + pen, X.T @ (w * Y[:, j])) for j, w in enumerate((W, W, W, W, np.ones(len(W))))]).T.tolist()
    next_ = {i: after(C.gk, i).groupby("player_id")[["gsae", "xga", "starter"]].sum().reindex(C.gids).fillna(0) for i in P}; fits = []
    for p, K in GOA:
        s = [gsums(PAIRS[i][0], p) for i in P]; own = np.concatenate([(x.gsae / (x.xga + K)).values for x in s]); Z = np.c_[np.ones(len(own)), np.concatenate([x.share.values - .4 for x in s])]
        w = np.concatenate([next_[i].xga.values for i in P]); r = np.concatenate([(next_[i].gsae / next_[i].xga.clip(lower=1e-9)).values for i in P]) - own
        c = np.linalg.solve(Z.T @ (Z * w[:, None]) + np.diag([1e-6, 20.]), Z.T @ (w * r)); fits.append(((w * (r - Z @ c) ** 2).sum(), p, K, *c.tolist()))
    Q["goalie"] = min(fits)[1:]; A = b = 0
    for i in P:
        y, h = next_[i], gsums(PAIRS[i][0], .5); k = ((y.xga > 0) & (h.gp > 0)).values; Z = np.c_[np.ones(k.sum()), h.share[k], gsums(PAIRS[i][0], .05).share[k], (h.age[k] - 28) / 5]
        A = A + Z.T @ Z; b = b + Z.T @ (y.starter[k] / (len(after(C.D, i).drop_duplicates(["game_id", "team_id"])) / 32)).values
    Q["starts"] = np.linalg.solve(A + np.diag([1e-6, .5, .5, .5]), b).tolist(); Q["penalty"], Q["noise"] = known(upto)
    Q["zero"] = levels(Q, range(int(upto > 1), max(upto, 1))); return Q


def ice_facts(s, Z):
    """What a season says about penalties (power-play goals minus shorthanded goals, two-minute penalties called) and about shot luck (xG in a stretch squared, seconds)."""
    g, dur, P, K, X, *_ = Z; h, a = (K[:, 0] > K[:, 1]) & (K[:, 1] >= 3), (K[:, 1] > K[:, 0]) & (K[:, 0] >= 3); five = (K == 5).all(1); d = C.sk[(C.sk.season == s) & C.sk.seen]
    return dict(pp=float((X[h, 2] - X[h, 3]).sum() + (X[a, 3] - X[a, 2]).sum()), calls=float(d.pt.sum()), ev=(float((X[five, :2] ** 2).sum()), float(2 * dur[five].sum())), st=(float((X[h, 0] ** 2).sum() + (X[a, 1] ** 2).sum()), float(dur[h | a].sum())))


def known(upto):
    """(net goals a two-minute penalty costs, {kind: variance of expected goals an hour, times seconds}) from the seasons before."""
    F = [C.facts[s] for s in SEASONS[:max(upto, 1)]]; return sum(f["pp"] for f in F) / sum(f["calls"] for f in F), {k: 3600 ** 2 * sum(f[k][0] for f in F) / sum(f[k][1] for f in F) for k in GRID}


# ---------- 5. the zero line: what freely available players did ----------

def fringe(i, r, how="expected"):
    """Players 23 or older whose expected ice time before the season put them outside the league's top 12 forwards, 6 defensemen and 2 goalies a team, and who played."""
    y = after(C.sk, i).groupby("player_id").toi_sec.sum().reindex(C.ids).fillna(0).values; v = y if how == "used" else (r.share * r.toi * (r.seen > 0)).values; o = np.zeros(len(v), bool)
    for g, k in (("F", 12 * 32), ("D", 6 * 32)): m = (C.G == g) & (y > 0); o |= m & (v < np.sort(v[m])[-k])
    return o & (sums(PAIRS[i][0], BOX).age.values >= (0 if how == "any age" else 23))


def bench(i, r, c):
    """Players our expected minutes leave out of the power-play or penalty-kill group: the next man up when a regular there is missing. The cut is the natural break in expected minutes."""
    y = after(C.sk, i).groupby("player_id").size().reindex(C.ids).notna().values; o = np.zeros(len(y), bool)
    for g in "FD": m = (C.G == g) & y & (r.seen > 0).values; o |= m & (r[c].values < CF.split(r[c][m]))
    return o


def pooled(kind, R, pick):
    """The group's own results as one player each for forwards and defensemen, on offense and defense: goals an hour against the average player, everyone else at his rating."""
    n = len(C.ids); a, d, t = ("off", "dfn", "touch") if kind == "ev" else ("ppo", "pkd", "ptouch"); parts = []; tot = 0
    for i, r in R.items():
        q = pick(i, r); f, e = np.where(q, 0, r[a] + r[t]), np.where(q, 0, -r[d]); o = np.zeros(n); V = np.array([np.r_[q & (C.G == g), o] for g in "FD"] + [np.r_[o, q & (C.G == g)] for g in "FD"]).T.astype(float)
        A, bx, bg = target(kind, i); W = np.zeros((2 * n + NC, 4 + NC)); W[:2 * n, :4] = V; W[2 * n:, 4:] = np.eye(NC); parts.append((W.T @ (A @ W), W.T @ (bg - A @ np.r_[f, e, np.zeros(NC)])))
        s = A.diagonal(); tot = tot + np.array([[(x * ~q)[C.G == g].sum(), (x * y * ~q)[C.G == g].sum(), (x * q)[C.G == g].sum()] for x, y in ((s[:n], f), (s[n:2 * n], e)) for g in "FD"])
    M = sum(p[0] for p in parts) + 1e-3 * np.eye(4 + NC); c = np.linalg.solve(M, sum(p[1] for p in parts))[:4]; v = c - (tot[:, 1] + c * tot[:, 2]) / (tot[:, 0] + tot[:, 2]); se = np.sqrt(np.diag(np.linalg.inv(M))[:4] * 3600 * 2.6)   # goals scored at 2.6 an hour, as a count
    return {g: (float(v[j]), float(-v[2 + j]), float(se[j]), float(se[2 + j]), float(tot[j, 2] / 3600)) for j, g in enumerate("FD")}


def levels(Q, I, how="expected"):
    """Replacement level: goals an hour below the average player at 5v5, on special teams and in penalties, and goals per expected goal faced for goalies."""
    R = {i: rates(PAIRS[i][0], Q) for i in I}; f = lambda i, r: fringe(i, r, how); ev, pp, pk = pooled("ev", R, f), pooled("st", R, lambda i, r: bench(i, r, "pp")), pooled("st", R, lambda i, r: bench(i, r, "pk")); o = {}
    for g in "FD":
        a = b = u = v = 0
        for i in I: y = after(C.sk[C.sk.G == g], i); k = y.player_id.isin(C.ids[f(i, R[i])]); n = y.pd - y.pt; a, b, u, v = a + n[k].sum(), b + y.toi_sec[k].sum() / 3600, u + n.sum(), v + y.toi_sec.sum() / 3600
        o[g] = dict(off=ev[g][0], dfn=ev[g][1], pp=pp[g][0], pk=pk[g][1], pen=float(a / b - u / v), se=float(np.hypot(*ev[g][2:4])), hours=ev[g][4])
    a = b = 0
    for i in I:
        y = after(C.gk, i).groupby("player_id")[["gsae", "xga", "starter"]].sum().reindex(C.gids).fillna(0); h = goalies(PAIRS[i][0], Q); v = (y.starter if how == "used" else h.share * (h.seen > 0)).values; k = (y.xga > 0).values
        k = k & (v < np.sort(v[k])[-64]) & (gsums(PAIRS[i][0], .5).age.values >= (0 if how == "any age" else 23)); a, b = a + y.gsae[k].sum(), b + y.xga[k].sum()
    o["G"] = dict(gk=float(a / b), se=float(b ** -.5), faced=float(b)); return o


# ---------- 6. wins ----------

PARTS = ["offense", "defense", "finishing", "special", "penalties", "goaltending"]


def season_value(on, Q, win, zero=None, cov=False):
    """One season (82 games, less the ones we expect him to miss) of his play: goals above average by part, then wins above replacement."""
    z = zero or Q["zero"]; r = rates(on, Q, cov); B = lambda k: np.where(r.G == "F", z["F"][k], z["D"][k]); gm = 82 * r.share; pv = Q["penalty"]; o = pd.DataFrame(dict(G=r.G, games=gm))
    o["offense"], o["defense"], o["finishing"], o["special"], o["penalties"], o["goaltending"] = gm * r.ev * r.off, gm * r.ev * r.dfn, gm * r.ev * r.touch, gm * (r.pp * (r.ppo + r.ptouch) + r.pk * r.pkd), gm * r.toi * r.pen * pv, 0.
    o["base"] = -gm * (r.ev * (B("off") + B("dfn")) + r.pp * B("pp") + r.pk * B("pk") + r.toi * B("pen") * pv); o["seen"] = r.seen; o["toi"], o["ev"], o["pp"], o["pk"] = r.toi * 60, r.ev * 60, r.pp * 60, r.pk * 60
    if cov:                                                                # what we don't know about his skill, part by part
        fv = np.zeros(len(r)); pn = np.zeros(len(r))
        for g in "FD": phi, K = Q["fin"][g]; s = sums(on, phi); fv = np.where(r.G == g, 1 / (s.ixg + K), fv); e = sums(on, BOX); pn = np.where(r.G == g, 3600 * sum(C.sk[c][C.sk.G == g].sum() / C.sk.toi_sec[C.sk.G == g].sum() / (e.toi_sec / 3600 + Q["K"][g][c] / 60) for c in ("pt", "pd")), pn)
        o["var"] = gm ** 2 * (Q["widen"] * (r.ev ** 2 * (r.v_off + r.v_dfn + 2 * r.c_ev + fv * (r.ix * Q["touch"]["ev"][0]) ** 2) + r.pp ** 2 * r.v_ppo + r.pk ** 2 * r.v_pkd + (r.toi * pv) ** 2 * pn) + r.ev ** 2 * np.where(r.G == "F", z["F"]["se"], z["D"]["se"]) ** 2)
    q = goalies(on, Q); gm = 82 * q.share; g = pd.DataFrame(dict(G="G", games=gm, goaltending=gm * XG60 * q.gk, base=-gm * XG60 * z["G"]["gk"], seen=q.seen), index=q.index)
    if cov: g["var"] = (gm * XG60) ** 2 * (q.v_gk + z["G"]["se"] ** 2)
    o = pd.concat([o, g]).fillna(0); o["goals"] = o[PARTS].sum(axis=1); o["war"] = (o.goals + o.base) * win; return o


def results():
    """One row a game: goal difference without the shootout, and who won."""
    g = pd.concat([pd.read_csv(f) for f in sorted(CF.GD.glob("games_*.csv"))]).drop_duplicates("game_id"); g = g[g.game_id.isin(C.D.game_id)].set_index("game_id"); so = g.last_period == "SO"
    return pd.DataFrame(dict(season=g.season, day=pd.to_datetime(g.date), home=g.home_id.astype(int), away=g.away_id.astype(int), so=so, ot=g.last_period != "REG", win=(g.home_score > g.away_score) * 1, gd=np.where(so, 0, g.home_score - g.away_score).astype(float)))


def wins_per_goal(R):
    """The slope of wins on goal difference over team seasons, and its standard error."""
    x = pd.concat([pd.DataFrame(dict(s=R.season, t=R[a], g=k * R.gd, w=(R.win if k > 0 else 1 - R.win) - .5)) for a, k in (("home", 1), ("away", -1))]).groupby(["s", "t"]).sum(); b = (x.g @ x.w) / (x.g @ x.g)
    return float(b), float(((x.w - b * x.g) ** 2).mean() ** .5 / (x.g @ x.g) ** .5)
