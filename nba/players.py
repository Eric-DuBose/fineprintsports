"""Player values and team availability for the NBA pregame number (model 14, version 3; whitepaper nba-game-prediction.md,
review docs/whitepapers/review/nba-injuries.md).

  lineup_segments(ev, box)   who was on the floor: one row per stretch between substitutions, both lineups, points
  game_equations(seg)        each game's ridge normal equations (players +1 home, -1 away, home court), for the RAPM
  box_features(box, ...)     per-36 box-score rates for the box-score prior
  Rapm                       the player value fit: ridge on lineup stretches toward a box-score and last-season prior
  allocate(...)              tonight's minutes: who plays and for how long, given who is out
  team_strength(...)         sum of value x minutes / 48 over a lineup allocation, in points per game

Everything here takes plain tables, so the review (nba/review/injury_review.py, prior seasons from sportsdataverse) and
production (nba/data, availability.py) run the same code.

Units. A player's value v is points per 48 minutes on the floor, relative to the other nine players around him
(a regularized adjusted plus-minus). A team's strength for one game is sum(v_i x minutes_i / 48) over its players; the
minutes add to 240 whatever the availability, so only differences between players matter and the level drops out of
every comparison.
"""
import math
import numpy as np, pandas as pd

SKIP_INVOLVE = ("Technical", "Ejection", "Timeout", "End Period", "End Game", "Delay", "Coach", "Instant Replay",
                "Defensive 3-Seconds")   # rows whose named player can be on the bench


def secs_elapsed(period, clock):
    """Game seconds elapsed at a play (quarters 720 s, overtimes 300 s)."""
    c = str(clock)
    s = float(c.split(":")[0]) * 60 + float(c.split(":")[1]) if ":" in c else float(c or 0)
    per = int(period)
    return (per - 1) * 720 + (720 - s) if per <= 4 else 2880 + (per - 5) * 300 + (300 - s)


def lineup_segments(ev, box):
    """ev: one game's (or many games') plays with columns game_id, period, clock, team (code or ""), type, p1, p2, p3,
    pts (points scored on the row), home, away, sub_in, sub_out (ids as strings, "" when none), in file order.
    box: game_id, team, player_id, starter (bool), played (bool).

    Players on the floor at the start of each period are the ones whose first appearance in it is not a substitution
    into the game (they act, or are subbed out, before anyone subs them in). Gaps (a player who did nothing logged all
    period) are filled from the previous period's closing lineup, or the box-score starters in the first period.
    Returns (segments, quality): segments has game_id, h (tuple of 5 home ids), a (5 away ids), dur (minutes),
    hp, ap (points scored by home and away while those ten were on); quality counts periods whose lineups could not
    be closed to five a side (those stretches are dropped)."""
    out, bad, tot = [], 0, 0
    box = box[box.played]
    for gid, e in ev.groupby("game_id", sort=False):
        bx = box[box.game_id == gid]
        if bx.empty:
            continue
        H, A = e.home.iloc[0], e.away.iloc[0]
        team_of = dict(zip(bx.player_id, bx.team))
        starters = {t: [p for p in bx[(bx.team == t) & bx.starter].player_id] for t in (H, A)}
        e = e.assign(t=[secs_elapsed(p, c) for p, c in zip(e.period, e.clock)], _o=np.arange(len(e)))
        e = e.sort_values(["period", "t", "_o"], kind="stable")
        prev_end = {t: list(starters[t]) for t in (H, A)}
        for per, pe in e.groupby("period", sort=True):
            tot += 1
            first = {}
            for r in pe.itertuples():
                if r.sub_in or r.sub_out:
                    if r.sub_out and r.sub_out not in first:
                        first[r.sub_out] = "on"
                    if r.sub_in and r.sub_in not in first:
                        first[r.sub_in] = "in"
                    continue
                if any(k in str(r.type) for k in SKIP_INVOLVE):
                    continue
                for p in (r.p1, r.p2, r.p3):
                    if p and p not in first and p in team_of:
                        first[p] = "on"
            on = {}
            for t in (H, A):
                s = [p for p, k in first.items() if k == "on" and team_of.get(p) == t]
                if len(s) < 5:
                    pool = prev_end[t] if per > 1 else starters[t]
                    s += [p for p in pool if p not in first and p not in s][:5 - len(s)]
                on[t] = s[:5]
            ok = all(len(on[t]) == 5 for t in (H, A))
            bad += not ok
            t0 = 720 * (per - 1) if per <= 4 else 2880 + 300 * (per - 5)
            t_end = t0 + (720 if per <= 4 else 300)
            hp = ap = 0
            for r in pe.itertuples():
                if r.sub_in or r.sub_out:
                    t = team_of.get(r.sub_in) or team_of.get(r.sub_out)
                    if t not in on:
                        continue
                    if r.t > t0 and ok and len(on[H]) == 5 and len(on[A]) == 5:
                        out.append((gid, tuple(sorted(on[H])), tuple(sorted(on[A])), (r.t - t0) / 60, hp, ap))
                    if r.t > t0:
                        t0, hp, ap = r.t, 0, 0
                    if r.sub_out in on[t]:
                        on[t].remove(r.sub_out)
                    if r.sub_in and r.sub_in not in on[t] and team_of.get(r.sub_in) == t:
                        on[t].append(r.sub_in)
                    continue
                if r.pts:
                    if r.team == H:
                        hp += r.pts
                    elif r.team == A:
                        ap += r.pts
            if t_end > t0 and ok and len(on[H]) == 5 and len(on[A]) == 5:
                out.append((gid, tuple(sorted(on[H])), tuple(sorted(on[A])), (t_end - t0) / 60, hp, ap))
            prev_end = {t: list(on[t]) for t in (H, A)}
    seg = pd.DataFrame(out, columns=["game_id", "h", "a", "dur", "hp", "ap"])
    return seg, {"periods": tot, "periods_not_closed": bad}


