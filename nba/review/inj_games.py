"""Game-level walk-forward table for the injury and availability review: for every game of every season, the pieces of
the current merged model and of the revision, each built from games before that date only.

  python nba/review/inj_games.py 2018 2019 ...     -> /tmp/nba-inj/games_<s>.pkl  (one DataFrame per season)

Columns (points of home margin unless noted):
  m_raw        current shared rating: models.rating's ridge (fading prior, real margin, home edge half fixed), pace,
               back-to-backs. Same parametric copy the Dec 9 review checked against production (common.ridge).
  m_zr, m_zg   the rating's response to the availability adjustment, per unit of k_r: the margin the ridge would add if
               every past game's per-100 margin were corrected by (home minus away missing value) x 100 / possessions,
               with players valued by RAPM (zr) or by Game Score per 48 in the same minutes framework (zg). The
               revised rating's margin is m_raw - k_r x m_z.
  dt_<val>_<scn>  tonight's availability: home minus away (strength with tonight's availability minus full strength),
               for values rapm or gs and availability scenarios:
                 oracle  who actually played (known only after the game: an upper bound)
                 proxy   pregame knowable: every rostered player who missed the team's previous game is out, nobody
                         else (no new injuries, no returns), the production-like test
  cur_<scn>    the current production injury cost (away minus home): 0.22 x (Game Score - 5) x min(1, mpg / 32) per
               player with 5+ games this season, 0.5-point floor, 6-point cap per team, same scenarios
  y, margin, spread (ESPN's line, expected home margin), season, date, b2b
Also /tmp/nba-inj/streaks_<s>.pkl: (streak of missed team games, missed tonight, mpg, value) for the return model.
"""
import math, pathlib, pickle, sys, zlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import inj_data as D  # noqa: E402
import players as PL  # noqa: E402
import common as C  # noqa: E402
from hist_ratings import season_end_rating  # noqa: E402

GS_COEF = 0.393        # Game Score per 48 -> points per 48 on the floor (development seasons, inj_rapm.py beta)
INJ_K, INJ_REPL, INJ_CAP, INJ_MIN = 0.22, 5.0, 6.0, 0.5
ROSTER_DAYS = 400
# Roster (Dec 12 2026, second pass): a player counts for his latest team only once he has a box-score row (played or
# DNP) this season. With INJ_ROSTER=400 the first pass's rule (any box row within 400 days) is used: it kept players
# who had left the league or the team in the summer as permanent absences (see nba-injuries.md, finding R1).
ROSTER_RULE = __import__("os").environ.get("INJ_ROSTER", "season")
# chance a player who has missed his team's last k games misses the next one (development seasons 2017-18 to 2021-22,
# rostered players with 8+ typical minutes; nba/review/inj_streaks.py prints the table): k = 1, 2, 3, 4-5, 6-10, 11-20, 21+
Q_STREAK = ((1, 0.54), (2, 0.69), (3, 0.76), (5, 0.83), (10, 0.89), (20, 0.946), (10 ** 6, 0.966))
if ROSTER_RULE == "400":
    Q_STREAK = ((1, 0.56), (2, 0.71), (3, 0.79), (5, 0.855), (10, 0.92), (20, 0.966), (10 ** 6, 0.99))


# Morning report simulation (scenario reportsim): ESPN's report as saved by the card on Dec 8 and Dec 10 2026 against who
# then played (363 rostered players with 10+ typical minutes who had played this season, 30 team-games;
# nba/review/inj_report_check.py). Listing chances (Out, Day-To-Day, not listed) given (missed last game, sat tonight):
REPORT_SIM = {(True, True): (35, 5, 18), (True, False): (4, 3, 8), (False, True): (4, 2, 20), (False, False): (0, 6, 258)}
REPORT_SIM_NEVER = 0.17     # players on the roster who have not played this season: share listed Out (11 of 64)
Q_OUT, Q_DTD = 1.0, 0.45    # production: chance a listed player sits (Out counts in full; Day-To-Day fitted 7 of 16)
ROT = float(__import__("os").environ.get("INJ_ROT", PL.ROT_SHARE))
SUFFIX = __import__("os").environ.get("INJ_SUFFIX", "")

