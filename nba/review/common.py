"""Shared helpers for the NBA model review (nba/review/). Read-only with respect to the repo: nothing here writes
into nba/data/. Scratch output goes to /tmp/nba-review/.

The rating code below is a parametric copy of the three production rating systems:
  models.power        y = real net rating per 100,                 lam 8, half-life 40, no prior
  predict.ratings     y = 0.7 real + 0.3 shot-quality net per 100, lam 8, half-life 40, no prior
  season_sim.ratings  same target as predict, ridge toward half of last season's adjusted net rating, fading by 25 GP
`check_against_repo()` asserts that the copies reproduce the repo functions to 1e-9 on the current season.
"""
import json, math, pathlib, sys
import numpy as np, pandas as pd

REPO = pathlib.Path(__file__).resolve().parents[2]
NBA = REPO / "nba"
sys.path.insert(0, str(NBA))
TMP = pathlib.Path("/tmp/nba-review"); TMP.mkdir(parents=True, exist_ok=True)
HIST = TMP / "hist"

import models as M          # noqa: E402
import predict as P         # noqa: E402
import season_sim as SS     # noqa: E402
import model as OLD         # noqa: E402
from teams import abbr      # noqa: E402

SQ2 = math.sqrt(2)


def phi(x):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(x, float) / SQ2))


# ---------------------------------------------------------------- metrics
def brier(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float); return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2)))


def calib(p, y, edges=(0, .2, .35, .5, .65, .8, 1.0001)):
    p, y = np.asarray(p, float), np.asarray(y, float)
    b = np.digitize(p, edges[1:-1])
    rows = []
    for k in range(len(edges) - 1):
        m = b == k
        if m.sum():
            rows.append({"bin": f"{edges[k]:.2f}-{min(edges[k + 1], 1):.2f}", "n": int(m.sum()),
                         "pred": round(float(p[m].mean()), 3), "actual": round(float(y[m].mean()), 3)})
    return rows


def ece(p, y, nb=10):
    p, y = np.asarray(p, float), np.asarray(y, float)
    b = np.minimum((p * nb).astype(int), nb - 1)
    return float(sum(abs(p[b == k].mean() - y[b == k].mean()) * (b == k).mean() for k in range(nb) if (b == k).any()))


def score(p, y, margin_pred=None, margin=None):
    out = {"n": int(len(p)), "brier": round(brier(p, y), 4), "logloss": round(logloss(p, y), 4),
           "acc": round(float(np.mean((np.asarray(p) > .5) == np.asarray(y, bool))), 3)}
    if margin_pred is not None:
        out["margin_rmse"] = round(rmse(margin_pred, margin), 2)
    return out