def game_equations(seg, index):
    """{game_id: (columns, A, c)}: the game's share of the ridge normal equations, over global player columns
    `columns` (index[player] values) plus the home-court column -1. Each stretch's margin per 48 minutes is weighted by
    its minutes / 48, so A = sum w x x' and c = sum (margin) x."""
    out = {}
    for gid, s in seg.groupby("game_id", sort=False):
        pl = sorted({p for t in s.h for p in t} | {p for t in s.a for p in t})
        loc = {p: k for k, p in enumerate(pl)}; n = len(pl)
        X = np.zeros((len(s), n + 1))
        for r, (h, a) in enumerate(zip(s.h, s.a)):
            X[r, [loc[p] for p in h]] = 1.0; X[r, [loc[p] for p in a]] = -1.0
        X[:, n] = 1.0
        w = s.dur.values / 48.0
        A = X.T @ (X * w[:, None]); c = X.T @ (s.hp.values - s.ap.values).astype(float)
        cols = np.array([index[p] for p in pl] + [-1])
        out[gid] = (cols, A, c)
    return out


# ---------------------------------------------------------------- box-score prior
BOX_STATS = ["PTS", "FGA", "FTA", "TPM", "AST", "TO", "OREB", "DREB", "STL", "BLK", "PF"]
SHRINK_MIN = 250.0    # minutes of league-average play added to every player's box rates


def box_features(sums, lg):
    """sums: DataFrame by player with MIN, GP and BOX_STATS totals (already weighted); lg: league per-36 rates.
    Returns the prior's features: shrunk per-36 rates, points per shot attempt above league, minutes per game."""
    m = sums.MIN.astype(float)
    f = pd.DataFrame(index=sums.index)
    for s in BOX_STATS:
        f[s] = (sums[s] + lg[s] * SHRINK_MIN / 36) / (m + SHRINK_MIN) * 36
    tsa = f.FGA + 0.44 * f.FTA
    f["SCOR"] = f.PTS - lg["PPSA"] * tsa                 # points above what a league-average shooter scores on his tries
    f["MPG"] = (m / sums.GP.clip(lower=1)).where(sums.GP > 0, 0.0)
    return f


PRIOR_FEATS = ["SCOR", "FGA", "TPM", "AST", "TO", "OREB", "DREB", "STL", "BLK", "PF", "MPG"]


def box_prior(feat, beta):
    """Box-score prior value (points per 48 on the floor) from features and fitted coefficients {name: coef, 'const': c}."""
    v = pd.Series(beta.get("const", 0.0), index=feat.index, dtype=float)
    for k in PRIOR_FEATS:
        v += beta.get(k, 0.0) * feat[k]
    return v


