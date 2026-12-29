"""What a first period between two teams should look like, for nhl/lookin/story.py. Posts nothing.

    python3 nhl/lookin/expected.py TBL CAR FLA 2026020601 expected.json     away, home, last opponent, last game id

Ridge fit on this season's first periods (team, opponent, home ice). Goals = the xG estimate times the season's first period
goals per xG. Checked by the Statistician Dec 28 2026 for one post: beats the home-road average by 4% on xG and 6% on shots out of
sample. It knows nothing about tonight's goalies or lineups. A regular feature needs a registry entry and a multi-season test.
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nhl/game"))
import numpy as np, pandas as pd  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.model_selection import GroupKFold, cross_val_score  # noqa: E402
import xg  # noqa: E402
from pregame_v3 import ID  # noqa: E402

ALPHAS = [10, 15, 30, 60, 100, 200, 400]


def main(away, home, last_opp, last_gid, out):
    sh = xg.features(xg.load()); sh["xg"] = xg.predict(xg.fit(sh[xg.window(sh)]), sh)
    s = sh[(sh.season == sh.season.max()) & (sh.period == 1) & ~sh.empty_net].copy()
    s["sog"] = s.type != "missed-shot"; s["near"] = (s.dist <= 20) & (s.depth > 0)
    a = s.groupby(["game_id", "team_id"]).agg(xg=("xg", "sum"), sog=("sog", "sum"), near=("near", "sum"), goals=("goal", "sum"))
    rows = []
    for gid, r in s.groupby("game_id")[["home_id", "away_id"]].first().iterrows():
        for t, o in ((r.home_id, r.away_id), (r.away_id, r.home_id)):
            v = a.loc[(gid, t)] if (gid, t) in a.index else dict.fromkeys(a.columns, 0)
            rows.append(dict(gid=gid, team=ID[int(t)], opp=ID[int(o)], home=float(t == r.home_id), **{c: float(v[c]) for c in a.columns}))
    R = pd.DataFrame(rows)
    X = pd.concat([pd.get_dummies(R.team, prefix="o"), pd.get_dummies(R.opp, prefix="d"), R.home], axis=1).astype(float)
    res = {away: {}, home: {}}
    for c in ("xg", "sog", "near"):
        cv = [cross_val_score(Ridge(alpha=k), X, R[c], groups=R.gid, cv=GroupKFold(10), scoring="neg_mean_squared_error").mean() for k in ALPHAS]
        m = Ridge(alpha=ALPHAS[int(np.argmax(cv))]).fit(X, R[c])
        for t, o, h in ((away, home, 0), (home, away, 1)):
            x = pd.Series(0.0, index=X.columns); x[f"o_{t}"] = 1; x[f"d_{o}"] = 1; x["home"] = h
            res[t][c] = round(float(m.predict(x.to_frame().T)[0]), 3)
    for t in (away, home): res[t]["goals"] = round(res[t]["xg"] * float(R.goals.sum() / R.xg.sum()), 3)
    res["curve"] = [round(float(s[s.sec <= 60 * k].xg.sum() / s.xg.sum()), 4) for k in range(21)]
    res["fla"] = [dict(sec=int(r.sec), team=away if ID[int(r.team_id)] == away else last_opp, xg=float(r.xg), goal=int(r.goal), type=r.type,
                       depth=float(r.depth), lat=float(r.lat)) for r in s[s.game_id == int(last_gid)].itertuples()]
    pathlib.Path(out).write_text(json.dumps(res)); print({t: res[t] for t in (away, home)}, len(res["fla"]), "shots last game")


if __name__ == "__main__":
    main(*sys.argv[1:6])
