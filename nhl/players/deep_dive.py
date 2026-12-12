"""Player deep dive: every number behind a Fine Print player evaluation (NHL skaters).

python3 nhl/players/deep_dive.py 8478010 [--out DIR]
  -> DIR/facts.json  (all windows, league ranks, last-10 trends, streak math, linemates, usage)
     DIR/shots.csv.gz (the player's unblocked shots with house xG, for the visuals)
Template and method: docs/players/DEEP-DIVE-TEMPLATE.md.

xG is FP-xG v1 (nhl/game/xg.py), cross-fitted so no shot is scored by a model that saw it: each season is scored by a
model trained on the three nearest other seasons. Scored shots are cached in nhl/players/cache/ (gitignored).
Linemates and 5v5/PP time need shift charts: run the "NHL player shift pull" Action with the player id first
(nhl/players/fetch_shifts.py -> nhl/players/data/shifts_<id>.csv.gz). Without them those sections are skipped.
Data: NHL.
"""
import argparse, glob, json, math, os, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nhl/game"))
GD = ROOT / "nhl/game/data"
PD = pathlib.Path(__file__).parent / "data"
CACHE = pathlib.Path(__file__).parent / "cache"
CUR = 20262027
WINDOWS = {  # label -> seasons. "Prior" windows are the completed seasons before this one.
    "This season": [CUR], "Last season": [CUR - 10001],
    "Prior 3 seasons": [CUR - 10001 * k for k in (3, 2, 1)], "Prior 5 seasons": [CUR - 10001 * k for k in (5, 4, 3, 2, 1)]}
MIN_GP = {"This season": 15, "Last season": 40, "Prior 3 seasons": 120, "Prior 5 seasons": 200}
SLOT = dict(dist=20, lat=12)   # "in tight": within 20 ft of the net and inside 12 ft of the middle


def scored_shots():
    """All unblocked shots 2021-22 on with cross-fitted FP-xG."""
    f = CACHE / f"shots_xg_{CUR}.csv.gz"
    if f.exists() and f.stat().st_mtime > max(p.stat().st_mtime for p in GD.glob("events_*.csv.gz")):
        return pd.read_csv(f)
    import xg
    sh = xg.features(xg.load())
    ss = sorted(sh.season.unique()); out = []
    for s in ss:
        others = sorted([o for o in ss if o != s], key=lambda o: abs(o - s))[:3]
        m = xg.fit(sh[sh.season.isin(others)]); te = sh[sh.season == s].copy(); te["xg"] = xg.predict(m, te)
        out.append(te)
    cols = ["game_id", "season", "idx", "period", "sec", "type", "shot_type", "team_id", "p1", "goalie_id", "own_sk", "opp_sk",
            "own_pulled", "empty_net", "dist", "angle", "depth", "lat", "rebound", "rush", "goal", "xg"]
    df = pd.concat(out)[cols]; CACHE.mkdir(exist_ok=True); df.to_csv(f, index=False)
    return df


def load():
    games = pd.concat([pd.read_csv(f) for f in GD.glob("games_*.csv")])
    lu = pd.concat([pd.read_csv(f) for f in GD.glob("lineups_*.csv.gz")]).merge(games[["game_id", "season", "date"]], on="game_id")
    players = pd.read_csv(GD / "players.csv")
    ev = pd.concat([pd.read_csv(f, usecols=["game_id", "season", "type", "p1", "situation", "team_id", "home_id"])
                    for f in GD.glob("events_*.csv.gz")])
    live = sorted((GD / "live").glob("*.csv.gz"))
    if live:
        lv = pd.concat([pd.read_csv(f, usecols=["game_id", "season", "type", "p1", "situation", "team_id", "home_id"]) for f in live])
        ev = pd.concat([ev[~ev.game_id.isin(lv.game_id.unique())], lv])
    blocks = ev[ev.type == "blocked-shot"]   # p1 = shooter
    return games, lu, players, blocks


