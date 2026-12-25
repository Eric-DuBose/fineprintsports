"""Where one game's team numbers rank among every team game this season (nhl/game/recap.py, The chances)."""
import pandas as pd
import gamedata, xg


def table(F, inner):
    """One row per team per game, season to date through this game: xG, chances, power play, time in the lead, estimated
    offensive-zone share, faceoffs and what they led to. inner(depth, lat) says if a shot came from the inner slot."""
    z, gid = F["szn"], F["game_id"]
    ev = xg.load([str(xg.season_of(gid))])
    ev = ev[(ev.game_id <= gid) & (ev.period_type != "SO")].sort_values(["game_id", "idx"])
    ev["t"] = (ev.period - 1) * 1200 + ev.sec
    own = z.own_sk - z.own_pulled
    pp = (own > z.opp_sk) & ~((z.own_pulled) & (own == z.opp_sk))
    k = [z.game_id, z.team_id]
    g = lambda s: s.groupby(k).sum()
    L = pd.DataFrame({"xg5": g(z.xg.where((z.own_sk == 5) & (z.opp_sk == 5), 0)), "xg": g(z.xg), "hq": g((z.xg >= .15).astype(int)),
                      "slot": g(pd.Series([inner(d, l) for d, l in zip(z.depth, z.lat)], index=z.index).astype(int)),
                      "ppg": g(z.goal.where(pp, 0)), "ppxg": g(z.xg.where(pp, 0))})
    shots = {(a, b): d for (a, b), d in z.groupby(["game_id", "team_id"])}
    rows = {}
    for game, e in ev.groupby("game_id"):
        h, a = int(e.home_id.iloc[0]), int(e.away_id.iloc[0])
        E_ = list(zip(e.type, e.t, e.period, e.team_id.fillna(0).astype(int), e.zone, e.reason))
        lead, oz, won, direct = {h: 0., a: 0.}, {h: 0., a: 0.}, {h: 0, a: 0}, {h: set(), a: set()}
        d = last = 0
        for ty, t, *_, tm, _z, _r in E_:
            if ty == "goal":
                if d: lead[h if d > 0 else a] += t - last
                d += 1 if tm == h else -1; last = t
        if d: lead[h if d > 0 else a] += E_[-1][1] - last
        for p, q in zip(E_, E_[1:]):   # zone time: the same estimate as gamedata.build
            if p[0] in ("stoppage", "period-end", "goal", "game-end", "penalty", "delayed-penalty") or p[2] != q[2] or not p[3] or not isinstance(p[4], str): continue
            zn = {"O": "D", "D": "O"}.get(p[4], p[4]) if p[0] == "blocked-shot" and p[5] != "teammate-blocked" else p[4]
            if zn != "N" and 0 < q[1] - p[1] <= 60: oz[p[3] if zn == "O" else a if p[3] == h else h] += q[1] - p[1]
        for i, p in enumerate(E_):
            if p[0] != "faceoff": continue
            w = p[3]; won[w] += 1
            for ty, t, per, tm, *_ in E_[i + 1:]:
                if ty in ("faceoff", "stoppage", "period-end") or per != p[2] or t - p[1] > gamedata.FO_DIRECT: break
                shot = ty in ("shot-on-goal", "missed-shot", "goal")
                if (shot or ty == "takeaway") and tm != w or ty == "giveaway" and tm == w: break
                if shot: direct[w].add(t)
                if ty == "goal": break
        S = {t: shots.get((game, t)) for t in (h, a)}
        x = {t: [] if S[t] is None else list(zip((S[t].minute * 60).round().astype(int), S[t].xg)) for t in (h, a)}
        x0 = {t: [v for m, v in x[t] if m not in direct[t]] for t in (h, a)}
        imp = gamedata.deserve([v for _, v in x[h]], [v for _, v in x[a]], F["ot_home"]) - gamedata.deserve(x0[h], x0[a], F["ot_home"])
        for t, s in ((h, 1), (a, -1)):
            rows[(game, t)] = dict(lead=lead[t], oz=oz[t] / max(oz[h] + oz[a], 1), fo=won[t] / max(won[h] + won[a], 1),
                                   foxg=sum(v for m, v in x[t] if m in direct[t]), imp=s * imp)
    R = pd.DataFrame.from_dict(rows, orient="index"); R.index = pd.MultiIndex.from_tuples(R.index, names=["game_id", "team_id"])
    return R.join(L).fillna(0)
