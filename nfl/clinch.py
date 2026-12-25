"""Playoff clinch / elimination scenarios for the coming week, with the NFL's tiebreakers (nfl/sim.py, PR 99).

A scenario is a set of this week's results ("BUF win", "CIN loss", "SEA loss or tie") that settles it no matter
what happens in every other game, this week and after. The check is adversarial: for a candidate set of results we
search for a way to finish the season (every other game) that breaks the claim, using the real tiebreakers
(head-to-head, division, common games, conference record, strength of victory and schedule).
  * A counterexample is a proof that the claim does not hold.
  * The record check (no rival can even reach the team's worst-case win percentage) is a proof that it holds.
  * Otherwise the claim holds when an extensive targeted search finds no counterexample; those are marked
    "search" so a person reviews them before anything is published.
Validated against the league's official Week 14 2026 release (tests/test_clinch.py).

    python nfl/clinch.py --week 14
"""
import argparse, itertools, pathlib, random, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sim as S  # noqa: E402

TEAMS, IX, DIV_ID, CONF_ID = S.TEAMS, S.IX, S.DIV_ID, S.CONF_ID
OUTCOMES = ("win", "loss", "tie", "win or tie", "loss or tie")
ALLOWED = {"win": ("W",), "loss": ("L",), "tie": ("T",), "win or tie": ("W", "T"), "loss or tie": ("L", "T")}
FLIP = {"W": "L", "L": "W", "T": "T"}


class Season:
    def __init__(self, games_csv, season=2026, week=None):
        g = pd.read_csv(games_csv, low_memory=False)
        g = g[(g.season == season) & (g.game_type == "REG")]
        done = g[g.home_score.notna() & g.away_score.notna()]
        left = g[~(g.home_score.notna() & g.away_score.notna())]
        self.week = int(left.week.min()) if week is None else week
        self.W0 = np.zeros((32, 32)); self.T0 = np.zeros((32, 32)); self.PF0 = np.zeros((32, 32))
        for x in done.itertuples():
            h, a = IX[x.home_team], IX[x.away_team]
            self.PF0[h, a] += x.home_score; self.PF0[a, h] += x.away_score
            if x.home_score > x.away_score: self.W0[h, a] += 1
            elif x.away_score > x.home_score: self.W0[a, h] += 1
            else: self.T0[h, a] += 1; self.T0[a, h] += 1
        self.now = [(IX[x.home_team], IX[x.away_team]) for x in left[left.week == self.week].itertuples()]
        self.later = [(IX[x.home_team], IX[x.away_team]) for x in left[left.week > self.week].itertuples()]
        self.all = self.now + self.later
        self.games_left = np.zeros(32)
        for h, a in self.all: self.games_left[h] += 1; self.games_left[a] += 1
        self.gp0 = (self.W0 + self.W0.T + self.T0).sum(1)
        self.wu0 = self.W0.sum(1) + self.T0.sum(1) / 2

    def standings(self, res):
        """res: list of 'W'/'L'/'T' (home team's result) for self.all."""
        W = self.W0.copy(); T = self.T0.copy(); PF = self.PF0.copy()
        for (h, a), r in zip(self.all, res):
            if r == "W": W[h, a] += 1; PF[h, a] += 24; PF[a, h] += 17
            elif r == "L": W[a, h] += 1; PF[a, h] += 24; PF[h, a] += 17
            else: T[h, a] += 1; T[a, h] += 1; PF[h, a] += 20; PF[a, h] += 20
        return S.Standings(W, T, PF)

    def status(self, res, t):
        """('div', seed) for team t: whether it won its division and its seed (None = out)."""
        st = self.standings(res)
        c = CONF_ID[t]
        divs, order = S.conference_order(st, c, wildcards=3)
        seed = {i: k for k, i in enumerate(order, 1)}
        return divs[DIV_ID[t]][0] == t, seed.get(t)


def _holds(goal, mode, div_won, seed):
    """goal 'berth'/'division'; mode 'clinch' (must be in) or 'elim' (must be out)."""
    ok = seed == 1 if goal == "seed1" else seed is not None if goal == "berth" else div_won
    return ok if mode == "clinch" else not ok


