"""What a trade does to the house NBA number: the shared rating and season sim, run on the old and the new rosters.

  python3 nba/trades/evaluate.py nba/trades/2026-12-29-davis.json

Nothing in the live model changes. The trade file lists who moves; this script moves them in the roster table for this
run only, so availability.past_adjustment re-rates every past game against the new full-strength rosters (the rule in
models.rating), and season_sim plays the rest of the schedule. Both runs share one random seed, so the gap between them
is the trade, not luck. A traded player's missed-game streak is carried over from his old team.

Limits: player value is box-score only (Game Score), so defense that never shows in a box
score is missed; players with no minutes this season count zero; anyone healthy is assumed to stay healthy.
"""
import csv, inspect, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import numpy as np  # noqa: E402
import availability as AV, models as M, season_sim as SS  # noqa: E402

_prepared, _streaks, _future = AV.prepared, AV._streaks, AV.future


def sim_with_wins():
    """season_sim.run, also returning every simulated win total (same code, one line added)."""
    src = inspect.getsource(SS.run)
    tail = '    out["_games"] = p_game'
    assert src.count(tail) == 1
    ns = dict(vars(SS)); exec(src.replace(tail, '    out["_wins"] = (teams, wins)\n' + tail), ns)
    return ns["run"]


def evaluate(asof, base, conf, moves=None, value=None, miss=None, S=10_000):
    """moves {player id: new team}; value {player id: points per 48} overrides; miss {player id: share of games missed}."""
    moves, value, miss = moves or {}, value or {}, miss or {}

    def prepared(a=None):
        V, rep = _prepared(a); V = V.copy()
        for p, t in moves.items():
            if p in V.index: V.loc[p, "team"] = t
        for p, v in value.items(): V.loc[p, "val"] = v
        return V, rep

    old = _prepared(asof)[0].team.to_dict()

    def streaks(team, a, R):
        out = _streaks(team, a, R)
        for p in moves:
            if p in R.index: out[p] = _streaks(old[p], a, R.loc[[p]])[p]
        return out

    def future(a, inj, games):
        F = _future(a, inj, games)
        for p, share in miss.items():                      # an average cost for the games he is expected to miss
            V, rep = prepared(a); R = AV.roster(V, V.team[p]); on = np.ones(len(R)); on[R.index.get_loc(p)] = 0
            F[V.team[p]] = F[V.team[p]] + share * float(AV._gap(R.mpg.values, R.val.values, rep, on[None, :])[0])
        return F

    AV.prepared, AV._streaks, AV.future = prepared, streaks, future
    AV._PAST.clear(); M._RATING.clear()
    try:
        R = sim_with_wins()(asof, base, S=S)
    finally:
        AV.prepared, AV._streaks, AV.future = _prepared, _streaks, _future
        AV._PAST.clear(); M._RATING.clear()
    teams, wins = R["_wins"]
    west = [i for i, t in enumerate(teams) if conf[t] == "West"]
    w = wins[:, west] + np.random.default_rng(1).random((S, len(west))) * 1e-3     # ties broken at random
    place = (-w).argsort(1).argsort(1) + 1
    names = [teams[i] for i in west]
    order = sorted(names, key=lambda t: -R[t]["rating"])
    out = {}
    for j, t in enumerate(names):
        out[t] = dict(rating=round(R[t]["rating"], 2), power=order.index(t) + 1, wins=round(R[t]["mean_w"], 1),
                      p10=R[t]["p10"], p90=R[t]["p90"], top6=round(float((place[:, j] <= 6).mean()), 3),
                      top10=round(float((place[:, j] <= 10).mean()), 3))
    byw = sorted(names, key=lambda t: -out[t]["wins"])
    for t in names: out[t]["finish"] = byw.index(t) + 1
    out["_all"] = {t: round(R[t]["rating"], 2) for t in teams}
    return out


if __name__ == "__main__":
    T = json.load(open(sys.argv[1])); asof = T["asof"]
    rows = list(csv.DictReader(open(HERE.parent / "data" / f"standings_{T['standings']}.csv")))
    base = {r["team"]: (int(r["w"]), int(r["l"])) for r in rows}; conf = {r["team"]: r["conf"] for r in rows}
    runs = {"before": evaluate(asof, base, conf), "after": evaluate(asof, base, conf, T["moves"])}
    for k, v in T.get("checks", {}).items():
        runs[k] = evaluate(asof, base, conf, T["moves"], v.get("value"), v.get("miss"))
    (pathlib.Path(sys.argv[1]).with_suffix(".result.json")).write_text(json.dumps(runs, indent=1))
    for k, r in runs.items():
        print(f"\n{k}")
        for t in sorted((x for x in r if x != "_all"), key=lambda t: -r[t]["wins"]):
            if k in ("before", "after") or t == T["team"]: print(f"  {t} {r[t]}")
        a = sorted(r["_all"].items(), key=lambda x: -x[1]); print("  league rating rank", [x[0] for x in a].index(T["team"]) + 1, a[:14])
