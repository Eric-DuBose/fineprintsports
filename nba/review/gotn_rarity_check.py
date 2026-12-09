"""Game of the Night score (nba/tonight.py gotn_score) and swing rarity (models.swing_profile, rarity) review.

  python nba/review/gotn_rarity_check.py     -> /tmp/nba-review/gotn_rarity_check.json

GOTN: every night of 2026-27 from Oct 27 with 3+ games is rebuilt walk-forward (standings from finals before the date,
the card's prediction without injuries, the exhaustive seeding scenarios, the production gotn_score), then compared
with what the games turned into: final margin and the swing measures. Rarity: the swing measures for every final
this season (computed directly with swing_profile, without the cache in nba/raw/) and for 2025-26.
"""
import sys, pathlib, json, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
from scipy.stats import spearmanr, ks_2samp
M, P = C.M, C.P
sys.path.insert(0, str(C.NBA))
import tonight as T
from teams import TEAMS


def standings_before(date):
    G = M.GAMES[M.GAMES.date_et < date].sort_values(["date_et", "game_id"])
    res = {}
    for x in G.itertuples():
        for me, us, th in ((x.home, x.home_score, x.away_score), (x.away, x.away_score, x.home_score)):
            res.setdefault(C.abbr(me), []).append(us > th)
    rows = []
    for t, r in res.items():
        w = sum(r); l = len(r) - w; last = r[-1]; n = 0
        for v in reversed(r):
            if v != last: break
            n += 1
        l10 = r[-10:]
        rows.append({"team": t, "name": TEAMS[t][0], "conf": TEAMS[t][1], "w": w, "l": l, "pct": w / len(r),
                     "streak": ("W" if last else "L") + str(n), "l10": f"{sum(l10)}-{len(l10) - sum(l10)}"})
    out = []
    for c in ("East", "West"):
        team = sorted([t for t in rows if t["conf"] == c], key=lambda t: -t["pct"])
        for i, t in enumerate(team, 1): t["seed"] = i; out.append(t)
    return out


