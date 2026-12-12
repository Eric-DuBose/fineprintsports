"""NFL player availability (nfl/availability.py): fitting and walk-forward tests against the shipped model.

    python nfl/review/injuries.py panels      # regulars, report categories and absences, 2013-2026 (~5 min, cached)
    python nfl/review/injuries.py tune        # quarterback value settings and group shrinkage on 2015-2019 only
    python nfl/review/injuries.py test        # every variant vs the shipped model, test seasons 2020-2026
    python nfl/review/injuries.py ahead       # later weeks: games 1-4 weeks after the cut, with and without the carry
    python nfl/review/injuries.py fit         # production parameters from 2013-2025 -> nfl/data/availability_params.json
    python nfl/review/injuries.py swing       # each input's 1st and 99th percentile effect on an even game (2026)

Rules: every game of week w is predicted from games of earlier weeks; parameters for test season T are fit on 2013 to
T-1 only (miss rates by report category on 2016 to T-1, when weekly roster statuses become usable); settings were
chosen on the development seasons 2017-2019 before any test season was scored. The shipped model ("current") is the
merged sim.py line: ratings on raw margins plus QB_PTS for a listed starter who is not the usual one. Data: nflverse
(CC-BY-4.0) injuries, snap counts, weekly rosters, player stats, games.csv. Outputs go to /tmp/nfl-inj/.
"""
import json, math, pathlib, pickle, sys, time
import numpy as np, pandas as pd
from scipy.stats import norm

HERE = pathlib.Path(__file__).resolve().parent
NFL = HERE.parent
sys.path.insert(0, str(NFL)); sys.path.insert(0, str(HERE))
import sim as S  # noqa: E402
import availability as AV  # noqa: E402

OUT = pathlib.Path("/tmp/nfl-inj"); OUT.mkdir(exist_ok=True)
SD_EFF = math.sqrt(S.SD_MARGIN ** 2 + 2 * S.RATING_SD ** 2)
RNG = np.random.default_rng(20261212)
DEV, TEST = list(range(2017, 2020)), list(range(2020, 2027))   # weekly roster statuses are usable from 2016 (AV.ROSTER_FROM)
QB0 = {"qb_decay": 0.7, "qb_n0": 300.0, "qb_prior": -0.10, "qb_min_starts": 3}
KMAX = 8
LONG = ["reserve|1", "reserve", "gone|1", "gone"]
CARRY = {"carry_healthy": False}   # chosen on the development seasons (part_ahead_dev): carry only absences already known


def games():
    G = pd.read_csv(NFL / "raw/games.csv", low_memory=False)
    for c in ("home_team", "away_team"): G[c] = G[c].replace(AV.TEAM_FIX)
    return G[G.game_type == "REG"]


def avail():
    f = OUT / "A.pkl"
    if f.exists(): return pickle.load(open(f, "rb"))
    A = AV.Avail(range(2012, 2027)); pickle.dump(A, open(f, "wb")); return A


def boot(d, cl, B=2000):
    d = np.asarray(d, float); f = pd.Series(d).groupby(np.asarray(cl))
    s, n = f.sum().values, f.size().values
    idx = RNG.integers(0, len(s), (B, len(s))); m = s[idx].sum(1) / n[idx].sum(1)
    return {"mean": float(d.mean()), "lo": float(np.percentile(m, 2.5)), "hi": float(np.percentile(m, 97.5)), "n": int(len(d))}


# ------------------------------------------------------------------ panels for fitting
def panels():
    """rates: one row per regular per team-week (category before the game, missed it or not).
    later: one row per regular per (report week r, k weeks later): state at r and missed at r+k."""
    f = OUT / "panels.pkl"
    if f.exists(): return pickle.load(open(f, "rb"))
    A, G = avail(), games(); rates, later = [], []; t0 = time.time()
    for s in range(2013, 2027):
        for t in sorted(set(G[G.season == s].home_team)):
            weeks = A.team_weeks.get((s, t), [])
            for w in weeks:
                regs = A.regulars(s, w, t)
                for gs, (grp, wt) in regs.items():
                    rates.append((s, w, t, gs, grp, wt, A.category(s, w, t, gs), A.missed(s, w, t, gs)))
                # later weeks: regulars as known after the week-w game, state at w, absences at w+k
                regs2 = A.regulars(s, w + 1, t)
                for gs, (grp, wt) in regs2.items():
                    cat = A.category(s, w, t, gs); m = A.missed(s, w, t, gs)
                    for w2 in weeks:
                        if w < w2 <= w + KMAX:
                            later.append((s, w, t, gs, cat, m, w2 - w, A.missed(s, w2, t, gs)))
        print("panels", s, f"{time.time() - t0:.0f}s", flush=True)
    R = pd.DataFrame(rates, columns=["season", "week", "team", "gsis", "grp", "wt", "cat", "missed"])
    L = pd.DataFrame(later, columns=["season", "week", "team", "gsis", "cat", "m", "k", "missed"])
    pickle.dump((R, L), open(f, "wb"))
    return R, L


def fe_panel(qbp, walk=False, rule=None):
    """Per decided game: each side's weighted missing regulars by group and the quarterback terms (values before that
    game). Used only to fit the group values and the quarterback terms.
    walk=False: the Dec 12 panel (regulars and the usual starter over the whole season, later games included).
    walk=True: production-faithful (Model Reviewer, finding 4): regulars, the usual starter and every count from games
    of earlier weeks only, the way availability.losses sees them before a game. rule: the quarterback rule keys
    (qb_usual_decay, qb_flag_bins, qb_settle_plays, qb_settle_starts; see availability.py)."""
    if walk: return fe_walk(qbp, rule or {})
    key = OUT / f"fe_{qbp['qb_decay']}_{qbp['qb_n0']}_{qbp['qb_prior']}.pkl"
    if key.exists(): return pd.read_pickle(key)
    A, G = avail(), games(); rows = []
    for s in range(2013, 2027):
        g = G[(G.season == s) & G.home_score.notna()]
        regs = {t: A.regulars(s, 99, t) for t in set(g.home_team) | set(g.away_team)}
        usual = AV.usual_qbs(g)
        for x in g.itertuples():
            r = {"season": s, "week": x.week, "game_id": x.game_id, "home": x.home_team, "away": x.away_team,
                 "y": x.home_score - x.away_score, "neutral": x.location == "Neutral"}
            for side, t, q in (("h", x.home_team, x.home_qb_id), ("a", x.away_team, x.away_qb_id)):
                M = {k: 0.0 for k in AV.GROUPS}
                if (s, x.week, t) in A.played:
                    for gs, (grp, wt) in regs[t].items(): M[grp] += wt * A.missed(s, x.week, t, gs)
                for k in AV.GROUPS: r[f"{side}_{k}"] = M[k]
                u = usual.get(t, (None, 0))
                r[f"{side}_qbgap"] = A.qb_gap(u[0], q, s, x.week, qbp) if u[1] >= 3 else 0.0
                r[f"{side}_qbflag"] = float(isinstance(q, str) and u[0] is not None and u[1] >= 3 and q != u[0])
            rows.append(r)
    D = pd.DataFrame(rows); D.to_pickle(key); return D


