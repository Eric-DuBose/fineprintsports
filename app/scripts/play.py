"""Numbers for the two games in the Play tab: python3 app/scripts/play.py [--stub]

Writes app/src/data/play.json (git-ignored, like the rest of src/data). Runs the NHL pregame model's own inputs
(nhl/game/pregame_v3.py); nothing here posts or changes a model. About a minute.

fantasy  Every finished NHL night since START: each skater's projection going in and what he deserved. The score is his
         own expected goals (empty nets and shootouts left out) times 10, so there are no weights to argue about. The
         projection is the same shrinkage the pregame model uses for a skater's value (P["pv_k"], ["pv_w"], ["pv_rep"]).
         Goalies are left out on purpose: one night of saves swings far more than six skaters do (docs/whitepapers/
         app-play-games.md).
         o is each team's rank in chances allowed per game before that night, 1 the most: our picker ignores it.
model    Every game since 2022-23 with ten home-minus-away gaps known before the puck dropped, each divided by its
         spread over the practice seasons and turned so that positive helps the home team, plus our own pregame
         chance, refit each day on earlier dates only.
"""
import argparse, json, pathlib, sys

APP = pathlib.Path(__file__).resolve().parents[1]
OUT = APP / "src/data/play.json"
START, NEXT_DAYS, F_KEEP, D_KEEP = "2026-11-30", 3, 9, 4
PRACTICE, EXAM = (20222023, 20232024, 20242025), 20252026
STATS = [   # key, input, sign that helps the home team, name, what it is
    ("xg", "xg_gap", 1, "Shot quality", "Who gets the better chances at five on five."),
    ("gk", "gk_gap", 1, "Goalie", "Goals the starter saves beyond what his shots were worth."),
    ("st", "st_gap", 1, "Special teams", "Chances made and allowed on power plays and penalty kills."),
    ("lv", "lu_lvl_gap", 1, "Roster talent", "What tonight's skaters usually produce, added up."),
    ("lu", "lu_gap", 1, "Who's missing", "Tonight's lineup against the team's usual one."),
    ("pt", "pts_gap", 1, "Record", "Share of the points won so far."),
    ("fn", "fin_gap", 1, "Finishing", "Goals scored and allowed beyond what the chances were worth."),
    ("bb", "b2b_gap", -1, "Back-to-back", "Played last night."),
    ("rs", "rest_gap", 1, "Rest", "Days off before the game, up to three."),
    ("tz", "tz_gap", -1, "Travel", "Time zones crossed since the last game."),
]
ap = argparse.ArgumentParser(); ap.add_argument("--stub", action="store_true"); ap.add_argument("--check", action="store_true", help="test the fantasy scoring on past seasons and print it"); A = ap.parse_args()
OUT.parent.mkdir(parents=True, exist_ok=True)
if A.stub:
    OUT.write_text(json.dumps(dict(fantasy=dict(nights=[]), model=dict(stats=[], seasons={}, now=[], next=[], practice=[], exam=0)))); raise SystemExit

sys.path.insert(0, str(APP.parent / "nhl/game"))
import numpy as np, pandas as pd
import pregame_v3 as V

B = V.build(); F = V.features_v3(B); G = B["G"]
F["house"] = V.walk_forward(F, V.SHIP)
name = lambda i: V.ID[int(i)]


# ---------- fantasy
def projections(sk, c="ixg", p=V.P):
    d = sk.sort_values(["player_id", "t"]); g = d.groupby(["player_id", "season"])[c]
    tot = g.agg(["sum", "size"]); last = [(a, b - 10001) for a, b in zip(d.player_id, d.season)]
    ls, ln = (tot[k].reindex(last).fillna(0).values for k in ("sum", "size"))
    mu = d.groupby(["season", "isd"])[c].mean()
    m = np.array([p["pv_rep"] * mu.get((s - 10001, i), mu[(s, i)]) for s, i in zip(d.season, d.isd)])
    v = (g.cumsum() - d[c] + p["pv_w"] * ls + p["pv_k"] * m) / (g.cumcount() + p["pv_w"] * ln + p["pv_k"])
    return v.reindex(sk.index)


def skater_nights(B):
    sh, LU = B["sh"], B["LU"]
    ix = sh[(sh.period_type != "SO") & ~sh.empty_net].groupby(["game_id", "p1"]).xg.sum().rename("ixg")
    sk = LU[LU.pos != "G"].merge(B["G"][["gid", "season", "day", "t", "h", "a", "hw"]], left_on="game_id", right_on="gid")
    sk = sk.join(ix, on=["game_id", "player_id"]); sk["ixg"] = sk.ixg.fillna(0.0); sk["isd"] = (sk.pos == "D").astype(int)
    sk["proj"] = projections(sk)
    # chances the opponent has allowed this season, before tonight: per game to skaters, and that against the league so far
    sk["opp_id"] = np.where(sk.team_id == sk.h, sk.a, sk.h)
    tg = sk.groupby(["season", "day", "game_id", "opp_id"]).ixg.sum().reset_index().sort_values(["day", "game_id"]); g = tg.groupby(["season", "opp_id"]).ixg
    n, lg = g.cumcount(), tg.groupby("season").ixg.transform(lambda x: x.shift().expanding().mean())
    tg["opp_n"], tg["allowed"] = n, (g.cumsum() - tg.ixg) / n.where(n > 0)
    k = 20; tg["soft"] = ((n * tg.allowed.fillna(0) + k * lg) / (n + k) / lg).fillna(1.0)
    return sk.merge(tg[["game_id", "opp_id", "opp_n", "allowed", "soft"]], on=["game_id", "opp_id"], how="left")


