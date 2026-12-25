"""Season report card data for every team: seven graded subjects, the most-used lines and pairs, and every skater on the ice.

    python3 nhl/holiday/season.py 2026-12-22     # after fetch_shifts.py (GitHub Actions) -> out/holiday/season_<date>.json

Grades are on a curve against the other 31 teams. Each subject's z-score turns into a letter with CUTS. The overall grade is half the record and
half the average of the other six, curved again. Subjects: record (points %), scoring (goals a game), control of play (5v5 share of expected goals), defense
(5v5 expected goals allowed a game), goaltending (goals saved above average a game), power play %, penalty kill %. No model decides the record half.
Lines: same three forwards or two defensemen, five-on-five with both goalies in. net60 = expected goals for minus against per 60 minutes together.
Shown: a team's most-used groups with 40 minutes or more together, each player once, current players only.
"""
import bisect, collections, json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import dig, facts as FA   # noqa: E402

CUTS = [(1.6, "A+"), (1.15, "A"), (.8, "A-"), (.5, "B+"), (.2, "B"), (-.05, "B-"), (-.3, "C+"), (-.6, "C"), (-.9, "C-"), (-1.2, "D+"), (-1.6, "D"), (-99, "F")]
SUBJ = [("rec", "Record", 0), ("gf", "Scoring", 0), ("xg5", "Control of play", 0), ("xga", "Defense", 1), ("gsax", "Goaltending", 0), ("pp", "Power play", 0), ("pk", "Penalty kill", 0)]   # 1 = low is good
letter = lambda z: next(g for c, g in CUTS if z >= c)


