"""NFL season simulation: plays out every remaining regular-season game 10,000 times, then the playoffs.

    from sim import run;  R = run("nfl/raw/games.csv", S=10000)

Method (full write-up: site/src/content/methods/nfl-season-simulation.md):
  1. Ratings. Ridge regressions on this season's games give each team a power rating (points of margin vs an average
     team, adjusted for opponent and home field) plus offense and defense scoring ratings for the game total.
     The power ratings start from half of last season's rating (PRIOR_CARRY) and this season's games pull them away
     from it (LAM_TEAM sets how hard), so Week 1 has a real opinion instead of picking every home team.
     Tuned walk-forward on 2021-25 (lowest margin error); see prior_ratings().
  2. Each game: expected margin = home edge + rating gap (+ small rest-days adjustment); expected total from the scoring
     ratings (+ weather when the schedule file has it). Margin ~ Normal(m, 13), total ~ Normal(t, 9.5).
  3. Each simulated season first draws one rating shock per team (sd 2 points: "we may have this team wrong"), so a
     team's good or bad luck carries across all its games. Then every remaining game is drawn.
  4. Seeds follow the displayed tiebreaker chain. Playoffs: 7 per conference, seed 1 byes, higher seed hosts,
     reseeded each round, Super Bowl on a neutral field.
Outputs: per team final record, playoff / division / #1 seed / conference / Super Bowl odds; per upcoming game the most likely
final score and each team's playoff-odds swing (win vs loss), which drives the high-leverage ranking and the clinch flags.
"""
import math
import numpy as np, pandas as pd

DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAMS = sorted(t for ts in DIVS.values() for t in ts)
IX = {t: i for i, t in enumerate(TEAMS)}
DIV_ID = np.array([next(i for i, ts in enumerate(DIVS.values()) if t in ts) for t in TEAMS])
CONF_ID = DIV_ID // 4
SD_MARGIN, SD_TOTAL, RATING_SD, HFA_PRIOR = 13.0, 9.5, 2.0, 1.5
PRIOR_CARRY = 0.5    # share of last season's power rating carried into this season
LAM_TEAM = 8.0       # ridge weight pulling each team toward that start (was 3.0 toward zero, before the carryover)
PRIOR_LAM = 3.0      # ridge weight used when rating last season itself
REST_PTS = 0.35      # points per day of rest advantage (capped at 3 days)
GAMES_PER = 17


def ridge(X, y, lam, prior=None):
    prior = np.zeros(X.shape[1]) if prior is None else prior
    return np.linalg.solve(X.T @ X + np.diag(lam), X.T @ y + lam * prior)


def margin_ratings(done, prior=None, lam_team=LAM_TEAM):
    """Ridge: home margin = hfa*(not neutral) + r_home - r_away, each r pulled toward prior (zeros if None)."""
    k = len(TEAMS)
    pr = np.r_[np.zeros(k) if prior is None else np.asarray(prior, float), HFA_PRIOR]
    if not len(done):
        return pr[:k] - pr[:k].mean(), HFA_PRIOR
    n = len(done)
    h = done.home_team.map(IX).to_numpy(); a = done.away_team.map(IX).to_numpy()
    X = np.zeros((n, k + 1)); X[np.arange(n), h] = 1; X[np.arange(n), a] = -1; X[:, -1] = (done.location != "Neutral").to_numpy()
    b = ridge(X, (done.home_score - done.away_score).to_numpy(float), np.r_[np.full(k, lam_team), 20.0], pr)
    return b[:k] - b[:k].mean(), b[-1]


def prior_ratings(games, season):
    """PRIOR_CARRY x last season's power ratings (regular season, rated with PRIOR_LAM toward zero). Zeros if missing."""
    last = games[(games.season == season - 1) & (games.game_type == "REG") & games.home_score.notna() & games.away_score.notna()]
    if not len(last):
        return np.zeros(len(TEAMS))
    r, _ = margin_ratings(last, None, PRIOR_LAM)
    return PRIOR_CARRY * r


