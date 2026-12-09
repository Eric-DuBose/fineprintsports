"""Held-out tests of the five NFL upgrades Eric approved on Dec 9 2026, each against the model it would replace.
Rule: an upgrade ships only if it is no worse on data it never saw, with the 95% interval of the paired difference
excluding a loss. Every difference is new minus old on a loss (lower is better), so it ships when the upper end of the
interval is at or below 0.

    python nfl/review/upgrades.py ep <season>    # EP A (deployed) vs B (regularized), fit on the 4 seasons before (~6 min each)
    python nfl/review/upgrades.py ep-summary     # pools the per-season files (2020-2026)
    python nfl/review/upgrades.py wp             # FP-WP rebuilt on each EP, held out 2024-2026 (~25 min)
    python nfl/review/upgrades.py fg             # field-goal curve, walk-forward 2016-2026 (seconds)
    python nfl/review/upgrades.py total          # SD_TOTAL, walk-forward 2016-2026 (~1 min)
    python nfl/review/upgrades.py qb             # QB-change flag, walk-forward 2016-2026 (~1 min)
    python nfl/review/upgrades.py shock          # rating shock sd 2 vs 4, playoff odds 2021-2025 at 7 cut weeks (~15 min)

Intervals: 2,000 bootstrap draws that resample whole games (snaps, attempts) or whole season-cuts (playoff odds), so
plays from one game are never treated as independent. Outputs go to /tmp/nfl-up/.
"""
import json, math, os, pathlib, pickle, sys, tempfile, time
import numpy as np, pandas as pd
from scipy.stats import norm

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load, chrono, ep_feats, state_mask, games, NFL, VAL  # noqa: E402
import sim as S  # noqa: E402

OUT = pathlib.Path("/tmp/nfl-up"); OUT.mkdir(exist_ok=True)
RNG = np.random.default_rng(20261209)


def boot(d, cl, B=2000):
    """Mean of d and a 95% cluster-bootstrap interval (clusters cl resampled with replacement)."""
    d = np.asarray(d, float); f = pd.Series(d).groupby(np.asarray(cl))
    s, n = f.sum().values, f.size().values
    k = len(s); idx = RNG.integers(0, k, (B, k))
    m = s[idx].sum(1) / n[idx].sum(1)
    return {"mean": float(d.mean()), "lo": float(np.percentile(m, 2.5)), "hi": float(np.percentile(m, 97.5)), "n": int(len(d)), "clusters": int(k)}


def verdict(b):
    return "ships" if b["hi"] <= 0 else ("tie, interval includes a loss" if b["mean"] <= 0 else "loss")


# ------------------------------------------------------------------ EP
EP_COLS = ["game_id", "play_id", "season", "posteam", "defteam", "game_half", "qtr", "down", "ydstogo", "yardline_100", "goal_to_go",
           "half_seconds_remaining", "game_seconds_remaining", "posteam_timeouts_remaining", "defteam_timeouts_remaining", "play_type",
           "touchdown", "td_team", "field_goal_result", "safety", "posteam_score", "posteam_score_post"]


def labels(p):
    """models.py label_half() exactly: game order, safety scored by the offense on a muffed punt goes to the offense."""
    p = chrono(p)
    lab = np.full(len(p), 3)
    pos = p.posteam.values; td = p.td_team.values; fg = p.field_goal_result.values; sf = p.safety.values; dt = p.defteam.values
    tdf = p.touchdown.values; off2 = (p.posteam_score_post - p.posteam_score).values == 2
    key = (p.game_id + "|" + p.game_half.astype(str)).values
    nxt = None; cur = None
    for k in range(len(p) - 1, -1, -1):
        if key[k] != cur: cur = key[k]; nxt = None
        if tdf[k] == 1 and isinstance(td[k], str): nxt = (td[k], 7)
        elif fg[k] == "made": nxt = (pos[k], 3)
        elif sf[k] == 1 and isinstance(dt[k], str): nxt = (pos[k] if off2[k] else dt[k], 2)
        if nxt and isinstance(pos[k], str):
            team, pts = nxt
            v = pts if team == pos[k] else -pts
            lab[k] = {7: 0, 3: 1, 2: 2, 0: 3, -2: 4, -3: 5, -7: 6}[v]
    p["ns"] = lab
    return p


def ep_models():
    from sklearn.ensemble import HistGradientBoostingClassifier as H
    return {"A": H(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, categorical_features=None, random_state=0),
            "B": H(max_iter=200, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=10.0, early_stopping=False,
                   categorical_features=None, random_state=0)}


