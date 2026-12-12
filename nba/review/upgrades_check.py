"""Acceptance test for the three NBA upgrades Eric approved on Dec 9 2026. Each one ships only if it beats today's
model on games it never saw: no worse on the held-out seasons, with the 95% interval of the paired difference
excluding a loss (upper end below zero).

  python nba/review/upgrades_check.py      -> /tmp/nba-review/upgrades_check.json  (about 15 minutes)

1. Shared rating (recap, card and season sim): season_sim's fading-prior ridge on the real margin, home court half
   fitted and half 2.5 per 100, back-to-back 2.5 points, win chance Phi(margin / sd) with sd fitted by log loss on the
   tuning seasons (2017-18, 2018-19, 2021-22), exactly as hist_tune.py does. Compared, walk-forward, with today's recap
   (models.power, sd 13.3, no back-to-back) and today's card (predict: 70/30 shot-quality target this season, real
   margin on the held-out seasons where there is no shot data, back-to-back 1.5, sd 13.5).
   Test sets: 2022-23 to 2025-26 (4,923 games, every game from opening night) and this season from Oct 27.
2. Injuries: predict.injury_cost's formula (INJ_K 0.22, Game Score over 5, minutes over 32, 0.5-point floor per player,
   6-point cap per team) priced from box scores, on top of the shared margin. Proxy for the injury report: a regular
   (5+ games for the team before the date, played for it within its last 10 games) who does not play. 2022-23 to
   2025-26 and this season. Absences are known after the fact here, so this is an upper bound on what the report can deliver.
3. Season simulation: rest-of-season wins from cuts at days 21, 42, 70 and 100 of the held-out seasons, today's sim
   against the shared-rating sim with and without recency decay. Paired bootstrap over team-cuts.
"""
import sys, pathlib, json, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
from hist_ratings import season_end_rating

TUNE, TEST = [2018, 2019, 2022], [2023, 2024, 2025, 2026]
CUT_DAYS = (21, 42, 70, 100)
INJ_K, INJ_REPL, INJ_CAP, INJ_MIN = 0.22, 5.0, 6.0, 0.5
SEASON_GAMES, DRIFT, RESID_SD = 82, 1.5, 13.5

# name: (ridge kwargs, uses prior, home court blend with 2.5, back-to-back points)
SYSTEMS = {
    "recap_today": ({"lam": 8, "hl": 40}, False, False, 0.0),
    "card_today":  ({"lam": 8, "hl": 40, "w_shot": C.OLD_W_SHOT}, False, False, C.OLD_B2B),
    "sim_today":   ({"lam": 8, "hl": 40, "w_shot": C.OLD_W_SHOT, "lam0": 6, "fade_gp": 25, "lam_floor": 8}, True, True, C.OLD_B2B),
    "shared":      ({"lam": 8, "hl": 40, "lam0": 6, "fade_gp": 25, "lam_floor": 8}, True, True, 2.5),
    "shared_hl0":  ({"lam": 8, "hl": 0, "lam0": 6, "fade_gp": 25, "lam_floor": 8}, True, True, 2.5),
}
SD_TODAY = {"recap_today": C.OLD_RECAP_SD, "card_today": C.OLD_CARD_SD, "sim_today": C.OLD_CARD_SD}


def rate(g, d, name, prior):
    kw, use_prior, blend, b2b = SYSTEMS[name]
    kw = dict(kw)
    if use_prior:
        kw["prior"] = prior
    if not g.xm.notna().any():
        kw.pop("w_shot", None)                      # no shot data before this season: real margin
    r, hca, pace = C.ridge(g, d, **kw)
    if blend:
        hca = 0.5 * hca + 0.5 * 2.5
    return r, hca, (pace if (g.date < d).any() else C.M.PACE_LAST_SEASON), b2b


def walk(season, prior, start_day=0):
    g = C.hist_games(season); g["b2b_h"], g["b2b_a"] = C.b2b_flags(g)
    d0 = pd.Timestamp(g.date.min()); rows = []; snaps = {}
    for d in sorted(g.date.unique()):
        day = (pd.Timestamp(d) - d0).days
        if day < start_day:
            continue
        t = g[g.date == d]
        out = {"game_id": t.game_id.values, "date": d, "day": day, "home": t.home.values, "away": t.away.values,
               "y": (t.home_score > t.away_score).astype(int).values, "margin": (t.home_score - t.away_score).values,
               "b2b_h": t.b2b_h.values, "b2b_a": t.b2b_a.values}
        for name in SYSTEMS:
            r, hca, pace, b2b = rate(g, d, name, prior)
            m = (r.reindex(t.home).values - r.reindex(t.away).values + hca) * pace / 100
            out["m_" + name] = m + b2b * (t.b2b_a.values.astype(float) - t.b2b_h.values.astype(float))
        rows.append(pd.DataFrame(out))
    v = pd.concat(rows, ignore_index=True); v["season"] = season
    return v


