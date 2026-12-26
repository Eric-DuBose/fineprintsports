"""How unlikely was each NHL team's scoring night? Every team in every regular-season game since 2021-22, plus one game's shot chances.

    python nhl/review/unlikely_nights.py 2026020598 --out visual/video/data/replay_2026020598.json

For each team-game: the chance of scoring at least that many goals if every unblocked shot (no empty nets, no shootout) goes in at its
xG, worked out exactly. The league comparison uses common.oos_shots, so no shot is scored by a model that saw it. The named game's own
shot chances come from the production recipe with that game left out, the same as its recap.
"""
import argparse, json, pathlib

import common as c
import xg


def nights(sh):
    """One row per team-game with a goal: goals, xG and p, the chance of at least that many goals."""
    s = sh[(~sh.empty_net.astype(bool)) & (sh.period_type != "SO")]
    g = s.groupby(["game_id", "team_id"])
    out = g.agg(goals=("goal", "sum"), xg=("xg", "sum")).reset_index()
    out["p"] = [c.pmf(x.xg.values)[int(x.goal.sum()):].sum() for _, x in g]
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("game", type=int); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    n = nights(c.oos_shots()).sort_values("p").reset_index(drop=True)
    sh = c.shots(); season = xg.season_of(a.game)
    m = xg.fit(sh[xg.window(sh, season) & (sh.game_id != a.game)])
    t = sh[(sh.game_id == a.game) & (~sh.empty_net.astype(bool)) & (sh.period_type != "SO")]
    t = t.assign(xg=xg.predict(m, t))
    top = n[n.game_id == a.game].iloc[0]
    d = dict(game_id=a.game, since=c.label(c.SEASONS[0]), team_nights=2 * int(sh.game_id.nunique()), rank=int(top.name) + 1, team_id=int(top.team_id), goals=int(top.goals),
             next_least_likely=[dict(game_id=int(r.game_id), team_id=int(r.team_id), goals=int(r.goals), p=round(float(r.p), 7)) for r in n.head(4).itertuples()],
             shots={str(int(k)): [round(float(v), 4) for v in g.xg] for k, g in t.groupby("team_id")})
    pathlib.Path(a.out).write_text(json.dumps(d, indent=1) + "\n")
    print({k: v for k, v in d.items() if k != "shots"})


if __name__ == "__main__":
    main()