def fit(done, prior=None):
    """Margin ratings r, home edge, scoring ratings (off, dfn), league mean points per team-game."""
    n, k = len(done), len(TEAMS)
    h = done.home_team.map(IX).to_numpy(); a = done.away_team.map(IX).to_numpy()
    neutral = (done.location == "Neutral").to_numpy()
    hs, as_ = done.home_score.to_numpy(float), done.away_score.to_numpy(float)
    r, hfa = margin_ratings(done, prior)
    # scoring: pts = mu + off[team] + dfn[opp] + hfa_pts*home   (dfn > 0 = leaky defense)
    mu = (hs.sum() + as_.sum()) / (2 * n) if n else 22.0   # no games yet: a typical NFL team-game
    X2 = np.zeros((2 * n, 2 * k + 1)); y2 = np.r_[hs, as_] - mu
    X2[np.arange(n), h] = 1; X2[np.arange(n), k + a] = 1; X2[np.arange(n), -1] = ~neutral
    X2[n + np.arange(n), a] = 1; X2[n + np.arange(n), k + h] = 1
    b2 = ridge(X2, y2, np.r_[np.full(2 * k, 15.0), 20.0])
    return r, hfa, b2[:k], b2[k:2 * k], mu


def tiebreak_order(idx, pct, W, dw, dl, cw, cl, pd_, same_div):
    """Order team indices by the displayed chain: record, head-to-head among the tied teams,
    division record (same division only), conference record, point differential."""
    out = []
    for p in sorted({pct[i] for i in idx}, reverse=True):
        grp = [i for i in idx if pct[i] == p]
        if len(grp) > 1:
            def key(i):
                w = sum(W[i, j] for j in grp if j != i); l = sum(W[j, i] for j in grp if j != i)
                h2h = w / (w + l) if w + l else .5
                dp = dw[i] / (dw[i] + dl[i]) if (dw[i] + dl[i]) else .5
                cp = cw[i] / (cw[i] + cl[i]) if (cw[i] + cl[i]) else .5
                return (-h2h, -(dp if same_div else 0), -cp, -pd_[i], i)
            grp.sort(key=key)
        out += grp
    return out


def seeds_for(wins, ties, W, dw, dl, cw, cl, pd_):
    pct = {i: (wins[i] + ties[i] / 2) / GAMES_PER for i in range(32)}
    seed = {}
    for c in (0, 1):
        winners, rest = [], []
        for d in range(4 * c, 4 * c + 4):
            order = tiebreak_order([i for i in range(32) if DIV_ID[i] == d], pct, W, dw, dl, cw, cl, pd_, True)
            winners.append(order[0]); rest += order[1:]
        winners = tiebreak_order(winners, pct, W, dw, dl, cw, cl, pd_, False)
        wc = tiebreak_order(rest, pct, W, dw, dl, cw, cl, pd_, False)[:3]
        for s, i in enumerate(winners + wc, 1):
            seed[i] = s
    return seed


def win_prob(r, hfa, h, a, neutral=False):
    return 0.5 * (1 + math.erf(((0 if neutral else hfa) + r[h] - r[a]) / SD_MARGIN / math.sqrt(2)))


def playoffs(seed_of, r, hfa, rng):
    """One playoff run. seed_of: {team index: seed}. Returns (conference champs [afc, nfc], champion)."""
    champs = []
    for c in (0, 1):
        by = {s: i for i, s in seed_of.items() if CONF_ID[i] == c}
        def play(hi, lo):  # higher seed hosts
            return hi if rng.random() < win_prob(r, hfa, hi, lo) else lo
        wc = [play(by[2], by[7]), play(by[3], by[6]), play(by[4], by[5])]
        pool = sorted([by[1]] + wc, key=lambda i: next(s for s, t in by.items() if t == i))
        sd = lambda i: next(s for s, t in by.items() if t == i)
        a = play(pool[0], pool[3]); b = play(pool[1], pool[2])
        hi, lo = (a, b) if sd(a) < sd(b) else (b, a)
        champs.append(play(hi, lo))
    f, n = champs
    champ = f if rng.random() < win_prob(r, hfa, f, n, neutral=True) else n
    return champs, champ


