"""Season simulation with availability: rest-of-season wins from cut dates, walk-forward.

  python nba/review/inj_sim_check.py      -> /tmp/nba-inj/sim_check.json

From each cut (days 21, 42, 70 and 100 of each test season 2022-23 to 2025-26), every remaining game gets a home win
chance from data before the cut only, and each team's expected wins over the games it actually played after the cut
are compared with its real wins. Variants:
  current     the shared rating as it is (models.rating), scale 11.5: the season sim before this revision
  full_decay  rating by who played (k_r) plus each future game's expected availability: a player who has missed his
              team's last k games misses the next with chance q(k), q(k+1) after that, and so on (q from the
              development seasons, inj_games.Q_STREAK); everyone else plays
  full_hold   the same rating, with tonight's availability held for the rest of the season (no return)
  full_none   the same rating with everyone back at once (shows why the availability term is needed)
Expected wins are the sums of the per-game chances (the simulation's mean without the rating shocks).
"""
import json, math, pathlib, pickle, sys
import numpy as np, pandas as pd
from scipy.stats import norm

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import inj_data as D  # noqa: E402
import inj_games as IG  # noqa: E402
import players as PL  # noqa: E402
import common as C  # noqa: E402

TEST = [2023, 2024, 2025, 2026]
_env = __import__("os").environ.get
# Dec 12 retest (docs/whitepapers/review/nba-injuries.md, response section): INJ_SIM_W=0 INJ_SIM_KR=0.95 INJ_SIM_KT=0.7
# INJ_MINUTES=season INJ_SUFFIX=_v3r scores the revised model (Game Score value, roster by this season's minutes)
SIM_W = float(_env("INJ_SIM_W", "0.5"))
CUT_DAYS = (21, 42, 70, 100)


def cut_state(s, cut, G, box, vals, prior, chosen):
    """Ratings (raw and the availability response), home edge, pace, and per team a function j -> expected deficit at
    its j-th game after the cut (1-based) for the decay rule, plus the deficit tonight held flat."""
    days = sorted(d for d in vals if d <= cut); V, _ = vals[days[-1]]
    V = V[V.mpg.notna()].copy()
    if IG.ROSTER_RULE == "season":                    # the roster: a box-score row this season (inj_games.py)
        V = V[V.seen >= G.date.min()].copy()
    if IG.MINUTES_RULE == "season":                  # minutes this season (inj_games INJ_MINUTES)
        mnow = box[box.played & (box.date < cut)].groupby("player_id").MIN.sum()
        V = V[mnow.reindex(V.index).fillna(0.0).values > 0].copy()
    # the value: SIM_W x RAPM + (1 - SIM_W) x Game Score per 48, each filled with its bench level
    r_rep = float(V.v[(V.mpg < 12) & V.v.notna()].mean())
    vg = IG.GS_COEF * V.gs48
    g_rep = float(vg[(V.mpg < 12) & vg.notna()].mean())
    V["v"] = SIM_W * V.v.fillna(r_rep) + (1 - SIM_W) * vg.fillna(g_rep)
    v_rep = SIM_W * r_rep + (1 - SIM_W) * g_rep
    played = box[box.played].groupby(["game_id", "team"]).player_id.agg(set).to_dict()
    has_box = set(box.game_id)
    past_g = G[G.date < cut]
    Dp, avail = {}, {}
    for T in sorted(set(G.home) | set(G.away)):
        lst = past_g[(past_g.home == T) | (past_g.away == T)].sort_values("date").game_id.tolist()
        R = V[(V.team == T) & (V.mpg > 0)]
        if lst:
            U = sorted(set(R.index) | (set().union(*[played.get((g, T), set()) for g in lst]) & set(V.index)))
            VU = V.loc[U]; inR = np.isin(U, R.index)
            av = np.array([[p in played.get((g, T), set()) for p in U] for g in lst])
            al = PL.allocate(VU.mpg.values, av)
            vv = np.r_[np.nan_to_num(VU.v.values, nan=v_rep), v_rep]
            fullR = PL.allocate(VU.mpg.values[inR], np.ones(inR.sum(), bool))[0]
            base = fullR @ np.r_[vv[:-1][inR], v_rep] / 48
            for g, x in zip(lst, al @ vv / 48 - base):
                Dp[(g, T)] = float(x) if g in has_box else 0.0
        streak = {}
        for p in R.index:
            k = 0
            for g in reversed(lst):
                if p in played.get((g, T), set()):
                    break
                k += 1
            streak[p] = k
        m = R.mpg.values; vv = np.r_[np.nan_to_num(R.v.values, nan=v_rep), v_rep]
        full = PL.allocate(m, np.ones(len(m), bool))[0] @ vv / 48
        # chance each player is still out at the j-th game ahead: prod_{i<j} q(k + i)
        rows = []
        for j in range(1, 83):
            a = []
            for p in R.index:
                k = streak[p]
                if k == 0 or not lst:
                    a.append(1.0); continue
                pr = 1.0
                for i in range(j):
                    pr *= IG.q_streak(k + i)
                a.append(1.0 - pr)
            rows.append(a)
        dec = PL.allocate(m, np.array(rows)) @ vv / 48 - full if len(m) else np.zeros(82)
        hold = dec[0] if len(m) else 0.0
        avail[T] = (dec, hold)
    Gp = past_g.copy()
    zh = np.array([Dp.get((g, h), 0.0) for g, h in zip(Gp.game_id, Gp.home)])
    za = np.array([Dp.get((g, a), 0.0) for g, a in zip(Gp.game_id, Gp.away)])
    Gp["zr"] = (zh - za) * 100 / Gp.poss.values
    parts = IG.ridge_parts(Gp, cut, prior, ["zr"], sorted(set(G.home) | set(G.away)))
    return parts, avail


