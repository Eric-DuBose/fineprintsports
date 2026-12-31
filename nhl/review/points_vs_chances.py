"""Each NHL team's points this season next to the points its chances would normally earn, and the same gap in earlier seasons.

    python nhl/review/points_vs_chances.py --team EDM --out visual/video/data/chances_EDM.json

Expected points for a game: every unblocked shot (no empty nets, no shootout) goes in at its out-of-sample xG, 2 points for a win, 1 for
an overtime loss, ties after 60 minutes split 52/48 to the home team. It gives no credit for shooting or goaltending talent.
Earlier seasons are cut at the same number of games as the named team has played.
"""
import argparse, json, pathlib

import numpy as np
import pandas as pd

import common as c

HOME_OT = .52


def official():
    return pd.concat([pd.read_csv(c.GAME / f"data/games_{y}.csv") for y in c.SEASONS])


def games():
    s = c.oos_shots(); s = s[(~s.empty_net.astype(bool)) & (s.period_type != "SO")]
    r, rows = c.results(), []
    o = official().set_index("game_id")   # the league"s final scores: one shootout"s winning goal is missing from the shot feed
    won, ot = o.home_score > o.away_score, o.last_period != "REG"
    for gid, g in s.groupby("game_id"):
        m = r.loc[gid]; h = g.team_id == m.home_id
        j = np.outer(c.pmf(g.xg[h].values), c.pmf(g.xg[~h].values)); a, b = np.indices(j.shape)
        win, tie = j[a > b].sum(), j[a == b].sum()
        rows += [(gid, m.season, m.home_id, 2 if won[gid] else int(ot[gid]), 2 * win + tie * (1 + HOME_OT)),
                 (gid, m.season, m.away_id, int(ot[gid]) if won[gid] else 2, 2 * (1 - win - tie) + tie * (2 - HOME_OT))]
    t = pd.DataFrame(rows, columns=["game_id", "season", "team_id", "pts", "xpts"]).sort_values("game_id")
    t["n"] = t.groupby(["season", "team_id"]).cumcount() + 1
    return t


def table(t):
    a = t.groupby("team_id").agg(gp=("n", "size"), pts=("pts", "sum"), xpts=("xpts", "sum"))
    a["rank"] = (a.pts / a.gp).rank(ascending=False, method="min").astype(int)
    a["xrank"] = (a.xpts / a.gp).rank(ascending=False, method="min").astype(int)
    a["gap"] = a.pts - a.xpts
    return a


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--team", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    gm = official()
    code = {(r.season, r.home_id): r.home for r in gm.itertuples()}
    name = lambda t, s: t.assign(team=[code[(s, i)] for i in t.index])
    t = games(); now = name(table(t[t.season == c.CUR]), c.CUR); me = now[now.team == a.team].iloc[0]
    past = pd.concat([name(table(t[(t.season == s) & (t.n <= me.gp)]), s).assign(season=c.label(s)) for s in c.SEASONS]).nlargest(5, "gap")
    s = c.oos_shots(); s = s[(s.season == c.CUR) & (s.team_id == me.name) & (s.period_type != "SO")]
    who = pd.read_csv(c.GAME / "data/players.csv").set_index("player_id").name
    p = s.groupby("p1").agg(goals=("goal", "sum"), xg=("xg", "sum")).nlargest(2, "goals")
    o = c.oos_shots(); o = o[(o.season == c.CUR) & (o.period_type != "SO") & (~o.empty_net.astype(bool))]
    o = o[o.game_id.isin(t[(t.season == c.CUR) & (t.team_id == me.name)].game_id) & (o.team_id != me.name)]
    last = t[t.season == c.CUR].game_id.max()
    row = lambda r: dict(team=r.team, gp=int(r.gp), pts=int(r.pts), xpts=round(float(r.xpts), 1), rank=int(r["rank"]), xrank=int(r.xrank))
    d = dict(team=a.team, through=str(gm.set_index("game_id").date[last]), since=c.label(c.SEASONS[0]),
             teams=[row(r) for _, r in now.sort_values(["rank", "xrank"]).iterrows()],
             widest=[dict(season=r.season, team=r.team, gap=round(float(r.gap), 1)) for _, r in past.iterrows()],
             shooters=[dict(name=who[int(i)], goals=int(r.goals), xg=round(float(r.xg), 1)) for i, r in p.iterrows()],
             against=dict(goals=int(o.goal.sum()), xg=round(float(o.xg.sum()), 1)))
    pathlib.Path(a.out).write_text(json.dumps(d, indent=1) + "\n")
    print(row(me), d["widest"], d["shooters"], d["through"])


if __name__ == "__main__":
    main()