def fe_groups_walk():
    """Group features with regulars from earlier weeks only (availability.regulars before each game)."""
    f = OUT / "fe_groups_walk.pkl"
    if f.exists(): return pd.read_pickle(f)
    A, G = avail(), games(); rows = []; t0 = time.time()
    for s in range(2013, 2027):
        g = G[(G.season == s) & G.home_score.notna()]
        for x in g.itertuples():
            r = {"season": s, "week": x.week, "game_id": x.game_id, "home": x.home_team, "away": x.away_team,
                 "y": x.home_score - x.away_score, "neutral": x.location == "Neutral"}
            for side, t in (("h", x.home_team), ("a", x.away_team)):
                M = {k: 0.0 for k in AV.GROUPS}
                if (s, x.week, t) in A.played:
                    for gs, (grp, wt) in A.regulars(s, int(x.week), t).items(): M[grp] += wt * A.missed(s, x.week, t, gs)
                for k in AV.GROUPS: r[f"{side}_{k}"] = M[k]
            rows.append(r)
        print("fe groups walk", s, f"{time.time() - t0:.0f}s", flush=True)
    D = pd.DataFrame(rows); D.to_pickle(f); return D


def rule_key(qbp, rule):
    return "_".join(str(v) for v in (qbp["qb_decay"], qbp["qb_n0"], qbp["qb_prior"], rule.get("qb_usual_decay", 1.0),
                                     rule.get("qb_flag_bins"), rule.get("qb_settle_plays"), rule.get("qb_settle_starts"))).replace(" ", "")


def flag_feats(rule):
    bins = rule.get("qb_flag_bins")
    return [f"qbflag{i}" for i in range(len(bins) + 1)] if bins else ["qbflag"]


def fe_walk(qbp, rule):
    """Production-faithful panel: walk-forward group features plus quarterback terms under `rule`, each from the
    team's games of earlier weeks (usual starter, the replacement's earlier starts for the team, his plays)."""
    f = OUT / f"fe_walk_{rule_key(qbp, rule)}.pkl"
    if f.exists(): return pd.read_pickle(f)
    A, G = avail(), games(); D = fe_groups_walk().copy(); P = {**qbp, **rule}
    feats = flag_feats(rule); bins = rule.get("qb_flag_bins")
    cols = {f"{sd}_{c}": [] for sd in ("h", "a") for c in ["qbgap"] + feats}
    gi = {}
    for s in range(2013, 2027):
        g = G[(G.season == s) & G.home_score.notna()]
        for w in sorted(g.week.unique()):
            done = g[g.week < w]
            u = AV.usual_qbs(done, rule.get("qb_usual_decay", 1.0)); seq = AV.team_starts(done)
            for x in g[g.week == w].itertuples():
                v = {}
                for sd, t, q in (("h", x.home_team, x.home_qb_id), ("a", x.away_team, x.away_qb_id)):
                    uu = u.get(t, (None, 0)); k = seq.get(t, []).count(q) if isinstance(q, str) else 0
                    on = isinstance(q, str) and uu[0] is not None and uu[1] >= qbp.get("qb_min_starts", 3) and q != uu[0]
                    if on and AV.qb_settled(P, A, q, s, int(w), k): on = False
                    v[f"{sd}_qbgap"] = A.qb_gap(uu[0], q, s, int(w), qbp) if on else 0.0
                    if bins:
                        b = sum(k >= z for z in bins)
                        for i in range(len(bins) + 1): v[f"{sd}_qbflag{i}"] = float(on and b == i)
                    else:
                        v[f"{sd}_qbflag"] = float(on)
                gi[x.game_id] = v
    for c in cols: D[c] = [gi[gid][c] for gid in D.game_id]
    D.to_pickle(f); return D


def fit_beta(D, seasons, lam=0.0, feats=None):
    """Least squares with a rating per team-season: margin = home edge + r_home - r_away - sum beta x (home - away)."""
    feats = feats or AV.GROUPS + ["qbflag", "qbgap"]
    D = D[D.season.isin(seasons)].reset_index(drop=True)
    ts = sorted(set(zip(D.season, D.home)) | set(zip(D.season, D.away))); ix = {k: i for i, k in enumerate(ts)}
    n, k = len(D), len(ts)
    X = np.zeros((n, k + 1 + len(feats)))
    X[np.arange(n), [ix[v] for v in zip(D.season, D.home)]] = 1
    X[np.arange(n), [ix[v] for v in zip(D.season, D.away)]] -= 1
    X[:, k] = (~D.neutral.astype(bool)).astype(float)
    for j, f in enumerate(feats): X[:, k + 1 + j] = -(D["h_" + f] - D["a_" + f])
    pen = np.r_[np.full(k, 1e-3), 0, [lam if f in AV.GROUPS else 0.0 for f in feats]]
    XtX = X.T @ X + np.diag(pen); b = np.linalg.solve(XtX, X.T @ D.y.values)
    res = D.y.values - X @ b; s2 = (res ** 2).sum() / (n - k - 1 - len(feats))
    se = np.sqrt(np.diag(np.linalg.inv(XtX)) * s2)
    return {f: (float(b[k + 1 + j]), float(se[k + 1 + j])) for j, f in enumerate(feats)}


