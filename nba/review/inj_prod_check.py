"""Production checks for the Dec 12 2026 retest of NBA model 14 v3 (docs/whitepapers/review/nba-injuries.md).

  python nba/review/inj_prod_check.py            -> printed, /tmp/nba-inj/prod_check.json

1. Production equals the backtest: predict.pregame's margin on every 2026-27 date without a saved report against the
   review table's formula (m_raw - K_R x m_zg + K_T x clip(gap, 12), streak chances only; /tmp/nba-inj/games_2027_v2s.pkl).
2. Returning players (F5): on the Dec 8 and Dec 10 finals, the posted availability term with Out after 5+ missed games
   at 0.86 against 1.0, each against the hindsight term (who played), and the log loss of the two on those games.
3. Swings this season (item 3) in the production path, every final and the Dec 12 slate: tonight's term, the
   full-strength refit and both, at the 1st and 99th percentile; the largest gap between two teams before K_T.
4. Team-nights rated stronger than full strength (F7), Game Score value against the blend reviewed.
"""
import csv, json, pathlib, pickle, sys
import numpy as np, pandas as pd
from scipy.stats import norm

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import models as M  # noqa: E402
import predict as P  # noqa: E402
import availability as AV  # noqa: E402
import players as PL  # noqa: E402

out = {}
G = M.GAMES.sort_values(["date_et", "game_id"])
saved = {f.stem.split("_")[1] for f in (HERE.parent / "data").glob("injuries_*.json")}

# 1. identity with the backtest
T = pickle.loads(pathlib.Path("/tmp/nba-inj/games_2027_v2s.pkl").read_bytes())
T = T.set_index("game_id")
worst, n = 0.0, 0
for x in G.itertuples():
    if x.date_et in saved:
        continue
    gid = str(x.game_id)
    if gid not in T.index:
        continue
    r = T.loc[gid]
    bt = r.m_raw - AV.K_R * r.m_zg + AV.K_T * float(np.clip(r.dt_gs_proxyq, -AV.CAP, AV.CAP))
    pm = P.pregame(x.home, x.away, x.date_et)["margin"]
    worst = max(worst, abs(pm - bt)); n += 1
out["production_vs_backtest"] = {"games": n, "max_abs_margin_diff": float(f"{worst:.2e}")}
print(out["production_vs_backtest"], flush=True)

# 2. returning players on the real reports
played = AV._played()
rows = []
for d in sorted(saved):
    today = G[G.date_et == d]
    if today.empty or (str(today.game_id.iloc[0]), today.home.iloc[0]) not in played:
        continue
    inj = P.fetch_injuries(d, fetch=False)
    V, rep = AV.prepared(d)
    for x in today.itertuples():
        gid = str(x.game_id); terms = {}
        for lab, qlong in (("q086", AV.Q_OUT_LONG), ("q100", 1.0)):
            keep = AV.Q_OUT_LONG; AV.Q_OUT_LONG = qlong
            terms[lab] = AV.margin_effect(AV.tonight(x.home, d, inj)[0], AV.tonight(x.away, d, inj)[0])
            AV.Q_OUT_LONG = keep
        hs = []
        for t in (x.home, x.away):                         # hindsight: who played
            R = AV.roster(V, t, d); U = sorted(set(R.index) | (played.get((gid, t), set()) & set(V.index)))
            VU = V.loc[U]; av = np.array([[p in played.get((gid, t), set()) for p in U]], float); inR = np.isin(U, R.index)
            vv = np.r_[VU.val.values, rep]
            full = PL.allocate(VU.mpg.values[inR], np.ones(inR.sum()))[0] @ np.r_[vv[:-1][inR], rep] / 48.0
            hs.append(float(PL.allocate(VU.mpg.values, av)[0] @ vv / 48.0 - full))
        hind = AV.margin_effect(hs[0], hs[1])
        base = P.pregame(x.home, x.away, d)["margin"] - terms["q086"]
        y = int(x.home_score > x.away_score)
        rows.append(dict(date=d, game=f"{x.away} at {x.home}", q086=terms["q086"], q100=terms["q100"], hindsight=hind,
                         ll086=float(-np.log(norm.cdf((base + terms["q086"]) / M.SIGMA) if y else 1 - norm.cdf((base + terms["q086"]) / M.SIGMA))),
                         ll100=float(-np.log(norm.cdf((base + terms["q100"]) / M.SIGMA) if y else 1 - norm.cdf((base + terms["q100"]) / M.SIGMA)))))
