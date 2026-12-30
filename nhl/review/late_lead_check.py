"""One-goal leads in the last five minutes of regulation: does the live win chance match how often they held? (Eric, Dec 29 2026.)

The live model (gamedata.fit_wp) against the same model with one more term, LATE1: the sign of a one-goal lead times how far into the
last five minutes the game is. Five minutes was picked on 2022 to 2025 from windows of 2 to 20 minutes; 2026 is the check. Each season is scored by models fit on the seasons before it. Intervals resample whole games.

  python nhl/review/late_lead_check.py
"""
import pathlib, sys
import numpy as np, pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "game"))
import gamedata as G, pregame, xg  # noqa: E402

LATE = 300   # seconds; the same window as gamedata.LATE


def rows(ev, pre):
    """Every regulation event with its game state, as fit_wp builds them, and who won."""
    ev = ev.sort_values(["game_id", "idx"]); g = ev[ev.type == "goal"]; h = g.team_id == g.home_id; so = g.period_type == "SO"
    n = lambda m: g[m].groupby("game_id").size().reindex(ev.game_id.unique()).fillna(0)
    d, s = n(h & ~so) - n(~h & ~so), n(h & so) - n(~h & so); win = ((d > 0) | ((d == 0) & (s > 0))).astype(int)
    r = ev[(ev.period <= 3) & ev.game_id.isin(pre.dropna().index)]; k = r.type == "goal"
    r = r.assign(d=(k & (r.team_id == r.home_id)).groupby(r.game_id).cumsum() - (k & (r.team_id != r.home_id)).groupby(r.game_id).cumsum())
    r = r[pd.to_numeric(r.situation, errors="coerce").notna()]; c = pd.to_numeric(r.situation).astype(int).astype(str).str.zfill(4)
    ag, as_, hs, hg = (c.str[i].astype(int) for i in range(4)); left = (3600 - ((r.period - 1) * 1200 + r.sec)).clip(lower=0)
    return pd.DataFrame({"g": r.game_id.values, "season": r.game_id.values // 1000000, "left": left.values, "d": r.d.values,
                         "sk": ((hs - (hg == 0)) - (as_ - (ag == 0))).clip(-2, 2).values, "eh": (hg == 0).astype(int).values, "ea": (ag == 0).astype(int).values,
                         "lp": G.logit_pre(pre.reindex(r.game_id).values), "y": win.reindex(r.game_id).values})


def X(r, late):
    x, off = G._wp_X(r.d.values, r.left.values / 3600, r.sk.values, r.eh.values, r.ea.values, r.lp.values)
    if late: x = np.column_stack([x, np.where(r.d.abs() == 1, r.d, 0) * np.clip(1 - r.left.values / LATE, 0, 1)])
    return x, off


def main():
    ev = xg.load(); sh = xg.features(ev); sh["xg"] = xg.predict(xg.fit(sh), sh); T = pregame.games(ev, sh); R = rows(ev, pregame.walk_forward(pregame.features(T)))
    out = []
    for s in sorted(R.season.unique())[1:]:
        a, b = R[R.season < s], R[R.season == s].copy()
        for late in (0, 1):
            x, o = X(a, late); m = G.WPModel().fit(x, o, a.y.values); b[f"p{late}"] = m.prob(*X(b, late))
        out.append(b); print(s, len(b.g.unique()), "games; late term", round(m.coef_[-1], 3))
    D = pd.concat(out); D = D[D.left > 0]
    for c in ("p0", "p1"): D["l" + c] = -np.log(np.clip(np.where(D.y == 1, D[c], 1 - D[c]), 1e-9, 1))
    rng = np.random.default_rng(1)
    for name, q in (("all regulation events", D), ("this season, all", D[D.season == 2026]), ("last 5:00", D[D.left <= 300]), ("last 5:00, one-goal lead", D[(D.left <= 300) & (D.d.abs() == 1)]), ("last 1:00, one-goal lead", D[(D.left <= 60) & (D.d.abs() == 1)]), ("last 5:00, one-goal lead, this season", D[(D.left <= 300) & (D.d.abs() == 1) & (D.season == 2026)])):
        z = q.groupby("g").agg(v=("lp0", "sum"), w=("lp1", "sum"), n=("lp0", "size")); v, w, n = z.values.T; i = rng.integers(0, len(z), (2000, len(z)))
        k = (v[i].sum(1) - w[i].sum(1)) / n[i].sum(1); print(f"{name}: {len(q)} events, {len(z)} games, log loss {v.sum() / n.sum():.4f} -> {w.sum() / n.sum():.4f}, gain {(v.sum() - w.sum()) / n.sum():.4f} [{np.quantile(k, .025):.4f}, {np.quantile(k, .975):.4f}]")
    # state at a set moment, one row per game: what each model said for the leader and how often he won
    for s in (300, 240, 120, 60, 30, 10, 6):
        q = D[D.left >= s].groupby("g").tail(1); q = q[q.d.abs() == 1].copy(); u = q.d > 0
        # the same state with s seconds left
        q["left"] = float(s); say = []
        for late in (0, 1):
            p = np.empty(len(q))
            for se in q.season.unique():
                a = MODELS.setdefault((se, late), G.WPModel().fit(*X(R[R.season < se], late), R[R.season < se].y.values)); j = (q.season == se).values; p[j] = a.prob(*X(q[j], late))
            say.append(np.where(u, p, 1 - p).mean())
        print(f"{s:>4} seconds left, up one: {len(q)} games, now {100 * say[0]:.1f}%, with the late term {100 * say[1]:.1f}%, held {100 * (q.y == u).mean():.1f}%")


MODELS = {}
if __name__ == "__main__":
    main()
