"""A fuller implementation of the NFL's published tiebreaking procedures, written for the review to measure how far the
simplified chain in nfl/sim.py and nfl/weekly.py is from the real seeding.

Division ties: head-to-head, division record, common games, conference record, strength of victory, strength of
schedule, combined conference and league rank in points scored and allowed, net points in common games, net points.
Wild-card and division-winner ties: only the top remaining team of each division takes part (the division tiebreaker
decides which), then head-to-head (only a sweep counts when three or more teams are tied), conference record, common
games (at least four), strength of victory, strength of schedule, combined ranks, net points in conference games, net points.
When a step separates some teams but leaves two or more tied, the two-team or multi-team procedure restarts from its
first step, and after each team is placed the rest start over, as the league's rules say.
Net touchdowns and the coin toss are replaced by team index (deterministic).

    python nfl/review/nfl_tiebreak.py     # replays 2020-2025 final standings against the real seeds
"""
import sys, json
import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import games, TMP  # noqa: E402
import sim as S  # noqa: E402


class Season:
    def __init__(self, games_list):
        n = 32
        self.W = np.zeros((n, n)); self.T = np.zeros((n, n)); self.G = np.zeros((n, n))
        self.PFm = np.zeros((n, n)); self.PAm = np.zeros((n, n))
        for h, a, hs, as_ in games_list:
            self.G[h, a] += 1; self.G[a, h] += 1
            self.PFm[h, a] += hs; self.PAm[h, a] += as_; self.PFm[a, h] += as_; self.PAm[a, h] += hs
            if hs > as_: self.W[h, a] += 1
            elif as_ > hs: self.W[a, h] += 1
            else: self.T[h, a] += 1; self.T[a, h] += 1
        self.L = self.W.T
        self.wins = self.W.sum(1); self.ties = self.T.sum(1); self.gp = self.G.sum(1)
        self.pct = (self.wins + self.ties / 2) / np.maximum(self.gp, 1)
        self.PF = self.PFm.sum(1); self.PA = self.PAm.sum(1)
        conf = S.CONF_ID
        self.conf_pf_rank = np.zeros(n); self.conf_pa_rank = np.zeros(n)
        for c in (0, 1):
            m = np.where(conf == c)[0]
            self.conf_pf_rank[m] = _rank(-self.PF[m]); self.conf_pa_rank[m] = _rank(self.PA[m])
        self.all_rank = _rank(-self.PF) + _rank(self.PA)

    def pct_vs(self, i, opps):
        w = sum(self.W[i, j] for j in opps); l = sum(self.L[i, j] for j in opps); t = sum(self.T[i, j] for j in opps)
        return (w + t / 2) / (w + l + t) if w + l + t else None

    def sov(self, i):
        beaten = [(j, self.W[i, j]) for j in range(32) if self.W[i, j]]
        num = sum(k * (self.wins[j] + self.ties[j] / 2) for j, k in beaten); den = sum(k * self.gp[j] for j, k in beaten)
        return num / den if den else 0.0

    def sos(self, i):
        num = sum(self.G[i, j] * (self.wins[j] + self.ties[j] / 2) for j in range(32)); den = sum(self.G[i, j] * self.gp[j] for j in range(32))
        return num / den if den else 0.0


def _rank(v):
    """1 = best (smallest value), ties share the lower rank number (NFL: 'combined ranking')."""
    order = np.argsort(v, kind="stable"); r = np.empty(len(v))
    vals = np.asarray(v)[order]
    cur = 1
    for k, idx in enumerate(order):
        if k and vals[k] != vals[k - 1]: cur = k + 1
        r[idx] = cur
    return r