def fit_rates(R, seasons):
    x = R[R.season.isin(seasons)]
    g = x.groupby("cat").missed.agg(["sum", "size"])
    out = {c: float((g.loc[c, "sum"] + 0.5) / (g.loc[c, "size"] + 1)) if c in g.index else 0.03 for c in AV.CATS}
    out["out"] = max(out["out"], out["doubtful"])
    return out


def fit_surv(L, seasons):
    """{state: [P(missed k weeks later) for k = 1..KMAX]} for states with and without the missed flag."""
    x = L[L.season.isin(seasons)].copy()
    x["s1"] = [AV.state_of(c, m) for c, m in zip(x.cat, x.m)]
    x["s0"] = [AV.state_of(c, None) for c in x.cat]
    out = {}
    for col in ("s1", "s0"):
        g = x.groupby([col, "k"]).missed.agg(["sum", "size"])
        for st in x[col].unique():
            cur = []
            for k in range(1, KMAX + 1):
                if (st, k) in g.index:
                    sm, n = g.loc[(st, k)]; cur.append(float((sm + 0.5) / (n + 1)))
                else: cur.append(cur[-1] if cur else 0.05)
            out[st] = cur
    return out


def params_for(test, qbp=None, lam=0.0, groups=True, panels_=None, D=None, rule=None, seasons=None, fit_groups=True):
    """Parameters for test season T, fit on 2013 to T-1 (or `seasons`). rule: quarterback rule keys (fe_walk); with a
    rule, D must be the matching fe_walk panel."""
    qbp = dict(QB0 if qbp is None else qbp); rule = rule or {}
    R, L = panels_ or panels()
    D = fe_panel(qbp) if D is None else D
    seasons = seasons or list(range(2013, test))
    ff = flag_feats(rule)
    b = fit_beta(D, seasons, lam, (AV.GROUPS if fit_groups else []) + ff + ["qbgap"])
    P = dict(qbp); P.update(rule)
    P["beta"] = {g: (max(b[g][0], 0.0) if groups and fit_groups else 0.0) for g in AV.GROUPS}
    P["beta_se"] = {g: (b[g][1] if fit_groups else None) for g in AV.GROUPS}
    P["beta_qb"] = b["qbgap"][0]; P["beta_qb_se"] = b["qbgap"][1]
    if rule.get("qb_flag_bins"):
        P["beta_qbflag_bins"] = [b[f][0] for f in ff]; P["beta_qbflag_bins_se"] = [b[f][1] for f in ff]
        P["beta_qbflag"] = P["beta_qbflag_bins"][0]; P["beta_qbflag_se"] = P["beta_qbflag_bins_se"][0]
    else:
        P["beta_qbflag"] = b["qbflag"][0]; P["beta_qbflag_se"] = b["qbflag"][1]
    rs = [y for y in seasons if y >= AV.ROSTER_FROM] or seasons   # report categories need the roster statuses
    P["rates"] = fit_rates(R, rs); P["surv"] = fit_surv(L, rs)
    P["fit_seasons"] = [seasons[0], seasons[-1]]
    return P


# ------------------------------------------------------------------ walk-forward rows
def walk(season, P, info="final", ahead=0, A=None, G=None, listing="actual"):
    """Rows for every decided game of the season: the shipped margin and the availability variants.
    info: 'final' (the week's final injury report and roster, Friday information), 'prior' (only the previous
    week's report and roster, decayed one week: what a Tuesday or Wednesday run knows).
    ahead: 0 = each week predicted just before it; k >= 1 = predicted with only the games through week w-k known
    (no listed quarterbacks; absences carried by the decay curve). The shipped and the new margins come from
    sim.expected_margins, the function sim.run and pick_record use.
    listing: 'actual' (the starter who played) or 'wed' (the starter games.csv listed at 10 AM ET Wednesday of the game
    week, nfl/review/wed_listings.csv: what the posted run sees; games already played keep the starter who played)."""
    A = A or avail(); G = G if G is not None else games()
    g = G[(G.season == season) & G.home_score.notna()]
    WED = wed() if listing == "wed" else None
    rows = []
    for w in sorted(g.week.unique()):
        cut = w - ahead + 1 if ahead else w          # games of weeks before `cut` are known
        done = g[g.week < cut]; left = g[g.week == w]
        if ahead and not len(done): continue
        info_max = (w if info == "final" else w - 1) if not ahead else cut - 1
        listed = None if not ahead else 0
        dq = done if not ahead else done
        lq = left if not ahead else left.assign(home_qb_id=None, away_qb_id=None)
        if WED is not None and not ahead:
            lq = left.assign(home_qb_id=[WED.get(gid, (np.nan, np.nan))[0] for gid in left.game_id],
                             away_qb_id=[WED.get(gid, (np.nan, np.nan))[1] for gid in left.game_id])
        E0 = S.expected_margins(G, season, dq, lq, None)                                   # shipped: flat QB_PTS
        E1 = S.expected_margins(G, season, dq, lq, (A, P), info_max=info_max, listed_max=listed)   # new, full
        Er = S.expected_margins(G, season, dq.assign(home_qb_id=None, away_qb_id=None), lq.assign(home_qb_id=None, away_qb_id=None), None)  # nothing
        prior = E1["prior"]; past = E1["past"]
        r0, hfa0 = S.margin_ratings(done, prior)
        r2, hfa2 = S.margin_ratings(done, prior, y=AV.adjusted_margins(done, past, qb_only=True))
        for k, x in enumerate(left.itertuples()):
            h, a = S.IX[x.home_team], S.IX[x.away_team]
            neutral = x.location == "Neutral"
            rest = np.clip(float(x.home_rest) - float(x.away_rest), -3, 3) if pd.notna(x.home_rest) and pd.notna(x.away_rest) else 0
            base = lambda r, hfa: (0 if neutral else hfa) + r[h] - r[a] + S.REST_PTS * rest
            d = E1["detail"][k]; qh, qa = d["home"][1]["QB"], d["away"][1]["QB"]
            gh, ga = d["home"][0] - qh, d["away"][0] - qa
            rows.append({"season": season, "week": int(w), "ahead": ahead, "game_id": x.game_id, "home": x.home_team, "away": x.away_team,
                         "result": x.result, "spread": x.spread_line, "ml": S_ml(x.home_moneyline, x.away_moneyline),
                         "m_raw": Er["m"][k],                            # no availability at all
                         "m_cur": E0["m"][k],                            # shipped: flat QB_PTS
                         "m_qb": base(r0, hfa0) - (qh - qa),             # QB value, raw ratings
                         "m_qb_dd": base(r2, hfa2) - (qh - qa),          # QB value, ratings on QB-adjusted margins
                         "m_all": base(r0, hfa0) - (qh + gh - qa - ga),  # QB + groups, raw ratings
                         "m_all_dd": E1["m"][k],                         # QB + groups, ratings on adjusted margins (production)
                         "m_dd_only": (0 if neutral else E1["hfa"]) + E1["r"][h] - E1["r"][a] + S.REST_PTS * rest,   # adjusted ratings, no loss tonight
                         "Lq": qh - qa, "Lg": gh - ga, "flag": E0["la"][k] - E0["lh"][k],
                         **{f"L_{gp}": d["home"][1][gp] - d["away"][1][gp] for gp in AV.GROUPS}})
    return pd.DataFrame(rows)


