"""Season simulation review: projected wins from cut dates in four held-out seasons, the 10th-90th percentile range
coverage, baselines, and seed / simulation-count stability on this season.

  python nba/review/season_sim_check.py      -> /tmp/nba-review/season_sim_check.json

Held-out seasons 2022-23 to 2025-26: the production season_sim.run() (since Dec 9 2026: back-to-back 2.5, game noise
matched so each game's chance is Phi(margin / 11.5)) with ratings built the production way (real margin; fading prior =
half of the previous season's final rating; home court half fitted, half 2.5) and the actual remaining schedule. Cuts
at day 21, 42, 70 and 100.
"""
import sys, pathlib, json, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
from hist_ratings import season_end_rating
SS, OLD = C.SS, C.OLD


def strength_hist(g, cut, prior, sigma=SS.RESID_SD, drift=SS.DRIFT):
    r, hca, pace = C.ridge(g, cut, prior=prior, lam0=SS.LAM, fade_gp=SS.FADE_GP, lam_floor=SS.LAM_FLOOR)
    x = g[g.date < cut]; w = 0.5 ** ((pd.to_datetime(cut) - pd.to_datetime(x.date)).dt.days / 40)
    ne = pd.concat([pd.Series(w.values, index=x.home.values), pd.Series(w.values, index=x.away.values)]).groupby(level=0).sum()
    se = {t: math.sqrt((sigma * 100 / pace) ** 2 / (ne.get(t, 0) + SS.LAM_FLOOR) + drift ** 2) for t in r.index}
    return r, 0.5 * hca + 0.5 * SS.HCA_PRIOR, pace, se


def one_cut(g, cut, prior, S=2000, drift=SS.DRIFT):
    before, after = g[g.date < cut], g[g.date >= cut]
    rec, pf, pa = {}, {}, {}
    for x in before.itertuples():
        for me, us, them in ((x.home, x.home_score, x.away_score), (x.away, x.away_score, x.home_score)):
            w_, l_ = rec.get(me, (0, 0)); rec[me] = (w_ + (us > them), l_ + (us < them))
            pf[me] = pf.get(me, 0) + us; pa[me] = pa.get(me, 0) + them
    games = [(x.date, x.home, x.away) for x in after.itertuples()]
    left = {t: 0 for t in rec}
    for _, h, a in games: left[h] += 1; left[a] += 1
    base = {t: rec[t] for t in rec}
    # run() assumes 82 games: hand it each team's real remaining count by padding the record with phantom games
    pad = {t: (rec[t][0], rec[t][1] + (C.SS.SEASON_GAMES - sum(rec[t]) - left[t])) for t in rec}
    sim = SS.run(cut, pad, S=S, games=games, rating=strength_hist(g, cut, prior, drift=drift), fill=False)
    act = {t: 0 for t in rec}
    for x in after.itertuples(): act[x.home if x.home_score > x.away_score else x.away] += 1
    rows = []
    for t in rec:
        gp = sum(rec[t]); n = left[t]
        py = OLD.pythag_pct(pf[t] / gp, pa[t] / gp)
        rows.append({"team": t, "cut": cut, "left": n, "actual": act[t], "sim": sim[t]["mean_w"] - rec[t][0],
                     "p10": sim[t]["p10"] - rec[t][0], "p90": sim[t]["p90"] - rec[t][0],
                     "carry": n * rec[t][0] / gp, "old_proj": n * OLD.true_pct(OLD.fpr((pf[t] - pa[t]) / gp, gp)),
                     "pythag": n * py, "coin": n * .5})
    return rows