# Dec 12 response to the Model Reviewer (docs/whitepapers/review/nba-injuries.md, "Response to the reviewer"):
_env = __import__("os").environ.get
# INJ_LISTING v2: the simulated report draws a listing given (streak bucket 0 / 1-4 / 5+, sat tonight), so that "Out
# but played" falls on returning players as it did on Dec 8 and Dec 10 (all four 10+ minute cases had missed 5+ games).
# Counts from inj_report_check.py (363 player-games, 10+ typical minutes), each cell plus 0.5.
LISTING = _env("INJ_LISTING", "v1")
REPORT_SIM_V2 = {(0, False): (0, 6, 258), (0, True): (4, 2, 20), (1, False): (0, 3, 6), (1, True): (7, 4, 8),
                 (5, False): (4, 0, 2), (5, True): (28, 1, 10)}
N_DRAWS = int(_env("INJ_DRAWS", "2"))
# Out for a player who has missed his team's last 5+ games: 31 of 36 sat on Dec 8 and Dec 10 (all rostered players);
# every Out listing of a player with a shorter streak sat (14 of 14). Scored as the "rsq" scenarios next to "rs".
Q_OUT_LONG, LONG_K = 0.86, 5
# INJ_DATED 1 (Model Reviewer C2, Dec 12 2026): production counts an Out player with a return date still ahead in his
# report comment (or season-ending news) as 1, and Q_OUT_LONG only for open-ended Out after 5+ missed games. The
# simulated report has no comments, so each simulated Out listing with a 5+ streak draws whether it is dated, from the
# Dec 8 and Dec 10 reports (10+ typical minutes, Out with 5+ missed: sat 8 dated of 28, played 0 of 4; each cell plus
# 0.5), from a separate random stream so the listings themselves are the same draws as without it.
DATED = _env("INJ_DATED", "0") == "1"
REPORT_DATED = {True: (8, 20), False: (0, 4)}       # sat tonight -> (dated, open-ended)
# INJ_MINUTES season: the roster needs minutes this season (a player whose only rows are DNPs is not counted; F7)
MINUTES_RULE = _env("INJ_MINUTES", "carry")
# INJ_DROP N > 0: a player who has missed his team's last N games is off the roster (rated as gone) until he plays again
DROP_N = int(_env("INJ_DROP", "0"))


def kbucket(k):
    return 0 if k <= 0 else (1 if k < LONG_K else 5)


def q_streak(k):
    for hi, q in Q_STREAK:
        if k <= hi:
            return q if k > 0 else 0.0
    return Q_STREAK[-1][1]


def ridge_parts(g, asof, prior, z_cols, teams):
    """Production rating (common.ridge with the fading prior) plus, for each extra target in z_cols, the same ridge's
    response to it with a zero prior. Returns {name: (ratings, hca, pace)} with 'y' for the real margin."""
    x = g[g.date < asof]
    ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    X = np.zeros((len(x), n + 1))
    X[np.arange(len(x)), x.home.map(ix).values.astype(int)] = 1; X[np.arange(len(x)), x.away.map(ix).values.astype(int)] = -1; X[:, n] = 1
    age = (pd.to_datetime(asof) - pd.to_datetime(x.date)).dt.days.values
    w = 0.5 ** (age / 40.0)
    fade = max(0.0, 1 - 2 * len(x) / n / 25.0)
    pr = np.r_[[fade * prior.get(k, 0.0) for k in teams], 0.0]; pr[:n] -= pr[:n].mean()
    Pm = np.eye(n + 1) * (6.0 * fade + 8.0 * (1 - fade)); Pm[n, n] = 0.1
    M = X.T @ (X * w[:, None]) + Pm
    pace = float(x.poss.mean()) if len(x) else C.M.PACE_LAST_SEASON
    out = {}
    b = np.linalg.solve(M, X.T @ (w * x.net.values) + Pm @ pr)
    r = pd.Series(b[:n], index=teams); r -= r.mean(); out["y"] = (r, float(b[n]), pace)
    for k in z_cols:
        b = np.linalg.solve(M, X.T @ (w * np.nan_to_num(x[k].values)))
        r = pd.Series(b[:n], index=teams); r -= r.mean(); out[k] = (r, float(b[n]), pace)
    return out