def special(ev, G):
    """Power-play goals and chances per team per game, counted the way pregame.team_stats() counts them for the Tonight card."""
    sk = lambda s, h: (int(s) // 10 % 10) if h else (int(s) // 100 % 10)
    gk = lambda s, h: (int(s) % 10) if h else (int(s) // 1000 % 10)
    eff = lambda s, h: sk(s, h) - (gk(s, h) == 0)
    pp = lambda s, h: eff(s, h) > eff(s, not h) and not (sk(s, h) == 1 and sk(s, not h) == 0)
    out = []
    ev = ev[ev.period_type != "SO"]; goals = dict(tuple(ev[ev.type == "goal"].groupby("game_id"))); pens = dict(tuple(ev[(ev.type == "penalty") & ev.pen_min.isin([2, 4])].groupby("game_id")))
    for r in G.itertuples():
        gl, pn = goals.get(r.game_id), pens.get(r.game_id)
        if pn is not None: n = pn.groupby(["period", "sec"]).team_id.nunique(); off = set(n[n > 1].index); pn = pn[[(p, s) not in off for p, s in zip(pn.period, pn.sec)]]
        for t, tid, oid, h in ((r.home, r.home_id, r.away_id, True), (r.away, r.away_id, r.home_id, False)):
            z = lambda i, hh: 0 if gl is None else sum(pp(s, hh) for s in gl[gl.team_id == i].situation)
            c = lambda i: 0 if pn is None else int((pn.team_id == i).sum())
            out.append(dict(game_id=r.game_id, team=t, ppg=z(tid, h), ppo=c(oid), pga=z(oid, not h), pko=c(tid)))
    return pd.DataFrame(out)


def lines(day, sh, L, G):
    S = pd.read_csv(ROOT / f"nhl/holiday/data/shifts_{FA.S}.csv.gz"); S = S[S.game_id.isin(set(G.game_id))]
    pos = L.drop_duplicates("player_id", keep="last").set_index("player_id").pos.to_dict()
    S = S[S.player_id.map(pos).isin(["C", "L", "R", "D"])]; per = S.period.clip(upper=4); S = S.assign(a=(per - 1) * 1200 + S.start, b=(per - 1) * 1200 + S.end)
    S = S[(S.b > S.a) & (S.period < 5)].drop_duplicates(["game_id", "player_id", "a", "b"])
    five = sh[(pd.to_numeric(sh.situation, errors="coerce") == 1551) & ~sh.empty_net.astype(bool) & (sh.period < 5)]; five = five.assign(at=(five.period.clip(upper=4) - 1) * 1200 + five.sec)
    shots = dict(tuple(five.groupby("game_id"))); U = collections.defaultdict(lambda: np.zeros(5)); P = collections.defaultdict(lambda: np.zeros(5)); hit = tot = 0
    for r in G.itertuples():
        g = S[S.game_id == r.game_id]
        if g.empty: continue
        cuts = sorted(set(g.a) | set(g.b)); on = {t: [set() for _ in cuts] for t in (r.home, r.away)}   # sets: some reports list a player in two overlapping shifts
        for x in g.itertuples():
            if x.team not in on: continue
            for i in range(bisect.bisect_left(cuts, x.a), bisect.bisect_left(cuts, x.b)): on[x.team][i].add(x.player_id)
        def units(t, i):
            pl = on[t][i]; f = tuple(sorted(p for p in pl if pos[p] != "D")); d = tuple(sorted(p for p in pl if pos[p] == "D"))
            return pl, [("F", f)] * (len(f) == 3) + [("D", d)] * (len(d) == 2)
        for i in range(len(cuts) - 1):
            if len(on[r.home][i]) == 5 == len(on[r.away][i]):
                for t in (r.home, r.away):
                    pl, us = units(t, i)
                    for u in us: U[t, u][0] += cuts[i + 1] - cuts[i]
                    for p in pl: P[t, p][0] += cuts[i + 1] - cuts[i]
        for q in (shots.get(r.game_id).itertuples() if r.game_id in shots else ()):
            i = bisect.bisect_left(cuts, q.at) - 1; tot += 1   # on the ice when a < t <= b
            if i < 0 or i >= len(cuts) - 1: continue
            own = r.home if q.team_id == r.home_id else r.away
            if len(on[r.home][i]) == 5 == len(on[r.away][i]): hit += 1
            for t in (r.home, r.away):
                pl, us = units(t, i)
                if len(pl) != 5: continue
                k = 1 if t == own else 2
                for u in us: U[t, u][k] += q.xg; U[t, u][k + 2] += q.goal
                for p in pl: P[t, p][k] += q.xg; P[t, p][k + 2] += q.goal
    print(f"shifts for {S.game_id.nunique()} of {len(G)} games; {hit} of {tot} five-on-five shots matched to ten skaters")
    return U, P


def season(day):
    G = FA.games(FA.S, day); T = FA.per_team(G); gids = G.sort_values(["date", "game_id"]); T["game_id"] = np.repeat(gids.game_id.values, 2)
    allsh, allL = dig.load(day); sh = allsh[allsh.game_id.isin(set(G.game_id))]; L = allL[allL.s == FA.S]
    import xg
    ev = xg.load([FA.S]); T = T.merge(special(ev[ev.game_id.isin(set(G.game_id))], G), on=["game_id", "team"])
    ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}; sh = sh.assign(t=sh.team_id.map(ids)); ne = ~sh.empty_net.astype(bool)
    five = sh[(pd.to_numeric(sh.situation, errors="coerce") == 1551) & ne]; per = lambda d, c: d.groupby(["game_id", "t"])[c].sum()
    look = lambda s, key: np.array([s.get((g, t), 0.0) for g, t in zip(T.game_id, T[key])], float)
    x5, xa, ga = per(five, "xg"), per(sh[ne], "xg"), per(sh[ne], "goal"); T["xf5"], T["xa5"] = look(x5, "team"), look(x5, "opp"); T["gs"] = look(xa, "opp") - look(ga, "opp")
    calc = lambda d: dict(rec=100 * d.pts.sum() / (2 * len(d)), gf=d.gf.mean(), xg5=100 * d.xf5.sum() / (d.xf5.sum() + d.xa5.sum()), xga=d.xa5.mean(), gsax=d.gs.mean(), pp=100 * d.ppg.sum() / d.ppo.sum(), pk=100 - 100 * d.pga.sum() / d.pko.sum())
    Y = pd.DataFrame({t: calc(d) for t, d in T.groupby("team")}).T; X = pd.DataFrame({t: calc(d.tail(10)) for t, d in T.groupby("team")}).T
    Z = pd.DataFrame({k: (Y[k] - Y[k].mean()) / Y[k].std(ddof=0) * (-1 if low else 1) for k, _, low in SUBJ}); six = Z.drop(columns="rec").mean(axis=1)
    std = lambda s: (s - s.mean()) / s.std(ddof=0); ov = std(.5 * std(Z.rec) + .5 * std(six)); rk = lambda s, low: s.rank(ascending=bool(low), method="min").astype(int)
    U, P = lines(day, sh, L, G); nm = L.drop_duplicates("player_id", keep="last").set_index("player_id"); team_of = nm.team_id.map(ids).to_dict(); name, pos = nm.name.to_dict(), nm.pos.to_dict()
    unit = lambda u, v: dict(p=[name[p] for p in sorted(u, key=lambda p: "LCRD".find(pos[p]))], min=round(v[0] / 60), xgf=round(v[1], 2), xga=round(v[2], 2), gf=int(v[3]), ga=int(v[4]), net60=round((v[1] - v[2]) / v[0] * 3600, 2))
    out = {}
    for t in Y.index:
        s = {k: dict(v=float(Y[k][t]), r=int(rk(Y[k], low)[t]), l10=float(X[k][t]), l10r=int(rk(X[k], low)[t]), g=letter(Z[k][t]), z=round(float(Z[k][t]), 2)) for k, _, low in SUBJ}
        pick = {}
        for kind, n in (("F", 4), ("D", 3)):
            used, got = set(), []
            for (tt, (kk, u)), v in sorted(((a, b) for a, b in U.items() if a[0] == t and a[1][0] == kind), key=lambda z: -z[1][0]):
                if used & set(u) or v[0] < 2400 or any(team_of.get(p) != t for p in u): continue
                used |= set(u); got.append(unit(u, v))
                if len(got) == n: break
            pick[kind] = got
        shown = [set(u["p"]) for u in pick["F"]]; also = None   # the most-used trio the once-per-player rule left out
        for (tt, (kk, u)), v in sorted(((a, b) for a, b in U.items() if a[0] == t and a[1][0] == "F"), key=lambda z: -z[1][0]):
            if any(team_of.get(p) != t for p in u) or {name[p] for p in u} in shown: continue
            if v[0] >= 6000: also = unit(u, v)
            break
        sk = [dict(n=name[p], pos=pos[p], min=round(v[0] / 60), on=100 * v[1] / (v[1] + v[2]), xgf60=round(v[1] / v[0] * 3600, 2), xga60=round(v[2] / v[0] * 3600, 2), gf=int(v[3]), ga=int(v[4])) for (tt, p), v in P.items() if tt == t and v[0] >= 60 * 100 and team_of.get(p) == t]
        out[t] = dict(overall=letter(ov[t]), oz=round(float(ov[t]), 2), orank=int(rk(ov, 0)[t]), s=s, F=pick["F"], D=pick["D"], also=also, skaters=sorted(sk, key=lambda q: -q["min"]))
    return out


if __name__ == "__main__":
    day = sys.argv[1]; R = season(day); (ROOT / f"out/holiday/season_{day}.json").write_text(json.dumps(R, indent=1, ensure_ascii=False))
    for t, r in sorted(R.items(), key=lambda z: z[1]["orank"]): print(f"{r['orank']:2d} {t} {r['overall']:2s} {r['oz']:+.2f}", " ".join(f"{k}:{v['g']}({v['r']})" for k, v in r["s"].items()), "| lines", len(r["F"]), len(r["D"]))
