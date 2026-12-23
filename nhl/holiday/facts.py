"""Facts behind the NHL Christmas wishes: one block per team, in division standings order, from the committed feed files.

    python3 nhl/holiday/facts.py 2026-12-22        # data through that date -> out/holiday/facts_<date>.json, and prints it
"""
import json, pathlib, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build   # noqa: E402

D = ROOT / "nhl/game/data"
S, P = "20262027", "20252026"


def games(season, through=None):
    g = pd.read_csv(D / f"games_{season}.csv")
    g = g[g.state.isin(["OFF", "FINAL"]) & (g.game_id // 10000 % 100 == 2)]
    return g[g.date <= through] if through else g


def per_team(g):
    """One row per team per game in date order. gf/ga leave out the shootout goal; pts is the standings points."""
    rows = []
    for r in g.sort_values(["date", "game_id"]).itertuples():
        so = r.last_period == "SO"
        for t, f, a, home in ((r.home, r.home_score, r.away_score, 1), (r.away, r.away_score, r.home_score, 0)):
            w = f > a
            rows.append(dict(team=t, opp=r.away if home else r.home, home=home, date=r.date, gf=f - (so and w), ga=a - (so and not w), w=w,
                             ot=r.last_period != "REG", one=abs(f - a) == 1, pts=2 if w else int(r.last_period != "REG")))
    return pd.DataFrame(rows)


def rec(x):
    return f"{int(x.w.sum())}-{int((~x.w & ~x.ot).sum())}-{int((~x.w & x.ot).sum())}"


def facts(day):
    L = per_team(games(S, day)); prev = per_team(games(P))
    gids = set(games(S, day).game_id)
    LU = pd.read_csv(D / f"lineups_{S}.csv.gz"); LU = LU[LU.game_id.isin(gids)]
    lack = gids - set(LU.game_id)
    if lack: raise SystemExit(f"{len(lack)} finished games have no box scores yet")
    G = games(S, day); ids = dict(zip(G.home, G.home_id)); ids.update(zip(G.away, G.away_id))
    T = L.groupby("team").agg(gf=("gf", "mean"), ga=("ga", "mean"))
    rk = lambda s, low=False: s.rank(ascending=low, method="min").astype(int)
    T["gfr"], T["gar"] = rk(T.gf), rk(T.ga, True)
    sys.path.insert(0, str(ROOT / "nhl/game")); import pregame, xg
    ev = xg.load([S]); missing = gids - set(ev.game_id)
    if missing: raise SystemExit(f"{len(missing)} finished games have no events yet: {sorted(missing)[:5]}")
    if set(ev[ev.season == pregame.SEASON].game_id) - gids: raise SystemExit("events run past the day asked for")
    # special teams only, counted as on the Tonight card; that function also wants shot quality, which nothing here prints
    pregame._CACHE.update(ev=ev, T=pd.DataFrame(dict(gid=sorted(gids), xh=1., xa=1.)))
    ts, _ = pregame.team_stats(); PP, PK = (rk(pd.Series({t: v[k][0] for t, v in ts.items()})) for k in ("pp", "pk"))
    sk = LU[LU.pos != "G"]; gk = LU[LU.pos == "G"].fillna(0)
    PL = sk.groupby(["player_id"]).agg(name=("name", "last"), team=("team_id", "last"), teams=("team_id", "nunique"), pos=("pos", "last"), gp=("game_id", "nunique"), g=("goals", "sum"), a=("assists", "sum"))
    PL["p"] = PL.g + PL.a; PL["gr"], PL["pr"] = rk(PL.g), rk(PL.p)
    GK = gk[gk.toi_sec > 0].groupby("player_id").agg(name=("name", "last"), team=("team_id", "last"), gp=("game_id", "nunique"), sa=("shots_against", "sum"), sv=("saves", "sum"), w=("decision", lambda s: (s == "W").sum()))
    GK["pct"] = GK.sv / GK.sa; q = GK[GK.sa >= 400].copy(); q["r"] = rk(q.pct); GK["r"] = q.r
    out = {}
    divs = build.compute(build.load_csv(ROOT / f"data/standings_{day}.csv"))
    for d, tl in divs.items():
        for t in tl:
            k = t["team"]; x = L[L.team == k]; y = prev[prev.team == k].head(len(x)); i = ids[k]
            st = 1
            while st < len(x) and x.w.iloc[-st - 1] == x.w.iloc[-1]: st += 1
            tp = PL[PL.team == i].sort_values(["p", "g"], ascending=False).head(4); tg = PL[PL.team == i].sort_values("g", ascending=False).head(3)
            trip = lambda z: tuple(map(int, rec(z).split("-")))
            raw = dict(rw=t["rw"], gf=T.gf[k], gfr=int(T.gfr[k]), ga=T.ga[k], gar=int(T.gar[k]), pp=ts[k]["pp"][0], ppr=int(PP[k]), pk=ts[k]["pk"][0], pkr=int(PK[k]),
                       w=t["w"], l=t["l"], otl=t["otl"], home=trip(x[x.home == 1]), road=trip(x[x.home == 0]), l10=trip(x.tail(10)), one=trip(x[x.one]), past60=trip(x[x.ot]),
                       won=x.w.iloc[-1], run=st, last=(x.opp.iloc[-1], x.date.iloc[-1], int(x.gf.iloc[-1]), int(x.ga.iloc[-1])),
                       sk={r.name: dict(pos=r.pos, g=int(r.g), a=int(r.a), p=int(r.p), gp=int(r.gp), gr=int(r.gr), pr=int(r.pr)) for r in PL[PL.team == i].sort_values("p", ascending=False).itertuples()},
                       gk={r.name: dict(gp=int(r.gp), w=int(r.w), pct=float(r.pct), r=None if r.r != r.r else int(r.r)) for r in GK[GK.team == i].itertuples()})
            out[k] = dict(raw=raw, name=t["name"], division=d, rank=t["rank"], record=f'{t["w"]}-{t["l"]}-{t["otl"]}', pts=t["pts"], in_now=bool(t["in_off"]),
                          pts_last_year_same_gp=int(y.pts.sum()), last_year_final=int(prev[prev.team == k].pts.sum()),
                          gf=f"{T.gf[k]:.2f} ({T.gfr[k]})", ga=f"{T.ga[k]:.2f} ({T.gar[k]})", pp=f"{ts[k]['pp'][0]:.1f} ({PP[k]})", pk=f"{ts[k]['pk'][0]:.1f} ({PK[k]})", home=rec(x[x.home == 1]), road=rec(x[x.home == 0]), l10=rec(x.tail(10)),
                          streak=("W" if x.w.iloc[-1] else "L") + str(st), one_goal=rec(x[x.one]), past60=rec(x[x.ot]),
                          points=[f"{r.name} {r.pos} {r.g}G {r.a}A {r.p}P in {r.gp} (pts #{r.pr}, goals #{r.gr}){' TRADED' if r.teams > 1 else ''}" for r in tp.itertuples()],
                          goals=[f"{r.name} {r.g}" for r in tg.itertuples()],
                          goalies=[f"{r.name} {r.gp}gp {r.w}W {r.pct:.3f}" + (f" (#{int(r.r)} of {len(q)})" if r.r == r.r else "") for r in GK[GK.team == i].sort_values("gp", ascending=False).head(2).itertuples()])
    return out


if __name__ == "__main__":
    day = sys.argv[1]; F = facts(day)
    p = ROOT / f"out/holiday/facts_{day}.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(F, indent=1, default=str))
    for k, v in F.items(): print(k, json.dumps({a: b for a, b in v.items() if a != "raw"}, default=str, ensure_ascii=False))