if __name__ == "__main__":
    res = {}
    R = []
    for s in (2023, 2024, 2025, 2026):
        g = C.hist_games(s); prior = {k: .5 * v for k, v in season_end_rating(s - 1).items()}
        d0 = pd.Timestamp(g.date.min())
        for day in (21, 42, 70, 100):
            cut = (d0 + pd.Timedelta(days=day)).date().isoformat()
            for r in one_cut(g, cut, prior): R.append(r | {"season": s, "day": day})
    v = pd.DataFrame(R); v.to_csv(C.TMP / "season_sim_hist.csv", index=False)
    res["held_out"] = {}
    for day, x in v.groupby("day"):
        res["held_out"][f"day {day}"] = {"team_seasons": len(x), "games_left_mean": round(float(x.left.mean()), 1),
                                         "mae_wins": {k: round(float((x[k] - x.actual).abs().mean()), 2) for k in ("sim", "pythag", "old_proj", "carry", "coin")},
                                         "p10_p90_coverage": round(float(((x.actual >= x.p10) & (x.actual <= x.p90)).mean()), 3),
                                         "below_p10": round(float((x.actual < x.p10).mean()), 3), "above_p90": round(float((x.actual > x.p90).mean()), 3)}
    # drift / shock sensitivity on coverage (day 42 and 70 cuts)
    res["coverage_by_drift"] = {}
    for drift in (0.0, 1.5, 3.0):
        RR = []
        for s in (2023, 2024, 2025, 2026):
            g = C.hist_games(s); prior = {k: .5 * v for k, v in season_end_rating(s - 1).items()}; d0 = pd.Timestamp(g.date.min())
            for day in (42, 70):
                RR += one_cut(g, (d0 + pd.Timedelta(days=day)).date().isoformat(), prior, drift=drift)
        x = pd.DataFrame(RR)
        res["coverage_by_drift"][str(drift)] = {"coverage": round(float(((x.actual >= x.p10) & (x.actual <= x.p90)).mean()), 3),
                                                "mae": round(float((x.sim - x.actual).abs().mean()), 2)}
    # rating half-life sensitivity (40 = production, 80, 0 = no decay) against the old PROJ formula
    import functools
    orig = C.ridge; res["half_life"] = {}
    try:
        for hl in (40, 80, 0):
            C.ridge = functools.partial(orig, hl=hl)
            RR = []
            for s in (2023, 2024, 2025, 2026):
                g = C.hist_games(s); prior = {k: .5 * v for k, v in season_end_rating(s - 1).items()}; d0 = pd.Timestamp(g.date.min())
                for day in (21, 42, 70, 100):
                    RR += one_cut(g, (d0 + pd.Timedelta(days=day)).date().isoformat(), prior)
            x = pd.DataFrame(RR)
            res["half_life"][str(hl)] = {"team_cuts": len(x), "mae_sim": round(float((x.sim - x.actual).abs().mean()), 3),
                                         "mae_old_proj": round(float((x.old_proj - x.actual).abs().mean()), 3),
                                         "coverage": round(float(((x.actual >= x.p10) & (x.actual <= x.p90)).mean()), 3)}
    finally:
        C.ridge = orig
    # this season: the production validate() and seed / S stability
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        res["this_season_production_validate"] = SS.validate()
    base = {r["team"]: (int(r["w"]), int(r["l"])) for r in pd.read_csv(C.NBA / "data/standings_2026-12-08.csv").to_dict("records")}
    st = SS.strength("2026-12-09")
    runs = {seed: SS.run("2026-12-09", base, S=10000, seed=seed, rating=st) for seed in (1, 2, 3, 4, 5)}
    small = {seed: SS.run("2026-12-09", base, S=2000, seed=seed, rating=st) for seed in (1, 2, 3)}
    teams = [t for t in base]
    mw = np.array([[runs[s][t]["mean_w"] for t in teams] for s in runs])
    pw = np.array([[runs[s][t]["proj_w"] for t in teams] for s in runs])
    mw2 = np.array([[small[s][t]["mean_w"] for t in teams] for s in small])
    res["stability_10000"] = {"max_range_mean_wins": round(float((mw.max(0) - mw.min(0)).max()), 3),
                              "teams_whose_rounded_record_changes_across_5_seeds": int(((pw.max(0) - pw.min(0)) > 0).sum())}
    res["stability_2000"] = {"max_range_mean_wins": round(float((mw2.max(0) - mw2.min(0)).max()), 3)}
    res["sim_meta"] = runs[1]["_meta"]
    C.dump("season_sim_check", res); print(json.dumps(res, indent=1, default=str))