def fit_sd(v, col):
    grid = np.arange(8, 16.01, .1); ll = [C.logloss(C.phi(v[col] / s), v.y) for s in grid]
    return round(float(grid[int(np.argmin(ll))]), 1)


def compare(v, sd, new="shared", olds=("recap_today", "card_today")):
    pn = C.phi(v["m_" + new] / sd[new]); out = {"games": int(len(v))}
    out[new] = C.score(pn, v.y, v["m_" + new], v.margin) | {"ece": round(C.ece(pn, v.y), 4)}
    for o in olds:
        po = C.phi(v["m_" + o] / sd[o])
        bn, bo = (pn - v.y) ** 2, (po - v.y) ** 2
        ln = -(v.y * np.log(np.clip(pn, 1e-4, 1)) + (1 - v.y) * np.log(np.clip(1 - pn, 1e-4, 1)))
        lo = -(v.y * np.log(np.clip(po, 1e-4, 1)) + (1 - v.y) * np.log(np.clip(1 - po, 1e-4, 1)))
        out[o] = C.score(po, v.y, v["m_" + o], v.margin) | {"ece": round(C.ece(po, v.y), 4),
                                                            f"brier_diff_{new}_minus_this": C.boot_diff(bn, bo),
                                                            f"logloss_diff_{new}_minus_this": C.boot_diff(ln, lo)}
    return out


# ---------------------------------------------------------------- upgrade 2: injuries priced from box scores
def missing_value(season):
    """{(game_id, team): points the injury formula takes off for regulars who sat}, from box scores before each date."""
    if season == 2027:
        b = C.M.PB.copy()
        for c in ("MIN", "PTS", "OREB", "DREB", "STL", "AST", "BLK", "PF", "TO"):
            b[c] = pd.to_numeric(b[c], errors="coerce")
        fg = b.FG.fillna("0-0").str.split("-", expand=True).astype(float); ft = b.FT.fillna("0-0").str.split("-", expand=True).astype(float)
        b["FGM"], b["FGA"], b["FTM"], b["FTA"] = fg[0], fg[1], ft[0], ft[1]
        g = C.current_games()
    else:
        b = pd.read_csv(C.HIST / f"player_box_{season}.csv", dtype={"game_id": str, "player_id": str}); g = C.hist_games(season)
    b["date"] = b.game_id.map(dict(zip(g.game_id, g.date))); b = b[b.date.notna()]
    b["played"] = (~b.dnp.astype(bool)) & (b.MIN.fillna(0) > 0)
    pl = b[b.played].copy()
    pl["gs"] = (pl.PTS + .4 * pl.FGM - .7 * pl.FGA - .4 * (pl.FTA - pl.FTM) + .7 * pl.OREB + .3 * pl.DREB + pl.STL
                + .7 * pl.AST + .7 * pl.BLK - .4 * pl.PF - pl.TO)
    out = {}
    for team in sorted(set(g.home) | set(g.away)):
        tg_ = g[(g.home == team) | (g.away == team)].sort_values("date"); p_ = pl[pl.team == team]
        for k, x in enumerate(tg_.itertuples()):
            before = p_[p_.date < x.date]
            prev = before.groupby("player_id").agg(gs=("gs", "mean"), mpg=("MIN", "mean"), gp=("gs", "size"), last=("date", "max"))
            prev = prev[prev.gp >= 5]
            cut10 = tg_.date.iloc[k - 10] if k >= 10 else "0"
            gone = prev[~prev.index.isin(set(p_[p_.game_id == x.game_id].player_id)) & (prev["last"] >= cut10)]
            pts = INJ_K * np.maximum(0, gone.gs - INJ_REPL) * np.minimum(1, gone.mpg / 32)
            out[(x.game_id, team)] = float(min(INJ_CAP, pts[pts >= INJ_MIN].sum()))
    return out


