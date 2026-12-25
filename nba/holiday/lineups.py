"""Who was on the floor, rebuilt period by period and checked against the box score.

ESPN logs some substitutions late and never lists the five who start a period. For each period this tries every five that fits the plays, then keeps
the set of fives whose minutes and plus-minus come closest to each player's official box score line. Substitutions stamped at the very start of a period
contradict each other in some games, so the plays decide who opened it. Nothing is dropped.
Returns rows of (game_id, team, five ids, minutes, margin).
"""
import collections, itertools, multiprocessing
import pandas as pd

SKIP = ("Technical", "Ejection", "Timeout", "End", "Delay", "Coach", "Instant", "Defensive 3")


def options(rec, team, tm, length, starters):
    first = {}
    for _, kind, _, a, c, _ in rec:
        if kind == "Substitution": first.setdefault(c, "on"); first.setdefault(a, "in")
        elif not any(k in kind for k in SKIP):
            for x in (a, c):
                if x in tm: first.setdefault(x, "on")
    on = [x for x, k in first.items() if k == "on" and tm.get(x) == team]; pool = [x for x in tm if tm[x] == team and x not in first]; need = min(5 - len(on), len(pool))
    fives = [tuple(starters)] if starters else [tuple(on)] if need <= 0 else [tuple(on) + c for c in itertools.combinations(pool, need)]; out = []
    for f in fives:
        cur, t0, m, rows, err = list(f), 0, 0, [], 0
        for t, kind, te, a, c, pts in rec:
            if kind == "Substitution" and team in (tm.get(a), tm.get(c)):
                if t > t0 or m: rows.append((tuple(sorted(cur)), (t - t0) / 60, m)); t0, m = t, 0
                if c in cur: cur.remove(c)
                else: err += 1
                if a and a not in cur: cur.append(a)
                else: err += 1
            elif pts: m += pts if te == team else -pts
        out.append((rows + [(tuple(sorted(cur)), (length - t0) / 60, m)], err))
    return out


def game(job):
    gid, plays, bx = job; tm = {p: t for p, t, *_ in bx}; mins = {p: m for p, _, _, m, _ in bx}; pm = {p: v for p, *_, v in bx}; out = []
    for team in dict.fromkeys(tm.values()):
        per = [options(rec, team, tm, 720 if n <= 4 else 300, [p for p, t, s, *_ in bx if t == team and s] if n == 1 else None) for n, rec in sorted(plays.items())]; mine = [p for p in tm if tm[p] == team]

        def miss(pick):
            M, Q, e = collections.Counter(), collections.Counter(), 0
            for opts, k in zip(per, pick):
                e += .5 * opts[k][1]
                for five, d, m in opts[k][0]:
                    e += abs(len(five) - 5) * d
                    for x in five: M[x] += d; Q[x] += m
            return e + sum(2 * max(0, abs(M[x] - mins[x]) - .6) + abs(Q[x] - pm[x]) for x in mine)
        pick = [0] * len(per)
        for _ in range(3):
            was = list(pick)
            for i, opts in enumerate(per):
                if len(opts) > 1: pick[i] = min(range(len(opts)), key=lambda k: miss(pick[:i] + [k] + pick[i + 1:]))
            if pick == was: break
        out += [(gid, team, five, d, m) for opts, k in zip(per, pick) for five, d, m in opts[k][0]]
    return out


def build(p, b):
    """p: plays with game_id, period, clock, team, type, p1, p2 (ids as strings) and pts. b: box rows with MIN > 0 and pm."""
    left = p.clock.astype(str).str.split(":").map(lambda x: 60 * float(x[0]) + float(x[1]) if len(x) == 2 else float(x[0])); p = p.assign(t=p.period.astype(int).map(lambda n: 720 if n <= 4 else 300) - left, o=range(len(p))).sort_values(["game_id", "period", "t", "o"])
    boxes = {i: list(zip(d.player_id, d.team, d.starter.astype(str) == "True", d.MIN, d.pm)) for i, d in b.groupby("game_id")}
    jobs = [(i, {int(n): [r for r in zip(x.t, x.type, x.team, x.p1, x.p2, x.pts) if r[0] > 0 or r[1] != "Substitution"] for n, x in d.groupby("period")}, boxes[i]) for i, d in p.groupby("game_id")]
    with multiprocessing.Pool() as pool: return [r for rows in pool.imap_unordered(game, jobs, 8) for r in rows]