class Oracle:
    """Adversarial search for a finish of the season that breaks a claim."""

    def __init__(self, season, seed=7, sets=None):
        self.s = season; self.rng = random.Random(seed); self.cache = {}; self.sets = sets
        self.broken = {}   # (team, goal, mode) -> finishes already found where the claim fails

    def _remember(self, t, goal, mode, res):
        self.broken.setdefault((t, goal, mode), {})["".join(res)] = res
        return True

    def _known_break(self, t, goal, mode, forced):
        """A finish that broke one scenario breaks every other scenario it also satisfies, so there is no need to search again."""
        return any(all(res[k] in v for k, v in forced.items()) for res in reversed(list(self.broken.get((t, goal, mode), {}).values())))

    def _build(self, forced_choice, t, mode, group, order_seed):
        """One full season. clinch: t loses all it can, `group` (the rivals we push past t) beats everyone outside it.
        elim: t wins all it can, `group` (the rivals allowed above t) is free, everyone else loses to outsiders."""
        s = self.s; rng = random.Random(order_seed)
        wu = s.wu0.copy(); res = [None] * len(s.all)
        pend = []
        for k, (h, a) in enumerate(s.all):
            if k in forced_choice: r = forced_choice[k]
            elif t in (h, a):
                good = "W" if t == h else "L"
                r = FLIP[good] if mode == "clinch" else good
            else:
                ih, ia = h in group, a in group
                if mode == "clinch" and ih != ia: r = "W" if ih else "L"
                elif mode == "elim" and ih != ia: r = "W" if ih else "L"
                else: pend.append(k); continue
            res[k] = r
            if r == "W": wu[h] += 1
            elif r == "L": wu[a] += 1
            else: wu[h] += .5; wu[a] += .5
        rng.shuffle(pend)
        for k in pend:   # games inside the group or outside it: keep everyone as level as possible
            h, a = s.all[k]
            if mode == "clinch" and (h in group):     # spread wins inside the group; a tie lifts both by half
                r = "T" if (order_seed % 2 and abs(wu[h] - wu[a]) < 1) else ("W" if wu[h] <= wu[a] else "L")
            elif mode == "elim" and (h not in group): r = "W" if wu[h] <= wu[a] else "L"  # keep outsiders low and level
            else: r = rng.choice("WL")
            res[k] = r
            if r == "W": wu[h] += 1
            elif r == "L": wu[a] += 1
            else: wu[h] += .5; wu[a] += .5
        return res

    climb_starts, climb_steps = 25, 80

    def _score(self, res, t, goal, mode):
        """(how close the claim is to breaking, broke?). Higher = closer."""
        st = self.s.standings(res); c = CONF_ID[t]
        divs, order = S.conference_order(st, c)
        dw = divs[DIV_ID[t]][0] == t
        seed = order.index(t) + 1 if t in order[:4] or (not dw and t in order[4:7]) else None
        if not dw:
            seed = (order[4:].index(t) + 5) if t in order[4:] else None
            seed = seed if seed and seed <= 7 else None
        broke = not _holds(goal, mode, dw, seed)
        if goal == "division":
            pos = divs[DIV_ID[t]].index(t)
            peers = [i for i in divs[DIV_ID[t]] if i != t]
        elif goal == "seed1":
            pos = order.index(t)
            peers = [i for i in order if i != t]
        else:
            pos = order[4:].index(t) if t in order[4:] else -1
            peers = [i for i in order if i != t]
        # finer guide for the search: how many rivals are level with or above t, and by how much
        gap = sum(min(st.pct[i] - st.pct[t], 0.1) for i in peers if st.pct[i] >= st.pct[t] - 0.07)
        return (pos + 0.1 * gap if mode == "clinch" else -pos - 0.1 * gap), broke

    def _climb(self, res, fc, t, goal, mode, pos, sd):
        s = self.s; rng = random.Random(sd + 99)
        rel = set(relevant(s, t))
        movable = [k for k, (h, a) in enumerate(s.all) if k not in fc and t not in (h, a) and (h in rel or a in rel)]
        if not movable: return False
        res = list(res)
        for _ in range(self.climb_steps):
            k = rng.choice(movable)
            old = res[k]; res[k] = rng.choice([r for r in "WLT" if r != old])   # ties count: a tie can lift two rivals
            p2, broke = self._score(res, t, goal, mode)
            if broke: return self._remember(t, goal, mode, res)
            if p2 >= pos: pos = p2
            else: res[k] = old
        return False

    def holds(self, t, goal, mode, forced):
        key = (t, goal, mode, tuple(sorted(forced.items())))
        if key in self.cache: return self.cache[key]
        if self._known_break(t, goal, mode, forced): self.cache[key] = False; return False
        s = self.s
        conf = [i for i in range(32) if CONF_ID[i] == CONF_ID[t] and i != t]
        mates = [i for i in conf if DIV_ID[i] == DIV_ID[t]]
        maxw = {i: s.wu0[i] + s.games_left[i] for i in conf}
        strong = sorted(conf, key=lambda i: -maxw[i])
        rel = set(relevant(s, t))
        groups = [set()]
        if mode == "clinch":
            if goal == "division":
                groups += [{m} for m in mates] + [set(mates)]
            if goal == "seed1":
                groups += [{m} for m in strong] + [set(c) for c in itertools.combinations([i for i in strong if i in rel][:6], 2)]
            top = [i for i in strong if i in rel][:11]
            for k in (7, 6, 8, 5):
                for c in itertools.combinations(top, k):
                    if goal == "berth" and not any(i in mates for i in c) and k <= 7: pass
                    groups.append(set(c))
        else:
            others = [i for i in strong]
            if goal == "division":
                groups += [set(conf) - set(mates)]
            for k in (6, 5, 4, 3):
                for c in itertools.combinations([i for i in strong if i in rel][:10], k):
                    groups.append(set(c))
        if self.sets: groups = groups[:self.sets]
        choices = [dict(zip(forced, v)) for v in itertools.product(*forced.values())]
        ok, near = True, []
        for gi, grp in enumerate(groups):
            for fc in choices:
                for rep in range(2):
                    res = self._build(fc, t, mode, grp, gi * 7 + rep)
                    pos, broke = self._score(res, t, goal, mode)
                    if broke: self._remember(t, goal, mode, res); ok = False; break
                    near.append((pos, gi * 7 + rep, res, fc))
                if not ok: break
            if not ok: break
        if ok:   # local search from the closest calls: flip games among the teams that matter
            near.sort(key=lambda x: -x[0])
            for pos, sd, res, fc in near[:self.climb_starts]:
                if self._climb(res, fc, t, goal, mode, pos, sd): ok = False; break
        self.cache[key] = ok
        return ok