def strength(df):
    eff = df.own_sk - df.own_pulled.astype(int)
    return np.where(df.empty_net, "EN", np.where((df.own_sk == 5) & (df.opp_sk == 5), "5v5",
                    np.where(eff > df.opp_sk, "PP", np.where(eff < df.opp_sk, "SH", "EV"))))


def table(sh, lu, blocks, seasons, gp_min, fwd_ids):
    """One row per forward over `seasons`: counting stats and per-60 rates, all situations unless named."""
    L = lu[lu.season.isin(seasons) & lu.player_id.isin(fwd_ids)]
    t = L.groupby("player_id").agg(gp=("game_id", "size"), toi=("toi_sec", "sum"), g=("goals", "sum"), a=("assists", "sum"),
                                   sog_box=("sog", "sum"), ppg=("ppg", "sum"))
    t = t[t.gp >= gp_min]
    s = sh[sh.season.isin(seasons) & sh.p1.isin(t.index) & ~sh.empty_net]
    s = s.assign(st=strength(s), slot=(s.dist <= SLOT["dist"]) & (s.lat.abs() <= SLOT["lat"]))
    grp = s.groupby("p1")
    t["iff"] = grp.size(); t["ixg"] = grp.xg.sum(); t["gs"] = grp.goal.sum()
    t["sog"] = s[s.type != "missed-shot"].groupby("p1").size()
    t["blk"] = blocks[blocks.season.isin(seasons)].groupby("p1").size().reindex(t.index)
    for st in ("5v5", "PP"):
        q = s[s.st == st].groupby("p1"); t[f"ixg_{st}"] = q.xg.sum(); t[f"g_{st}"] = q.goal.sum(); t[f"iff_{st}"] = q.size()
    t["slot_share"] = s.groupby("p1").slot.mean(); t["avg_dist"] = grp.dist.mean()
    t = t.fillna(0)
    h = t.toi / 3600
    t["toi_gp"] = t.toi / t.gp / 60
    t["p"] = t.g + t.a
    t["g60"], t["p60"], t["ixg60"] = t.g / h, t.p / h, t.ixg / h
    t["sog60"], t["icf60"], t["iff60"] = t.sog / h, (t.iff + t.blk) / h, t.iff / h
    t["xg_shot"] = t.ixg / t.iff
    t["slot_gp"] = t.slot_share * t.iff / t.gp
    t["sh_pct"] = t.gs / t.sog
    t["gax"] = t.gs - t.ixg            # goals above house xG (unblocked, non-empty-net shots)
    t["gax_gp"] = t.gax / t.gp
    t["fin"] = t.gs / t.ixg
    t["pp_ixg_gp"], t["pp_g_gp"] = t.ixg_PP / t.gp, t.g_PP / t.gp
    t["ev_ixg_gp"] = t["ixg_5v5"] / t.gp
    return t


RANK_METRICS = {  # metric -> (label, higher is better)
    "g60": ("Goals per 60", True), "p60": ("Points per 60", True), "ixg60": ("House xG per 60", True),
    "sog60": ("Shots on goal per 60", True), "icf60": ("Shot attempts per 60", True), "xg_shot": ("xG per shot", True),
    "sh_pct": ("Shooting %", True), "gax": ("Goals above xG", True), "slot_share": ("Shots from in tight", True),
    "avg_dist": ("Average shot distance (ft)", False), "slot_gp": ("In-tight shots per game", True), "pp_ixg_gp": ("PP xG per game", True), "ev_ixg_gp": ("5v5 xG per game", True),
    "toi_gp": ("Ice time per game (min)", True)}


def ranks(t, pid):
    out = {}
    for m, (lab, hi) in RANK_METRICS.items():
        r = t[m].rank(ascending=not hi, method="min")
        out[m] = dict(label=lab, value=float(t.at[pid, m]), rank=int(r[pid]), of=len(t), league_median=float(t[m].median()))
    return out