def part_ep(test):
    t0 = time.time()
    tr = pd.concat([labels(load(y, EP_COLS)) for y in range(test - 4, test)], ignore_index=True); tr = tr[state_mask(tr)]
    te = labels(load(test, EP_COLS)); te = te[state_mask(te)]
    X, y, Xs, ys = ep_feats(tr), tr.ns.values, ep_feats(te), te.ns.values
    res = {"season": test, "game_id": te.game_id.values, "y": ys}
    for k, m in ep_models().items():
        m.fit(X, y)
        P = m.predict_proba(Xs)
        res[f"ll_{k}"] = -np.log(np.clip(P[np.arange(len(ys)), ys], 1e-12, 1))
        res[f"se_{k}"] = (P @ VAL - VAL[ys]) ** 2
        pickle.dump(m, open(OUT / f"ep_{k}_{test}.pkl", "wb"))
        print(test, k, f"logloss {res[f'll_{k}'].mean():.4f} rmse {np.sqrt(res[f'se_{k}'].mean()):.4f}", f"{time.time() - t0:.0f}s", flush=True)
    pickle.dump(res, open(OUT / f"ep_{test}.pkl", "wb"))


def part_ep_summary():
    out = {}; pool = {"ll": [], "se": [], "g": []}
    for y in range(2020, 2027):
        f = OUT / f"ep_{y}.pkl"
        if not f.exists(): continue
        r = pickle.load(open(f, "rb"))
        dll, dse = r["ll_B"] - r["ll_A"], r["se_B"] - r["se_A"]
        out[y] = {"snaps": int(len(dll)), "logloss_A": float(r["ll_A"].mean()), "logloss_B": float(r["ll_B"].mean()), "d_logloss": boot(dll, r["game_id"]),
                  "rmse_A": float(np.sqrt(r["se_A"].mean())), "rmse_B": float(np.sqrt(r["se_B"].mean())), "d_sq_err": boot(dse, r["game_id"])}
        pool["ll"].append(dll); pool["se"].append(dse); pool["g"].append(r["game_id"])
        print(y, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in out[y].items() if not isinstance(v, dict)},
              "dLL", {k: round(v, 5) for k, v in out[y]["d_logloss"].items()}, "dSE", {k: round(v, 4) for k, v in out[y]["d_sq_err"].items()})
    g = np.concatenate(pool["g"])
    out["pooled"] = {"d_logloss": boot(np.concatenate(pool["ll"]), g), "d_sq_err": boot(np.concatenate(pool["se"]), g)}
    out["pooled"]["verdict"] = verdict(out["pooled"]["d_logloss"])
    print("pooled", out["pooled"])
    json.dump(out, open(OUT / "ep_summary.json", "w"), indent=1, default=str)


# ------------------------------------------------------------------ FP-WP rebuilt on each EP
def part_wp():
    import wp_model as W
    P = {y: chrono(load(y, W.COLS)) for y in range(2016, 2027)}
    out = {}
    for test in (2024, 2025, 2026):
        T = pd.concat([P[y] for y in range(2016, test)])
        s = P[test][W.state_rows(P[test])]
        yv = W.label(s); ok = ~np.isnan(yv) & s.vegas_wp.notna().values
        pr = {}
        for k in ("A", "B"):
            E = pickle.load(open(OUT / f"ep_{k}_{test}.pkl", "rb"))   # EP fit on the 4 seasons before the test season
            ko = W.kickoff_ep(T, E); m = W.fit(T, E, ko)
            X, _ = W.feats(s, E, ko)
            pr[k] = m.predict_proba(X[ok])[:, 1]
        yy = yv[ok]; gid = s.game_id.values[ok]
        bA, bB = (pr["A"] - yy) ** 2, (pr["B"] - yy) ** 2
        lA = -(yy * np.log(pr["A"]) + (1 - yy) * np.log(1 - pr["A"])); lB = -(yy * np.log(pr["B"]) + (1 - yy) * np.log(1 - pr["B"]))
        out[test] = {"snaps": int(ok.sum()), "brier_A": float(bA.mean()), "brier_B": float(bB.mean()), "nflverse_vegas": float(((s.vegas_wp.values[ok] - yy) ** 2).mean()),
                     "d_brier": boot(bB - bA, gid), "d_logloss": boot(lB - lA, gid), "_d": (bB - bA, lB - lA, gid)}
        print(test, {k: v for k, v in out[test].items() if k != "_d"}, flush=True)
    d = [np.concatenate([out[t]["_d"][i] for t in out]) for i in range(3)]
    out["pooled"] = {"d_brier": boot(d[0], d[2]), "d_logloss": boot(d[1], d[2])}
    for t in (2024, 2025, 2026): out[t].pop("_d")
    print("pooled", out["pooled"])
    json.dump(out, open(OUT / "wp_summary.json", "w"), indent=1, default=str)