def run(games_csv, season=2026, S=10000, seed=7, upcoming_from=None):
    rng = np.random.default_rng(seed)
    allg = pd.read_csv(games_csv, low_memory=False)
    g = allg[(allg.season == season) & (allg.game_type == "REG")].copy()
    g["done"] = g.home_score.notna() & g.away_score.notna()
    done, left = g[g.done], g[~g.done].sort_values(["week", "gameday", "gametime"]).reset_index(drop=True)
    r0, hfa, off, dfn, mu = fit(done, prior_ratings(allg, season))

    # played-game tallies
    wins0 = np.zeros(32); ties0 = np.zeros(32); loss0 = np.zeros(32)
    W = np.zeros((S, 32, 32)); dw = np.zeros((S, 32)); dl = np.zeros((S, 32)); cw = np.zeros((S, 32)); cl = np.zeros((S, 32))
    pdiff = np.zeros((S, 32)); pf = np.zeros(32); pa = np.zeros(32)
    W0 = np.zeros((32, 32)); dw0 = np.zeros(32); dl0 = np.zeros(32); cw0 = np.zeros(32); cl0 = np.zeros(32)
    for x in done.itertuples():
        h, a = IX[x.home_team], IX[x.away_team]
        for me, op, f_, a_ in ((h, a, x.home_score, x.away_score), (a, h, x.away_score, x.home_score)):
            pf[me] += f_; pa[me] += a_
            if f_ > a_:
                wins0[me] += 1; W0[me, op] += 1
                if DIV_ID[me] == DIV_ID[op]: dw0[me] += 1
                if CONF_ID[me] == CONF_ID[op]: cw0[me] += 1
            elif f_ < a_:
                loss0[me] += 1
                if DIV_ID[me] == DIV_ID[op]: dl0[me] += 1
                if CONF_ID[me] == CONF_ID[op]: cl0[me] += 1
            else:
                ties0[me] += 1
    W[:] = W0; dw[:] = dw0; dl[:] = dl0; cw[:] = cw0; cl[:] = cl0; pdiff[:] = (pf - pa)
    wins = np.tile(wins0, (S, 1))

    # per-sim rating shocks (one per team), carried through every game of that simulated season
    shock = rng.normal(0, RATING_SD, (S, 32))
    G = len(left)
    hw = np.zeros((S, G), bool); M = np.zeros((S, G)); T = np.zeros((S, G))
    for k, x in enumerate(left.itertuples()):
        h, a = IX[x.home_team], IX[x.away_team]
        neutral = x.location == "Neutral"
        m = (0 if neutral else hfa) + (r0[h] - r0[a]) + (shock[:, h] - shock[:, a])
        rest = np.clip(float(x.home_rest) - float(x.away_rest), -3, 3) if pd.notna(x.home_rest) and pd.notna(x.away_rest) else 0
        m = m + REST_PTS * rest
        t = 2 * mu + 0.75 * (off[h] + dfn[a] + off[a] + dfn[h])   # scoring ratings shrunk 25% more: the additive model overshoots
        if pd.notna(getattr(x, "wind", np.nan)) and x.roof not in ("dome", "closed"):
            t -= min(5.0, max(0.0, (x.wind - 12) * .25))
        if pd.notna(getattr(x, "temp", np.nan)) and x.roof not in ("dome", "closed"):
            t -= min(3.0, max(0.0, (40 - x.temp) * .08))
        t = float(np.clip(t, 34, 60))
        mm = rng.normal(m, SD_MARGIN); tt = np.maximum(rng.normal(t, SD_TOTAL, S), 20)   # one total per simulation (was a single draw shared by all)
        T[:, k] = tt; M[:, k] = mm
        homewin = mm > 0
        hw[:, k] = homewin
        wins[:, h] += homewin; wins[:, a] += ~homewin
        W[:, h, a] += homewin; W[:, a, h] += ~homewin
        sd_ = DIV_ID[h] == DIV_ID[a]; sc_ = CONF_ID[h] == CONF_ID[a]
        if sd_:
            dw[:, h] += homewin; dl[:, h] += ~homewin; dw[:, a] += ~homewin; dl[:, a] += homewin
        if sc_:
            cw[:, h] += homewin; cl[:, h] += ~homewin; cw[:, a] += ~homewin; cl[:, a] += homewin
        mr = np.round(mm); pdiff[:, h] += mr; pdiff[:, a] -= mr

    made = np.zeros((S, 32), bool); divw = np.zeros((S, 32), bool); s1 = np.zeros((S, 32), bool)
    conf = np.zeros((S, 32), bool); sb = np.zeros((S, 32), bool)
    for s in range(S):
        sd = seeds_for(wins[s], ties0, W[s], dw[s], dl[s], cw[s], cl[s], pdiff[s])
        for i, v in sd.items():
            made[s, i] = True; divw[s, i] = v <= 4; s1[s, i] = v == 1
        rr = r0 + shock[s]
        champs, champ = playoffs(sd, rr, hfa, rng)
        for c in champs: conf[s, c] = True
        sb[s, champ] = True

    out = {"teams": {}, "games": [], "S": S, "ratings": {t: float(r0[IX[t]]) for t in TEAMS}, "hfa": float(hfa)}
    for t in TEAMS:
        i = IX[t]
        w = int(round(wins[:, i].mean()))
        out["teams"][t] = dict(proj_w=w, proj_l=GAMES_PER - w - int(ties0[i]), proj_t=int(ties0[i]), proj_mean=float(wins[:, i].mean()),
                               playoffs=float(made[:, i].mean()), division=float(divw[:, i].mean()), seed1=float(s1[:, i].mean()),
                               conf=float(conf[:, i].mean()), sb=float(sb[:, i].mean()))
    for k, x in enumerate(left.itertuples()):
        h, a = IX[x.home_team], IX[x.away_team]
        win_h = hw[:, k]
        p = float(win_h.mean())
        fav = h if p >= .5 else a
        # most likely final score: modal (winner points, loser points) among simulated games the favorite won
        fw = win_h if fav == h else ~win_h
        tot, mar = T[fw, k], np.abs(M[fw, k])
        wpts, lpts = np.round((tot + mar) / 2).astype(int), np.round((tot - mar) / 2).astype(int)
        ok = (wpts > lpts) & (lpts >= 3) & (wpts != 1)
        pairs, counts = np.unique(np.c_[wpts[ok], lpts[ok]], axis=0, return_counts=True)
        mode = pairs[counts.argmax()] if len(pairs) else np.array([24, 20])
        swing = {}
        for tm, mine in ((h, win_h), (a, ~win_h)):
            sw = {}
            for nm_, arr in (("playoffs", made), ("division", divw), ("seed1", s1), ("sb", sb)):
                sw[nm_] = (float(arr[mine, tm].mean()) if mine.any() else 0.0, float(arr[~mine, tm].mean()) if (~mine).any() else 0.0)
            swing[TEAMS[tm]] = sw
        out["games"].append(dict(game_id=x.game_id, week=int(x.week), away=x.away_team, home=x.home_team, p_home=p,
                                 fav=TEAMS[fav], score=[int(mode[0]), int(mode[1])], margin_med=float(np.median(M[:, k])),
                                 total_med=float(np.median(T[:, k])), swing=swing))
    return out


if __name__ == "__main__":
    import sys, time, json
    t0 = time.time()
    R = run(sys.argv[1] if len(sys.argv) > 1 else "nfl/raw/games.csv", S=int(sys.argv[2]) if len(sys.argv) > 2 else 2000)
    print(f"{time.time() - t0:.0f}s")
    for t, v in sorted(R["teams"].items(), key=lambda kv: -kv[1]["sb"])[:10]:
        print(t, f"{v['proj_w']}-{v['proj_l']}", f"PO {v['playoffs']:.0%} SB {v['sb']:.1%}")
    for gm in R["games"][:3]: print(gm["away"], gm["home"], round(gm["p_home"], 2), gm["score"])