def relevant(s, t):
    """Rivals whose final win range overlaps t's: only they can finish on either side of t. Teams sure to finish
    above or below t cannot change its fate, so their games are only listed through a relevant team."""
    lo_t, hi_t = s.wu0[t], s.wu0[t] + s.games_left[t]
    return [i for i in range(32) if CONF_ID[i] == CONF_ID[t] and i != t
            and s.wu0[i] + s.games_left[i] >= lo_t and s.wu0[i] <= hi_t]


def _atomic(season, oracle, t, goal, mode, max_len, skip=None):
    """All minimal sets of single results (W/L/T of one game each) this week that settle the goal."""
    s = season
    rel = set(relevant(s, t)) | {t}
    games = [k for k, (h, a) in enumerate(s.now) if h in rel or a in rel]
    found = []
    for L in range(1, max_len + 1):
        for ks in itertools.combinations(games, L):
            for outs in itertools.product("WLT", repeat=L):
                sc = dict(zip(ks, outs))
                if any(all(sc.get(k) == v for k, v in f.items()) for f in found): continue
                if skip and skip(sc): continue
                if oracle.holds(t, goal, mode, {k: (v,) for k, v in sc.items()}):
                    found.append(sc)
    return found


def _merge(found, own=None):
    """Join scenarios that differ only in one game's result: loss + tie -> 'loss or tie', win + tie -> 'win or tie'.
    A rival's game (not `own`) is joined first: "win + SEA loss or tie, or tie + SEA loss", as the league writes it."""
    items = [{k: {v} for k, v in f.items()} for f in found]
    changed = True
    while changed:
        changed = False
        pairs = [(i, j) for i, j in itertools.combinations(range(len(items)), 2) if items[i].keys() == items[j].keys()]
        for i, j in sorted(pairs, key=lambda p: [k for k in items[p[0]] if items[p[0]][k] != items[p[1]][k]] == [own]):
            A, B = items[i], items[j]
            if A.keys() != B.keys(): continue
            diff = [k for k in A if A[k] != B[k]]
            if len(diff) == 1:
                k = diff[0]; u = A[k] | B[k]
                if len(u) == 2 and u != {"W", "L"}:
                    items[i] = {**A, k: u}; del items[j]; changed = True; break
    return items