# ------------------------------------------------------------------ field goals
def fg_design(d, kind):
    d = np.asarray(d, float)
    if kind == "linear": return np.c_[d]
    if kind == "hinge": return np.c_[d, np.maximum(d - 50, 0)]   # logit linear in distance, its slope may steepen past 50 yards
    return np.c_[d, d ** 2]


def fg_predict(m, d, kind):
    d = np.asarray(d, float)
    if kind == "capped":   # quadratic held flat past its lowest point: never rises with distance
        b1, b2 = m.coef_[0]
        if b2 > 0: d = np.minimum(d, -b1 / (2 * b2))
        kind = "quadratic"
    return m.predict_proba(fg_design(d, kind))[:, 1]


def part_fg():
    from sklearn.linear_model import LogisticRegression
    cols = ["game_id", "season", "field_goal_attempt", "kick_distance", "field_goal_result"]
    D = pd.concat([load(y, cols) for y in range(2012, 2027)])
    D = D[(D.field_goal_attempt == 1) & D.kick_distance.notna()]
    out = {}; rows = []
    for test in range(2016, 2027):
        tr, te = D[D.season.between(test - 4, test - 1)], D[D.season == test]
        ytr, yte = (tr.field_goal_result == "made").astype(int).values, (te.field_goal_result == "made").astype(int).values
        pr = {}
        for kind in ("quadratic", "linear", "capped", "hinge"):
            m = LogisticRegression().fit(fg_design(tr.kick_distance.values.astype(float), "quadratic" if kind == "capped" else kind), ytr)
            if kind == "hinge": out[f"hinge_coef_{test}"] = m.coef_[0].round(4).tolist()
            pr[kind] = np.clip(fg_predict(m, te.kick_distance.values, kind), 1e-6, 1 - 1e-6)
            if kind == "quadratic":
                b1, b2 = m.coef_[0]; out[f"vertex_{test}"] = float(-b1 / (2 * b2)) if b2 > 0 else None
        ll = {k: -(yte * np.log(p) + (1 - yte) * np.log(1 - p)) for k, p in pr.items()}
        br = {k: (p - yte) ** 2 for k, p in pr.items()}
        rows.append(pd.DataFrame({"season": test, "game_id": te.game_id.values, "dist": te.kick_distance.values, **{f"ll_{k}": v for k, v in ll.items()},
                                  **{f"br_{k}": v for k, v in br.items()}}))
    R = pd.concat(rows, ignore_index=True)
    for k in ("linear", "capped", "hinge"):
        out[k] = {"d_logloss": boot(R[f"ll_{k}"] - R.ll_quadratic, R.game_id), "d_brier": boot(R[f"br_{k}"] - R.br_quadratic, R.game_id),
                  "by_season_d_logloss": {int(s): float((x[f"ll_{k}"] - x.ll_quadratic).mean()) for s, x in R.groupby("season")},
                  "logloss": float(R[f"ll_{k}"].mean()), "60_plus_d_logloss": float((R[f"ll_{k}"] - R.ll_quadratic)[R.dist >= 60].mean()),
                  "60_plus_attempts": int((R.dist >= 60).sum())}
        out[k]["verdict"] = verdict(out[k]["d_logloss"])
    out["quadratic_logloss"] = float(R.ll_quadratic.mean()); out["attempts"] = int(len(R))
    # 2026 model as models.py fits it (2022-2025), and its curve
    tr = D[D.season.between(2022, 2025)]; ytr = (tr.field_goal_result == "made").astype(int).values
    grid = np.arange(20, 81, 5.0)
    for kind in ("quadratic", "linear", "hinge"):
        m = LogisticRegression().fit(fg_design(tr.kick_distance.values.astype(float), kind), ytr)
        out[f"curve_{kind}"] = dict(zip(grid.astype(int).tolist(), fg_predict(m, grid, kind).round(3).tolist()))
    print(json.dumps(out, indent=1, default=str))
    json.dump(out, open(OUT / "fg_summary.json", "w"), indent=1, default=str)


# ------------------------------------------------------------------ season sim: walk-forward game rows
def walk_rows(seasons):
    from sim_review import walk
    f = OUT / "walk.pkl"
    if f.exists(): return pd.read_pickle(f)
    G = games()
    old = {"OAK": "LV", "SD": "LAC", "STL": "LA"}   # relocated franchises keep one index across seasons
    G["home_team"] = G.home_team.replace(old); G["away_team"] = G.away_team.replace(old)
    R = pd.concat([walk(G, s) for s in seasons], ignore_index=True)
    R.to_pickle(f)
    return R


