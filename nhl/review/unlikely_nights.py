"""How unlikely was each NHL team's scoring night? Every team in every regular-season game since 2021-22, plus one game's shot chances.

    python nhl/review/unlikely_nights.py 2026020598 --out visual/video/data/replay_2026020598.json

For each team-game: the chance of scoring at least that many goals if every unblocked shot (no empty nets, no shootout) goes in at its
xG, worked out exactly. The league comparison uses common.oos_shots, so no shot is scored by a model that saw it. The named game's own
shot chances come from the production recipe with that game left out, the same as its recap.
"""
import argparse, json, pathlib

import pandas as pd

import common as c
import xg


def nights(sh):
    """One row per team-game with a goal: goals, xG and p, the chance of at least that many goals."""
    s = sh[(~sh.empty_net.astype(bool)) & (sh.period_type != "SO")]
    g = s.groupby(["game_id", "team_id"])
    out = g.agg(goals=("goal", "sum"), xg=("xg", "sum")).reset_index()
    out["p"] = [c.pmf(x.xg.values)[int(x.goal.sum()):].sum() for _, x in g]
    return out


def story(o, game, team):
    """What a fan would want to know about one of these nights, from our own play-by-play and results files."""
    q = o[(o.game_id == game) & (o.period_type != "SO")]; mine = q[q.team_id == team]; other = q[q.team_id != team]
    f = pd.read_csv(c.GAME / f"data/games_{int(q.season.iloc[0])}.csv").set_index("game_id").loc[game]; home = f.home_id == team
    who = pd.read_csv(c.GAME / "data/players.csv").set_index("player_id").name
    sog = lambda t: int(t.type.isin(["goal", "shot-on-goal"]).sum())
    top = mine[mine.goal == 1].p1.value_counts(); xg_ = lambda t: round(float(t[~t.empty_net.astype(bool)].xg.sum()), 2)
    return dict(date=f.date, team=f.home if home else f.away, opp=f.away if home else f.home, score=[int(x) for x in ((f.home_score, f.away_score) if home else (f.away_score, f.home_score))],
                on_goal=sog(mine), opp_on_goal=sog(other), top=[who[int(top.index[0])], int(top.iloc[0])], xg=xg_(mine), opp_xg=xg_(other))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("game", type=int); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    o = c.oos_shots(); n = nights(o).sort_values("p").reset_index(drop=True)
    sh = c.shots(); season = xg.season_of(a.game)
    m = xg.fit(sh[xg.window(sh, season) & (sh.game_id != a.game)])
    t = sh[(sh.game_id == a.game) & (~sh.empty_net.astype(bool)) & (sh.period_type != "SO")]
    t = t.assign(xg=xg.predict(m, t))
    top = n[n.game_id == a.game].iloc[0]
    d = dict(game_id=a.game, since=c.label(c.SEASONS[0]), team_nights=2 * int(sh.game_id.nunique()), rank=int(top.name) + 1, team_id=int(top.team_id), goals=int(top.goals),
             next_least_likely=[dict(game_id=int(r.game_id), team_id=int(r.team_id), goals=int(r.goals), p=round(float(r.p), 7), **story(o, int(r.game_id), int(r.team_id))) for r in n.head(4).itertuples()],
             shots={str(int(k)): [round(float(v), 4) for v in g.xg] for k, g in t.groupby("team_id")},
             spots={str(int(k)): [[int(x.depth), int(x.lat), int(x.goal)] for x in g.itertuples()] for k, g in t.groupby("team_id")})   # feet out from the goal line and across, same order as shots
    pathlib.Path(a.out).write_text(json.dumps(d, indent=1) + "\n")
    print({k: v for k, v in d.items() if k not in ("shots", "spots")})


if __name__ == "__main__":
    main()