_WED = {}


def wed():
    if not _WED:
        import wed_listings
        _WED.update(wed_listings.load())
    return _WED


def S_ml(h, a):
    if pd.isna(h) or pd.isna(a): return np.nan
    f = lambda o: (-o / (-o + 100)) if o < 0 else (100 / (o + 100))
    ph, pa = f(h), f(a); return ph / (ph + pa)


def ll(m, res):
    y = (res > 0).astype(float)
    return -(y * norm.logcdf(m / SD_EFF) + (1 - y) * norm.logcdf(-m / SD_EFF))


def calib(p, y):
    """Logistic recalibration y ~ a + b logit(p) by Newton steps: (slope, slope 95% low, high, intercept,
    intercept 95% low, high), Wald intervals."""
    z = np.log(p / (1 - p)); X = np.c_[np.ones_like(z), z]; b = np.array([0.0, 1.0])
    for _ in range(50):
        q = 1 / (1 + np.exp(-X @ b)); H = X.T @ (X * (q * (1 - q))[:, None]); b = b + np.linalg.solve(H, X.T @ (y - q))
    q = 1 / (1 + np.exp(-X @ b)); se = np.sqrt(np.diag(np.linalg.inv(X.T @ (X * (q * (1 - q))[:, None]))))
    return float(b[1]), float(b[1] - 1.96 * se[1]), float(b[1] + 1.96 * se[1]), float(b[0]), float(b[0] - 1.96 * se[0]), float(b[0] + 1.96 * se[0])


# ------------------------------------------------------------------ parts
def part_panels():
    R, L = panels()
    print(R.groupby("cat").missed.agg(["mean", "size"]).round(3))
    x = L.copy(); x["st"] = [AV.state_of(c, m) for c, m in zip(x.cat, x.m)]
    print(x.groupby(["st", "k"]).missed.mean().unstack().round(2))


def run_rows(seasons, P_of, info="final", ahead=0, tag="", listing="actual"):
    A, G = avail(), games(); out = []
    for s in seasons:
        P = P_of(s); t0 = time.time()
        out.append(walk(s, P, info, ahead, A, G, listing))
        print(tag, s, f"{time.time() - t0:.0f}s", flush=True)
    return pd.concat(out, ignore_index=True)


def score(D, cols, ref="m_cur"):
    W = D[D.result != 0]
    res = {}
    for c in cols:
        d = ll(W[c].values, W.result.values) - ll(W[ref].values, W.result.values)
        res[c] = {"logloss": float(ll(W[c].values, W.result.values).mean()), "d_vs_ref": boot(d, W.game_id),
                  "rmse": float(np.sqrt(((D[c] - D.result) ** 2).mean())),
                  "d_sq": boot((D[c] - D.result) ** 2 - (D[ref] - D.result) ** 2, D.game_id)}
    return res


def part_tune():
    """Development seasons 2017-2019 only. Stage 1: 27 quarterback settings scored with the value on raw ratings.
    Stage 2: the stage-1 best and nine settings past the edge it landed on, scored in the shipped form (ratings refit on
    quarterback-adjusted margins); the lowest log loss is chosen. Then the ridge penalty on the group values."""
    R, L = panels(); out = {"stage1": {}, "stage2": {}}
    def run_qb(d, n0, pr, col):
        qbp = {"qb_decay": d, "qb_n0": n0, "qb_prior": pr, "qb_min_starts": 3}; D = fe_panel(qbp)
        Rw = run_rows(DEV, lambda s: params_for(s, qbp, groups=False, panels_=(R, L), D=D), tag=f"tune {d} {n0} {pr}")
        return score(Rw, [col])[col]["logloss"]
    for d in (0.4, 0.7, 1.0):
        for n0 in (150.0, 300.0, 600.0):
            for pr in (-0.15, -0.10, -0.05):
                out["stage1"][f"{d}|{n0}|{pr}"] = v = run_qb(d, n0, pr, "m_qb"); print("stage1", d, n0, pr, round(v, 5), flush=True)
    b = min(out["stage1"], key=out["stage1"].get); bd, bn, bp = (float(x) for x in b.split("|"))
    for d, n0, pr in [(bd, bn, bp), (0.2, 75.0, bp), (0.2, 150.0, bp), (bd, 75.0, bp), (0.0, 75.0, bp), (0.0, 150.0, bp),
                      (0.0, 300.0, bp), (0.0, 150.0, -0.15), (0.0, 150.0, -0.05)]:
        out["stage2"][f"{d}|{n0}|{pr}"] = v = run_qb(d, n0, pr, "m_qb_dd"); print("stage2", d, n0, pr, round(v, 5), flush=True)
    d, n0, pr = (float(x) for x in min(out["stage2"], key=out["stage2"].get).split("|"))
    qbp = {"qb_decay": d, "qb_n0": n0, "qb_prior": pr, "qb_min_starts": 3}
    D = fe_panel(qbp)
    for lam in (0.0, 20.0, 50.0):
        Rw = run_rows(DEV, lambda s: params_for(s, qbp, lam=lam, panels_=(R, L), D=D), tag=f"lam {lam}")
        sc = score(Rw, ["m_all_dd", "m_qb_dd"])
        out[f"groups_lam_{lam}"] = {k: {"logloss": v["logloss"], "d": v["d_vs_ref"]} for k, v in sc.items()}
        print("lam", lam, {k: round(v["logloss"], 5) for k, v in sc.items()}, flush=True)
    out["best_qb"] = qbp
    json.dump(out, open(OUT / "tune.json", "w"), indent=1, default=str)
    print(json.dumps(out["best_qb"]))