SEASONS = list(range(2013, 2027))


def part_total():
    R = walk_rows(SEASONS)
    R = R[R.total.notna()].copy()
    out = {}; rows = []
    for test in range(2016, 2027):
        past = R[R.season.between(2013, test - 1)]
        sd_est = float((past.total - past.t).std())
        x = R[R.season == test]
        z = x.total.values - x.t.values
        rows.append(pd.DataFrame({"season": test, "game_id": x.game_id.values, "z": z, "sd_est": sd_est}))
        out[f"sd_est_for_{test}"] = round(sd_est, 3)
    D = pd.concat(rows, ignore_index=True)
    ls = lambda sd: -norm.logpdf(D.z, 0, sd)
    def crps(sd):
        u = D.z / sd
        return sd * (u * (2 * norm.cdf(u) - 1) + 2 * norm.pdf(u) - 1 / np.sqrt(np.pi))
    for name, sd in (("13.5 fixed", 13.5), ("estimated from earlier seasons", D.sd_est.values)):
        out[name] = {"d_logscore": boot(ls(sd) - ls(9.5), D.game_id), "d_crps": boot(crps(sd) - crps(9.5), D.game_id),
                     "share_inside_80pct_band": float((np.abs(D.z) <= 1.2816 * sd).mean())}
        out[name]["verdict"] = verdict(out[name]["d_logscore"])
    out["9.5 share_inside_80pct_band"] = float((np.abs(D.z) <= 1.2816 * 9.5).mean())
    out["residual_sd_2016_2026"] = float(D.z.std()); out["games"] = int(len(D))
    print(json.dumps(out, indent=1, default=str))
    json.dump(out, open(OUT / "total_summary.json", "w"), indent=1, default=str)


# ------------------------------------------------------------------ QB change
def qb_flags(R):
    """1 when a team's starter is not its most frequent starter in earlier weeks of the season (that QB has 3+ starts).
    Missing ids never flag."""
    fl = {}
    for s, x in R.groupby("season", sort=False):
        hist = {}
        for w, xw in x.groupby("week", sort=True):
            for r in xw.itertuples():
                for side, team, qb in (("h", r.home, r.home_qb), ("a", r.away, r.away_qb)):
                    c = hist.get(team, {}); top = max(c, key=c.get) if c else None
                    fl[(r.Index, side)] = 1.0 if (isinstance(qb, str) and top is not None and qb != top and c[top] >= 3) else 0.0
            for r in xw.itertuples():
                for team, qb in ((r.home, r.home_qb), (r.away, r.away_qb)):
                    if isinstance(qb, str): hist.setdefault(team, {}); hist[team][qb] = hist[team].get(qb, 0) + 1
    return np.array([fl[(i, "h")] for i in R.index]), np.array([fl[(i, "a")] for i in R.index])


def part_qb():
    R = walk_rows(SEASONS).copy()
    fh, fa = qb_flags(R); R["qbd"] = fh - fa
    sd = math.sqrt(S.SD_MARGIN ** 2 + 2 * S.RATING_SD ** 2)
    out = {"share_games_flagged": float((R.qbd != 0).mean())}; rows = []
    for test in range(2016, 2027):
        tr = R[R.season.between(2013, test - 1)]
        coef = float(np.polyfit(tr.qbd, tr.result - tr.m, 1)[0])
        x = R[(R.season == test)].copy()
        x["m_qb"] = x.m + coef * x.qbd; x["coef"] = coef
        rows.append(x); out[f"coef_for_{test}"] = round(coef, 3)
    D = pd.concat(rows)
    W = D[D.result != 0]; y = (W.result > 0).astype(float).values
    ll = lambda m: -(y * norm.logcdf(m / sd) + (1 - y) * norm.logcdf(-m / sd))
    bri = lambda m: (norm.cdf(m / sd) - y) ** 2
    out["d_logloss"] = boot(ll(W.m_qb.values) - ll(W.m.values), W.game_id); out["verdict"] = verdict(out["d_logloss"])
    out["d_brier"] = boot(bri(W.m_qb.values) - bri(W.m.values), W.game_id)
    out["d_margin_sq_err"] = boot((D.m_qb - D.result) ** 2 - (D.m - D.result) ** 2, D.game_id)
    out["by_season_d_logloss"] = {int(s): float(v) for s, v in pd.Series(ll(W.m_qb.values) - ll(W.m.values)).groupby(W.season.values).mean().items()}
    out["flagged_only_d_logloss"] = boot((ll(W.m_qb.values) - ll(W.m.values))[W.qbd.values != 0], W.game_id[W.qbd.values != 0])
    out["logloss_old"] = float(ll(W.m.values).mean()); out["logloss_new"] = float(ll(W.m_qb.values).mean()); out["games"] = int(len(W))
    out["coef_all_2013_2025"] = float(np.polyfit(R[R.season <= 2025].qbd, (R.result - R.m)[R.season <= 2025], 1)[0])
    print(json.dumps(out, indent=1, default=str))
    json.dump(out, open(OUT / "qb_summary.json", "w"), indent=1, default=str)