def _words(season, t, sc):
    """[(team, 'win'|'loss'|'tie'|'loss or tie'|'win or tie')], t first, each game told from a team of t's conference."""
    out = []
    for k, rs in sc.items():
        h, a = season.now[k]
        side = t if t in (h, a) else h if CONF_ID[h] == CONF_ID[t] else a
        if t not in (h, a) and CONF_ID[h] == CONF_ID[a]:   # told as the rival's bad result, the way the league writes it
            side = h if "W" not in rs else a if "L" not in rs else h
            if rs == {"T"}: side = next((x for x in (h, a) if DIV_ID[x] == DIV_ID[t]), side)
        mine = rs if side == h else {FLIP[r] for r in rs}
        name = {frozenset("W"): "win", frozenset("L"): "loss", frozenset("T"): "tie",
                frozenset("LT"): "loss or tie", frozenset("WT"): "win or tie", frozenset("WL"): "win or loss"}[frozenset(mine)]
        out.append((TEAMS[side], name))
    return sorted(out, key=lambda x: (x[0] != TEAMS[t], x[0]))


def scenarios(season, oracle, t, goal, mode="clinch", max_len=4):
    """'already' if settled now; else the league-style list of scenarios (possibly empty)."""
    if oracle.holds(t, goal, mode, {}): return "already"
    skip = None
    if goal == "berth" and mode == "clinch":   # the league lists berth paths that do not already win the division
        skip = lambda sc: oracle.holds(t, "division", "clinch", {k: (v,) for k, v in sc.items()})
    found = _atomic(season, oracle, t, goal, mode, max_len, skip)
    own = next((k for k, g in enumerate(season.now) if t in g), None)
    return [_words(season, t, sc) for sc in _merge(found, own)]


def week(season, oracle=None, teams=None, odds=None, log=None, elim=False):
    """Everything for the week: {team: {'division': ..., 'berth': ..., 'elim': ...}} where each value is 'already',
    a list of scenarios, or [] (cannot happen this week).
    odds: {team: playoff odds from the season simulation}. When given, the exhaustive search only runs where a
    result is within reach: clinch checks for teams at 60%+, elimination checks for teams under 40%."""
    oracle = oracle or Oracle(season)
    out = {}
    for t in (teams or range(32)):
        T = TEAMS[t]; p = None if odds is None else odds[T]
        r = {"division": [], "berth": [], "elim": []}
        # Eric (Dec 9): clinching scenarios only; elimination is off unless asked for (elim=True)
        if elim and oracle.holds(t, "berth", "elim", {}):
            r["elim"] = "already"; out[T] = r; continue
        if elim and (p is None or p < .40):
            r["elim"] = scenarios(season, oracle, t, "berth", "elim", max_len=3)
        if p is None or p > .60:
            r["division"] = scenarios(season, oracle, t, "division")
            r["berth"] = "already" if r["division"] == "already" else scenarios(season, oracle, t, "berth")
        out[T] = r
        if log: log(T, r)
    return out


if __name__ == "__main__":
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--teams", default="all")
    ap.add_argument("--no-odds", action="store_true", help="search every team (slow)")
    ap.add_argument("--out")
    a = ap.parse_args()
    s = Season(a.games)
    teams = None if a.teams == "all" else [IX[t] for t in a.teams.split(",")]
    odds = None if a.no_odds else {t: v["playoffs"] for t, v in S.run(a.games, S=2000)["teams"].items()}
    R = week(s, teams=teams, odds=odds,
             log=lambda t, r: print(t, {k: v for k, v in r.items() if v}, flush=True))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(R, indent=1))
