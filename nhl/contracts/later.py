"""What a player is likely to be when his next deal starts: is he still in the league, and how good is he by then.

python3 nhl/contracts/later.py --learn     refits both parts on every NHL season since 2005-06 and writes later.json (after fetch_seasons.py, in July)
python3 nhl/contracts/later.py --odds      the odds as the card sees them, partway through a season, on seasons they never learned from
python3 nhl/contracts/later.py --test      learn from seasons through 2016, check on what happened after

still(): the chance he plays 10 or more NHL games in the season the deal starts, or in a later one.
aged():  his expected play when the deal starts, given he is still in the league. Skaters move in rank at their position; goalies in starts,
         save percentage and goals saved above expected.
Both learn from every player's form after each season (last four seasons, recent ones counting more, as in resign.py) against what he was one to eight
years later. Whitepaper: docs/whitepapers/nhl-resign-cost.md.
"""
import json, pathlib, sys
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent
SHORT = {2012: 48, 2019: 70, 2020: 56}        # games on the schedule in seasons cut short; otherwise 82, and 84 from 2026-27
slate = lambda y: SHORT.get(y, 84 if y >= 2026 else 82)
AGES, REACH, PULL, FLAT = (24, 28, 32, 35, 38), 8, .8, 200     # ages where the yearly change may bend; most years ahead learned; how much of a gap from average survives a year; the rank curve's bend in resign.py
TWICE = {"F": 1, "D": 2}                       # a league dresses half as many defensemen as forwards


def exposure(age, k):
    """Years spent past each bend between now and then, age being his age when the first of the k years starts."""
    age, k = np.asarray(age, float), np.asarray(k, float); steps = np.arange(int(np.ceil(k.max())) if k.size else 0)
    part = np.clip(k[..., None] - steps, 0, 1)                                 # the last step can be a part of a year
    return [(part * np.clip(age[..., None] + steps - b, 0, None)).sum(-1) for b in AGES]


def change_inputs(z, D, age, k): return np.stack([k, *exposure(age, k), (1 - PULL ** k) * z, 1 - PULL ** k, k * D], -1)


def stay_inputs(z, D, age, k):
    then = age + k
    return np.stack([k, np.log(k), z, z ** 2, D, *exposure(age, k), np.clip(then - 30, 0, None), np.clip(then - 35, 0, None), z * k, z * np.clip(then - 34, 0, None)], -1)


def spot(rank, G): return np.log(np.asarray(rank, float) * TWICE[G] + FLAT) - 6


# ---- learning ----
def seasons(): return pd.read_csv(HERE / "seasons.csv.gz", parse_dates=["born"])


def form(C, s, G, W, R):
    """Every player active in season s, on his form after it: skaters' rank, or a goalie's starts and save percentage."""
    d = C[(C.season <= s) & (C.season > s - 4) & (C.G == G)]; w = .5 ** (s - d.season); sched = sum(.5 ** (s - y) * slate(y) for y in range(s - 3, s + 1)); act = d[d.season == s].player_id
    if G == "G":
        shots = d.gp * 28.; g = pd.DataFrame(dict(p=d.player_id, starts=w * d.starts, n=w * shots, sv=w * shots * d.sv_pct.fillna(.9))).groupby("p").sum(); league = g.sv.sum() / g.n.sum()
        return pd.DataFrame(dict(starts=g.starts / sched, sv=(g.sv + league * R.K * 28) / (g.n + R.K * 28) - league)).loc[act]
    A = R.AVG[G]; g = pd.DataFrame(dict(p=d.player_id, n=w * d.gp, g=w * d.goals, a=w * d.assists, t=w * d.gp * d.toi * 60)).groupby("p").sum(); n = g.n + R.K; goals = ((g.g + A["g"] * R.K) / n) ** .5
    v = pd.Series(np.c_[goals, ((g.a + A["a"] * R.K) / n) ** .5, goals, (g.t + A["toi"] * R.K) / n / 1000, (g.n / sched).clip(0, 1.1)] @ W[G], g.index); a = np.sort(v[act])   # goals stand in for expected goals, which start in 2021-22
    return pd.DataFrame(dict(rank=len(a) - np.searchsorted(a, v[act], side="right") + 1), act.values)