def main():
    E = json.loads((D.CACHE / "eval.json").read_text())["chosen"]
    kr, kt, sd, cap = E["k_r"], E["k_t"], E["sigma"], E["cap"]
    kr, kt = float(_env("INJ_SIM_KR", kr)), float(_env("INJ_SIM_KT", kt))
    rows = []
    for s in TEST:
        G = C.hist_games(s).copy(); G["b2b_h"], G["b2b_a"] = C.b2b_flags(G)
        d = D.load(s); box = d["box"]
        vals = pickle.loads((D.CACHE / f"values_{s}.pkl").read_bytes())
        prior = IG.priors_for(s)
        d0 = pd.Timestamp(G.date.min())
        for day in CUT_DAYS:
            cut = (d0 + pd.Timedelta(days=day)).date().isoformat()
            parts, avail = cut_state(s, cut, G, box, vals, prior, E)
            r, hca, pace = parts["y"]; rz, hz, _ = parts["zr"]
            after = G[G.date >= cut].sort_values(["date", "game_id"])
            cnt = {}
            for x in after.itertuples():
                jh = cnt[x.home] = cnt.get(x.home, 0) + 1; ja = cnt[x.away] = cnt.get(x.away, 0) + 1
                b2b = 2.5 * (float(x.b2b_a) - float(x.b2b_h))
                m_raw = (r[x.home] - r[x.away] + 0.5 * hca + 1.25) * pace / 100 + b2b
                m_z = (rz[x.home] - rz[x.away] + 0.5 * hz) * pace / 100
                dh, da = avail[x.home], avail[x.away]
                dec = np.clip(dh[0][min(jh, 82) - 1] - da[0][min(ja, 82) - 1], -cap, cap)
                hold = np.clip(dh[1] - da[1], -cap, cap)
                rows.append({"season": s, "cut_day": day, "home": x.home, "away": x.away, "y": int(x.home_score > x.away_score),
                             "current": m_raw, "full_decay": m_raw - kr * m_z + kt * dec, "full_hold": m_raw - kr * m_z + kt * hold,
                             "full_none": m_raw - kr * m_z})
        print(s, flush=True)
    R = pd.DataFrame(rows)
    sds = {"current": 11.5, "full_decay": sd, "full_hold": sd, "full_none": sd}
    out = {"games": int(len(R))}
    team_rows = []
    for (s, day), X in R.groupby(["season", "cut_day"]):
        for T in sorted(set(X.home) | set(X.away)):
            hm, aw = X[X.home == T], X[X.away == T]
            rec = {"season": s, "cut_day": day, "team": T, "actual": int(hm.y.sum() + (1 - aw.y).sum())}
            for k in sds:
                rec[k] = float(norm.cdf(hm[k] / sds[k]).sum() + (1 - norm.cdf(aw[k] / sds[k])).sum())
            team_rows.append(rec)
    TR = pd.DataFrame(team_rows)
    for k in sds:
        p = norm.cdf(R[k] / sds[k])
        out[k] = {"wins_mae": round(float((TR[k] - TR.actual).abs().mean()), 3),
                  "game_logloss": round(float(IG_ll(p, R.y.values).mean()), 5),
                  "game_brier": round(float(((p - R.y) ** 2).mean()), 5),
                  "wins_mae_by_cut_day": {int(dd): round(float((TR[TR.cut_day == dd][k] - TR[TR.cut_day == dd].actual).abs().mean()), 3) for dd in CUT_DAYS}}
    ae = lambda k: (TR[k] - TR.actual).abs().values
    lg = lambda k: IG_ll(norm.cdf(R[k] / sds[k]), R.y.values)
    for k in ("full_decay", "full_hold", "full_none"):
        out[f"{k}_minus_current_wins_mae"] = C.boot_diff(ae(k), ae("current"))
        out[f"{k}_minus_current_game_logloss"] = C.boot_diff(lg(k), lg("current"))
    out["full_decay_minus_full_hold_wins_mae"] = C.boot_diff(ae("full_decay"), ae("full_hold"))
    # blocks: season-cut means, since teams in one season-cut move together
    TR["d"] = ae("full_decay") - ae("current")
    out["season_cut_means_full_decay_minus_current"] = [round(float(x), 3) for x in TR.groupby(["season", "cut_day"]).d.mean()]
    (D.CACHE / f"sim_check{IG.SUFFIX}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))


def IG_ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


if __name__ == "__main__":
    main()
