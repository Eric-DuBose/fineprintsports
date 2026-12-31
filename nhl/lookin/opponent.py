"""Restate a team's past games for tonight's opponent and rink: one factor per game for xG and one for shots on goal.

Every team gets an attack and a defense rating from all regulation play this season before tonight, plus home ice, by a log-link model whose
ratings are pulled toward average as far as the season's own spread says (REML). A past game's chances for are then multiplied by
exp(tonight's defense minus that game's defense, plus home ice); chances against use the attack ratings. Points percentage was tried and added
nothing. One factor for the whole game did as well as one per period in a walk-forward test (nhl/review/last5_opponent.py; results in docs/models/CHANGELOG.md)."""
import numpy as np
from scipy.optimize import minimize


def ratings(y, home, team, opp, N):
    """Quasi-Poisson, log link. y: per team-game; home: +.5 or -.5; team, opp: index 0..N-1. Returns home ice, attack, defense (allowed)."""
    y, home = np.asarray(y, float), np.asarray(home, float); I = np.eye(N)
    A = np.column_stack([np.ones(len(y)), home, I[team], I[opp]])
    eta, th = np.full(len(y), np.log(y.mean())), np.log([y.mean() * .1, .01, .01])
    for it in range(6):
        mu = np.exp(eta); z = eta + (y - mu) / mu; AW = A * mu[:, None]; G, b, zz = A.T @ AW, AW.T @ z, (z * mu * z).sum()

        def solve(th):
            phi, s = np.exp(th[0]), np.exp(th[1:])
            H = G / phi + np.diag(np.r_[0, 0, np.full(N, 1 / s[0]), np.full(N, 1 / s[1])]); L = np.linalg.cholesky(H); c = np.linalg.solve(H, b / phi)
            return .5 * (len(y) * th[0] + N * th[1:].sum() + 2 * np.log(np.diag(L)).sum() + zz / phi - c @ (b / phi)), c
        r = minimize(lambda t: solve(np.clip(t, -12, 5))[0], th, method="Nelder-Mead" if it == 0 else "L-BFGS-B", options=dict(maxiter=400))
        th = np.clip(r.x, -12, 5); c = solve(th)[1]; eta = A @ c
    return c[1], c[2:2 + N], c[2 + N:]


def factors(tg, team, games, opp, home):
    """tg: one row per team-game (game_id, team, opp, home True/False, xg, sog), regulation. games: [(game_id, opponent, at home)].
    Returns {game_id: {xg_for, sog_for, xg_against, sog_against}} to multiply that game's numbers by."""
    T = sorted(set(tg.team) | set(tg.opp)); ix = {t: i for i, t in enumerate(T)}; h = np.where(tg.home, .5, -.5)
    a, d = tg.team.map(ix).values, tg.opp.map(ix).values; out = {g: {} for g, _, _ in games}
    for k in ("xg", "sog"):
        ice, att, dfn = ratings(tg[k].values, h, a, d, len(T))
        for g, o, was_home in games:
            step = ice * (int(home) - int(was_home))
            out[g][k + "_for"] = float(np.exp(dfn[ix[opp]] - dfn[ix[o]] + step)); out[g][k + "_against"] = float(np.exp(att[ix[opp]] - att[ix[o]] - step))
    return out