def trend(sh_p, lu_p, blocks_p, pid, n=10):
    """Last-n games vs the rest of this season (per 60 or per game; gax = goals minus xG per game). Arrow: up/down if the change is 10%+ either way."""
    g = lu_p[lu_p.season == CUR].sort_values("date")
    last = g.tail(n).game_id; rest = g.game_id[~g.game_id.isin(last)]
    def rate(ids):
        h = g[g.game_id.isin(ids)].toi_sec.sum() / 3600
        s = sh_p[sh_p.game_id.isin(ids) & ~sh_p.empty_net]
        n = max(len(ids), 1); sl = (s.dist <= SLOT["dist"]) & (s.lat.abs() <= SLOT["lat"]); ons = (s.type != "missed-shot").sum()
        pp = (s.own_sk - s.own_pulled.astype(int)) > s.opp_sk
        return dict(g60=g[g.game_id.isin(ids)].goals.sum() / h, ixg60=s.xg.sum() / h, gax=(s.goal.sum() - s.xg.sum()) / n,
                    sh_pct=s.goal.sum() / ons if ons else 0, slot_gp=sl.sum() / n, pp_ixg_gp=s.xg[pp].sum() / n,
                    sog60=(s.type != "missed-shot").sum() / h, xg_shot=s.xg.mean() if len(s) else 0, toi_gp=h * 60 / max(len(ids), 1),
                    slot_share=((s.dist <= SLOT["dist"]) & (s.lat.abs() <= SLOT["lat"])).mean() if len(s) else 0)
    a, b = rate(last), rate(rest)
    def arrow(x, y):
        if y == 0 or (y < 0) != (x < 0): return "flat" if x == y else ("up" if x > y else "down")
        return "flat" if abs(x / y - 1) < .10 else ("up" if x > y else "down")
    return {k: dict(last10=a[k], before=b[k], arrow=arrow(a[k], b[k])) for k in a}


def streak(lu_p, sh_p, pid, base_fin):
    g = lu_p.sort_values("date")
    cur = g[g.season == CUR]
    n = 0
    for x in cur.goals[::-1]:
        if x > 0: break
        n += 1
    ids = cur.game_id.tail(n)
    s = sh_p[sh_p.game_id.isin(ids) & ~sh_p.empty_net]
    p0 = float(np.prod(1 - s.xg)); p0_fin = float(np.prod(1 - np.clip(s.xg * base_fin, 0, .95)))
    longest = {}
    for season, d in g.groupby("season"):
        best = run = 0
        for x in d.goals:
            run = 0 if x > 0 else run + 1; best = max(best, run)
        longest[int(season)] = best
    last_goal = cur[cur.goals > 0].date.max()
    return dict(games=n, since=str(last_goal), shots_on_goal=int((s.type != "missed-shot").sum()), unblocked=len(s),
                ixg=float(s.xg.sum()), p_zero_house=p0, p_zero_his_finishing=p0_fin, his_finishing=base_fin,
                longest_by_season=longest, pp_ixg=float(s[strength(s) == "PP"].xg.sum()))


def shot_mix(sh, seasons, pid):
    s = sh[sh.season.isin(seasons) & ~sh.empty_net]
    league = s.shot_type.value_counts(normalize=True)
    me = s[s.p1 == pid]
    mix = me.shot_type.value_counts(normalize=True)
    by = me.groupby("shot_type").agg(n=("xg", "size"), xg=("xg", "sum"), g=("goal", "sum"))
    return {k: dict(share=float(mix.get(k, 0)), league_share=float(league.get(k, 0)), n=int(by.n.get(k, 0)),
                    xg=float(by.xg.get(k, 0)), g=int(by.g.get(k, 0))) for k in ["wrist", "snap", "slap", "backhand", "tip-in", "deflected", "wrap-around"]}