def check(sk, draws=20, seed=1):
    """Does the better lineup win? Best projections against random lineups from the top half, on past nights."""
    sk = sk[sk.season.isin((20232024, 20242025, 20252026))]; rng = np.random.default_rng(seed)
    for title, val in (("deserved", "ixg"), ("goals", "goals")):
        win = []
        for _, q in sk.groupby("day"):
            if q.gid.nunique() < 4: continue
            f, d = q[q.isd == 0], q[q.isd == 1]; best = f.nlargest(4, "proj")[val].sum() + d.nlargest(2, "proj")[val].sum()
            F_, D_ = f.nlargest(max(12, len(f) // 2), "proj")[val].values, d.nlargest(max(6, len(d) // 2), "proj")[val].values
            o = [F_[rng.choice(len(F_), 4, False)].sum() + D_[rng.choice(len(D_), 2, False)].sum() for _ in range(draws)]
            win.append(np.mean([(best > x) + .5 * (best == x) for x in o]))
        k = sk.assign(k=sk.groupby(["player_id", "season"]).cumcount() % 2).groupby(["player_id", "season", "k"])[val].agg(["mean", "size"]).unstack()
        k = k[k[("size", 0)] >= 20]
        print(f"{title:9s} best projections win {np.mean(win):.3f} +/- {1.96 * np.std(win) / len(win) ** .5:.3f} over {len(win)} nights; odd games against even games r = {k[('mean', 0)].corr(k[('mean', 1)]):.2f}")
    # does knowing the opponent beat our picker, which ignores it? Same burn rule, whole weeks.
    sk["adj"] = sk.proj * sk.soft; sk["wk"] = sk.day.dt.to_period("W"); res = {"proj": [], "adj": []}
    for by in res:
        for _, w in sk.groupby("wk"):
            gone = set()
            for _, q in w.groupby("day"):
                q = q[~q.player_id.isin(gone)]; L = pd.concat([q[q.isd == 0].nlargest(4, by), q[q.isd == 1].nlargest(2, by)]); gone |= set(L.player_id); res[by].append(L.ixg.sum() * 10)
    a, b = (np.array(res[k]) for k in ("adj", "proj")); d = (a - b)[a != b]
    print(f"picking by opponent too: {d.mean():+.2f} points a night +/- {1.96 * d.std() / len(d) ** .5:.2f} against our picker, wins {np.mean(d > 0):.3f} of {len(d)} nights where the lineups differ")


def main():
    sk = skater_nights(B)
    if A.check: return check(sk)
    has = set(B["sh"].game_id.unique()); nights = []; cur_s = sk[sk.season == sk.season.max()]
    team_g = cur_s.groupby(["opp_id", "game_id", "day"]).ixg.sum().reset_index()
    for d, q in sk[sk.day >= START].groupby("day"):
        slate = G[G.day == d]
        if slate.hw.isna().any() or not set(slate.gid) <= has: continue      # a night counts once every game is in
        rows = []
        for (gid, tm, isd), x in q.groupby(["gid", "team_id", "isd"]):
            for r in x.nlargest(D_KEEP if isd else F_KEEP, "proj").itertuples():
                home = r.team_id == r.h
                rows.append([int(r.player_id), r.name, name(tm), name(r.a if home else r.h), int(home), "D" if isd else "F", round(r.proj * 10, 2), round(r.ixg * 10, 2), int(r.goals)])
        soft = team_g[team_g.day < d].groupby("opp_id").ixg.mean().rank(ascending=False, method="first").astype(int)      # 1 = gives up the most
        nights.append(dict(d=str(d.date()), o={name(t): int(k) for t, k in soft.items()}, g=[[name(a), name(h)] for a, h in zip(slate.a, slate.h)], p=sorted(rows, key=lambda r: -r[6])))

    cols = [s[1] for s in STATS]
    ok = F[cols].notna().all(axis=1) & (F.n_h >= V.MIN_N) & (F.n_a >= V.MIN_N) & F.house.notna()
    sd = F[ok & F.season.isin(PRACTICE)][cols].std()
    Z = (F[cols] / sd * [s[2] for s in STATS]).clip(-9, 9).mul(100).round()
    row = lambda i: [int(v) for v in Z.loc[i]]
    done = F[ok & F.hw.notna()]
    seasons = {str(s): [[int(r.hw), round(r.house * 1000), *row(r.Index)] for r in done[done.season == s].itertuples()] for s in (*PRACTICE, EXAM)}
    cur = done[done.season == done.season.max()]
    now = [[str(r.day.date()), name(r.a), name(r.h), int(r.ag), int(r.hg), round(r.house * 1000), *row(r.Index)] for r in cur.itertuples()]
    first = F[F.hw.isna()].day.min(); ahead = F[F.hw.isna() & (F.day < first + pd.Timedelta(days=NEXT_DAYS)) & F[cols].notna().all(axis=1)]
    m, _ = V.fit(F, V.SHIP); ph = m.predict(ahead[V.SHIP].values)
    nxt = [[str(r.day.date()), name(r.a), name(r.h), round(p * 1000), *row(r.Index)] for r, p in zip(ahead.itertuples(), ph)]
    OUT.write_text(json.dumps(dict(fantasy=dict(nights=nights), model=dict(stats=[dict(k=k, n=n, w=w) for k, _, _, n, w in STATS], practice=[str(s) for s in PRACTICE], exam=str(EXAM), seasons=seasons, now=now, next=nxt)), separators=(",", ":")))
    print(f"play {OUT.stat().st_size / 1024:.0f} KB, {len(nights)} nights, {sum(map(len, seasons.values()))} past games, {len(now)} this season, {len(nxt)} ahead")


if __name__ == "__main__":
    main()