def pairs():
    """One row per player, season and years ahead: his form then, his form later (blank if he was gone) and whether he was still in the league."""
    import resign as R
    C = seasons(); W = R.weights(R.signings()); end = int(C.season.max()) - 1; born = C.drop_duplicates("player_id").set_index("player_id").born; final = C[C.gp >= 10].groupby("player_id").season.max(); out = []
    for G in "FDG":
        F = {s: form(C, s, G, W, R) for s in range(2005, end + 1)}
        for s in range(2007, end):
            a = F[s]; age = (pd.Timestamp(s + 1, 7, 1) - born[a.index]).dt.days / 365.25
            for k in range(1, min(REACH, end - s) + 1): out.append(a.join(F[s + k], rsuffix="2").assign(G=G, s=s, k=k, age=age, stay=(final.reindex(a.index).fillna(0) >= s + k) * 1., player_id=a.index))
    X = pd.concat(out, ignore_index=True); X["D"] = (X.G == "D") * 1.; sk = X.G != "G"
    for c in ("", "2"): X.loc[sk, "z" + c] = np.log(X["rank" + c] * X.G.map(TWICE) + FLAT) - 6
    X.loc[~sk, "z"] = X.starts[~sk]
    X["known"] = X.s + X.k < end                                               # the newest season can't yet show who comes back in a later one
    return X


DAYS = ("11-15", "12-23", "02-01", "03-15")    # days of the season the odds are checked and corrected on


def replays():
    """The card's own view, replayed: everyone who had played that season by each of DAYS since 2021-22, with whether he was still in the league later."""
    import resign as R
    C = seasons(); W = R.weights(R.signings()); end = int(C.season.max()) - 1; B = C.drop_duplicates("player_id").set_index("player_id").born; final = C[C.gp >= 10].groupby("player_id").season.max(); out = []
    for s in range(2021, end - 1):
        for day in DAYS:
            for G, v in R.this_season(W, f"{s + (day < '09')}-{day}").items():
                v = v[v.index.isin(B.index)]; age = (pd.Timestamp(s + 1, 7, 1) - B[v.index]).dt.days.values / 365.25
                for k in range(1, end - s): out.append(pd.DataFrame(dict(player_id=v.index, G=G, s=s, day=day, k=k, age=age, z=v.values if G == "G" else spot(v.values, G), D=(G == "D") * 1., stay=(final.reindex(v.index).fillna(0).values >= s + k) * 1.)))
    return pd.concat(out, ignore_index=True)


def correct(M, Q):
    """Totals by season say too few last: they count late call-ups, and the league has since grown to 32 teams. Two numbers per group fix the odds on the replays."""
    from sklearn.linear_model import LogisticRegression
    for name, q in (("skaters", Q[Q.G != "G"]), ("goalies", Q[Q.G == "G"])):
        p = still(q.z.values, q.D.values, q.age.values, q.k.values, M, name == "goalies"); m = LogisticRegression(C=1e6).fit(np.log(p / (1 - p))[:, None], q.stay); a, b = float(m.intercept_[0]), float(m.coef_[0, 0])
        old = M[name]["stay"]; M[name]["stay"] = [a + b * old[0], *(b * x for x in old[1:])]; M[name]["correction"] = [round(a, 3), round(b, 3)]
    return M


def learn(X):
    from sklearn.linear_model import LinearRegression, LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    M = {}
    for name, q in (("skaters", X[X.G != "G"]), ("goalies", X[X.G == "G"])):
        t = q[q.known]; m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)).fit(stay_inputs(*(t[c].values for c in ("z", "D", "age", "k"))), t.stay); s, l = m[0], m[1]; b = l.coef_[0] / s.scale_
        M[name] = dict(stay=[float(l.intercept_[0] - b @ s.mean_), *map(float, b)], change={})
        for a, c in (("z", "z2"),) if name == "skaters" else (("starts", "starts2"), ("sv", "sv2")):
            t = q[q[c].notna()]; M[name]["change"][a] = [float(x) for x in LinearRegression(fit_intercept=False).fit(change_inputs(*(t[x].values for x in (a, "D", "age", "k"))), t[c] - t[a]).coef_]
    return M


_M = None


def model():
    global _M
    _M = _M or json.loads((HERE / "later.json").read_text()); return _M


# ---- using it ----
def still(z, D, age, k, M=None, goalie=False):
    """Chance he is in the league k seasons on. age: when the first of those seasons starts. z: spot(rank), or a goalie's share of the starts."""
    z, D, age, k = np.broadcast_arrays(*(np.asarray(x, float) for x in (z, D, age, k))); b = np.array((M or model())["goalies" if goalie else "skaters"]["stay"]); e = b[0] + stay_inputs(z, D, age, k) @ b[1:]
    return 1 / (1 + np.exp(-e))


