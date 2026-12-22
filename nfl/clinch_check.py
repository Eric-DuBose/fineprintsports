"""A second, separate check on every clinching claim before it is posted. The seeding here was written straight from the NFL
rulebook and shares no code with nfl/clinch.py, so one bug can't approve itself.

counterexample() plays out the rest of the season thousands of times with the claimed results fixed and everything else free,
leaning toward the team in question losing. One finish where the team misses the goal means the claim is wrong. Ties the
rulebook would settle on points go against the team. It can only disprove a claim; the proof itself is nfl/clinch.py's.
"""
import collections, random

import pandas as pd

DIV = {"AFC East": "BUF MIA NE NYJ", "AFC North": "BAL CIN CLE PIT", "AFC South": "HOU IND JAX TEN", "AFC West": "DEN KC LAC LV",
       "NFC East": "DAL NYG PHI WAS", "NFC North": "CHI DET GB MIN", "NFC South": "ATL CAR NO TB", "NFC West": "ARI LA SEA SF"}
DOF = {t: d for d, s in DIV.items() for t in s.split()}
FLIP = {"W": "L", "L": "W", "T": "T"}
WORDS = {"win": "W", "loss": "L", "tie": "T"}


def conf(t): return DOF[t][:3]
def pct(w, l, t): return (w + t / 2) / (w + l + t) if w + l + t else 0


class Finish:
    """One finished season: [(home, away, home result)]."""
    def __init__(self, games):
        self.opp = collections.defaultdict(list)
        for h, a, r in games: self.opp[h].append((a, r)); self.opp[a].append((h, FLIP[r]))
        self.full = {t: self._rec(self.opp[t]) for t in DOF}

    @staticmethod
    def _rec(rows):
        r = [x for _, x in rows]; return r.count("W"), r.count("L"), r.count("T")

    def p(self, t, keep=None): return pct(*(self.full[t] if keep is None else self._rec([x for x in self.opp[t] if keep(x[0])])))

    def strength(self, t, beaten):
        tot = [0, 0, 0]
        for o, r in self.opp[t]:
            k = (1 if r == "W" else .5 if r == "T" else 0) if beaten else 1
            for i in range(3): tot[i] += k * self.full[o][i]
        return pct(*tot)

    # each step scores the tied group, or returns None when the rule does not apply
    def h2h(self, gr): return {t: self.p(t, lambda o: o in gr) for t in gr}
    def division(self, gr): return {t: self.p(t, lambda o, t=t: DOF[o] == DOF[t]) for t in gr}
    def conference(self, gr): return {t: self.p(t, lambda o, t=t: conf(o) == conf(t)) for t in gr}
    def sov(self, gr): return {t: self.strength(t, True) for t in gr}
    def sos(self, gr): return {t: self.strength(t, False) for t in gr}

    def common(self, gr, least=0):
        c = set.intersection(*({o for o, _ in self.opp[t]} for t in gr))
        if any(sum(o in c for o, _ in self.opp[t]) < least for t in gr): return None
        return {t: self.p(t, lambda o: o in c) for t in gr}

    def wc_h2h(self, gr):
        if len(gr) == 2: return self.h2h(gr) if any(o in gr for o, _ in self.opp[gr[0]]) else None
        for t in gr:   # three or more: only a full sweep counts
            res = {o: [r for x, r in self.opp[t] if x == o] for o in gr if o != t}
            if all(res.values()):
                flat = {r for v in res.values() for r in v}
                if flat == {"W"}: return {u: int(u == t) for u in gr}
                if flat == {"L"}: return {u: int(u != t) for u in gr}
        return None

    def best(self, gr, steps, target):
        gr = list(gr)
        while len(gr) > 1:
            for st in steps:
                sc = st(gr)
                if sc is None: continue
                top = max(sc.values()); keep = [t for t in gr if top - sc[t] < 1e-9]
                if len(keep) < len(gr): gr = keep; break
            else:
                return next(t for t in gr if t != target)   # left to points: the target team loses it
        return gr[0]

    def order(self, teams, steps, target):
        out, rem = [], list(teams)
        while rem:
            top = max(self.p(t) for t in rem)
            b = self.best([t for t in rem if top - self.p(t) < 1e-9], steps, target); out.append(b); rem.remove(b)
        return out

    def seeds(self, c, target):
        """(the seven playoff teams in order, the division winners)."""
        ds = [self.h2h, self.division, self.common, self.conference, self.sov, self.sos]
        ws = [self.wc_h2h, self.conference, lambda gr: self.common(gr, 4), self.sov, self.sos]
        rank = {d: self.order(s.split(), ds, target) for d, s in DIV.items() if d[:3] == c}
        win = [r[0] for r in rank.values()]; rem = [t for r in rank.values() for t in r[1:]]; wild = []
        while len(wild) < 3:
            top = max(self.p(t) for t in rem); by = {}
            for t in sorted((t for t in rem if top - self.p(t) < 1e-9), key=lambda t: rank[DOF[t]].index(t)): by.setdefault(DOF[t], t)
            b = self.best(list(by.values()), ws, target); wild.append(b); rem.remove(b)
        return self.order(win, ws, target) + wild, win


class Checker:
    def __init__(self, games_csv, season=2026):
        g = pd.read_csv(games_csv, low_memory=False); g = g[(g.season == season) & (g.game_type == "REG")]
        self.done, self.left = [], []
        for x in g.sort_values(["gameday", "gametime"]).itertuples():
            if pd.notna(x.home_score) and pd.notna(x.away_score):
                self.done.append((x.home_team, x.away_team, "W" if x.home_score > x.away_score else "L" if x.home_score < x.away_score else "T"))
            else: self.left.append((x.home_team, x.away_team, int(x.week)))
        self.week = min(w for *_, w in self.left)

    def fixed(self, scenario):
        """[(team, 'win or tie')] -> {this week's game: allowed home results}."""
        out = {}
        for t, words in scenario:
            i = next(i for i, (h, a, w) in enumerate(self.left) if w == self.week and t in (h, a))
            ok = {WORDS[w] for w in words.split(" or ")}
            if self.left[i][1] == t: ok = {FLIP[r] for r in ok}
            out[i] = sorted(ok & set(out.get(i, "WLT")))
            assert out[i], f"{scenario} contradicts itself"
        return out

    def counterexample(self, team, goal, scenario=(), n=3000, seed=1):
        rnd = random.Random(seed); fix = self.fixed(scenario)
        for _ in range(n):
            luck = {t: rnd.random() for t in DOF}; res = []; bad = rnd.choice((.6, .85, 1))
            for i, (h, a, _w) in enumerate(self.left):
                if i in fix: r = rnd.choice(fix[i])
                elif rnd.random() < .03: r = "T"
                elif team in (h, a) and rnd.random() < bad: r = "L" if h == team else "W"
                else: r = "W" if rnd.random() * (luck[h] + luck[a]) < luck[h] else "L"
                res.append((h, a, r))
            sd, win = Finish(self.done + res).seeds(conf(team), team)
            if not {"berth": team in sd, "division": team in win, "seed1": sd[0] == team}[goal]: return res
        return None