def tuned():
    t = json.load(open(OUT / "tune.json"))
    lam = min((k for k in t if k.startswith("groups_lam_")), key=lambda k: t[k]["m_all_dd"]["logloss"])
    return t["best_qb"], float(lam.split("_")[-1])


def part_test(info="final", seasons=None, name="test"):
    """Position groups on (lam from the development seasons), so m_all_dd is QB + groups and m_qb_dd is the
    quarterback part alone (what production computes when the group values are 0)."""
    qbp, lam = tuned(); R, L = panels(); D = fe_panel(qbp)
    def P_of(s):
        P = params_for(s, qbp, lam=lam, panels_=(R, L), D=D); P.update(CARRY); return P
    Rw = run_rows(seasons or TEST, P_of, info=info, tag=f"{name} {info}")
    Rw.to_pickle(OUT / f"{name}_{info}.pkl")
    summarize(Rw, f"{name}_{info}")


def summarize(Rw, name):
    cols = ["m_raw", "m_cur", "m_qb", "m_qb_dd", "m_all", "m_all_dd"]
    out = {"pooled": score(Rw, cols)}
    for s in sorted(Rw.season.unique()):
        x = Rw[Rw.season == s]; out[int(s)] = score(x, cols)
        W = x[x.result != 0]; y = (W.result > 0).astype(float).values
        for c in ("m_cur", "m_qb_dd", "m_all_dd"):
            p = norm.cdf(W[c].values / SD_EFF)
            b, lo, hi, a, alo, ahi = calib(p, y)
            out[int(s)][c]["calib"] = {"slope": b, "lo": lo, "hi": hi, "intercept": a, "a_lo": alo, "a_hi": ahi}
    # market benchmark (lines never enter our number)
    W = Rw[(Rw.result != 0) & Rw.spread.notna()]
    out["market_spread_logloss"] = float(ll(W.spread.values, W.result.values).mean())
    out["market_same_games"] = {c: float(ll(W[c].values, W.result.values).mean()) for c in cols}
    json.dump(out, open(OUT / f"{name}.json", "w"), indent=1, default=str)
    for k in ["pooled"] + [int(s) for s in sorted(Rw.season.unique())]:
        print(k, {c: (round(v["logloss"], 4), round(v["d_vs_ref"]["mean"] * 1e3, 2), round(v["d_vs_ref"]["lo"] * 1e3, 2), round(v["d_vs_ref"]["hi"] * 1e3, 2), round(v["rmse"], 2)) for c, v in out[k].items()})


def part_ahead():
    """Games k = 1..4 weeks after the last known week, test seasons: does carrying known absences forward help?"""
    qbp, lam = tuned(); R, L = panels(); D = fe_panel(qbp); out = {}
    for k in (1, 2, 3, 4):
        def P_of(s):
            P = params_for(s, qbp, lam=lam, groups=False, panels_=(R, L), D=D); P.update(CARRY); return P
        Rw = run_rows(TEST, P_of, ahead=k, tag=f"ahead {k}")
        Rw.to_pickle(OUT / f"ahead_{k}.pkl")
        out[k] = score(Rw, ["m_cur", "m_dd_only", "m_all_dd"], ref="m_cur")
        out[k]["carry_vs_dd_only"] = score(Rw, ["m_all_dd"], ref="m_dd_only")["m_all_dd"]["d_vs_ref"]
        print(k, {c: (round(v["logloss"], 4), round(v["d_vs_ref"]["mean"] * 1e3, 2), round(v["d_vs_ref"]["lo"] * 1e3, 2), round(v["d_vs_ref"]["hi"] * 1e3, 2)) for c, v in out[k].items() if c.startswith("m_")},
              "carry vs none", {q: round(v * 1e3, 2) for q, v in out[k]["carry_vs_dd_only"].items() if q != "n"}, flush=True)
    json.dump(out, open(OUT / "ahead.json", "w"), indent=1, default=str)


def part_ahead_dev():
    """Development seasons only: which carry rule for later weeks (all states, or only absences already known)."""
    qbp, lam = tuned(); R, L = panels(); D = fe_panel(qbp); out = {}
    variants = (("all states", {}), ("known absences only", {"carry_healthy": False}),
                ("known next week, reserve lists after", {"carry_healthy": False, "carry_long_states": LONG}))
    for name, extra in variants:
        if len(sys.argv) > 2 and sys.argv[2] not in name: continue
        for k in (1, 2, 3, 4):
            def P_of(s):
                P = params_for(s, qbp, lam=lam, groups=False, panels_=(R, L), D=D); P.update(extra); return P
            Rw = run_rows(DEV, P_of, ahead=k, tag=f"dev ahead {name} {k}")
            d = score(Rw, ["m_all_dd"], ref="m_dd_only")["m_all_dd"]["d_vs_ref"]
            c = score(Rw, ["m_all_dd"], ref="m_cur")["m_all_dd"]["d_vs_ref"]
            out[f"{name}|{k}"] = {"carry_vs_none": d, "vs_current": c}
            print(name, k, "carry vs none", {q: round(v * 1e3, 2) for q, v in d.items() if q != "n"}, "vs current", {q: round(v * 1e3, 2) for q, v in c.items() if q != "n"}, flush=True)
    json.dump(out, open(OUT / f"ahead_dev{'_' + sys.argv[2] if len(sys.argv) > 2 else ''}.json", "w"), indent=1, default=str)