def change(z, D, age, years, M=None, part=None):
    z, D, age, years = np.broadcast_arrays(*(np.asarray(x, float) for x in (z, D, age, years))); return change_inputs(z, D, age, years) @ np.array((M or model())["goalies" if part else "skaters"]["change"][part or "z"])


def aged_rank(rank, G, age, years):
    """His expected rank that many years on, if he is still playing. age: his age now."""
    z = spot(rank, G); return float(max((np.exp(z + change(z, G == "D", age, years) + 6) - FLAT) / TWICE[G], 1.))


def test_odds():
    """Learn from seasons through 2021, correct on the replays that had finished by 2023, check on the replays after; and the other way round."""
    X = pairs(); Q = replays(); base = lambda: learn(X[X.s + X.k <= 2021].assign(known=True)); g = np.random.default_rng(0)
    for label, a, b in (("later seasons", Q[(Q.s <= 2022) & (Q.s + Q.k <= 2023)], Q[Q.s >= 2023]), ("earlier seasons", Q[Q.s >= 2023], Q[Q.s <= 2022])):
        raw, M = base(), correct(base(), a)
        for name, q in (("skaters", b[b.G != "G"]), ("goalies", b[b.G == "G"])):
            p0, p = (still(q.z.values, q.D.values, q.age.values, q.k.values, m, name == "goalies") for m in (raw, M)); print(f"checked on {label}, {name}: {len(q)} cases, Brier {np.mean((p0 - q.stay) ** 2):.4f} before the correction, {np.mean((p - q.stay) ** 2):.4f} after {M[name]['correction']}")
            for what, m in (("all", p > 0), ("under 20%", p < .2), ("20 to 35%", (p >= .2) & (p < .35)), ("35 to 50%", (p >= .35) & (p < .5)), ("50 to 65%", (p >= .5) & (p < .65)), ("65 to 80%", (p >= .65) & (p < .8)), ("80%+", p >= .8), ("under 50%", p < .5), ("under 50%, 34+", (p < .5) & (q.age + q.k - 1 >= 34).values), ("under 50%, next season", (p < .5) & (q.k == 1).values)):
                if m.sum() < 20: continue
                u = q[m].groupby("player_id").stay.agg(["sum", "size"]); t = [(lambda z: z["sum"].sum() / z["size"].sum())(u.iloc[g.integers(0, len(u), len(u))]) for _ in range(400)]; lo, hi = np.percentile(t, [2.5, 97.5])
                print(f"   {what}: {m.sum()} cases, {len(u)} players, said {p[m].mean():.0%}, happened {q.stay[m].mean():.0%} [{lo:.0%}, {hi:.0%}]")


def test():
    X = pairs(); cut = 2016; M = learn(X[(X.s + X.k <= cut)].assign(known=True)); T = X[X.s >= cut]
    for name, q in (("skaters", T[T.G != "G"]), ("goalies", T[T.G == "G"])):
        t = q[q.known]; p = still(t.z.values, t.D.values, t.age.values, t.k.values, M, name == "goalies"); old = (t.age + t.k >= 36).values
        print(f"{name}, still playing: {len(t)} cases, Brier {np.mean((p - t.stay) ** 2):.3f} (same chance for everyone at that distance {np.mean((t.stay - t.groupby('k').stay.transform('mean')) ** 2):.3f}); 36 and older: said {p[old].mean():.0%}, happened {t.stay[old].mean():.0%} of {old.sum()}")
        print(pd.DataFrame(dict(said=p, happened=t.stay.values)).groupby(pd.cut(p, np.linspace(0, 1, 11))).agg(n=("said", "size"), said=("said", "mean"), happened=("happened", "mean")).round(2).T.to_string())
        for a in M[name]["change"]:
            t = q[q[a + "2"].notna()]; y = (t[a + "2"] - t[a]).values; e = y - change(t[a].values, t.D.values, t.age.values, t.k.values, M, None if name == "skaters" else a); old = (t.age + t.k >= 34).values
            print(f"{name}, {a}: squared miss if nothing changes {np.mean(y ** 2):.3g}, aged {np.mean(e ** 2):.3g}; 34 and older {np.mean(y[old] ** 2):.3g}, {np.mean(e[old] ** 2):.3g}; average move left over there {np.mean(e[old]):+.4f} of {np.mean(y[old]):+.4f}")


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    if "--odds" in sys.argv: test_odds()
    elif "--test" in sys.argv: test()
    elif "--learn" in sys.argv: (HERE / "later.json").write_text(json.dumps(correct(learn(pairs()), replays()), indent=1) + "\n"); print("wrote later.json")
    else: print(__doc__)