def _steps(sn, grp, division):
    """Yield one value per team for each tiebreak step, larger = better. grp: list of team indices."""
    def common():
        opp = [set(np.where(sn.G[i] > 0)[0]) - set(grp) for i in grp]
        c = set.intersection(*opp) if opp else set()
        return c
    h2h_multi = len(grp) > 2
    # 1. head-to-head
    if division or not h2h_multi:
        yield {i: sn.pct_vs(i, [j for j in grp if j != i]) for i in grp} if all(sn.pct_vs(i, [j for j in grp if j != i]) is not None for i in grp) else None
    else:  # sweep rule for 3+ wild-card teams
        played_all = lambda i: all(sn.G[i, j] > 0 for j in grp if j != i)
        sweep = {i: (1 if played_all(i) and all(sn.W[i, j] >= sn.G[i, j] for j in grp if j != i) else
                     -1 if played_all(i) and all(sn.L[i, j] >= sn.G[i, j] for j in grp if j != i) else 0) for i in grp}
        yield sweep if any(v != 0 for v in sweep.values()) else None
    divs = [j for j in range(32)]
    if division:
        yield {i: sn.pct_vs(i, [j for j in divs if S.DIV_ID[j] == S.DIV_ID[i] and j != i]) or 0 for i in grp}
        c = common(); yield {i: sn.pct_vs(i, c) or 0 for i in grp} if c else None
        yield {i: sn.pct_vs(i, [j for j in divs if S.CONF_ID[j] == S.CONF_ID[i] and j != i]) or 0 for i in grp}
    else:
        yield {i: sn.pct_vs(i, [j for j in divs if S.CONF_ID[j] == S.CONF_ID[i] and j != i]) or 0 for i in grp}
        c = common()
        ok = c and all(sum(sn.G[i, j] for j in c) >= 4 for i in grp)
        yield {i: sn.pct_vs(i, c) or 0 for i in grp} if ok else None
    yield {i: sn.sov(i) for i in grp}
    yield {i: sn.sos(i) for i in grp}
    yield {i: -(sn.conf_pf_rank[i] + sn.conf_pa_rank[i]) for i in grp}
    yield {i: -sn.all_rank[i] for i in grp}
    if division:
        c = common(); yield {i: sum(sn.PFm[i, j] - sn.PAm[i, j] for j in c) for i in grp} if c else None
    else:
        yield {i: sum(sn.PFm[i, j] - sn.PAm[i, j] for j in range(32) if S.CONF_ID[j] == S.CONF_ID[i]) for i in grp}
    yield {i: sn.PF[i] - sn.PA[i] for i in grp}
    yield {i: -i for i in grp}


def best_of(sn, grp, division):
    grp = list(grp)
    while len(grp) > 1:
        n0 = len(grp)
        for v in _steps(sn, grp, division):
            if v is None: continue
            top = max(v.values())
            keep = [i for i in grp if abs(v[i] - top) < 1e-12]
            if len(keep) < len(grp):
                grp = keep
                break  # restart from step 1 with the smaller group (two-team or multi-team procedure)
        if len(grp) == n0: return grp[0]
    return grp[0]


def order(sn, teams, division):
    teams = sorted(teams, key=lambda i: -sn.pct[i]); out = []
    while teams:
        top = sn.pct[teams[0]]
        tied = [i for i in teams if sn.pct[i] == top]
        if division:
            b = best_of(sn, tied, True)
        else:  # top team of each division first (division tiebreak), then the wild-card steps
            reps = {}
            for d in sorted({S.DIV_ID[i] for i in tied}):
                same = [i for i in tied if S.DIV_ID[i] == d]
                reps[d] = order(sn, same, True)[0] if len(same) > 1 else same[0]
            r = list(reps.values())
            b = r[0] if len(r) == 1 else best_of(sn, r, False)
        out.append(b); teams.remove(b)
    return out


def seeds(sn):
    seed = {}
    for c in (0, 1):
        winners, rest = [], []
        for d in range(4 * c, 4 * c + 4):
            o = order(sn, [i for i in range(32) if S.DIV_ID[i] == d], True)
            winners.append(o[0]); rest += o[1:]
        w = order(sn, winners, False)
        # wild cards: within a division the division order stands; across divisions the wild-card steps
        wc = order(sn, rest, False)[:3]
        for s, i in enumerate(w + wc, 1): seed[i] = s
    return seed


def main():
    import sim_seeding as SS
    G = games(); out = {}
    for season in range(2020, 2026):
        A = SS.actual_seeds(G, season)
        d = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna()]
        sn = Season([(S.IX[x.home_team], S.IX[x.away_team], x.home_score, x.away_score) for x in d.itertuples()])
        by = {S.TEAMS[i]: s for i, s in seeds(sn).items()}
        field = set(by) == set(A) | {v[1] for v in A.values() if isinstance(v, tuple)}
        wrong = [t for t, v in A.items() if (v == 1 and by.get(t) != 1) or (isinstance(v, tuple) and not (by.get(t, 0) + by.get(v[1], 0) == 9 and by.get(t, 9) < by.get(v[1], 0)))]
        out[season] = {"field": field, "all_seeds_match": field and not wrong, "wrong": wrong}
        print(season, out[season])
    json.dump(out, open(TMP / "nfl_tiebreak.json", "w"), indent=1)


if __name__ == "__main__":
    main()
