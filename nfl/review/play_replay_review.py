"""Review of model 24, v3: Deserve to win as a play replay (nfl/play_replay.py) against the possession replay it replaced.

    python nfl/review/play_replay_review.py PBP_DIR      # PBP_DIR holds nflverse play_by_play_<YEAR>.parquet as <YEAR>.parquet
                                                         # for 2019-2025; about 2 minutes; writes data/play_replay_validation.json

Each season is scored with the house expected points model (data/house_models.pkl, fit on 2022-25, so 2019-21 and 2026 are
unseen seasons for it). The league averages are refit without the season being tested; the
kickoff average is the season before it, as in production.
  1. Spread: the replay says how far a game's margin could have moved. Split each game's possessions into odd and even
     halves; their difference, divided by the replay's standard deviation, should have a standard deviation of 1.00 and pass
     1.645 in 10% of games.
  2. Prediction: a team's deserved margin so far (after 3 to 13 games) against its margin the rest of the season, each season
     predicted by a line fit on the other seasons. Compared with the score and with the possession replay (refit before every
     test season, 2021-25), paired by team-season (4,000 bootstrap samples).
  3. Agreement with the result, for the record: how often the winner is under 50%, Brier, logistic slope and intercept.
"""
import json, pathlib, sys, warnings
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

NFL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NFL))
import pickle  # noqa: E402
import dtw_model as DT, models_cols, play_replay as R, refresh  # noqa: E402
warnings.filterwarnings("ignore")
YEARS = list(range(2019, 2026))


def scored(d, y):
    import pyarrow.parquet as pq
    M = pickle.load(open(NFL / "data/house_models.pkl", "rb")); f = f"{d}/{y}.parquet"; have = set(pq.ParquetFile(f).schema.names)
    want = set(models_cols.COLS) | set(DT.COLS) | {"season_type", "week", "fixed_drive", "fixed_drive_result"}
    p = refresh.chrono(pd.read_parquet(f, columns=[c for c in want if c in have]))
    st = p.down.notna() & p.posteam.notna() & p.play_type.isin(["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"])
    p["ep_h"] = np.nan; p.loc[st, "ep_h"] = M["ep"].predict_proba(refresh.feats(p[st])) @ refresh.VAL
    p["epa_h"] = p.groupby("game_id", group_keys=False).apply(refresh.epa_game)
    fa = p.field_goal_attempt == 1; kd = np.minimum(p.loc[fa, "kick_distance"].fillna(40).astype(float), M.get("fg_cap", np.inf))
    p["fg_xmake"] = np.nan; p.loc[fa, "fg_xmake"] = M["fg"].predict_proba(np.c_[kd, kd ** 2])[:, 1]
    return p


def season_rows(p, k):
    out = []
    for gid, g in p.groupby("game_id"):
        r = R.replay(g, k, n=4000); q = R.values(g, k); s = np.where(q.posteam == r["home"], 1, -1) * q.v
        odd = (q.fixed_drive.values // 2) % 2 == 1
        sd = np.sqrt(sum(len(x) * x.var(ddof=0) for _, x in q.groupby("posteam").v))
        out.append(dict(game_id=gid, week=int(g.week.iloc[0]), season=int(g.season.iloc[0]) if "season" in g else int(gid[:4]), home=r["home"], away=r["away"],
                        act=float(g.home_score.iloc[0] - g.away_score.iloc[0]), p=r["p"], m=r["m"], z=float((s[odd].sum() - s[~odd].sum()) / sd)))
    return pd.DataFrame(out)


def old_margin(P, y):
    m = DT.fit(pd.concat([P[k] for k in range(2019, y)], ignore_index=True)); s = DT.last_snaps(P[y]); pr = DT.drive_probs(s, m)
    home = np.where(s.posteam == s.home_team, 1, -1); d = home * (pr @ DT.OUTS - DT.OUTS[DT.label(s)])
    return pd.Series(d).groupby(s.game_id.values).sum()   # add the real margin: possession values replace what happened


def logit(z, y):
    X = np.c_[np.ones(len(z)), z]; b = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ b)); H = (X * (p * (1 - p))[:, None]).T @ X; b = b + np.linalg.solve(H, X.T @ (y - p))
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