def part_fit():
    """Production parameters: fit on 2013-2025 (report categories on 2016-2025). Since Dec 12 (Model Reviewer finding 4)
    on the production-faithful panel (fe_walk: everything from earlier games, as availability.losses sees it) with the
    rule and settings chosen on the development seasons (FAITHFUL_CHOICE)."""
    sel = FAITHFUL_CHOICE
    qbp = {**QBP, **sel["qbp"]}; rule = RULES[sel["rule"]]
    P = params_for(2026, qbp, lam=0.0, groups=False, D=fe_panel(qbp, walk=True, rule=rule), rule=rule, fit_groups=sel["fit_groups"])
    P.update(CARRY)
    P["version"] = "1.5-shadow (Dec 12 2026, production-faithful refit)"
    P["rule_name"] = sel["rule"]
    P["note"] = ("Fit by nfl/review/injuries.py fit on seasons 2013-2025 (report categories 2016-2025), every input from "
                 "earlier games only; data: nflverse. Position-group values are 0. In shadow: sim.AVAIL is False because the "
                 "retest with Wednesday listings did not clear the acceptance test (docs/whitepapers/review/nfl-injuries.md).")
    json.dump(P, open(AV.PARAMS, "w"), indent=1)
    print(json.dumps({k: v for k, v in P.items() if k not in ("surv", "rates")}, indent=1))


def reliability(info="prior", col="m_qb_dd"):
    """Pooled test seasons: predicted home win chance in tenths vs how often the home team won."""
    Rw = pd.read_pickle(OUT / f"test_{info}.pkl"); W = Rw[Rw.result != 0]
    p = norm.cdf(W[col].values / SD_EFF); y = (W.result.values > 0).astype(float)
    b = np.clip((p * 10).astype(int), 0, 9); out = []
    for k in range(10):
        m = b == k
        if m.any(): out.append({"bin": f"{k * 10}-{k * 10 + 10}%", "games": int(m.sum()), "pred": float(p[m].mean()), "won": float(y[m].mean())})
    for o in out: print(o)
    return out


def part_swing(info="prior"):
    """Definition of done item 3: each input's 1st and 99th percentile effect on an even game, 2026 games."""
    Rw = pd.read_pickle(OUT / f"test_{info}.pkl"); x = Rw[Rw.season == 2026]
    cols = {"quarterback tonight (fixed + gap), shipped": x.Lq,
            "ratings refit on QB-adjusted margins, shipped": -(x.m_qb_dd - x.m_qb),
            "shipped total vs no availability": -(x.m_qb_dd - x.m_raw),
            "shipped total vs the flat rule": -(x.m_qb_dd - x.m_cur),
            "flat rule (before)": -x.flag,
            **{f"group {g} (not shipped)": x[f"L_{g}"] for g in AV.GROUPS}, "all groups (not shipped)": x.Lg}
    out = {}
    for k, v in cols.items():
        lo, hi = np.percentile(-v, [1, 99])   # minus: a home loss lowers the home margin
        out[k] = {"p1_pts": float(lo), "p99_pts": float(hi), "p1_winpct": float(100 * (norm.cdf(lo / SD_EFF) - .5)),
                  "p99_winpct": float(100 * (norm.cdf(hi / SD_EFF) - .5)), "max_abs_pts": float(np.abs(v).max())}
        print(f"{k:40s} {lo:6.2f} {hi:6.2f}  win pct {out[k]['p1_winpct']:6.1f} {out[k]['p99_winpct']:6.1f}  max {out[k]['max_abs_pts']:.2f}")
    json.dump(out, open(OUT / f"swing_{info}.json", "w"), indent=1)


def part_today(S_=10000):
    """Today's effect: sim.run with the flat rule vs with availability (same seed), playoff odds and the next games.
    Week 15 is also scored as if it were the coming week (today's reports, listed starters), the way the Wednesday
    preview will see it, before the Week 14 results are known."""
    games_csv = str(NFL / "raw/games.csv")
    old = S.run(games_csv, S=S_, avail=None); new = S.run(games_csv, S=S_)
    print("availability:", new["availability"])
    rows = []
    for t in S.TEAMS:
        o, n = old["teams"][t], new["teams"][t]
        rows.append({"team": t, **{f"{k}_old": o[k] for k in ("playoffs", "division", "seed1", "sb")}, **{f"{k}_new": n[k] for k in ("playoffs", "division", "seed1", "sb")},
                     "rating_raw": old["ratings"][t], "rating_full_strength": new["ratings_full_strength"][t]})
    T = pd.DataFrame(rows); T["d_playoffs"] = T.playoffs_new - T.playoffs_old; T["d_sb"] = T.sb_new - T.sb_old
    T.to_csv(OUT / "today_teams.csv", index=False)
    print(T.sort_values("d_playoffs").round(3).to_string())
    av, _ = S.load_availability(2026, fetch=False)
    allg = pd.read_csv(games_csv, low_memory=False); g = allg[(allg.season == 2026) & (allg.game_type == "REG")]
    done = g[g.home_score.notna()]
    out = []
    for wk in (14, 15):
        left = g[(g.week == wk) & g.home_score.isna()].reset_index(drop=True)
        E0 = S.expected_margins(allg, 2026, done, left, None); E1 = S.expected_margins(allg, 2026, done, left, av)
        for k, x in enumerate(left.itertuples()):
            d = E1["detail"][k]
            who = "; ".join(f"{av[0].names.get(gs, gs)} ({grp}) {-pts:+.1f}" for side in ("away", "home") for gs, grp, pts in d[side][2] if abs(pts) >= 0.3)
            out.append({"week": wk, "game": f"{x.away_team} at {x.home_team}", "qbs": f"{x.away_qb_name} at {x.home_qb_name}",
                        "p_home_flat": norm.cdf(E0["m"][k] / SD_EFF), "p_home_new": norm.cdf(E1["m"][k] / SD_EFF),
                        "line_flat": E0["m"][k], "line_new": E1["m"][k], "away_loss": E1["la"][k], "home_loss": E1["lh"][k], "who": who})
    G = pd.DataFrame(out); G["d_pts"] = 100 * (G.p_home_new - G.p_home_flat); G.to_csv(OUT / "today_games.csv", index=False)
    print(G.round(3).to_string())