def injury_test(v, season, sd):
    mv = missing_value(season) if not isinstance(season, dict) else season
    mh = np.array([mv.get((a, b), 0.0) for a, b in zip(v.game_id, v.home)])
    ma = np.array([mv.get((a, b), 0.0) for a, b in zip(v.game_id, v.away)])
    m0 = v.m_shared.values; m1 = m0 + ma - mh
    p0, p1 = C.phi(m0 / sd), C.phi(m1 / sd)
    X = np.c_[(ma - mh) / INJ_K, np.ones(len(v))]; res = v.margin.values - m0
    b, *_ = np.linalg.lstsq(X, res, rcond=None); r = res - X @ b
    se = float(np.sqrt(np.linalg.inv(X.T @ X)[0, 0] * r.var()))
    ll = lambda p: -(v.y * np.log(np.clip(p, 1e-4, 1)) + (1 - v.y) * np.log(np.clip(1 - p, 1e-4, 1)))
    return {"games": int(len(v)), "games_with_a_priced_absence": int(((mh > 0) | (ma > 0)).sum()),
            "without_injuries": C.score(p0, v.y, m0, v.margin), "with_injuries": C.score(p1, v.y, m1, v.margin),
            "brier_diff_with_minus_without": C.boot_diff((p1 - v.y) ** 2, (p0 - v.y) ** 2),
            "logloss_diff_with_minus_without": C.boot_diff(ll(p1), ll(p0)),
            "sq_err_diff_with_minus_without": C.boot_diff((m1 - v.margin) ** 2, (m0 - v.margin) ** 2),
            "fitted_k_points_per_unit": round(float(b[0]), 3), "fitted_k_se": round(se, 3), "INJ_K": INJ_K}


# ---------------------------------------------------------------- upgrade 3: season simulation
def sim_cut(g, cut, prior, name, sd_prob, mode, S=2000, seed=7):
    """Rest-of-season wins from `cut`. mode 'today': game noise RESID_SD plus rating shocks (season_sim as of Dec 8);
    'matched': game noise sqrt(sd_prob^2 - shock variance), so each game's chance equals Phi(margin / sd_prob)."""
    rng = np.random.default_rng(seed)
    kw, _, _, b2b = SYSTEMS[name]
    r, hca, pace, _ = rate(g, cut, name, prior)
    before, after = g[g.date < cut], g[g.date >= cut]
    hl = kw.get("hl", 40)
    w = 0.5 ** ((pd.to_datetime(cut) - pd.to_datetime(before.date)).dt.days / hl) if hl else pd.Series(1.0, index=before.index)
    ne = pd.concat([pd.Series(w.values, index=before.home.values), pd.Series(w.values, index=before.away.values)]).groupby(level=0).sum()
    teams = sorted(set(g.home) | set(g.away)); ix = {t: i for i, t in enumerate(teams)}
    se = np.array([math.sqrt((RESID_SD * 100 / pace) ** 2 / (ne.get(t, 0) + kw.get("lam_floor", 8)) + DRIFT ** 2) for t in teams])
    rat = r.reindex(teams).values
    shock = rng.normal(0, 1, (S, len(teams))) * se
    wins = np.zeros((S, len(teams))); exp_w = np.zeros(len(teams))
    for x in after.itertuples():
        i, j = ix[x.home], ix[x.away]
        m = (rat[i] - rat[j] + hca) * pace / 100 + b2b * (float(x.b2b_a) - float(x.b2b_h))
        sv = (se[i] ** 2 + se[j] ** 2) * (pace / 100) ** 2
        noise = RESID_SD if mode == "today" else math.sqrt(max(sd_prob ** 2 - sv, 6.0 ** 2))
        hw = m + (shock[:, i] - shock[:, j]) * pace / 100 + rng.normal(0, noise, S) > 0
        wins[:, i] += hw; wins[:, j] += ~hw
        p = 0.5 * (1 + math.erf(m / (math.sqrt(noise ** 2 + sv) * math.sqrt(2))))
        exp_w[i] += p; exp_w[j] += 1 - p
    act = {t: 0 for t in teams}
    for x in after.itertuples():
        act[x.home if x.home_score > x.away_score else x.away] += 1
    rows = []
    for t in teams:
        k = ix[t]
        if not ((before.home == t) | (before.away == t)).any():
            continue
        rows.append({"team": t, "cut": cut, "actual": act[t], "mean": float(wins[:, k].mean()), "exp": float(exp_w[k]),
                     "p10": float(np.percentile(wins[:, k], 10)), "p90": float(np.percentile(wins[:, k], 90))})
    return rows


