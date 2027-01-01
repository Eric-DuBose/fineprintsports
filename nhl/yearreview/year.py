"""Calendar 2026 for every NHL team, in two halves: Jan 1 to the end of 2025-26, and 2026-27 through Dec 31. Regular season; the playoffs are kept apart.

    python3 nhl/yearreview/year.py      # about a minute -> out/yearreview/year.json

xG, goals saved and special teams are counted exactly as the season scorecards count them (nhl/holiday/season.py). Ranks are out of 32.
"""
import json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import facts as FA, xg   # noqa: E402
from season import special   # noqa: E402

A, B = "2026-01-01", "2026-12-31"; OUT = ROOT / "out/yearreview"; OUT.mkdir(parents=True, exist_ok=True)
SUBJ = [("pct", 0), ("gf", 0), ("ga", 1), ("xg5", 0), ("gsax", 0), ("pp", 0), ("pk", 0)]


def main():
    G = pd.concat([FA.games(FA.P).query("date >= @A"), FA.games(FA.S, B)]).sort_values(["date", "game_id"])
    T = FA.per_team(G); T["game_id"] = np.repeat(G.game_id.values, 2); T["half"] = np.where(T.date < "2026-08", "late", "now")
    ev = xg.load([FA.P, FA.S]); T = T.merge(special(ev[ev.game_id.isin(set(G.game_id))], G), on=["game_id", "team"])
    pp = pd.read_csv(ROOT / "nhl/yearreview/data/powerplays_2026.csv").set_index("game_id"); missing = set(T.game_id) - set(pp.index); assert not missing, f"no league power-play counts for {sorted(missing)[:5]}"   # the league's own counts; ours from play by play run a few low
    x = pp.loc[T.game_id]; h = (x.home.values == T.team.values); assert (np.where(h, x.home, x.away) == T.team.values).all()
    for c, a, b in (("ppg", "home_ppg", "away_ppg"), ("ppo", "home_ppo", "away_ppo"), ("pga", "away_ppg", "home_ppg"), ("pko", "away_ppo", "home_ppo")): T[c] = np.where(h, x[a], x[b])
    sh = xg.features(xg.load()); m = xg.fit(sh[xg.window(sh)]); sh = sh[(sh.period_type != "SO") & sh.game_id.isin(set(G.game_id))].copy(); sh["xg"] = xg.predict(m, sh)
    ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}; sh["t"] = sh.team_id.map(ids); ne = ~sh.empty_net.astype(bool)
    five = sh[(pd.to_numeric(sh.situation, errors="coerce") == 1551) & ne]; per = lambda d, c: d.groupby(["game_id", "t"])[c].sum()
    look = lambda s, key: np.array([s.get((g, t), 0.0) for g, t in zip(T.game_id, T[key])], float)
    x5, g5, xa, ga = per(five, "xg"), per(five, "goal"), per(sh[ne], "xg"), per(sh[ne], "goal")
    T["xf5"], T["xa5"], T["g5"], T["a5"] = look(x5, "team"), look(x5, "opp"), look(g5, "team"), look(g5, "opp"); T["gs"] = look(xa, "opp") - look(ga, "opp"); T["fin"] = look(ga, "team") - look(xa, "team")
    calc = lambda d: dict(gp=len(d), w=int(d.w.sum()), l=int((~d.w & ~d.ot).sum()), o=int((~d.w & d.ot).sum()), pts=int(d.pts.sum()), rw=int((d.w & ~d.ot).sum()), pct=d.pts.sum() / 2 / len(d), gf=d.gf.mean(), ga=d.ga.mean(), xg5=100 * d.xf5.sum() / (d.xf5.sum() + d.xa5.sum()),
                          g5=int(d.g5.sum()), a5=int(d.a5.sum()), gsax=d.gs.sum(), fin=d.fin.sum(), pp=100 * d.ppg.sum() / d.ppo.sum(), pk=100 - 100 * d.pga.sum() / d.pko.sum(), one=FA.rec(d[d.one]), past60=FA.rec(d[d.ot]), home=FA.rec(d[d.home == 1]), road=FA.rec(d[d.home == 0]))
    out = {t: {} for t in sorted(ids.values())}
    for half, d in (("cal", T), ("late", T[T.half == "late"]), ("now", T[T.half == "now"]), ("l10", T.groupby("team").tail(10))):
        Y = pd.DataFrame({t: calc(x) for t, x in d.groupby("team")}).T
        R = {k: Y[k].astype(float).round(6).rank(ascending=bool(low), method="min").astype(int) for k, low in SUBJ}
        for t in Y.index: out[t][half] = {**Y.loc[t].to_dict(), "rank": {k: int(R[k][t]) for k in R}}
    for t, d in T.groupby("team"):   # month by month and streaks
        out[t]["months"] = {mo: FA.rec(x) for mo, x in d.groupby(d.date.str[:7])}
        run, best, worst = 0, (0, ""), (0, "")
        for h, x in d.groupby("half"):
            run = 0
            for r in x.itertuples():
                run = (run + 1 if run > 0 else 1) if r.w else (run - 1 if run < 0 else -1)
                if run > best[0]: best = (run, r.date)
                if run < worst[0]: worst = (run, r.date)
        out[t]["streaks"] = dict(win=best, lose=worst)
    L = pd.concat([pd.read_csv(FA.D / f"lineups_{s}.csv.gz") for s in (FA.P, FA.S)]); L = L[L.game_id.isin(set(G.game_id))]; L["t"] = L.team_id.map(ids); L["half"] = np.where(L.game_id < 2026000000, "late", "now")
    k = L[L.pos != "G"]; off = sh[ne].groupby(["p1", "game_id"]).xg.sum(); k = k.merge(off.rename("xg").reset_index().rename(columns={"p1": "player_id"}), on=["player_id", "game_id"], how="left").fillna({"xg": 0})
    egoal = sh[~ne].groupby(["p1", "game_id"]).goal.sum(); k = k.merge(egoal.rename("en").reset_index().rename(columns={"p1": "player_id"}), on=["player_id", "game_id"], how="left").fillna({"en": 0})
    ag = lambda d: dict(gp=int(d.game_id.nunique()), g=int(d.goals.sum()), a=int(d.assists.sum()), p=int(d.goals.sum() + d.assists.sum()), sog=int(d.sog.sum()), xg=round(float(d.xg.sum()), 1), en=int(d.en.sum()), ppg=int(d.ppg.sum()), pm=int(d.plus_minus.sum()), toi=round(d.toi_sec.mean() / 60, 1))
    tot = k.groupby("player_id").agg(g=("goals", "sum"), a=("assists", "sum"), pos=("pos", "last")); tot["p"] = tot.g + tot.a; tot["pr"] = tot.p.rank(ascending=False, method="min").astype(int); tot["gr"] = tot.g.rank(ascending=False, method="min").astype(int)
    dd = tot[tot.pos == "D"]; dr = dd.p.rank(ascending=False, method="min").astype(int).to_dict(); dgr = dd.g.rank(ascending=False, method="min").astype(int).to_dict()
    for t, d in k.groupby("t"):
        rows = []
        for pid, x in d.groupby("player_id"):
            x = x.sort_values("game_id"); r = dict(id=int(pid), n=x.name.iloc[-1], pos=x.pos.iloc[-1], cal=ag(x), nhl_p=int(tot.p[pid]), nhl_rank=int(tot.pr[pid]), goal_rank=int(tot.gr[pid]), d_rank=dr.get(pid), dg_rank=dgr.get(pid))
            for h, z in x.groupby("half"): r[h] = ag(z)
            r["l10"] = ag(x.tail(10)); rows.append(r)
        out[t]["skaters"] = sorted(rows, key=lambda r: (-r["cal"]["p"], -r["cal"]["g"]))
    gx = sh[ne].groupby(["goalie_id", "game_id"]).agg(x=("xg", "sum"), gg=("goal", "sum")).reset_index().rename(columns={"goalie_id": "player_id"}); q = L[(L.pos == "G") & (L.toi_sec.fillna(0) > 0)].merge(gx, on=["player_id", "game_id"], how="left").fillna({"x": 0, "gg": 0})
    gag = lambda d: dict(gp=int(d.game_id.nunique()), w=int((d.decision == "W").sum()), l=int((d.decision == "L").sum()), o=int((d.decision == "O").sum()), sv=round(float(d.saves.sum() / d.shots_against.sum()), 3), gaa=round(float(3600 * d.goals_against.sum() / d.toi_sec.sum()), 2), gsax=round(float((d.x - d.gg).sum()), 1))
    gr = q.assign(s=q.x - q.gg).groupby("player_id").s.sum().rank(ascending=False, method="min").astype(int); print("goalies in calendar 2026:", len(gr))
    for t, d in q.groupby("t"): out[t]["goalies"] = sorted([dict(id=int(p), n=x.name.iloc[-1], cal=gag(x), rank=int(gr[p]), **{h: gag(z) for h, z in x.groupby("half")}) for p, x in d.groupby("player_id")], key=lambda r: -r["cal"]["gp"])
    (OUT / "year.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=lambda v: v.item())); return out


if __name__ == "__main__":
    R = main()
    for t, r in sorted(R.items(), key=lambda z: z[1]["cal"]["rank"]["pct"]):
        c = r["cal"]; print(c["rank"]["pct"], t, f"{c['w']}-{c['l']}-{c['o']}", c["pts"], c["gp"], {k: round(c[k], 1) for k in ("gf", "ga", "xg5", "gsax", "pp", "pk")}, c["rank"])