# ------------------------------------------------------------------ Dec 12 response to the Model Reviewer
QBP = {"qb_decay": 0.0, "qb_n0": 300.0, "qb_prior": -0.10, "qb_min_starts": 3}   # the shipped quarterback value settings
RULES = {   # quarterback rules tried on the development seasons (finding 2: settled replacements charged too much)
    "walk": {},                                                   # shipped rule, production-faithful fit
    "split_k": {"qb_flag_bins": [1, 3]},                          # fixed cost by the replacement's earlier starts: 0, 1-2, 3+
    "decay_0.7": {"qb_usual_decay": 0.7},                         # usual starter from starts weighted 0.7 per game back
    "decay_0.5": {"qb_usual_decay": 0.5},
    "settle_plays_150": {"qb_settle_plays": 150},                 # replacement with 150+ plays this season: his own value
    "settle_plays_300": {"qb_settle_plays": 300},                 #   is the baseline (no loss)
    "settle_starts_3": {"qb_settle_starts": 3},                   # replacement with 3+ starts for the team: no loss
    "decay_0.7_split_k": {"qb_usual_decay": 0.7, "qb_flag_bins": [1, 3]},
}


# Chosen on the development seasons only (part_faithful_grid, Dec 12): the lowest 2017-2019 log loss (0.61628) of 36
# settings, rules walk and split_k x n0 150/300/600 x prior -0.15/-0.10/-0.05 x joint or quarterback-only fit.
FAITHFUL_CHOICE = {"rule": "walk", "qbp": {"qb_n0": 600.0, "qb_prior": -0.15}, "fit_groups": False}


def P_rule(s, rule, R_L=None, qbp=None, fit_groups=True):
    qbp = qbp or QBP
    P = params_for(s, qbp, lam=0.0, groups=False, panels_=R_L, D=fe_panel(qbp, walk=True, rule=rule), rule=rule, fit_groups=fit_groups)
    P.update(CARRY); return P


def part_faithful_grid(rule_name):
    """Development seasons only (second look, Dec 12): for one rule, the quarterback value settings (n0, prior) and
    whether the fit includes the group terms (production applies none), on the production-faithful panel."""
    R_L = panels(); res = {}
    for n0 in (150.0, 300.0, 600.0):
        for pr in (-0.15, -0.10, -0.05):
            qbp = {**QBP, "qb_n0": n0, "qb_prior": pr}
            for fg in (True, False):
                Rw = run_rows(DEV, lambda s: P_rule(s, RULES[rule_name], R_L, qbp, fg), info="prior", tag=f"grid {rule_name} {n0} {pr} {fg}")
                g = grade(Rw, "m_all_dd"); res[f"{rule_name}|{n0}|{pr}|{'joint' if fg else 'qb_only'}"] = {"logloss": g["logloss"], "d": g["d"]}
                print(rule_name, n0, pr, fg, round(g["logloss"], 5), flush=True)
    json.dump(res, open(OUT / f"faithful_grid_{rule_name}.json", "w"), indent=1, default=str)


def boot2(d, games_, weeks_):
    a, b = boot(d, games_), boot(d, weeks_)
    return {"mean": a["mean"] * 1e3, "lo": a["lo"] * 1e3, "hi": a["hi"] * 1e3, "wk_lo": b["lo"] * 1e3, "wk_hi": b["hi"] * 1e3, "n": a["n"]}


def grade(D, col, ref="m_cur"):
    """Log loss, paired difference vs ref (x 1e-3, resampling games and weeks), margin RMSE, Brier, and per season the
    calibration slope and intercept (joint fit, Wald 95%) with both acceptance versions."""
    W = D[D.result != 0]; y = (W.result > 0).astype(float).values
    d = ll(W[col].values, W.result.values) - ll(W[ref].values, W.result.values)
    p = norm.cdf(W[col].values / SD_EFF); p0 = norm.cdf(W[ref].values / SD_EFF)
    out = {"logloss": float(ll(W[col].values, W.result.values).mean()), "ref_logloss": float(ll(W[ref].values, W.result.values).mean()),
           "d": boot2(d, W.game_id.values, (W.season.astype(str) + "_" + W.week.astype(str)).values),
           "rmse": float(np.sqrt(((D[col] - D.result) ** 2).mean())), "ref_rmse": float(np.sqrt(((D[ref] - D.result) ** 2).mean())),
           "brier": float(((p - y) ** 2).mean()), "ref_brier": float(((p0 - y) ** 2).mean()), "seasons": {}}
    for s in sorted(W.season.unique()):
        x = W[W.season == s]; yy = (x.result > 0).astype(float).values
        ds = ll(x[col].values, x.result.values) - ll(x[ref].values, x.result.values)
        e = {"n": int(len(x)), "logloss": float(ll(x[col].values, x.result.values).mean()), "ref_logloss": float(ll(x[ref].values, x.result.values).mean()),
             "d": boot2(ds, x.game_id.values, x.week.astype(str).values)}
        for nm, c in (("new", col), ("ref", ref)):
            b, lo, hi, a, alo, ahi = calib(norm.cdf(x[c].values / SD_EFF), yy)
            e[f"calib_{nm}"] = {"slope": b, "lo": lo, "hi": hi, "icpt": a, "a_lo": alo, "a_hi": ahi,
                                "as_written": bool(lo <= 1 <= hi and abs(a) <= 0.10), "noise_aware": bool(lo <= 1 <= hi and alo <= 0 <= ahi)}
        out["seasons"][int(s)] = e
    bins = np.clip((p * 10).astype(int), 0, 9)
    out["reliability"] = [{"bin": f"{k * 10}-{k * 10 + 10}%", "n": int((bins == k).sum()), "pred": float(p[bins == k].mean()),
                           "won": float(y[bins == k].mean()), "se": float(np.sqrt(p[bins == k].mean() * (1 - p[bins == k].mean()) / (bins == k).sum()))}
                          for k in range(10) if (bins == k).any()]
    return out


