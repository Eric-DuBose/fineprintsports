"""Pregame win chance and form lines for the tonight card, from our own FP-xG (no outside odds).

Team rating = 5v5 xG share, blending season to date and last 10 games. Win chance = logistic on the
rating gap + home ice, fit on this season's games (rating from games before each one).
`python nhl/game/pregame.py` prints a chronological holdout check (log loss vs a coin flip).
"""
import pathlib, pickle, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import xg

ID = {1: "NJD", 2: "NYI", 3: "NYR", 4: "PHI", 5: "PIT", 6: "BOS", 7: "BUF", 8: "MTL", 9: "OTT", 10: "TOR", 12: "CAR", 13: "FLA",
      14: "TBL", 15: "WSH", 16: "CHI", 17: "DET", 18: "NSH", 19: "STL", 20: "CGY", 21: "COL", 22: "EDM", 23: "VAN", 24: "ANA",
      25: "DAL", 26: "LAK", 28: "SJS", 29: "CBJ", 30: "MIN", 52: "WPG", 68: "UTA", 54: "VGK", 55: "SEA"}
SEASON = 20262027
LAST = 10


def table():
    """One row per team-game: game order, 5v5 xG for/against, goals for/against, win flag, home flag."""
    ev = xg.load([str(SEASON)])
    ev = ev[ev.season == SEASON]
    sh = xg.features(ev)
    m = pickle.load(open(xg.DATA / "xg_model.pkl", "rb"))
    sh["xg"] = xg.predict(m, sh)
    s5 = sh[sh.situation == 1551]
    rows = []
    for gid, g in ev.groupby("game_id"):
        h, a = int(g.home_id.iloc[0]), int(g.away_id.iloc[0])
        gl = g[(g.type == "goal") & (g.period_type != "SO")]
        hg, ag = int((gl.team_id == h).sum()), int((gl.team_id == a).sum())
        so = g[g.period_type == "SO"]
        if hg == ag:
            hw = (so[so.type == "goal"].team_id == h).sum() > (so[so.type == "goal"].team_id == a).sum()
            if len(so) == 0: continue
        else: hw = hg > ag
        x = s5[s5.game_id == gid]
        xh, xa = x[x.team_id == h].xg.sum(), x[x.team_id == a].xg.sum()
        rows.append((gid, h, a, xh, xa, hg, ag, int(hw)))
    return pd.DataFrame(rows, columns="gid h a xh xa hg ag hw".split()).sort_values("gid").reset_index(drop=True)


def ratings(t, upto=None):
    """team -> blended 5v5 xG share (0.5 = even) using games before `upto` (a game id) or all games."""
    t = t if upto is None else t[t.gid < upto]
    long = pd.concat([t.assign(team=t.h, xf=t.xh, xa_=t.xa), t.assign(team=t.a, xf=t.xa, xa_=t.xh)]).sort_values("gid")
    out = {}
    for tm, g in long.groupby("team"):
        sea = g.xf.sum() / max(g.xf.sum() + g.xa_.sum(), 1e-9)
        l = g.tail(LAST); rec = l.xf.sum() / max(l.xf.sum() + l.xa_.sum(), 1e-9)
        n = len(g); w = min(1, 0.4 + 0.0)  # fixed blend: 60% season, 40% last 10
        out[tm] = (0.6 * sea + 0.4 * rec, sea, rec, n)
    return out


def _feat(r, h, a):
    return [r[h][0] - r[a][0], 1.0] if h in r and a in r else None


def fit(t, min_games=8):
    X, y = [], []
    for i, g in t.iterrows():
        r = ratings(t, g.gid)
        if h_ok(r, g.h, min_games) and h_ok(r, g.a, min_games):
            X.append([r[g.h][0] - r[g.a][0]]); y.append(g.hw)
    lr = LogisticRegression(C=1.0).fit(np.array(X), y)
    return lr, len(y)


def h_ok(r, tm, n): return tm in r and r[tm][3] >= n


