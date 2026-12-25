"""Player on-ice ratings for the NHL shadow test (pre-registered Dec 25 2026; see nhl/shadow/README.md). Posts nothing.

A ridge regression on 5-on-5 shifts (the idea behind Micah McCurdy's Magnus, far simpler): every stint is two rows, one
per attacking team; the target is that team's expected goals per hour; the columns are each skater's offense and
defense, home ice and score state. Settings are frozen: ridge LAM seconds, earlier seasons weighted PHI per year back,
new players start PRIOR below average. A team's strength is 5 x the ice-time-weighted mean net rating of its skaters.
Do not tune these during the test.
"""
import numpy as np, pandas as pd, scipy.sparse as sp

LAM, PHI, PRIOR = 3000.0, 0.6, 0.1
NEW_TOI = 600.0       # seconds of 5v5 assumed for a skater with no history
NK = 8                # non-player columns: home, attacking score state -2..2 (and two unused, kept as tested)


def shot_index(sh):
    """({(game, period): [(sec, team, xg)]} of 5v5 regulation shots, {game: [(game sec, team)]} of goals)."""
    sit = pd.to_numeric(sh.situation, errors="coerce")
    s5 = sh[(sit == 1551) & (sh.period_type != "SO") & (sh.period_type != "OT")]
    sec = "sec" if "sec" in s5.columns else "abs_sec"
    ev, gl = {}, {}
    for gid, per, t, tm, x in zip(s5.game_id, s5.period, s5[sec], s5.team_id, s5.xg):
        ev.setdefault((gid, int(per)), []).append((t if t <= 1200 else t - (per - 1) * 1200, tm, x))
    goals = sh[(sh.goal == 1) & (sh.period_type != "SO")]
    for gid, per, t, tm in zip(goals.game_id, goals.period, goals[sec], goals.team_id):
        gl.setdefault(gid, []).append(((per - 1) * 1200 + (t if t <= 1200 else t - (per - 1) * 1200), tm))
    return ev, gl


def stints(shifts, home, team, ev, gl):
    """([(game, seconds, home five, away five, home xG, away xG, home score state)], {(game, player): 5v5 seconds})."""
    s = shifts[shifts.period <= 3].drop_duplicates(["game_id", "player_id", "period", "start"])
    out, toi = [], {}
    for gid, g in s.groupby("game_id"):
        if gid not in home or not any((gid, p) in ev for p in (1, 2, 3)): continue      # no play-by-play yet
        h = home[gid]
        for per, d in g.groupby("period"):
            tm = np.array([team.get((gid, p), 0) for p in d.player_id]); k = tm > 0   # skaters only
            pl = d.player_id.values[k]; st = d.start.values[k]; en = d.end.values[k]; tm = tm[k]
            cuts = np.unique(np.r_[st, en]); e = ev.get((gid, int(per)), [])
            for a, b in zip(cuts[:-1], cuts[1:]):
                on = (st <= a) & (en >= b)
                hp = pl[on & (tm == h)]; ap = pl[on & (tm != h)]
                if len(hp) != 5 or len(ap) != 5: continue
                xh = sum(x for t, t_, x in e if a < t <= b and t_ == h)
                xa = sum(x for t, t_, x in e if a < t <= b and t_ != h)
                abs_a = (per - 1) * 1200 + a
                sd = sum((1 if t_ == h else -1) for t, t_ in gl.get(gid, []) if t <= abs_a)
                out.append((gid, b - a, tuple(hp), tuple(ap), xh, xa, int(np.clip(sd, -2, 2))))
                for p in np.r_[hp, ap]: toi[(gid, p)] = toi.get((gid, p), 0) + (b - a)
    return out, toi


def design(st, ix, day):
    """Sparse design, target, weights and game day of a list of stints. ix: {player: column}."""
    n = len(ix); rows, cols, val, y, w, d, r = [], [], [], [], [], [], 0
    for gid, dur, hp, ap, xh, xa, sd in st:
        for off, de, x, is_home, sdd in ((hp, ap, xh, 1, sd), (ap, hp, xa, 0, -sd)):
            c = [ix[p] for p in off] + [n + ix[p] for p in de] + [2 * n, 2 * n + 3 + sdd]
            if is_home: c.append(2 * n + 1)
            rows += [r] * len(c); cols += c; val += [1] * len(c)
            y.append(3600 * x / dur); w.append(dur); d.append(day[gid]); r += 1
    return (sp.csr_matrix((val, (rows, cols)), shape=(r, 2 * n + NK)), np.array(y), np.array(w, float),
            np.array(d, dtype="datetime64[ns]"))


def normal(X, y, w):
    Xw = X.multiply(w[:, None]).tocsr()
    return (Xw.T @ X).tocsr(), np.asarray(Xw.T @ y).ravel()


def solve(A, b, n):
    """Net rating (offense minus defense) of each of n players from the summed normal equations."""
    pen = np.r_[np.full(2 * n, LAM), np.full(NK, 1.0)]
    b0 = np.r_[np.full(n, -PRIOR), np.full(n, PRIOR), np.zeros(NK)]
    M = A.toarray() if sp.issparse(A) else np.array(A)
    M[np.diag_indices(2 * n + NK)] += pen
    beta = np.linalg.solve(M, b + pen * b0)
    return beta[:n] - beta[n:2 * n]


def team_strength(weights, net, ix):
    """weights: {player: recent 5v5 seconds per game} of the lineup."""
    tot = sum(weights.values())
    return 5 * sum(w * (net[ix[p]] if p in ix else -2 * PRIOR) for p, w in weights.items()) / tot if tot else 0.0