def sim_test(priors, sd):
    variants = {"sim_today": ("sim_today", C.OLD_CARD_SD, "today"),
                "shared_hl40": ("shared", sd["shared"], "matched"),
                "shared_hl0": ("shared_hl0", sd["shared_hl0"], "matched")}
    R = []
    for s in TEST:
        g = C.hist_games(s); g["b2b_h"], g["b2b_a"] = C.b2b_flags(g); d0 = pd.Timestamp(g.date.min())
        for day in CUT_DAYS:
            cut = (d0 + pd.Timedelta(days=day)).date().isoformat()
            base = None
            for lab, (name, sdp, mode) in variants.items():
                rows = pd.DataFrame(sim_cut(g, cut, priors[s], name, sdp, mode))
                if base is None:
                    base = rows[["team", "cut", "actual"]].copy()
                base[f"{lab}_mean"], base[f"{lab}_p10"], base[f"{lab}_p90"] = rows["mean"].values, rows.p10.values, rows.p90.values
            base["season"], base["day"] = s, day
            R.append(base)
    v = pd.concat(R, ignore_index=True); v.to_csv(C.TMP / "upgrades_sim.csv", index=False)
    out = {"team_cuts": int(len(v))}
    for lab in variants:
        e = (v[f"{lab}_mean"] - v.actual).abs()
        out[lab] = {"mae_wins": round(float(e.mean()), 3),
                    "p10_p90_coverage": round(float(((v.actual >= v[f"{lab}_p10"]) & (v.actual <= v[f"{lab}_p90"])).mean()), 3),
                    "mae_by_day": {int(d): round(float(e[v.day == d].mean()), 2) for d in CUT_DAYS}}
    ae = lambda lab: (v[f"{lab}_mean"] - v.actual).abs()
    out["mae_diff_shared_hl40_minus_sim_today"] = C.boot_diff(ae("shared_hl40"), ae("sim_today"))
    out["mae_diff_shared_hl0_minus_sim_today"] = C.boot_diff(ae("shared_hl0"), ae("sim_today"))
    out["mae_diff_shared_hl0_minus_shared_hl40"] = C.boot_diff(ae("shared_hl0"), ae("shared_hl40"))
    # season-level blocks: 16 season-cuts, so the interval also respects that teams in one season-cut move together
    blk = v.assign(d0=ae("shared_hl0") - ae("shared_hl40"), d1=ae("shared_hl40") - ae("sim_today")).groupby(["season", "day"])[["d0", "d1"]].mean()
    out["season_cut_means_hl0_minus_hl40"] = [round(float(x), 3) for x in blk.d0]
    out["season_cut_means_hl40_minus_today"] = [round(float(x), 3) for x in blk.d1]
    return out


# ---------------------------------------------------------------- production: one number per game and day
def same_game_check():
    """Every 2026-27 game date: the recap's pregame call (predict.pregame), the card's call (predict.predict as
    tonight.prepare makes it) and the season sim's per-game chance (season_sim.run) for the same game and day, plus
    the production rating against the parametric copy scored above (on the margins models.rating reads:
    common.rated_games). Since Dec 12 2026 the sim adds the same availability term as the card, so the sim is compared
    with the card's final chance; before, with the card's chance before injuries."""
    M, P, SS = C.M, C.P, C.SS
    from teams import abbr
    G = M.GAMES.sort_values("date_et"); diffs = {"recap_vs_card": 0.0, "sim_vs_card": 0.0, "rating_vs_copy": 0.0}
    n = 0
    for d in sorted(G.date_et.unique()):
        cp = C.ridge(C.rated_games(d), d, prior=C.prior_2025_26(), lam0=SS.LAM, fade_gp=SS.FADE_GP, lam_floor=SS.LAM_FLOOR)
        r, hca, pace = M.rating(d)
        diffs["rating_vs_copy"] = max(diffs["rating_vs_copy"], float((r - cp[0].reindex(r.index)).abs().max()),
                                      abs(hca - (0.5 * cp[1] + 0.5 * M.HCA_FIXED)))
        rt, prof = P.ratings(d), P.profile(d)
        inj = P.fetch_injuries(d, fetch=False); vals = P.player_values(d) if (inj and not M.AVAILABILITY) else None
        today = G[G.date_et == d]
        rec = {}
        for x in G[G.date_et < d].itertuples():
            for t, won in ((abbr(x.home), x.home_score > x.away_score), (abbr(x.away), x.away_score > x.home_score)):
                w_, l_ = rec.get(t, (0, 0)); rec[t] = (w_ + won, l_ + (not won))
        base = {abbr(t): rec.get(abbr(t), (0, 0)) for t in set(M.GAMES.home) | set(M.GAMES.away)}
        sim = SS.run(d, base, S=50, games=[(d, abbr(x.home), abbr(x.away)) for x in today.itertuples()], fill=False)
        ps = {(h, a): p for _, h, a, p in sim["_games"]}
        for x in today.itertuples():
            b2b = [t for t in (x.home, x.away) if M.back_to_back(t, d)]
            card = P.predict(x.home, x.away, d, rating=rt, prof=prof, b2b=b2b, inj=inj, vals=vals)
            recap = P.pregame(x.home, x.away, d)
            sim_ref = card["p_home"] if M.AVAILABILITY else \
                M.pregame_wp(x.home, x.away, rt, b2b_home=x.home in b2b, b2b_away=x.away in b2b)[0]
            diffs["recap_vs_card"] = max(diffs["recap_vs_card"], abs(recap["p_home"] - card["p_home"]))
            diffs["sim_vs_card"] = max(diffs["sim_vs_card"], abs(ps[(abbr(x.home), abbr(x.away))] - sim_ref))
            n += 1
    return {"games": n, "max_abs_difference": {k: float(f"{v:.2e}") for k, v in diffs.items()}}