# ---------------------------------------------------------------- the RAPM solve
def solve(A, c, prior_mean, prior_prec, hca_prec=0.01):
    """Ridge with a per-player prior: (A + diag(prec)) b = c + prec * mean. The last column is home court."""
    P = np.r_[prior_prec, hca_prec]
    m = np.r_[prior_mean, 0.0]
    return np.linalg.solve(A + np.diag(P), c + P * m)


# ---------------------------------------------------------------- the season chain (shared by the review and production)
CARRY = 0.5            # box-score totals from earlier seasons count this much per season back
MIN_HL_GAMES = 10      # typical minutes: exponentially weighted over the player's box-score games (a DNP counts 0)
PARAMS = dict(lam_box=50.0, lam_carry=50.0, hl=None, v_unknown=-1.0)   # ridge weights, chosen on 2018-19 to 2021-22
# Box-score prior: points per 48 on the floor per unit of each per-36 feature, fitted by least squares on the lineup
# stretches of 2017-18 to 2021-22 with features as of each date (nba/review/inj_rapm.py beta)
BETA = {"SCOR": 0.8555, "FGA": 0.2373, "TPM": 0.7128, "AST": 0.8648, "TO": -1.7064, "OREB": 0.5861, "DREB": 0.2381,
        "STL": 1.3327, "BLK": 1.0374, "PF": 0.3510, "MPG": 0.1047}
COLS = ["MIN", "GP", "GS"] + BOX_STATS


def gs_row(b):
    """Hollinger Game Score per box-score row."""
    return (b.PTS + 0.4 * b.FGM - 0.7 * b.FGA - 0.4 * (b.FTA - b.FTM) + 0.7 * b.OREB + 0.3 * b.DREB + b.STL
            + 0.7 * b.AST + 0.7 * b.BLK - 0.4 * b.PF - b.TO)


