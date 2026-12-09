"""Seeding check for model 27: replay finished seasons' final regular-season results through both seeding codes
and compare with the real playoff field.

    python nfl/review/sim_seeding.py         # seconds; prints a table per season

* nfl/sim.py seeds()       (seeds inside the simulation: playoff, division, #1 seed odds; seeds_for() before Dec 9 2026)
* nfl/weekly.py seed()     (the seed badges on the Tuesday standings and Wednesday preview; a wrapper over sim.py)
The real field comes from the playoff games in nfl/raw/games.csv: the team in the divisional round that played no
wild-card game is the #1 seed, wild-card hosts are seeds 2-4 and their opponents 7, 6 and 5 (2 hosts 7, 3 hosts 6,
4 hosts 5), so each wild-card pairing pins the seeds down exactly.
"""
import sys, json
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import games, TMP, NFL  # noqa: E402
import sim as S  # noqa: E402
import weekly as WK  # noqa: E402


def actual_seeds(G, season):
    p = G[(G.season == season) & (G.game_type.isin(["WC", "DIV"]))]
    wc = p[p.game_type == "WC"]; dv = p[p.game_type == "DIV"]
    seeds = {}
    for conf_id, conf in ((0, "AFC"), (1, "NFC")):
        inconf = lambda t: S.CONF_ID[S.IX[t]] == conf_id
        w = wc[wc.home_team.map(inconf)]
        one = [t for t in set(dv.home_team) | set(dv.away_team) if inconf(t) and t not in set(w.home_team) | set(w.away_team)]
        assert len(one) == 1, (season, conf, one)
        seeds[one[0]] = 1
        # among hosts: order by pairing is not visible directly; record decides 2-4 except ties, so read it from the
        # divisional round: #1 hosts the lowest remaining seed. Keep the pairings and resolve with records below.
        for x in w.itertuples():
            seeds[x.home_team] = ("host", x.away_team)
    return seeds


def standings_arrays(G, season):
    d = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna()]
    wins = np.zeros(32); ties = np.zeros(32); W = np.zeros((32, 32)); dw = np.zeros(32); dl = np.zeros(32); cw = np.zeros(32); cl = np.zeros(32)
    pf = np.zeros(32); pa = np.zeros(32)
    for x in d.itertuples():
        h, a = S.IX[x.home_team], S.IX[x.away_team]
        for me, op, f_, a_ in ((h, a, x.home_score, x.away_score), (a, h, x.away_score, x.home_score)):
            pf[me] += f_; pa[me] += a_
            if f_ > a_:
                wins[me] += 1; W[me, op] += 1
                if S.DIV_ID[me] == S.DIV_ID[op]: dw[me] += 1
                if S.CONF_ID[me] == S.CONF_ID[op]: cw[me] += 1
            elif f_ < a_:
                if S.DIV_ID[me] == S.DIV_ID[op]: dl[me] += 1
                if S.CONF_ID[me] == S.CONF_ID[op]: cl[me] += 1
            else:
                ties[me] += 1
    gp = np.bincount(np.r_[d.home_team.map(S.IX), d.away_team.map(S.IX)], minlength=32)
    return wins, ties, W, dw, dl, cw, cl, pf - pa, gp


def main():
    G = games()
    out = {}
    for season in range(2020, 2026):
        A = actual_seeds(G, season)
        wins, ties, W, dw, dl, cw, cl, pdiff, gp = standings_arrays(G, season)
        d = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna()]
        st = S.Standings.from_games(d.home_team.map(S.IX), d.away_team.map(S.IX), d.home_score, d.away_score)
        sim_seed = S.seeds(st)   # Dec 9 2026: the full NFL procedure (was seeds_for, the simplified chain)
        sim_by = {S.TEAMS[i]: s for i, s in sim_seed.items()}
        # weekly.py seed() on the same games
        g = WK.load(str(NFL / "raw/games.csv"), season)
        rec = WK.records(g); WK.seed(rec)
        wk_by = {t: R["seed"] for t, R in rec.items() if R["seed"] and R["seed"] <= 7}
        # actual seeds: #1 from the bye; wild-card pairs (host, visitor) must be (2,7), (3,6) or (4,5)
        res = {}
        for name, by in (("sim.seeds", sim_by), ("weekly.seed", wk_by)):
            field_ok = set(by) == set(A) | {v[1] for v in A.values() if isinstance(v, tuple)}
            one_ok = all(by.get(t) == 1 for t, v in A.items() if v == 1)
            pairs_ok = all(by.get(t, 0) + by.get(v[1], 0) == 9 and by.get(t, 9) < by.get(v[1], 0) for t, v in A.items() if isinstance(v, tuple))
            wrong = sorted([f"{t}: model {by.get(t)}" for t, v in A.items() if (v == 1 and by.get(t) != 1)] +
                           [f"{t} vs {v[1]}: model {by.get(t)} vs {by.get(v[1])}" for t, v in A.items() if isinstance(v, tuple)
                            and not (by.get(t, 0) + by.get(v[1], 0) == 9 and by.get(t, 9) < by.get(v[1], 0))])
            res[name] = {"field": field_ok, "seed1": one_ok, "wildcard_pairings": pairs_ok, "wrong": wrong}
        res["games_per_team"] = sorted(set(gp.tolist()))
        out[season] = res
        print(season, json.dumps(res))
    json.dump(out, open(TMP / "sim_seeding.json", "w"), indent=1)


if __name__ == "__main__":
    main()