def swings_all(games_tab, pre):
    rows = []
    for gid in games_tab.game_id:
        rows.append(M.swing_profile(gid, pre.get(str(gid), 0.0)) | {"comeback": M.comeback(gid)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    res = {}
    g = C.current_games()
    # every game's pregame margin as production uses it (predict.pregame, the same call as models.season_swings)
    pre = {x.game_id: float(P.pregame(x.home, x.away, x.date)["margin"]) for x in g.itertuples()}
    SW = swings_all(M.GAMES, pre); SW.to_csv(C.TMP / "swings_2027.csv", index=False)
    # --- GOTN walk-forward
    G = g.merge(SW, on="game_id")
    G["abs_margin"] = (G.home_score - G.away_score).abs()
    nights = []
    for d in sorted(G.date.unique()):
        today = G[G.date == d]
        if d < "2026-10-27" or len(today) < 3: continue
        rows = standings_before(d); Tm = {t["team"]: t for t in rows}
        for t in rows: t["code"] = T.TO_ESPN.get(t["team"], t["team"])
        rt = P.ratings(d); prof = P.profile(d)
        rk = {c: i for i, c in enumerate(prof.net.sort_values(ascending=False).index)}
        gl = [{"home": C.abbr(x.home), "away": C.abbr(x.away), "gid": x.game_id} for x in today.itertuples()]
        if any(x["home"] not in Tm or x["away"] not in Tm for x in gl): continue
        sc = T.scenarios(rows, gl)
        for x in gl:
            x["pred"] = P.predict(T.TO_ESPN.get(x["home"], x["home"]), T.TO_ESPN.get(x["away"], x["away"]), d, rating=rt, prof=prof)
            x["score"], _ = T.gotn_score(x, Tm[x["away"]], Tm[x["home"]], sc, rk)
            x["pred_abs"] = abs(x["pred"]["margin"])
        f = pd.DataFrame(gl).merge(today[["game_id", "abs_margin", "swing", "late", "low"]], left_on="gid", right_on="game_id")
        f["date"] = d; nights.append(f)
    N = pd.concat(nights, ignore_index=True)
    per = []
    for d, f in N.groupby("date"):
        top = f.score.idxmax()
        per.append({"n": len(f), "close_pct": float((f.abs_margin >= f.loc[top, "abs_margin"]).mean()),
                    "late_pct": float((f.late <= f.loc[top, "late"]).mean()), "pick_margin": f.loc[top, "abs_margin"], "night_margin": f.abs_margin.mean(),
                    "pick_late": f.loc[top, "late"], "night_late": f.late.mean()})
    pr = pd.DataFrame(per)
    res["gotn"] = {"nights": len(pr), "games": len(N),
                   "pick_final_margin_mean": round(float(pr.pick_margin.mean()), 2), "all_games_final_margin_mean": round(float(N.abs_margin.mean()), 2),
                   "pick_late_swing_mean": round(float(pr.pick_late.mean()), 3), "all_games_late_swing_mean": round(float(N.late.mean()), 3),
                   "pick_within_5_pts": round(float((pr.pick_margin <= 5).mean()), 3), "all_within_5_pts": round(float((N.abs_margin <= 5).mean()), 3),
                   "spearman_score_vs_minus_abs_margin": [round(float(x), 3) for x in spearmanr(N.score, -N.abs_margin)],
                   "spearman_score_vs_late_swing": [round(float(x), 3) for x in spearmanr(N.score, N.late)],
                   "spearman_pred_closeness_vs_actual_closeness": [round(float(x), 3) for x in spearmanr(-N.pred_abs, -N.abs_margin)]}
    # random-pick baseline: expected share of pick-margin <= 5 equals all_within_5_pts
    # --- rarity: distributions this season and 2025-26
    pl = pd.read_csv(C.HIST / "plays_2026.csv.gz", dtype={"game_id": str, "p1": str, "p2": str}, low_memory=False)
    for c in ("p1", "p2"): pl[c] = pl[c].fillna("")
    h = C.hist_games(2026); tab = h[h.game_id.isin(set(pl.game_id))][["game_id", "home", "away", "home_score", "away_score"]]
    # 2025-26: the parametric copy of the shared rating (prior = half of 2024-25's final rating), back-to-backs 2.5
    from hist_ratings import season_end_rating
    pr25 = {k: 0.5 * v for k, v in season_end_rating(2025).items()}
    h["b2b_h"], h["b2b_a"] = C.b2b_flags(h)
    pre26 = {}
    for d in sorted(h.date.unique()):
        r, hca, pace = C.ridge(h, d, prior=pr25, lam0=C.SS.LAM, fade_gp=C.SS.FADE_GP, lam_floor=C.SS.LAM_FLOOR)
        hca = 0.5 * hca + 0.5 * M.HCA_FIXED; pace = pace if len(h[h.date < d]) else M.PACE_LAST_SEASON
        for x in h[h.date == d].itertuples():
            pre26[x.game_id] = (r[x.home] - r[x.away] + hca) * pace / 100 + M.B2B * (float(x.b2b_a) - float(x.b2b_h))
    old = (M._PL, M.GAMES)
    try:
        M._PL, M.GAMES = pl, tab
        S26 = swings_all(tab, pre26)
    finally:
        M._PL, M.GAMES = old
    S26.to_csv(C.TMP / "swings_2026.csv", index=False)
    q = lambda s, v: round(float(v), 3)
    res["rarity"] = {"games_2027": len(SW), "games_2026": len(S26)}
    for k in ("low", "swing", "late", "big", "comeback"):
        a, b = SW[k], S26[k]
        res["rarity"][k] = {"median_2027": q(k, a.median()), "median_2026": q(k, b.median()), "p10_2027": q(k, a.quantile(.1)), "p10_2026": q(k, b.quantile(.1)),
                            "p90_2027": q(k, a.quantile(.9)), "p90_2026": q(k, b.quantile(.9)), "ks_p": round(float(ks_2samp(a, b).pvalue), 3)}
    res["rarity"]["winners_low_below_10pct"] = {"2027": round(float((SW.low < .1).mean()), 3), "2026": round(float((S26.low < .1).mean()), 3)}
    res["rarity"]["comeback_15_plus"] = {"2027": int((SW.comeback >= 15).sum()), "2026": int((S26.comeback >= 15).sum())}
    # how much the percentile moves when a reference season replaces this season's few hundred games
    ex = SW.low.quantile(.05)
    res["rarity"]["example_low_at_2027_p5"] = {"low": round(float(ex), 3), "share_2027": round(float((SW.low <= ex).mean()), 3), "share_2026": round(float((S26.low <= ex).mean()), 3)}
    C.dump("gotn_rarity_check", res); print(json.dumps(res, indent=1, default=str))