class Chain:
    """Player values walked through the seasons in order. `season` yields, for each game date, the state before that
    date's games: lineup normal equations so far this season (A, c), box-score totals (this season plus earlier
    seasons at CARRY per season back), last season's end value per player (b_prev), typical minutes, latest team and
    last box-score date. `close` turns the season's last state into next season's b_prev."""

    def __init__(self):
        self.box_carry = pd.DataFrame(columns=COLS, dtype=float)
        self.b_prev = pd.Series(dtype=float)
        self.mins, self.team, self.seen = {}, {}, {}

    def season(self, g, b, seg, params, label=None, final=False):
        b = b.assign(GS=gs_row(b), GP=b.played.astype(float))
        players = sorted(set(b.player_id))
        ix = {p: k for k, p in enumerate(players)}; n = len(players)
        eq = game_equations(seg, ix)
        A = np.zeros((n + 1, n + 1)); c = np.zeros(n + 1)
        cur = pd.DataFrame(0.0, index=players, columns=COLS)
        carry = self.box_carry.reindex(players).fillna(0.0)
        bp = self.b_prev.reindex(players)
        H = params.get("hl")
        last = None
        bpl = b[b.played]
        dec = 0.5 ** (1 / MIN_HL_GAMES)
        for day in sorted(g.date.unique()) + (["end"] if final else []):
            if last is not None and H and day != "end":
                f = 0.5 ** ((pd.Timestamp(day) - pd.Timestamp(last)).days / H); A *= f; c *= f
            tot = cur + carry
            lg_m = tot.MIN.sum()
            lg = {k: tot[k].sum() / lg_m * 36 for k in BOX_STATS} if lg_m > 0 else None
            if lg is not None:
                lg["PPSA"] = tot.PTS.sum() / (tot.FGA.sum() + 0.44 * tot.FTA.sum())
            yield {"date": day, "players": players, "ix": ix, "tot": tot, "lg": lg, "A": A, "c": c, "b_prev": bp,
                   "games": g[g.date == day], "eq": eq, "season": label, "cur": cur}
            if day == "end":
                break
            for gid in g.game_id[g.date == day]:
                if gid in eq:
                    cols, Ag, cg = eq[gid]
                    cc = np.where(cols < 0, n, cols)
                    A[np.ix_(cc, cc)] += Ag; c[cc] += cg
            add = bpl[bpl.date == day].groupby("player_id")[COLS].sum()
            cur.loc[add.index] += add.values
            allb = b[b.date == day]
            for p, t, mn, pl in zip(allb.player_id, allb.team, allb.MIN, allb.played):
                x = float(mn) if pl else 0.0
                m0, w0 = self.mins.get(p, (0.0, 0.0))
                self.mins[p] = (m0 * dec * w0 / (w0 * dec + 1) + x / (w0 * dec + 1) if w0 else x, w0 * dec + 1)
                self.team[p] = t; self.seen[p] = day
            last = day
        allp = sorted(set(self.box_carry.index) | set(players))
        self.end_state = {"players": players, "A": A, "c": c, "tot": cur + carry, "b_prev": bp, "season": label}
        self._next_carry = CARRY * (self.box_carry.reindex(allp).fillna(0.0) + cur.reindex(allp).fillna(0.0))

    def close(self, params, beta):
        """Season over: carry box totals and make the end-of-season values next season's prior."""
        es = self.end_state; tot = es["tot"]
        lg = {k: tot[k].sum() / tot.MIN.sum() * 36 for k in BOX_STATS}
        lg["PPSA"] = tot.PTS.sum() / (tot.FGA.sum() + 0.44 * tot.FTA.sum())
        st = {"players": es["players"], "tot": tot, "lg": lg, "A": es["A"], "c": es["c"], "b_prev": es["b_prev"]}
        v, _, _ = values(st, params, beta)
        self.b_prev = pd.concat([self.b_prev[~self.b_prev.index.isin(v.index)], v])
        self.box_carry = self._next_carry

    def export(self):
        """The chain between seasons as one table (nba/ref/player_prior_<season>.csv)."""
        idx = sorted(set(self.box_carry.index) | set(self.b_prev.index) | set(self.mins))
        d = self.box_carry.reindex(idx).fillna(0.0)
        d.insert(0, "b_prev", self.b_prev.reindex(idx))
        d["m"] = [self.mins.get(p, (np.nan, np.nan))[0] for p in idx]
        d["w"] = [self.mins.get(p, (np.nan, np.nan))[1] for p in idx]
        d["team"] = [self.team.get(p, "") for p in idx]; d["seen"] = [self.seen.get(p, "") for p in idx]
        d.index.name = "player_id"
        return d

    @classmethod
    def from_export(cls, d):
        ch = cls()
        d = d.drop(columns=[c for c in ("name",) if c in d]).copy(); d.index = d.index.astype(str)
        ch.box_carry = d[COLS].astype(float)
        ch.b_prev = d.b_prev.dropna().astype(float)
        mm = d[d.m.notna()]
        ch.mins = {p: (float(m), float(w)) for p, m, w in zip(mm.index, mm.m, mm.w)}
        ch.team = {p: t for p, t in zip(d.index, d.team.fillna("")) if t}
        ch.seen = {p: s for p, s in zip(d.index, d.seen.fillna("")) if s}
        return ch


def prior(state, params, beta):
    """(prior mean, prior precision, box-score prior) per player of the season, in state order. Every player is pulled
    toward his box-score prior with weight lam_box; a player with a value from last season is also pulled toward it
    with weight lam_carry (the two combine into one weighted mean)."""
    tot = state["tot"]; lg = state["lg"]
    if lg is None or beta is None:
        b0 = pd.Series(params.get("v_unknown", -1.0), index=tot.index)
    else:
        b0 = box_prior(box_features(tot, lg), beta)
    lb, lc = params["lam_box"], params["lam_carry"]
    bp = state["b_prev"]
    has = bp.notna().values
    prec = lb + lc * has
    mean = np.where(has, (lb * b0.values + lc * np.nan_to_num(bp.values)) / prec, b0.values)
    return mean, prec, b0


def values(state, params, beta):
    """(value per player, home edge per 48, box-score prior) from a chain state."""
    mean, prec, b0 = prior(state, params, beta)
    sol = solve(state["A"], state["c"], mean, prec, hca_prec=params.get("hca_prec", 1.0))
    return pd.Series(sol[:-1], index=state["players"]), float(sol[-1]), b0