if __name__ == "__main__":
    res = {}
    res["production_same_game_same_day"] = same_game_check()
    print(res)
    priors = {s: {k: 0.5 * x for k, x in season_end_rating(s - 1).items()} for s in TUNE + TEST}
    V = pd.concat([walk(s, priors[s]) for s in TUNE + TEST], ignore_index=True); V.to_csv(C.TMP / "upgrades_walk.csv", index=False)
    tr, te = V[V.season.isin(TUNE)], V[V.season.isin(TEST)]
    sd = dict(SD_TODAY)
    for k in ("shared", "shared_hl0"):
        sd[k] = fit_sd(tr, "m_" + k)
    res["sd_fitted_on_tuning_seasons"] = {k: sd[k] for k in ("shared", "shared_hl0")}
    res["sd_used"] = sd
    # 1. shared rating
    res["held_out"] = compare(te, sd)
    res["held_out_sim_today"] = compare(te, sd, olds=("sim_today",))["sim_today"]
    res["held_out_by_season"] = {int(s): compare(x, sd) for s, x in te.groupby("season")}
    res["held_out_calibration_shared"] = C.calib(C.phi(te.m_shared / sd["shared"]), te.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    res["held_out_calibration_recap_today"] = C.calib(C.phi(te.m_recap_today / sd["recap_today"]), te.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    res["held_out_calibration_card_today"] = C.calib(C.phi(te.m_card_today / sd["card_today"]), te.y, edges=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001))
    cur = walk(2027, C.prior_2025_26(), start_day=7); cur.to_csv(C.TMP / "upgrades_walk_current.csv", index=False)
    res["this_season"] = compare(cur, sd)
    res["this_season_from_nov10"] = compare(cur[cur.date >= "2026-11-10"], sd)
    res["this_season_calibration_shared"] = C.calib(C.phi(cur.m_shared / sd["shared"]), cur.y)
    both = pd.concat([te, cur], ignore_index=True)
    res["held_out_plus_this_season"] = compare(both, sd)
    # 3a. recency decay on the per-game chance (the shared rating would carry it to the recap and card)
    res["hl0_vs_hl40_per_game"] = {"held_out": compare(te, sd, new="shared_hl0", olds=("shared",)),
                                   "this_season": compare(cur, sd, new="shared_hl0", olds=("shared",))}
    # 2. injuries
    mv = {}
    for s_ in TEST:
        mv.update(missing_value(s_))
    res["injuries"] = {"held_out_2022_23_to_2025_26": injury_test(te.reset_index(drop=True), mv, sd["shared"]),
                       "by_season": {int(s_): injury_test(te[te.season == s_].reset_index(drop=True), mv, sd["shared"])["brier_diff_with_minus_without"] for s_ in TEST},
                       "2026_27": injury_test(cur.reset_index(drop=True), 2027, sd["shared"])}
    # 3b. season simulation
    res["season_sim"] = sim_test(priors, sd)
    C.dump("upgrades_check", res); print(json.dumps(res, indent=1, default=str))