def main(d):
    with ProcessPoolExecutor(4) as ex:
        P = dict(zip(YEARS, ex.map(scored, [d] * len(YEARS), YEARS))); P[2026] = pd.read_pickle(NFL / "data/pbp_2026_house.pkl")
        ks = [{**R.fit([P[x] for x in YEARS if x != y], season=P[y - 1 if y - 1 in P else y + 1])} for y in P]
        G = pd.concat(ex.map(season_rows, P.values(), ks), ignore_index=True)
        old = pd.concat(ex.map(old_margin, [P] * 5, range(2021, 2026)))
    G["old"] = G.game_id.map(old) + G.act; res = {}
    for y, x in G.groupby("season"):
        z = x.z; x = x[x.act != 0]; w = (x.act > 0).values.astype(float); q = x.p.clip(.0005, .9995); b, se = logit(np.log(q / (1 - q)).values, w)
        res[str(y)] = dict(games=len(x), spread_sd=round(float(z.std()), 3), outside_90=round(float((z.abs() > 1.645).mean()), 3),
                           winner_under_50=round(float(((x.p > .5) != (w > 0)).mean()), 3), brier=round(float(((x.p - w) ** 2).mean()), 3),
                           slope=[round(float(v), 2) for v in (b[1], b[1] - 1.96 * se[1], b[1] + 1.96 * se[1])],
                           intercept=[round(float(v), 2) for v in (b[0], b[0] - 1.96 * se[0], b[0] + 1.96 * se[0])], corr_margin=round(float(x.m.corr(x.act)), 3))
    r = G[G.week <= 18]; L = pd.concat([r.assign(t=r.home, s=1), r.assign(t=r.away, s=-1)]); cut = []
    for (y, t), x in L.sort_values("week").groupby(["season", "t"]):
        a = x[["act", "m", "old"]].values * x.s.values[:, None]
        cut += [[y, t, *a[:c].mean(0), a[c:, 0].mean()] for c in range(3, 14) if len(a) > c + 1]
    C = pd.DataFrame(cut, columns=["y", "t", "score", "new", "old", "rest"]); out = {}
    for name, use, cols in (("2019-2026", C, ["score", "new"]), ("2021-2025", C[C.old.notna()].copy(), ["score", "new", "old"])):
        use = use.copy()
        for c in cols:
            for y in use.y.unique():
                a, b = use[use.y != y], use.y == y; use.loc[b, "e_" + c] = (np.polyval(np.polyfit(a[c], a.rest, 1), use.loc[b, c]) - use.loc[b, "rest"]) ** 2
        g = use.groupby(["y", "t"])[["e_" + c for c in cols]].agg("sum"); n = use.groupby(["y", "t"]).size().values; rng = np.random.default_rng(1)
        i = rng.integers(0, len(g), (4000, len(g))); rm = np.sqrt(g.values[i].sum(1) / n[i].sum(1)[:, None]); o = dict(cuts=len(use), rmse={c: round(float(np.sqrt(use["e_" + c].mean())), 3) for c in cols})
        for j, c in enumerate(cols):
            if c != "new": o["new_minus_" + c] = [round(float(v), 3) for v in (np.sqrt(use.e_new.mean()) - np.sqrt(use["e_" + c].mean()), *np.percentile(rm[:, 1] - rm[:, j], [2.5, 97.5]))]
        out[name] = o
    J = {"seasons": res, "rest_of_season": out}; (NFL / "data/play_replay_validation.json").write_text(json.dumps(J, indent=1) + "\n"); print(json.dumps(J, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