def roster_table(chain, state, v, b0, days=400):
    """Every player seen in a box score within `days` of the state's date: latest team, last date, typical minutes,
    value (this season's fit, else last season's end value, else NaN), Game Score per 48, box prior, minutes (min_season
    adds earlier seasons' carried totals; min_now is this season's alone)."""
    tot = state["tot"]
    seen = pd.DataFrame({"team": pd.Series(chain.team, dtype=object), "seen": pd.Series(chain.seen, dtype=object),
                         "mpg": pd.Series({p: m for p, (m, w) in chain.mins.items()}, dtype=float)})
    if state["date"] != "end":
        cut = (pd.Timestamp(state["date"]) - pd.Timedelta(days=days)).date().isoformat()
        seen = seen[seen.seen >= cut]
    else:
        last = max(chain.seen.values()) if chain.seen else "0"
        cut = (pd.Timestamp(last) + pd.Timedelta(days=1) - pd.Timedelta(days=days)).date().isoformat()
        seen = seen[seen.seen >= cut]
    seen["v"] = v.reindex(seen.index).fillna(chain.b_prev.reindex(seen.index))
    seen["gs48"] = (tot.GS / (tot.MIN + 300) * 48).reindex(seen.index)
    seen["box"] = b0.reindex(seen.index)
    seen["min_season"] = tot.MIN.reindex(seen.index).fillna(0.0)          # this season plus carried earlier seasons
    seen["min_now"] = (state["cur"].MIN.reindex(seen.index).fillna(0.0) if "cur" in state else np.nan)  # this season only
    return seen


# ---------------------------------------------------------------- minutes and team strength
MIN_CAP = 42.0       # most minutes one player gets in the allocation
ROT_SHARE = 0.0      # share of a missing player's minutes that goes to the rest of the rotation; the rest goes down the
                     # depth chart (0 fitted best on 2017-18 to 2021-22 among 0, 0.5 and 1; nba-injuries.md)


def _fill(m, a, total, cap=MIN_CAP):
    """Depth-chart fill: available players in order of typical minutes, each up to his minutes, until `total`; if the
    roster's usual minutes add to less, everyone available is scaled up (to the cap)."""
    x = np.zeros(len(m)); left = total
    for j in range(len(m)):
        if a[j] and left > 0:
            x[j] = min(m[j], cap, left); left -= x[j]
    if left > 1e-9:
        room = np.where(a & (x < cap), cap - x, 0.0)
        if room.sum() > 0:
            add = np.minimum(room, room / room.sum() * left); x += add; left -= add.sum()
    return x, max(0.0, left)


def allocate(mpg, avail, cap=MIN_CAP, rot_share=ROT_SHARE, total=240.0):
    """Minutes for one game. mpg: typical minutes per game played (the team's roster); avail: chance each player plays
    (1 or 0, or in between for an uncertain player), one row per game or a single row. Full strength fills 240 minutes
    down the depth chart (players in order of typical minutes get their usual minutes until 240 is used). A player
    who may not play keeps that share of his minutes; `rot_share` of the missing minutes goes to the available
    rotation in proportion to its minutes (none above `cap`), and the rest to the next players down the depth chart at
    up to their usual minutes; anything still uncovered goes to the rotation up to the cap, and then to a replacement
    player (the extra last column). Returns (games, players + 1) expected minutes adding to 240 per row."""
    mpg = np.asarray(mpg, float)
    av = np.clip(np.atleast_2d(np.asarray(avail, float)), 0.0, 1.0)
    order = np.argsort(-mpg, kind="stable"); m = mpg[order]; a = av[:, order]
    full, _ = _fill(m, np.ones(len(m), bool), total, cap)
    rot = full > 0
    out = np.zeros((a.shape[0], len(m) + 1))
    for k in range(a.shape[0]):
        x = full * a[k]
        short = total - x.sum()
        if short > 1e-9:
            r = rot & (a[k] > 0)
            if r.any() and rot_share > 0:
                add = np.minimum(x * (short * rot_share / x[r].sum()), (cap - x) * a[k]) * r
                x = x + add; short -= add.sum()
            for j in np.flatnonzero((a[k] > 0) & ~rot):      # bench in depth order
                if short <= 1e-9:
                    break
                g = min(short, min(m[j], cap) * a[k, j]); x[j] += g; short -= g
            if short > 1e-9:
                room = np.maximum(cap - x, 0.0) * a[k]
                if room.sum() > 0:
                    add = np.minimum(room, room / room.sum() * short); x += add; short -= add.sum()
            out[k, -1] = max(0.0, short)
        out[k, order] = x
    return out


def team_strength(v, minutes, v_rep):
    """Points per game from a minutes allocation (last column = replacement player)."""
    v = np.r_[np.asarray(v, float), v_rep]
    return np.atleast_2d(minutes) @ v / 48.0