def part_faithful(which="dev"):
    """dev: every rule in RULES on 2017-2019 (starters who played; no Wednesday listings exist before 2021), refit on
    the production-faithful panel. test RULE [RULE...]: the named rules on 2020-2026 with the starters who played and
    with the Wednesday 10 AM listing, against the flat rule."""
    R_L = panels(); res = {}
    names = sys.argv[3:] or list(RULES)
    if which == "dev":
        for nm in names:
            Rw = run_rows(DEV, lambda s: P_rule(s, RULES[nm], R_L), info="prior", tag=f"dev {nm}")
            Rw.to_pickle(OUT / f"faithful_dev_{nm}.pkl")
            res[nm] = grade(Rw, "m_all_dd")
            print(nm, round(res[nm]["logloss"], 5), {k: round(v, 2) for k, v in res[nm]["d"].items()}, flush=True)
        json.dump(res, open(OUT / "faithful_dev.json", "w"), indent=1, default=str)
        return
    for nm in names:
        for listing in ("wed", "actual"):
            Rw = run_rows(TEST, lambda s: P_rule(s, RULES[nm], R_L), info="prior", tag=f"test {nm} {listing}", listing=listing)
            Rw.to_pickle(OUT / f"faithful_test_{nm}_{listing}.pkl")
            res[f"{nm}|{listing}"] = g = grade(Rw, "m_all_dd")
            res[f"{nm}|{listing}|2021on"] = grade(Rw[Rw.season >= 2021], "m_all_dd")
            print(nm, listing, round(g["logloss"], 5), round(g["ref_logloss"], 5), {k: round(v, 2) for k, v in g["d"].items()}, flush=True)
    json.dump(res, open(OUT / f"faithful_test_{'_'.join(names)}.json", "w"), indent=1, default=str)


def settled_sides(D, listing):
    """Per game and side: 1 when the side's starter (listed or actual, as in `listing`) is a settled replacement, the
    Model Reviewer's finding 2 definition: he started at least 3 of the team's last 4 games but does not have more
    starts than the usual starter."""
    G = games(); WED = wed() if listing == "wed" else {}
    out = {}
    for s in sorted(D.season.unique()):
        g = G[(G.season == s) & G.home_score.notna()]
        for w in sorted(D[D.season == s].week.unique()):
            done = g[g.week < w]; u = AV.usual_qbs(done); seq = AV.team_starts(done)
            for x in g[g.week == w].itertuples():
                lw = WED.get(x.game_id, (x.home_qb_id, x.away_qb_id)) if listing == "wed" else (x.home_qb_id, x.away_qb_id)
                for i, t in enumerate((x.home_team, x.away_team)):
                    q = lw[i]; uu = u.get(t, (None, 0)); last = seq.get(t, [])[-4:]
                    out[(x.game_id, i)] = float(isinstance(q, str) and uu[1] >= 3 and q != uu[0] and last.count(q) >= 3)
    return out


def part_response():
    """Every number in the Dec 12 response section: the shipped form (whole-season fit), the production-faithful refit
    and the dev-chosen rule, each with the Wednesday listing (headline) and the starters who played, against the flat
    rule; calibration per test season under both acceptance versions; the settled-replacement residuals."""
    R_L = panels(); res = {}
    sel = FAITHFUL_CHOICE
    runs = {"shipped_dec12": lambda s: {**params_for(s, QBP, lam=0.0, groups=False, panels_=R_L), **CARRY},
            "faithful": lambda s: P_rule(s, RULES["walk"], R_L),
            "chosen": lambda s: P_rule(s, RULES[sel["rule"]], R_L, {**QBP, **sel["qbp"]}, sel["fit_groups"]),
            # secondary (finding 2): the best split_k setting on development, the rule that prices settled replacements apart
            "split_k_best": lambda s: P_rule(s, RULES["split_k"], R_L, {**QBP, "qb_n0": 600.0, "qb_prior": -0.10}, False)}
    for nm, P_of in runs.items():
        for listing in ("wed", "actual"):
            f = OUT / f"response_{nm}_{listing}.pkl"
            Rw = pd.read_pickle(f) if f.exists() else run_rows(TEST, P_of, info="prior", tag=f"response {nm} {listing}", listing=listing)
            Rw.to_pickle(f)
            g = grade(Rw, "m_all_dd"); g21 = grade(Rw[Rw.season >= 2021], "m_all_dd")
            st = settled_sides(Rw, listing); resid = {}
            for col in ("m_cur", "m_all_dd"):
                v = []
                for x in Rw.itertuples():
                    e = x.result - getattr(x, col)
                    if st.get((x.game_id, 0)): v.append(e)
                    if st.get((x.game_id, 1)): v.append(-e)
                v = np.asarray(v, float); bs = RNG.choice(v, (2000, len(v))).mean(1) if len(v) else np.zeros(1)
                resid[col] = {"n": int(len(v)), "mean": float(v.mean()) if len(v) else None, "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5))}
            res[f"{nm}|{listing}"] = {"all": g, "2021on": g21, "settled_residual": resid}
            print(nm, listing, round(g["logloss"], 5), round(g["ref_logloss"], 5), {k: round(v, 2) for k, v in g["d"].items()},
                  "settled", {k: (v["n"], round(v["mean"] or 0, 2), round(v["lo"], 2), round(v["hi"], 2)) for k, v in resid.items()}, flush=True)
    json.dump(res, open(OUT / "response.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "test"
    if part == "panels": part_panels()
    elif part == "tune": part_tune()
    elif part == "test": part_test(sys.argv[2] if len(sys.argv) > 2 else "final")
    elif part == "dev": part_test(sys.argv[2] if len(sys.argv) > 2 else "final", DEV, "dev")
    elif part == "ahead": part_ahead()
    elif part == "ahead-dev": part_ahead_dev()
    elif part == "fit": part_fit()
    elif part == "today": part_today()
    elif part == "swing": part_swing(sys.argv[2] if len(sys.argv) > 2 else "prior")
    elif part == "response": part_response()
    elif part == "grid": part_faithful_grid(sys.argv[2])
    elif part == "faithful": part_faithful(sys.argv[2] if len(sys.argv) > 2 else "dev")
    elif part == "reliability": reliability(sys.argv[2] if len(sys.argv) > 2 else "prior", sys.argv[3] if len(sys.argv) > 3 else "m_qb_dd")