def priors_for(s):
    if s == 2027:
        return C.prior_2025_26()
    return {k: 0.5 * x for k, x in season_end_rating(s - 1).items()}


def strength(R, avail, v, v_rep):
    """Points per game of each availability row against full strength: (rows,) deficits (negative = weaker)."""
    m = R.mpg.values
    full = PL.allocate(m, np.ones(len(m), bool))
    vv = np.r_[np.nan_to_num(v, nan=v_rep), v_rep]
    rows = PL.allocate(m, avail)
    return (rows @ vv - full[0] @ vv) / 48.0


def season_table(s):
    G = C.hist_games(s).copy()
    G["b2b_h"], G["b2b_a"] = C.b2b_flags(G)
    d = D.load(s); box = d["box"]
    spread = dict(zip(d["games"].game_id, d["games"].spread))
    G["spread"] = G.game_id.map(spread)
    vals = pickle.loads((D.CACHE / f"values_{s}.pkl").read_bytes())
    prior = priors_for(s)
    played = box[box.played].groupby(["game_id", "team"]).player_id.agg(set).to_dict()
    has_box = set(box.game_id)
    tgames = {}
    for r in G.sort_values(["date", "game_id"]).itertuples():
        tgames.setdefault(r.home, []).append((r.date, r.game_id)); tgames.setdefault(r.away, []).append((r.date, r.game_id))
    bp = box[box.played].copy(); bp["gs"] = (bp.PTS + .4 * bp.FGM - .7 * bp.FGA - .4 * (bp.FTA - bp.FTM) + .7 * bp.OREB
                                            + .3 * bp.DREB + bp.STL + .7 * bp.AST + .7 * bp.BLK - .4 * bp.PF - bp.TO)
    rows, streak_rows = [], []
    Dpast = {}                                                 # (gid, team) -> (rapm deficit, gs deficit), refreshed daily
    first_day = G.date.min()
    for day in sorted(G.date.unique()):
        today = G[G.date == day]
        if day not in vals:
            continue
        V, _ = vals[day]
        V = V[V.mpg.notna()]
        if ROSTER_RULE == "season":
            V = V[V.seen >= first_day]
        mnow = bp[bp.date < day].groupby("player_id").MIN.sum()       # minutes this season (min_season adds carry)
        V = V.assign(min_now=mnow.reindex(V.index).fillna(0.0).values)
        if MINUTES_RULE == "season":
            V = V[V.min_now > 0]
        v_rep = float(V.v[(V.mpg < 12) & V.v.notna()].mean()) if len(V) else 0.0
        V_gs = GS_COEF * V.gs48
        g_rep = float(V_gs[(V.mpg < 12) & V_gs.notna()].mean()) if V_gs.notna().any() else 0.0
        V = V.assign(vg=V_gs)
        # current production values: this season's games before the date
        pb = bp[bp.date < day]
        cur = pb.groupby("player_id").agg(gs=("gs", "mean"), mpg=("MIN", "mean"), gp=("gs", "size"), team=("team", "last"))
        cur = cur[cur.gp >= 5]
        cur["cost"] = INJ_K * np.maximum(0, cur.gs - INJ_REPL) * np.minimum(1, cur.mpg / 32)
        Dpast = {}
        tonight = {}
        for T, lst in tgames.items():
            past = [gid for dd, gid in lst if dd < day]
            R = V[(V.team == T) & (V.mpg > 0)]
            if DROP_N and past:                        # long absences with no return yet: off the roster
                keep = []
                for p in R.index:
                    k = 0
                    for pg in reversed(past):
                        if p in played.get((pg, T), set()) or k >= DROP_N:
                            break
                        k += 1
                    keep.append(k < DROP_N)
                R = R[np.array(keep, bool)]
            plays_today = [gid for dd, gid in lst if dd == day]
            # past games: deficits with the values of the day
            if past:
                U = sorted(set(R.index) | (set().union(*[played.get((gid, T), set()) for gid in past]) & set(V.index)))
                VU = V.loc[U]
                av = np.array([[p in played.get((gid, T), set()) for p in U] for gid in past])
                ok = np.array([gid in has_box for gid in past])
                full_m = VU.mpg.values
                inR = np.isin(U, R.index)
                fullR = PL.allocate(full_m[inR], np.ones(inR.sum(), bool), rot_share=ROT)[0] if inR.any() else None
                alloc = PL.allocate(full_m, av, rot_share=ROT)
                for kind, col, rep in (("r", "v", v_rep), ("g", "vg", g_rep)):
                    vv = np.r_[np.nan_to_num(VU[col].values, nan=rep), rep]
                    dd_ = alloc @ vv / 48.0 - fullR @ np.r_[vv[:-1][inR], rep] / 48.0 if fullR is not None \
                        else np.zeros(len(past))
                    for gid, x, o in zip(past, dd_, ok):
                        Dpast.setdefault((gid, T), {})[kind] = float(x) if o else 0.0
            if not plays_today:
                continue
            gid = plays_today[0]
            # streaks: consecutive most recent team games each rostered player did not play
            streak = {}
            for p in R.index:
                k = 0
                for pg in reversed(past):
                    if p in played.get((pg, T), set()):
                        break
                    k += 1
                streak[p] = k
            out = {}
            pl_now = played.get((gid, T), set())
            # simulated morning reports (N_DRAWS independent draws; draws 1 and 2 are the original reportsim1, 2)
            listing, dated = {}, {}
            for sd_ in range(1, N_DRAWS + 1):
                rng = np.random.default_rng(zlib.crc32(f"{s}|{day}|{T}|{sd_}".encode()))
                for p in R.index:
                    sat = (p not in pl_now) if gid in has_box else False
                    if not past:
                        listing[(sd_, p)] = "none"; continue
                    if (R.min_now if LISTING == "v2" else R.min_season).get(p, 0) <= 0:
                        listing[(sd_, p)] = "Out" if rng.random() < REPORT_SIM_NEVER else "none"; continue
                    if LISTING == "v2":
                        w = np.array(REPORT_SIM_V2[(kbucket(streak[p]), sat)], float) + 0.5
                    else:
                        w = np.array(REPORT_SIM[(streak[p] > 0, sat)], float)
                    listing[(sd_, p)] = ("Out", "DTD", "none")[rng.choice(3, p=w / w.sum())]
                if DATED:
                    rng_d = np.random.default_rng(zlib.crc32(f"{s}|{day}|{T}|{sd_}|dated".encode()))
                    for p in R.index:
                        if listing[(sd_, p)] == "Out" and streak[p] >= LONG_K:
                            sat = (p not in pl_now) if gid in has_box else False
                            c = np.array(REPORT_DATED[sat], float) + 0.5
                            dated[(sd_, p)] = rng_d.random() < c[0] / c.sum()

            def q_prod(p, sd_, long_out=False):
                st_ = listing[(sd_, p)]
                if st_ == "Out":
                    return Q_OUT_LONG if (long_out and streak[p] >= LONG_K and not dated.get((sd_, p))) else Q_OUT
                if st_ == "DTD":
                    return max(Q_DTD, q_streak(streak[p]) if past else 0.0)
                return q_streak(streak[p]) if past else 0.0
            scns = ["oracle", "proxy", "proxyq"] + [f"rs{j}" for j in range(1, N_DRAWS + 1)] + \
                   [f"rsq{j}" for j in range(1, N_DRAWS + 1)]
            for scn in scns:
                if scn == "oracle":
                    U = sorted(set(R.index) | (pl_now & set(V.index)))
                    VU = V.loc[U]; av = np.array([[p in pl_now for p in U]])
                    if gid not in has_box:
                        av = np.ones((1, len(U)), bool)
                    inR = np.isin(U, R.index)
                elif scn == "proxy":
                    U = list(R.index); VU = R.assign(vg=V.vg.reindex(R.index)); av = np.array([[streak[p] == 0 or not past for p in U]])
                    inR = np.ones(len(U), bool)
                elif scn == "proxyq":
                    U = list(R.index); VU = R.assign(vg=V.vg.reindex(R.index))
                    av = np.array([[1.0 - (q_streak(streak[p]) if past else 0.0) for p in U]])
                    inR = np.ones(len(U), bool)
                else:
                    sd_ = int(scn.lstrip("rsq")); lo = scn.startswith("rsq")
                    U = list(R.index); VU = R.assign(vg=V.vg.reindex(R.index))
                    av = np.array([[1.0 - q_prod(p, sd_, lo) for p in U]])
                    inR = np.ones(len(U), bool)
                alloc = PL.allocate(VU.mpg.values, av, rot_share=ROT)
                fullR = PL.allocate(VU.mpg.values[inR], np.ones(inR.sum(), bool), rot_share=ROT)[0] if inR.any() else None
                for kind, col, rep in (("rapm", "v", v_rep), ("gs", "vg", g_rep)):
                    vv = np.r_[np.nan_to_num(VU[col].values, nan=rep), rep]
                    # no rostered player yet (a team's first game under the season roster): nothing to compare with
                    out[f"{kind}_{scn}"] = float(alloc[0] @ vv / 48.0 - fullR @ np.r_[vv[:-1][inR], rep] / 48.0) \
                        if fullR is not None else 0.0
                if scn.startswith("rsq"):
                    continue                                   # the current model has no Out-chance variant
                # current production cost: report = who sat (oracle) or who missed the last game (proxy)
                cc = cur[cur.team == T]
                if scn == "oracle":
                    gone = cc[~cc.index.isin(pl_now)] if gid in has_box else cc.iloc[0:0]
                    pts = gone.cost
                elif scn == "proxy":
                    gone = cc.loc[np.array([bool(past) and streak.get(p, len(past)) > 0 for p in cc.index], bool)]
                    pts = gone.cost
                elif scn == "proxyq":                          # status share = the streak chance (same input)
                    sh = np.array([q_streak(streak.get(p, len(past))) if past else 0.0 for p in cc.index])
                    pts = cc.cost * sh
                else:                                          # production rule on the simulated report: Out 1, DTD 0.5
                    sd_ = int(scn[2:])
                    sh = np.array([{"Out": 1.0, "DTD": 0.5}.get(listing.get((sd_, p), "none"), 0.0) for p in cc.index])
                    pts = cc.cost * sh
                pts = pts[pts >= INJ_MIN]
                out[f"cur_{scn}"] = float(min(INJ_CAP, pts.sum()))
            tonight[T] = out
            if gid in has_box and past:
                for p in R.index:
                    if streak[p] > 0:
                        streak_rows.append((s, day, T, p, streak[p], p not in pl_now, float(R.mpg[p]), float(np.nan_to_num(R.v[p], nan=v_rep) - v_rep)))
        # ratings with the adjustment targets
        Gp = G[G.date < day].copy()
        zz = {}
        for kind in ("r", "g"):
            zz[(kind, "h")] = np.array([Dpast.get((gid, h), {}).get(kind, 0.0) for gid, h in zip(Gp.game_id, Gp.home)])
            zz[(kind, "a")] = np.array([Dpast.get((gid, a), {}).get(kind, 0.0) for gid, a in zip(Gp.game_id, Gp.away)])
            Gp["z" + kind] = (zz[(kind, "h")] - zz[(kind, "a")]) * 100 / Gp.poss.values
            # floored: a past game's lineup never counts as stronger than full strength (F7)
            Gp["z" + kind + "F"] = (np.minimum(zz[(kind, "h")], 0) - np.minimum(zz[(kind, "a")], 0)) * 100 / Gp.poss.values
        zbh = 0.5 * zz[("r", "h")] + 0.5 * zz[("g", "h")]; zba = 0.5 * zz[("r", "a")] + 0.5 * zz[("g", "a")]
        Gp["zbF"] = (np.minimum(zbh, 0) - np.minimum(zba, 0)) * 100 / Gp.poss.values
        if not len(Gp):
            Gp = Gp.assign(zr=np.zeros(0), zg=np.zeros(0), zrF=np.zeros(0), zgF=np.zeros(0), zbF=np.zeros(0))
        parts = ridge_parts(Gp, day, prior, ["zr", "zg", "zrF", "zgF", "zbF"], sorted(set(G.home) | set(G.away)))
        r, hca, pace = parts["y"]
        if not len(Gp):
            pace = C.M.PACE_LAST_SEASON
        b2b = 2.5 * (today.b2b_a.values.astype(float) - today.b2b_h.values.astype(float))
        m_raw = (r.reindex(today.home).values - r.reindex(today.away).values + 0.5 * hca + 0.5 * 2.5) * pace / 100 + b2b
        res = {"game_id": today.game_id.values, "date": day, "season": s, "home": today.home.values,
               "away": today.away.values, "y": (today.home_score > today.away_score).astype(int).values,
               "margin": (today.home_score - today.away_score).values, "spread": today.spread.values,
               "m_raw": m_raw, "b2b": b2b, "pace": pace}
        for kind in ("r", "g", "rF", "gF", "bF"):
            rz, hz, _ = parts["z" + kind]
            res["m_z" + kind] = (rz.reindex(today.home).values - rz.reindex(today.away).values + 0.5 * hz) * pace / 100
        scns = ["oracle", "proxy", "proxyq"] + [f"rs{j}" for j in range(1, N_DRAWS + 1)] + [f"rsq{j}" for j in range(1, N_DRAWS + 1)]
        alias = {"rs1": "reportsim1", "rs2": "reportsim2"}
        for kind in ("rapm", "gs"):
            for scn in scns:
                key = f"{kind}_{scn}"
                res["gh_" + key] = np.array([tonight.get(h, {}).get(key, 0.0) for h in today.home])
                res["ga_" + key] = np.array([tonight.get(a, {}).get(key, 0.0) for a in today.away])
                res["dt_" + f"{kind}_{alias.get(scn, scn)}"] = res["gh_" + key] - res["ga_" + key]
        for scn in scns:
            if scn.startswith("rsq"):
                continue
            res["cur_" + alias.get(scn, scn)] = np.array([tonight.get(a, {}).get("cur_" + scn, 0.0) - tonight.get(h, {}).get("cur_" + scn, 0.0)
                                                          for h, a in zip(today.home, today.away)])
        rows.append(pd.DataFrame(res))
    out = pd.concat(rows, ignore_index=True)
    (D.CACHE / f"games_{s}{SUFFIX}.pkl").write_bytes(pickle.dumps(out))
    (D.CACHE / f"streaks_{s}{SUFFIX}.pkl").write_bytes(pickle.dumps(pd.DataFrame(
        streak_rows, columns=["season", "date", "team", "player_id", "streak", "missed", "mpg", "v_above_bench"])))
    return out


if __name__ == "__main__":
    for s in [int(x) for x in sys.argv[1:]]:
        t = season_table(s)
        print(s, len(t), "games", flush=True)