def win_prob(lr, r, home, away):
    """Home win probability. The intercept carries home ice."""
    return float(lr.predict_proba([[r[home][0] - r[away][0]]])[0, 1])


if __name__ == "__main__":
    t = table(); print(len(t), "games")
    cut = int(len(t) * .7)
    lr, n = fit(t.iloc[:cut])
    X, y = [], []
    for _, g in t.iloc[cut:].iterrows():
        r = ratings(t, g.gid)
        if h_ok(r, g.h, 8) and h_ok(r, g.a, 8): X.append([r[g.h][0] - r[g.a][0]]); y.append(g.hw)
    p = lr.predict_proba(np.array(X))[:, 1]; y = np.array(y)
    ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)); base = -np.mean(y * np.log(y.mean()) + (1 - y) * np.log(1 - y.mean()))
    print(f"train {n} test {len(y)}  logloss {ll:.4f}  home-rate baseline {base:.4f}  coin .6931  acc {((p>.5)==y).mean():.3f}  coef {lr.coef_[0][0]:.2f} icpt {lr.intercept_[0]:.3f}")


def team_stats():
    """team abbr -> {metric: (YTD, last 10)} for the tonight card, plus league (min, max) per metric over YTD and L10.
    Metrics: gf, ga (per game), sf (shots on goal per game), pp, pk (%), xg (5v5 xG share, %).
    Power plays = opponent minors (2 or 4 min), offsetting same-second minors dropped; PP goal = scorer had more skaters."""
    ev = xg.load([str(SEASON)]); ev = ev[ev.season == SEASON]
    T = table().set_index("gid")
    rows = []
    for gid, g in ev.groupby("game_id"):
        if gid not in T.index: continue
        h, a = int(g.home_id.iloc[0]), int(g.away_id.iloc[0])
        gl = g[(g.type == "goal") & (g.period_type != "SO")]
        sog = g[g.type.isin(["shot-on-goal", "goal"]) & (g.period_type != "SO")]
        pn = g[(g.type == "penalty") & g.pen_min.isin([2, 4])]
        keys = pn.groupby(["period", "sec"]).team_id.nunique(); off = set(keys[keys > 1].index)
        pn = pn[[(p, s) not in off for p, s in zip(pn.period, pn.sec)]]
        sk = lambda s, home: (int(s) // 10 % 10) if home else (int(s) // 100 % 10)
        for tm, opp, home in ((h, a, True), (a, h, False)):
            mine, theirs = gl[gl.team_id == tm], gl[gl.team_id == opp]
            ppg = sum(sk(s, home) > sk(s, not home) for s in mine.situation)
            ppga = sum(sk(s, not home) > sk(s, home) for s in theirs.situation)
            x = T.loc[gid]
            rows.append(dict(gid=gid, team=ID[tm], gf=len(mine), ga=len(theirs), sf=int((sog.team_id == tm).sum()),
                             ppg=ppg, ppo=int((pn.team_id == opp).sum()), ppga=ppga, pko=int((pn.team_id == tm).sum()),
                             xf=x.xh if home else x.xa, xa=x.xa if home else x.xh))
    R = pd.DataFrame(rows).sort_values("gid")
    def calc(g):
        pct = lambda n, d: 100 * n.sum() / d.sum() if d.sum() else 0.0
        return dict(gf=g.gf.mean(), ga=g.ga.mean(), sf=g.sf.mean(), pp=pct(g.ppg, g.ppo), pk=100 - pct(g.ppga, g.pko),
                    xg=pct(g.xf, g.xf + g.xa))
    out = {tm: {k: (v, calc(g.tail(LAST))[k]) for k, v in calc(g).items()} for tm, g in R.groupby("team")}
    lg = {k: (min(v[k][0] for v in out.values()), max(v[k][0] for v in out.values())) for k in ("gf", "ga", "sf", "pp", "pk", "xg")}  # YTD range sets the axis
    return out, lg