Rr = pd.DataFrame(rows)
out["returning_players"] = {
    "games": len(Rr), "max_term_change_pts": round(float((Rr.q086 - Rr.q100).abs().max()), 2),
    "rms_vs_hindsight_q086": round(float(np.sqrt(((Rr.q086 - Rr.hindsight) ** 2).mean())), 2),
    "rms_vs_hindsight_q100": round(float(np.sqrt(((Rr.q100 - Rr.hindsight) ** 2).mean())), 2),
    "logloss_q086": round(float(Rr.ll086.mean()), 4), "logloss_q100": round(float(Rr.ll100.mean()), 4),
    "largest": Rr.assign(ch=(Rr.q086 - Rr.q100).abs()).sort_values("ch", ascending=False).head(4)[
        ["date", "game", "q100", "q086", "hindsight"]].round(2).values.tolist()}
print(out["returning_players"], flush=True)

# 3. swings in the production path (and 4. team-nights above full strength)
dates = sorted(G.date_et.unique()) + ["2026-12-12"]
ton, refit, both, gaps, team_gaps = [], [], [], [], []
from teams import ESPN_ABBR
to_espn = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}
for d in dates:
    inj = P.fetch_injuries(d, fetch=False)
    M._RATING.clear(); AV._PAST.clear()
    r_on = M.rating(d); M.AVAILABILITY = False; r_off = M.rating(d); M.AVAILABILITY = True
    if d == "2026-12-12":
        today = [(to_espn.get(g["home"], g["home"]), to_espn.get(g["away"], g["away"]))
                 for g in csv.DictReader(open(HERE.parent / "data" / "slate_2026-12-12.csv"))]
    else:
        today = [(x.home, x.away) for x in G[G.date_et == d].itertuples()]
    for h, a in today:
        b2b = dict(b2b_home=M.back_to_back(h, d), b2b_away=M.back_to_back(a, d))
        m_on = M.pregame_wp(h, a, r_on, **b2b)[1]; m_off = M.pregame_wp(h, a, r_off, **b2b)[1]
        gh, ga = AV.tonight(h, d, inj)[0], AV.tonight(a, d, inj)[0]
        t = AV.margin_effect(gh, ga)
        ton.append(t); refit.append(m_on - m_off); both.append(m_on - m_off + t); gaps.append(gh - ga); team_gaps += [gh, ga]
sw = {}
for nm, xx in (("tonight", ton), ("refit", refit), ("both", both)):
    lo, hi = np.percentile(xx, [1, 99])
    sw[nm] = {"p1": round(float(lo), 2), "p99": round(float(hi), 2), "p1_win_pts": round(100 * (norm.cdf(lo / M.SIGMA) - .5), 1),
              "p99_win_pts": round(100 * (norm.cdf(hi / M.SIGMA) - .5), 1)}
sw["games"] = len(ton); sw["max_team_pair_gap_before_KT"] = round(float(np.abs(gaps).max()), 2)
sw["share_tonight_term_over_2.91"] = round(float(np.mean(np.abs(ton) > 2.91)), 3)
tg = np.array(team_gaps)
sw["team_nights_above_full_strength"] = [int((tg > 0).sum()), int((tg > 0.5).sum()), len(tg), round(float(tg.max()), 2)]
out["swings_production"] = sw
print(sw)
pathlib.Path("/tmp/nba-inj/prod_check.json").write_text(json.dumps(out, indent=1, default=str))
