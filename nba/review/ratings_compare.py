"""The three NBA rating systems as published before Dec 9 2026, head to head on 2026-27, walk-forward (ratings from
games before each game's date). Constants pinned in common.py (OLD_*); the shared rating that replaced them on Dec 9
is scored against them in upgrades_check.py.

  python nba/review/ratings_compare.py        -> /tmp/nba-review/ratings_compare.json

Systems as published:
  recap   models.power + pregame_wp, no back-to-back term (nba/recap.py line 36-37), sd 13.3
  card    predict.ratings + predict.predict with back-to-backs, no injuries (nba/tonight.py prepare), sd 13.5
  sim     season_sim.strength (prior, HCA blended with 2.5) per-game chance with back-to-backs, sd 13.5
Baselines: coin flip, home team at the league's home win rate so far, better record (log5 + home edge),
Pythagorean (exp 14, log5 + home edge), and nba/model.py's FPR fallback (K 12, HCA 2.5, sd 12.5).
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C

G = C.current_games()
BH, BA = C.b2b_flags(G)
G["b2b_h"], G["b2b_a"] = BH, BA
PRIOR = C.prior_2025_26()
dates = sorted(G.date.unique())


def logit(p): p = np.clip(p, 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def inv(x): return 1 / (1 + np.exp(-x))


def run(start="2026-10-27"):
    rows = []
    for d in dates:
        if d < start: continue
        before = G[G.date < d]
        if before.empty: continue
        ra = C.ridge(G, d)
        rb = C.ridge(G, d, w_shot=C.OLD_W_SHOT)
        rc = C.ridge(G, d, w_shot=C.OLD_W_SHOT, prior=PRIOR)
        hc = 0.5 * rc[1] + 0.5 * C.SS.HCA_PRIOR
        # baselines from records to date
        rec, pf, pa = {}, {}, {}
        for x in before.itertuples():
            for me, us, them in ((x.home, x.home_score, x.away_score), (x.away, x.away_score, x.home_score)):
                w_, l_ = rec.get(me, (0, 0)); rec[me] = (w_ + (us > them), l_ + (us < them))
                pf[me] = pf.get(me, 0) + us; pa[me] = pa.get(me, 0) + them
        hr = ((before.home_score > before.away_score).sum() + 5) / (len(before) + 10)
        hadj = logit(hr)
        for x in G[G.date == d].itertuples():
            h, a = x.home, x.away
            b2 = C.OLD_B2B * (float(x.b2b_a) - float(x.b2b_h))
            mA = (ra[0][h] - ra[0][a] + ra[1]) * ra[2] / 100
            mB = (rb[0][h] - rb[0][a] + rb[1]) * rb[2] / 100 + b2
            mC = (rc[0][h] - rc[0][a] + hc) * rc[2] / 100 + b2
            gp = {t: sum(rec.get(t, (0, 0))) for t in (h, a)}
            wp = {t: (rec.get(t, (0, 0))[0] + 1) / (gp[t] + 2) for t in (h, a)}
            py = {t: C.OLD.pythag_pct(pf[t] / gp[t], pa[t] / gp[t]) if gp[t] else .5 for t in (h, a)}
            py = {t: (py[t] * gp[t] + .5 * 2) / (gp[t] + 2) for t in (h, a)}
            log5 = lambda p, q: inv(logit(p) - logit(q) + hadj)
            fpr = {t: C.OLD.fpr((pf[t] - pa[t]) / gp[t], gp[t]) if gp[t] else 0 for t in (h, a)}
            rows.append({"game_id": x.game_id, "date": d, "home": h, "away": a, "y": int(x.home_score > x.away_score),
                         "margin": x.home_score - x.away_score, "b2b": b2,
                         "mA": mA, "pA": float(C.phi(mA / C.OLD_RECAP_SD)), "mB": mB, "pB": float(C.phi(mB / C.OLD_CARD_SD)),
                         "mC": mC, "pC": float(C.phi(mC / C.OLD_CARD_SD)),
                         "mA_b2b": mA + b2, "pA_b2b": float(C.phi((mA + b2) / C.OLD_RECAP_SD)),
                         "p_coin": .5, "p_home": hr, "p_record": float(log5(wp[h], wp[a])), "p_pyth": float(log5(py[h], py[a])),
                         "m_old": C.OLD.home_margin(fpr[h], fpr[a]), "p_old": C.OLD.home_win_prob(fpr[h], fpr[a]),
                         "m_home": float((before.home_score - before.away_score).mean())})
    return pd.DataFrame(rows)


def summarize(v, label):
    out = {}
    for k, m in (("recap (power)", "A"), ("card (predict)", "B"), ("sim (season_sim)", "C"), ("power + b2b", "A_b2b")):
        out[k] = C.score(v["p" + m], v.y, v["m" + m], v.margin)
    out["FPR fallback (model.py)"] = C.score(v.p_old, v.y, v.m_old, v.margin)
    out["Pythagorean log5"] = C.score(v.p_pyth, v.y)
    out["better record log5"] = C.score(v.p_record, v.y)
    out["home team at league rate"] = C.score(v.p_home, v.y, v.m_home, v.margin)
    out["coin flip"] = C.score(v.p_coin, v.y)
    return {"window": label, "scores": out}


if __name__ == "__main__":
    v = run()
    v.to_csv(C.TMP / "ratings_walkforward.csv", index=False)
    res = {"games_total": len(v)}
    res["all_from_oct27"] = summarize(v, "Oct 27 to Dec 8")
    w = v[v.date >= "2026-11-10"]
    res["from_nov10"] = summarize(w, "Nov 10 to Dec 8")
    # disagreement on the same game, same day
    dis = {}
    for a_, b_ in (("A", "B"), ("A", "C"), ("B", "C"), ("A", "A_b2b")):
        d = (v["p" + a_] - v["p" + b_]).abs()
        flip = ((v["p" + a_] > .5) != (v["p" + b_] > .5))
        dis[f"{a_} vs {b_}"] = {"mean_abs_pts": round(100 * d.mean(), 1), "p90_abs_pts": round(100 * d.quantile(.9), 1),
                                "max_abs_pts": round(100 * d.max(), 1), "share_ge_5pts": round(float((d >= .05).mean()), 3),
                                "share_ge_10pts": round(float((d >= .10).mean()), 3), "favorite_differs": int(flip.sum()),
                                "margin_mean_abs": round(float((v["m" + a_] - v["m" + b_]).abs().mean()), 2)}
    res["disagreement"] = dis
    for k, (a_, b_) in {"recap_minus_card_worst": ("A", "B")}.items():
        d = (v["p" + a_] - v["p" + b_]); i = d.abs().idxmax()
        res[k] = v.loc[i, ["date", "home", "away", "pA", "pB", "pC", "b2b"]].to_dict()
    # paired bootstrap of Brier differences (from Nov 10, all three systems)
    for a_, b_ in (("A", "B"), ("B", "C"), ("A", "C")):
        la, lb = (w["p" + a_] - w.y) ** 2, (w["p" + b_] - w.y) ** 2
        res[f"brier_diff_{a_}_minus_{b_}_nov10"] = C.boot_diff(la, lb)
    # by period
    res["by_period"] = {}
    for lab, lo, hi in (("Oct 27-Nov 9", "2026-10-27", "2026-11-10"), ("Nov 10-Nov 26", "2026-11-10", "2026-11-27"), ("Nov 27-Dec 8", "2026-11-27", "2026-12-09")):
        s = v[(v.date >= lo) & (v.date < hi)]
        res["by_period"][lab] = {k: round(C.brier(s["p" + k], s.y), 4) for k in ("A", "B", "C")} | {"n": len(s), "pyth": round(C.brier(s.p_pyth, s.y), 4), "coin": .25}
    # calibration of the card (B) and recap (A)
    res["calibration_card"] = C.calib(v.pB, v.y); res["calibration_recap"] = C.calib(v.pA, v.y); res["calibration_sim"] = C.calib(v.pC, v.y)
    # implied sd that best fits the margins (walk-forward residual sd)
    res["resid_sd"] = {k: round(float((v.margin - v["m" + k]).std()), 2) for k in ("A", "B", "C")}
    res["mean_resid"] = {k: round(float((v.margin - v["m" + k]).mean()), 2) for k in ("A", "B", "C")}
    C.dump("ratings_compare", res)
    import json; print(json.dumps(res, indent=1, default=str))