def boot_diff(loss_a, loss_b, B=2000, seed=1):
    """Paired bootstrap of mean(loss_a - loss_b): (mean, 2.5%, 97.5%)."""
    d = np.asarray(loss_a) - np.asarray(loss_b); rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return round(float(d.mean()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)


# ---------------------------------------------------------------- game tables
def poss(fga, orb, tov, fta, fga_o, orb_o, tov_o, fta_o):
    return 0.5 * ((fga - orb + tov + 0.44 * fta) + (fga_o - orb_o + tov_o + 0.44 * fta_o))


def current_games():
    """One row per 2026-27 final: date (ET), home, away, scores, possessions, net per 100, xm (cached shot-quality margin)."""
    t = M.tg(); h = t[t.home].copy()
    xm = P._xm()
    g = pd.DataFrame({"game_id": h.game_id.astype(str), "date": h.date, "home": h.team, "away": h.opp,
                      "home_score": h.pts, "away_score": h.pts_o, "poss": h.poss, "net": h.net})
    g["xm"] = g.game_id.map(xm)
    return g.sort_values(["date", "game_id"]).reset_index(drop=True)


def hist_games(season):
    if season == 2027:          # this season, same columns
        return current_games()
    g = pd.read_csv(HIST / f"games_{season}.csv", dtype={"game_id": str})
    g["poss"] = poss(g.fga_h, g.orb_h, g.tov_h, g.fta_h, g.fga_a, g.orb_a, g.tov_a, g.fta_a)
    # 2017-18 has scores only, and one 2025-26 game has no box: use the season's mean pace (100 if none)
    g["poss"] = g.poss.fillna(g.poss.mean() if g.poss.notna().any() else 100.0)
    g["net"] = 100 * (g.home_score - g.away_score) / g.poss
    g["xm"] = np.nan
    return g.reset_index(drop=True)


# ---------------------------------------------------------------- ratings (parametric copy of the three systems)
def ridge(g, asof, lam=8.0, hl=40.0, w_shot=0.0, prior=None, lam0=6.0, fade_gp=25.0, lam_floor=8.0, teams=None,
          hca_pen=0.1, xcol="xm"):
    """Ratings from games before `asof`. Returns (ratings Series per 100, hca per 100, pace).
    prior: {team: rating per 100} (already regressed); None = shrink to 0 with weight lam."""
    x = g[g.date < asof]
    teams = teams or sorted(set(g.home) | set(g.away)); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    if w_shot:
        xnet = (x[xcol] / x.poss * 100).fillna(x.net)
        y = ((1 - w_shot) * x.net + w_shot * xnet).values
    else:
        y = x.net.values
    X = np.zeros((len(x), n + 1))
    X[np.arange(len(x)), x.home.map(ix).values] = 1; X[np.arange(len(x)), x.away.map(ix).values] = -1; X[:, n] = 1
    age = (pd.to_datetime(asof) - pd.to_datetime(x.date)).dt.days.values
    w = 0.5 ** (age / hl) if hl else np.ones(len(x))
    if prior is None:
        Pm = np.eye(n + 1) * lam; Pm[n, n] = hca_pen; pr = np.zeros(n + 1)
    else:
        fade = max(0.0, 1 - 2 * len(x) / n / fade_gp) if fade_gp else 1.0
        pr = np.r_[[fade * prior.get(k, 0.0) for k in teams], 0.0]; pr[:n] -= pr[:n].mean()
        Pm = np.eye(n + 1) * (lam0 * fade + lam_floor * (1 - fade)); Pm[n, n] = hca_pen
    b = np.linalg.solve(X.T @ (X * w[:, None]) + Pm, X.T @ (w * y) + Pm @ pr)
    r = pd.Series(b[:n], index=teams); r -= r.mean()
    return r, float(b[n]), float(x.poss.mean()) if len(x) else 100.0


def b2b_flags(g):
    """(home on 2nd night, away on 2nd night) for each game, from the game table itself."""
    last = {}
    days = {}
    for r in g.itertuples():
        days.setdefault(r.home, set()).add(r.date); days.setdefault(r.away, set()).add(r.date)
    prev = lambda d: (pd.Timestamp(d) - pd.Timedelta(days=1)).date().isoformat()
    return (np.array([prev(r.date) in days[r.home] for r in g.itertuples()]),
            np.array([prev(r.date) in days[r.away] for r in g.itertuples()]))


def prior_2025_26():
    import csv
    pr = {r["team"]: float(r["nrtg_adj"]) for r in csv.DictReader(open(SS.PRIOR_CSV))}
    # house abbr -> ESPN code used in the game tables
    inv = {}
    for code in set(M.GAMES.home) | set(M.GAMES.away):
        inv[abbr(code)] = code
    return {inv[k]: SS.PRIOR_REG * v for k, v in pr.items() if k in inv}


def check_against_repo(asof="2026-12-01"):
    g = current_games()
    r1, h1, p1 = M.power(asof); a = ridge(g, asof)
    r2, h2, p2 = P.ratings(asof); b = ridge(g, asof, w_shot=P.W_SHOT)
    r3, h3, p3 = SS.ratings(asof); c = ridge(g, asof, w_shot=P.W_SHOT, prior=prior_2025_26())
    assert np.allclose(r1.sort_index().values, a[0].sort_index().values, atol=1e-9) and abs(h1 - a[1]) < 1e-9 and abs(p1 - a[2]) < 1e-9
    assert np.allclose(r2.sort_index().values, b[0].sort_index().values, atol=1e-9) and abs(h2 - b[1]) < 1e-9
    c3 = c[0].copy(); c3.index = [abbr(k) for k in c3.index]
    assert np.allclose(r3.sort_index().values, c3.sort_index().values, atol=1e-9) and abs(h3 - c[1]) < 1e-9
    return True


def dump(name, obj):
    f = TMP / f"{name}.json"; f.write_text(json.dumps(obj, indent=1, default=str)); return f
