"""nba/model.py review: Pythagorean exponent, whether +/-xW persists, the FPR shrink K, wins per point, and the
model.py fallback win chance. Team-seasons 2016-17 to 2025-26 excluding 2019-20 and 2020-21; this season too.

  python nba/review/model_check.py     -> /tmp/nba-review/model_check.json
"""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
OLD = C.OLD
SEASONS = [2017, 2018, 2019, 2022, 2023, 2024, 2025, 2026]


def team_log(g):
    rows = []
    for x in g.sort_values(["date", "game_id"]).itertuples():
        rows.append((x.home, x.date, x.home_score, x.away_score)); rows.append((x.away, x.date, x.away_score, x.home_score))
    t = pd.DataFrame(rows, columns=["team", "date", "pf", "pa"]); t["w"] = (t.pf > t.pa).astype(int)
    t["k"] = t.groupby("team").cumcount() + 1
    return t


if __name__ == "__main__":
    res = {}
    TL = {s: team_log(C.hist_games(s)) for s in SEASONS}
    # 1. Pythagorean exponent (season totals)
    ts = pd.concat([t.groupby("team").agg(pf=("pf", "sum"), pa=("pa", "sum"), w=("w", "sum"), n=("w", "size")).assign(season=s) for s, t in TL.items()]).astype(float)
    grid = np.arange(10, 18.01, .1)
    sse = [float((((ts.pf ** e) / (ts.pf ** e + ts.pa ** e)) - ts.w / ts.n).pow(2).sum()) for e in grid]
    e_best = float(grid[int(np.argmin(sse))])
    rm = lambda e: float(np.sqrt(np.mean((ts.n * ((ts.pf ** e) / (ts.pf ** e + ts.pa ** e)) - ts.w) ** 2)))
    res["pythag"] = {"team_seasons": len(ts), "best_exponent": round(e_best, 1), "rmse_wins_exp14": round(rm(14), 2),
                     "rmse_wins_best": round(rm(e_best), 2), "rmse_wins_exp16.5": round(rm(16.5), 2)}
    # wins per point of margin (season level, per 82)
    mpg = (ts.pf - ts.pa) / ts.n; b = np.polyfit(mpg, ts.w / ts.n, 1)
    res["wins_per_point"] = {"slope_winpct_per_point": round(float(b[0]), 4), "intercept": round(float(b[1]), 3), "model_value": OLD.WINS_PER_POINT}
    # 2. does +/-xW persist? first half luck vs second half luck; and does xW beat W at predicting second-half win%
    rows = []
    for s, t in TL.items():
        for team, x in t.groupby("team"):
            h = len(x) // 2; a, b_ = x.iloc[:h], x.iloc[h:]
            xw = lambda d: len(d) * OLD.pythag_pct(d.pf.mean(), d.pa.mean())
            rows.append({"luck1": a.w.sum() - xw(a), "luck2": b_.w.sum() - xw(b_), "w1": a.w.mean(), "xw1": xw(a) / len(a), "w2": b_.w.mean()})
    L = pd.DataFrame(rows)
    res["luck_persistence"] = {"team_halves": len(L), "corr_luck1_luck2": round(float(np.corrcoef(L.luck1, L.luck2)[0, 1]), 3),
                               "rmse_second_half_pct_from_first_half_pct": round(float(np.sqrt(((L.w1 - L.w2) ** 2).mean())), 4),
                               "rmse_second_half_pct_from_first_half_pythag": round(float(np.sqrt(((L.xw1 - L.w2) ** 2).mean())), 4)}
    # 3. FPR shrink K: predict the rest-of-season margin per game from the first n games' margin per game
    rows = []
    for s, t in TL.items():
        for team, x in t.groupby("team"):
            for n in (5, 10, 15, 20, 30, 41):
                a, b_ = x.iloc[:n], x.iloc[n:]
                rows.append({"n": n, "d": (a.pf - a.pa).mean(), "fut": (b_.pf - b_.pa).mean()})
    F = pd.DataFrame(rows); out = {}
    for K in (0, 4, 8, 12, 16, 20, 30):
        out[K] = round(float(np.sqrt(((F.d * F.n / (F.n + K) - F.fut) ** 2).mean())), 3)
    res["fpr_K_rmse_future_margin"] = out
    res["fpr_K_best"] = min(out, key=out.get)
    # 4. model.py's fallback chance (FPR K 12, HCA 2.5, sd 12.5) is scored in ratings_compare.py; best sd on its own margins
    v = pd.read_csv(C.TMP / "ratings_walkforward.csv")
    grid = np.arange(8, 18.01, .25); ll = [C.logloss(C.phi(v.m_old / s), v.y) for s in grid]
    res["fallback_this_season"] = {"games": len(v), **C.score(v.p_old, v.y, v.m_old, v.margin), "best_sd": float(grid[int(np.argmin(ll))])}
    # 5. this season: xW table sanity (sum of xW vs sum of W) from the latest standings file
    st = pd.read_csv(C.NBA / "data/standings_2026-12-08.csv")
    t = [OLD.add_model_fields({"w": r.w, "l": r.l, "ppg": r.ppg, "opp_ppg": r.opp_ppg}) for r in st.itertuples()]
    res["standings_2026_12_08"] = {"sum_w": int(sum(x["w"] for x in t)), "sum_xw": round(sum(x["xw"] for x in t), 1),
                                   "max_abs_luck": round(max(abs(x["luck"]) for x in t), 2),
                                   "luck_notes_triggered": int(sum(abs(x["luck"]) >= 2.5 for x in t))}
    C.dump("model_check", res); print(json.dumps(res, indent=1))