def shifts_block(pid, team_ids, players, games, sh):
    f = PD / f"shifts_{pid}.csv.gz"
    if not f.exists(): return None
    S = pd.read_csv(f)
    goalies = set(players[players.pos == "G"].player_id)
    pos = dict(zip(players.player_id, players.pos)); name = dict(zip(players.player_id, players.name))
    S = S[~S.player_id.isin(goalies)]
    S["a0"] = (S.period - 1) * 1200 + S.start; S["a1"] = (S.period - 1) * 1200 + S.end
    gs = games.set_index("game_id")
    res = {}
    shp = sh[sh.game_id.isin(S.game_id.unique())].copy()
    shp["abs"] = (shp.period - 1) * 1200 + shp.sec
    for gid, d in S.groupby("game_id"):
        me = d[d.player_id == pid]
        if me.empty: continue
        my_team = me.team.iloc[0]
        T = int(d.a1.max()) + 1
        cnt = {k: np.zeros(T, int) for k in ("us", "them")}
        on = np.zeros(T, bool)
        for r in d.itertuples():
            side = "us" if r.team == my_team else "them"
            cnt[side][int(r.a0):int(r.a1)] += 1
            if r.player_id == pid: on[int(r.a0):int(r.a1)] = True
        five = (cnt["us"] == 5) & (cnt["them"] == 5)
        pp = cnt["us"] > cnt["them"]
        season = int(gs.at[gid, "season"])
        R = res.setdefault(season, dict(gp=0, toi5=0, toipp=0, mates={}, xgf=0., xga=0., gf=0, ga=0, team_pp=0, me_pp=0))
        R["gp"] += 1; R["toi5"] += int((on & five).sum()); R["toipp"] += int((on & pp).sum())
        R["team_pp"] += int(pp.sum())
        for r in d[(d.team == my_team) & (d.player_id != pid)].itertuples():
            seg = slice(int(r.a0), int(r.a1)); shared = int((on[seg] & five[seg]).sum())
            if shared: R["mates"][r.player_id] = R["mates"].get(r.player_id, 0) + shared
        # on-ice 5v5 shots (both teams). Event at time t counts if the player was on during the second before it.
        s = shp[(shp.game_id == gid)]
        s = s[(s.own_sk == 5) & (s.opp_sk == 5) & ~s.empty_net]
        tt = np.clip(s["abs"].astype(int) - 1, 0, T - 1)
        mask = on[tt] & five[tt]
        team_id = int(gs.at[gid, "home_id"]) if gs.at[gid, "home"] == my_team else int(gs.at[gid, "away_id"])
        ours = s.team_id == team_id
        R["xgf"] += float(s.xg[mask & ours].sum()); R["xga"] += float(s.xg[mask & ~ours].sum())
        R["gf"] += int(s.goal[mask & ours].sum()); R["ga"] += int(s.goal[mask & ~ours].sum())
    out = {}
    for season, R in sorted(res.items()):
        h5 = R["toi5"] / 3600
        mates = sorted(((m, v) for m, v in R["mates"].items() if pos.get(m) in ("C", "L", "R")), key=lambda kv: -kv[1])[:4]
        out[season] = dict(gp=R["gp"], toi5_gp=R["toi5"] / R["gp"] / 60, toipp_gp=R["toipp"] / R["gp"] / 60,
                           pp_share=R["toipp"] / max(R["team_pp"], 1), xgf60=R["xgf"] / h5, xga60=R["xga"] / h5,
                           xg_pct=R["xgf"] / (R["xgf"] + R["xga"]), gf60=R["gf"] / h5, ga60=R["ga"] / h5,
                           g_pct=R["gf"] / max(R["gf"] + R["ga"], 1), gf=R["gf"], ga=R["ga"], xgf=R["xgf"], xga=R["xga"],
                           mates=[dict(name=name.get(m, str(m)), pos=pos.get(m), min_5v5=v / 60, share=v / max(R["toi5"], 1)) for m, v in mates])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pid", type=int); ap.add_argument("--out", default=None)
    a = ap.parse_args(); pid = a.pid
    out = pathlib.Path(a.out or (pathlib.Path(__file__).parent / "out" / str(pid))); out.mkdir(parents=True, exist_ok=True)
    sh = scored_shots(); games, lu, players, blocks = load()
    fwd = set(players[players.pos.isin(["C", "L", "R"])].player_id)
    me = players[players.player_id == pid].iloc[0]
    facts = dict(player=dict(id=pid, name=me["name"], pos=me.pos, hand=me.hand), data_through=str(games[games.state.isin(["OFF", "FINAL"])].date.max()),
                 windows={}, seasons={}, method=dict(xg="FP-xG v1, cross-fitted by season", slot=SLOT, min_gp=MIN_GP, population="NHL forwards"))
    for lab, ss in WINDOWS.items():
        t = table(sh, lu, blocks, ss, MIN_GP[lab], fwd)
        row = t.loc[pid]
        facts["windows"][lab] = dict(seasons=ss, gp=int(row.gp), g=int(row.g), a=int(row.a), p=int(row.p), ppg=int(row.ppg),
                                     ixg=float(row.ixg), gs=int(row.gs), sog=int(row.sog), ranks=ranks(t, pid), league_sh_pct=float(t.gs.sum() / t.sog.sum()),
                                     league_fin=float(t.gs.sum() / t.ixg.sum()), shot_mix=shot_mix(sh, ss, pid))
    for s in sorted(lu[lu.player_id == pid].season.unique()):
        t = table(sh, lu, blocks, [s], 15 if s == CUR else 40, fwd)
        r = t.loc[pid]
        facts["seasons"][int(s)] = {k: float(r[k]) for k in ["gp", "g", "a", "p", "toi_gp", "g60", "p60", "ixg60", "sog60", "icf60", "xg_shot", "sh_pct",
                                                              "gax", "slot_share", "avg_dist", "ixg", "gs", "g_PP", "ixg_PP", "g_5v5", "ixg_5v5", "iff"]}
        facts["seasons"][int(s)]["ranks"] = {m: v["rank"] for m, v in ranks(t, pid).items()}
        facts["seasons"][int(s)]["of"] = len(t)
        facts["seasons"][int(s)]["league_median"] = {m: float(t[m].median()) for m in RANK_METRICS}
        q = sh[(sh.season == s) & ~sh.empty_net]; mq = q[q.p1 == pid]
        slot = (mq.dist <= SLOT["dist"]) & (mq.lat.abs() <= SLOT["lat"])
        nb = int(((blocks.p1 == pid) & (blocks.season == s)).sum())
        facts["seasons"][int(s)].update(
            slot_shots_gp=float(slot.sum() / r.gp), slot_g=int(mq.goal[slot].sum()), slot_xg=float(mq.xg[slot].sum()),
            on_net_pct=float((mq.type != "missed-shot").sum() / (len(mq) + nb)), blocked_pct=nb / (len(mq) + nb),
            wrist=float((mq.shot_type == "wrist").mean()), snap=float((mq.shot_type == "snap").mean()),
            league_wrist=float((q.shot_type == "wrist").mean()), league_snap=float((q.shot_type == "snap").mean()))
    lu_p = lu[lu.player_id == pid]; sh_p = sh[sh.p1 == pid]
    facts["last10"] = trend(sh_p, lu_p, blocks, pid)
    base = [s for s in WINDOWS["Prior 5 seasons"]]
    b = sh_p[sh_p.season.isin(base) & ~sh_p.empty_net]
    facts["streak"] = streak(lu_p, sh_p, pid, float(b.goal.sum() / b.xg.sum()))
    facts["usage"] = shifts_block(pid, None, players, games, sh)
    gl = PD / f"gamelog_{pid}.csv.gz"
    if gl.exists():
        G = pd.read_csv(gl).sort_values("date"); car = {}
        for season, d in G.groupby("season"):
            best = run = 0
            for x in d.goals: run = 0 if x > 0 else run + 1; best = max(best, run)
            car[int(season)] = dict(gp=len(d), g=int(d.goals.sum()), longest_goalless=best)
        facts["career"] = car
    facts["sources"] = ["NHL play-by-play, box scores and shift charts (api-web.nhle.com, api.nhle.com)", "House xG: FP-xG v1"]
    json.dump(facts, open(out / "facts.json", "w"), indent=1, default=float)
    sh_p.assign(st=strength(sh_p)).to_csv(out / "shots.csv.gz", index=False)
    print(json.dumps({k: facts[k] for k in ("streak", "last10")}, indent=1, default=float))


if __name__ == "__main__":
    main()