# ------------------------------------------------------------------ rating shock sd
CUTS = (2, 4, 6, 8, 10, 12, 15)


def part_shock():
    import sim_seeding as SS
    G = games(); rows = []; t0 = time.time()
    for season in range(2021, 2026):
        A = SS.actual_seeds(G, season)
        field = set(A) | {v[1] for v in A.values() if isinstance(v, tuple)}
        one = {t for t, v in A.items() if v == 1}
        for cut in CUTS:
            g = G.copy()
            m = (g.season == season) & (g.game_type == "REG") & (g.week > cut)
            g.loc[m, ["home_score", "away_score", "result", "total"]] = np.nan
            g = g[(g.season <= season) & (g.season >= season - 1)]
            f = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, dir=OUT); g.to_csv(f.name, index=False)
            for sd in (2.0, 4.0):
                S.RATING_SD = sd
                R = S.run(f.name, season=season, S=10000, seed=7)   # same seed: the shocks are the same draws scaled
                for t, v in R["teams"].items():
                    rows.append({"season": season, "cut": cut, "sd": sd, "team": t, "p_playoffs": v["playoffs"], "p_div": v["division"],
                                 "p_seed1": v["seed1"], "made": t in field, "won_div": t in A, "seed1": t in one})
            S.RATING_SD = 2.0; os.unlink(f.name)
            print(season, cut, f"{time.time() - t0:.0f}s", flush=True)
    D = pd.DataFrame(rows); D.to_pickle(OUT / "shock.pkl")
    shock_summary(D)


def shock_summary(D=None):
    D = pd.read_pickle(OUT / "shock.pkl") if D is None else D
    a, b = D[D.sd == 2.0].reset_index(drop=True), D[D.sd == 4.0].reset_index(drop=True)
    cl = (a.season.astype(str) + "_" + a.cut.astype(str)).values
    out = {}
    for col, yc in (("p_playoffs", "made"), ("p_div", "won_div"), ("p_seed1", "seed1")):
        y = a[yc].astype(float).values
        da = (a[col].values - y) ** 2; db = (b[col].values - y) ** 2
        cl_ = lambda p: np.clip(p, 1e-4, 1 - 1e-4)
        la = -(y * np.log(cl_(a[col].values)) + (1 - y) * np.log(1 - cl_(a[col].values)))
        lb = -(y * np.log(cl_(b[col].values)) + (1 - y) * np.log(1 - cl_(b[col].values)))
        o = {"brier_sd2": float(da.mean()), "brier_sd4": float(db.mean()), "d_brier": boot(db - da, cl), "d_logloss": boot(lb - la, cl)}
        o["verdict"] = verdict(o["d_brier"])
        o["by_cut"] = {int(c): [round(float(da[a.cut.values == c].mean()), 4), round(float(db[a.cut.values == c].mean()), 4)] for c in CUTS}
        out[col] = o
        print(col, {k: v for k, v in o.items()}, flush=True)
    # what the shock does to the printed game win chance: share of simulated wins = Phi(m / sqrt(13^2 + 2 sd^2))
    R = walk_rows(SEASONS); W = R[(R.result != 0) & R.season.between(2016, 2026)]; y = (W.result > 0).astype(float).values
    ll = lambda s: -(y * norm.logcdf(W.m.values / s) + (1 - y) * norm.logcdf(-W.m.values / s))
    s2, s4 = math.sqrt(169 + 8), math.sqrt(169 + 32)
    out["game_win_chance_2016_2026"] = {"sd_eff": [s2, s4], "logloss_sd2": float(ll(s2).mean()), "logloss_sd4": float(ll(s4).mean()),
                                        "d_logloss": boot(ll(s4) - ll(s2), W.game_id)}
    print(out["game_win_chance_2016_2026"])
    json.dump(out, open(OUT / "shock_summary.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "ep": part_ep(int(sys.argv[2]))
    else: {"ep-summary": part_ep_summary, "wp": part_wp, "fg": part_fg, "total": part_total, "qb": part_qb, "shock": part_shock,
           "shock-summary": shock_summary}[part]()
