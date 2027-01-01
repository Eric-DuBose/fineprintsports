"""Pregame win chance v3 (shipped 2026-12-11: the tonight card and the previews call slate()). Same idea as pregame.py v2, more inputs.
Results and the open decision: docs/whitepapers/review/nhl-pregame-v3.md; every number from nhl/review/pregame_v3_review.py.

Preview use (once a model is chosen):
    B = build(); F = features_v3(B, starters={(gid, home_id): goalie_id, (gid, away_id): goalie_id})
    model, n = fit(F, FEATS_ERIC); p_home = win_prob(model, F, gid)
build() reads data/games_*.csv (upcoming games included), data/lineups_*.csv.gz and the production xG model.

Every input for a game is computed from games that started on an EARLIER DATE (v2 orders by game id, which a postponed
game breaks). The starting goalie and the dressed lineup are treated as known: they are for the published number once
the NHL confirms them, and features_v3 takes them as optional arguments (projected from recent games when missing).

Candidate inputs (home minus away gaps unless noted; review nhl/review/pregame_v3_review.py picks the ones that ship):
  xg_gap    v2's rating: 5v5 xG share this season, shrunk toward last season's share regressed halfway to .500
            (M = 20 xG). xg_gap_sa: the same with score-adjusted 5v5 xG (trailing teams' shots count less).
  gk_gap    the starting goalie's GSAx per unblocked shot (xG faced minus goals allowed, empty net excluded), this
            season plus earlier seasons down-weighted by GK_DECAY per season, shrunk toward GK_MU with GK_K shots,
            times 30 (so it reads as goals saved per game).
  st_gap    special teams: net xG per game in uneven-strength play (power play and penalty kill, both directions,
            empty net excluded) this season, shrunk toward last season's figure x .5 with ST_M games.
  lu_gap    lineup: sum over the dressed skaters of each player's value per game (individual xG + .5 x assists per
            game, this season plus last season x PV_W, shrunk toward a replacement prior with PV_K games), minus the
            team's expected lineup (the same sum over its last-10 regulars, weighted by how often each dressed).
            Captures injuries, scratches and call-ups. lu_lvl_gap: the lineup sum itself (roster talent level).
  miss_gap  regulars missing: players who dressed in 8+ of the team's last 10 who are not in tonight's lineup.
  b2b_gap   played the day before (1/0); rest_gap: days of rest, capped at 3 (2-day gap = 1 day of rest).
  tz_gap    hours of time-zone change since the team's previous game (absolute); road_gap: road games in a row.
  fin_gap   finishing: goals minus xG per game in non-empty-net play, shrunk with FIN_M games.
Win chance = logistic regression on the chosen gaps (standardized, L2 penalty C, intercept = home ice), fit on every
game from earlier dates (all seasons, both teams 3+ games), refit each game date.
"""
import json, pathlib, pickle, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import xg
import availability as AV

DATA = xg.DATA
ID = {1: "NJD", 2: "NYI", 3: "NYR", 4: "PHI", 5: "PIT", 6: "BOS", 7: "BUF", 8: "MTL", 9: "OTT", 10: "TOR", 12: "CAR",
      13: "FLA", 14: "TBL", 15: "WSH", 16: "CHI", 17: "DET", 18: "NSH", 19: "STL", 20: "CGY", 21: "COL", 22: "EDM",
      23: "VAN", 24: "ANA", 25: "DAL", 26: "LAK", 28: "SJS", 29: "CBJ", 30: "MIN", 52: "WPG", 53: "ARI", 54: "VGK",
      55: "SEA", 59: "UTA", 68: "UTA"}
REV = {"NJD": 1, "NYI": 2, "NYR": 3, "PHI": 4, "PIT": 5, "BOS": 6, "BUF": 7, "MTL": 8, "OTT": 9, "TOR": 10, "CAR": 12,
       "FLA": 13, "TBL": 14, "WSH": 15, "CHI": 16, "DET": 17, "NSH": 18, "STL": 19, "CGY": 20, "COL": 21, "EDM": 22,
       "VAN": 23, "ANA": 24, "DAL": 25, "LAK": 26, "SJS": 28, "CBJ": 29, "MIN": 30, "WPG": 52, "ARI": 53, "VGK": 54,
       "SEA": 55}
# standard-time UTC offset of each home rink; neutral-site games abroad by venue
TZ = {**{t: -5 for t in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 17, 29)}, **{t: -6 for t in (16, 18, 19, 25, 30, 52)},
      **{t: -7 for t in (20, 21, 22, 53, 59, 68)}, **{t: -8 for t in (23, 24, 26, 28, 54, 55)}}
VENUE_TZ = {"Avicii Arena": 1, "O2 Czech Republic": 1, "Nokia Arena": 2, "Veikkaus Arena": 2}

# shrinkage settings, picked on the 2022-23 to 2024-25 walk-forward only (nhl/review/pregame_v3_review.py, part 1)
P = dict(m_prior=20.0, regress=0.5,          # v2 xG rating (kept: no setting beat it on the development seasons)
         gk_k=1500.0, gk_mu=0.0, gk_decay=1.0,  # goalie: prior shots, weight per season back
         st_m=20.0,                          # special teams: prior games
         pv_k=10.0, pv_w=0.5, pv_rep=0.7,    # player value: prior games, last-season weight, replacement = .7 x position mean
         fin_m=40.0,                         # finishing
         lu_kind="v3", lu_ref="last10")      # skater value and lineup reference (nhl/game/availability.py); these
                                             # defaults reproduce v3 as posted through Dec 12
# Inputs. FEATS passed the review's gate (a 95% interval excluding a loss on BOTH 2025-26 and 2026-27); FEATS_ERIC
# is the five-input model Eric asked for (xG, goalie, special teams, lineup, back-to-back), better on all seasons
# together and on 2026-27 but worse on 2025-26. Which one ships is Eric's call: docs/whitepapers/review/nhl-pregame-v3.md
# RELEASE is the exact version stamped on every logged post (ledger column "model"). Bump it in the same PR as the
# CHANGELOG entry that changes the posted number (tests/test_model_versions.py checks the registry and changelog agree).
RELEASE = "v3.6"
RELEASES = {"v3": RELEASE, "v2": "v2"}   # tonight.py MODEL_V (which path made the number) -> release name
FEATS = ["xg_gap"]
FEATS_ERIC = ["xg_gap", "gk_gap", "st_gap", "lu_gap", "b2b_gap"]
C = 0.01             # L2 strength on standardized inputs (the review's fixed-C check: same log loss as per-season tuning)
MIN_N = 3
MIN_TRAIN = 100
UNBLK_PER_GAME = 30  # scale for gk: GSAx per shot x 30 reads as goals per game


# ---------- inputs ----------
def load_games():
    """Every regular-season game in data/games_*.csv: finished games with result, upcoming ones with hw NaN."""
    G = pd.concat([pd.read_csv(f) for f in sorted(DATA.glob("games_*.csv"))], ignore_index=True)
    G = G.rename(columns={"game_id": "gid", "home_id": "h", "away_id": "a"})
    G["t"] = pd.to_datetime(G.start_utc, utc=True)
    G["day"] = pd.to_datetime(G.date)
    fin = G.state.isin(["OFF", "FINAL"]) & G.home_score.notna()
    G["hg"] = G.home_score.where(fin); G["ag"] = G.away_score.where(fin)
    G["hw"] = np.where(fin, (G.home_score > G.away_score).astype(float), np.nan)
    G["decision"] = G.last_period.where(fin, "")
    # a game dated before the latest finished game day that never finished was postponed (or its result is missing):
    # drop it, or rest and back-to-back would count a game that was never played (Model Reviewer, Dec 12)
    G = G[fin | (G.day >= G.day[fin].max())] if fin.any() else G
    return G[["gid", "season", "day", "t", "h", "a", "venue", "state", "hg", "ag", "hw", "decision"]].sort_values(["t", "gid"]).reset_index(drop=True)


def load_lineups():
    return pd.concat([pd.read_csv(f) for f in sorted(DATA.glob("lineups_*.csv.gz"))], ignore_index=True)


def prod_shots():
    """Unblocked shots with xG from the production model data/xg_model.pkl (the review passes out-of-sample xG)."""
    sh = xg.features(xg.load())
    sh["xg"] = xg.predict(pickle.load(open(DATA / "xg_model.pkl", "rb")), sh)
    return sh


def score_weights(sh):
    """League 5v5 xG share of the shooting team by (score state, home): weight = .5 / share (McCurdy-style)."""
    s5 = sh[pd.to_numeric(sh.situation, errors="coerce") == 1551]
    home = (s5.team_id == s5.home_id).astype(int)
    k = pd.DataFrame({"sd": s5.score_diff.clip(-2, 2), "home": home, "xg": s5.xg})
    tot = k.groupby(["sd", "home"]).xg.sum()
    share = {(sd, hm): tot[(sd, hm)] / (tot[(sd, hm)] + tot.get((-sd, 1 - hm), 0)) for sd, hm in tot.index}
    return {key: 0.5 / v for key, v in share.items()}


def team_game_shots(sh, sw=None):
    """Per (game, team): 5v5 xG for/against, score-adjusted 5v5 xG, uneven-strength xG for/against, non-empty-net
    goals and xG for/against."""
    sh = sh[sh.period_type != "SO"]
    sit = pd.to_numeric(sh.situation, errors="coerce")
    five = sit == 1551
    uneven = (sh.own_sk != sh.opp_sk) & ~sh.empty_net & ~sh.own_pulled & (np.minimum(sh.own_sk, sh.opp_sk) >= 3)
    nen = ~sh.empty_net
    home = (sh.team_id == sh.home_id).astype(int)
    w = 1.0
    if sw is not None:
        w = pd.Series([sw.get((sd, hm), 1.0) for sd, hm in zip(sh.score_diff.clip(-2, 2), home)], index=sh.index)
    d = pd.DataFrame({"gid": sh.game_id, "team": sh.team_id, "x5": sh.xg * five, "x5s": sh.xg * five * w,
                      "xu": sh.xg * uneven, "xn": sh.xg * nen, "gn": sh.goal * nen})
    f = d.groupby(["gid", "team"]).sum()
    opp = sh.home_id.where(sh.team_id != sh.home_id, sh.away_id)
    a = d.assign(team=opp.values).groupby(["gid", "team"]).sum().add_suffix("_a")
    return f.join(a, how="outer").fillna(0.0)


# ---------- team-game long table ----------
def _long(G):
    rows = []
    for side, me, op in (("h", "h", "a"), ("a", "a", "h")):
        d = G[["gid", "season", "day", "t", "venue", "hw", "decision"]].copy()
        d["team"], d["opp"], d["side"] = G[me].values, G[op].values, side
        d["win"] = G.hw if side == "h" else 1 - G.hw
        d["loc_tz"] = [VENUE_TZ.get(v, TZ.get(h, -5)) for v, h in zip(G.venue, G.h)]
        rows.append(d)
    L = pd.concat(rows, ignore_index=True)
    return L.sort_values(["team", "t", "gid"]).reset_index(drop=True)


def _shrunk_season(L, col_for, col_against, m, regress, done):
    """Shrunk share this season before each game, prior = last season's final share regressed toward .5."""
    g = L.groupby(["season", "team"])
    cf = g[col_for].transform(lambda s: s.where(done.loc[s.index], 0).shift(1).fillna(0).cumsum())
    ca = g[col_against].transform(lambda s: s.where(done.loc[s.index], 0).shift(1).fillna(0).cumsum())
    tot = L[done].groupby(["season", "team"])[[col_for, col_against]].sum()
    fin = (tot[col_for] / (tot[col_for] + tot[col_against])).to_dict()
    prior = np.array([0.5 + (1 - regress) * (fin.get((s - 10001, t), 0.5) - 0.5) for s, t in zip(L.season, L.team)])
    return (cf + m * prior) / (cf + ca + m)


def team_inputs(G, sh, p=P, sw=None):
    """Long table, one row per team per game (finished or not): every team-level input before that game."""
    L = _long(G)
    S = team_game_shots(sh, sw)
    key = list(zip(L.gid, L.team))
    for c in S.columns:
        L[c] = S[c].reindex(key).values
    done = L.win.notna() & L.x5.notna()          # finished and with play-by-play
    for c in S.columns:
        L[c] = L[c].fillna(0.0)
    L["done"] = done
    g = L.groupby(["season", "team"])
    L["n"] = g.cumcount()
    L["n_done"] = g.done.transform(lambda s: s.astype(int).shift(1).fillna(0).cumsum())
    L["shr"] = _shrunk_season(L, "x5", "x5_a", p["m_prior"], p["regress"], done)
    L["shr_sa"] = _shrunk_season(L, "x5s", "x5s_a", p["m_prior"], p["regress"], done)
    # special teams: uneven-strength net xG per game, shrunk toward .5 x last season's rate
    L["stn"] = (L.xu - L.xu_a).where(done, 0.0)
    c_st = g.stn.transform(lambda s: s.shift(1).fillna(0).cumsum())
    last = L[done].groupby(["season", "team"]).stn.mean().to_dict()
    st_prior = np.array([0.5 * last.get((s - 10001, t), 0.0) for s, t in zip(L.season, L.team)])
    L["st"] = (c_st + p["st_m"] * st_prior) / (L.n_done + p["st_m"])
    # finishing: non-empty-net goals minus xG per game (for minus against), shrunk toward 0
    L["fn"] = ((L.gn - L.xn) - (L.gn_a - L.xn_a)).where(done, 0.0)
    L["fin"] = g.fn.transform(lambda s: s.shift(1).fillna(0).cumsum()) / (L.n_done + p["fin_m"])
    # points % before the game (baseline only, not a model input)
    L["pts"] = (2 * L.win + ((L.win == 0) & L.decision.isin(["OT", "SO"]))).where(L.win.notna(), 0.0)
    n_res = g.win.transform(lambda s: s.notna().astype(int).shift(1).fillna(0).cumsum())
    L["ptsp"] = g.pts.transform(lambda s: s.shift(1).fillna(0).cumsum()) / (2 * n_res).replace(0, np.nan)
    # rest and travel (previous game of the same team, any season; first game of a season counts as rested)
    gt = L.groupby("team")
    prev_day = gt.day.shift(1)
    same = gt.season.shift(1) == L.season
    days = (L.day - prev_day).dt.days.where(same)
    L["b2b"] = (days == 1).astype(float)
    L["rest"] = (days - 1).clip(upper=3).fillna(3)
    L["tz"] = (L.loc_tz - gt.loc_tz.shift(1)).abs().where(same).fillna(0)
    road = (L.side == "a").astype(int)
    L["road"] = road.groupby([L.team, (road == 0).groupby(L.team).cumsum()]).cumsum()
    return L


# ---------- goalies ----------
def goalie_games(sh):
    s = sh[sh.goalie_id.notna() & ~sh.empty_net & (sh.period_type != "SO")]
    return s.groupby(["goalie_id", "game_id"]).agg(season=("season", "first"), xga=("xg", "sum"), ga=("goal", "sum"),
                                                   n=("goal", "size")).reset_index()


def goalie_rating(gg, G):
    """Per goalie and season: game start times in order and running totals of saves above expected (sv) and shots (n)."""
    gg = gg.merge(G[["gid", "t"]], left_on="game_id", right_on="gid", how="inner").sort_values(["goalie_id", "t"])
    gg["sv"] = gg.xga - gg.ga
    idx = {}
    for (gk, s), d in gg.groupby(["goalie_id", "season"]):
        idx[(gk, s)] = (d.t.values, np.r_[0, d.sv.cumsum().values], np.r_[0, d.n.cumsum().values])
    return idx


def starter_rating(G, idx, starters, p=P):
    """Shrunk GSAx per shot of the goalie in `starters` {(gid, team): goalie_id} entering each game: this season's
    games that started earlier, plus the two seasons before weighted gk_decay and gk_decay^2, shrunk toward gk_mu
    with gk_k shots. A goalie with no history gets gk_mu."""
    out = {}
    for (gid, team), gk in starters.items():
        if gk is None or gk != gk:
            out[(gid, team)] = p["gk_mu"]; continue
        season, t = int(G.season[gid]), G.t[gid].to_datetime64()
        sv = n = 0.0
        if (gk, season) in idx:
            ts, csv_, cn = idx[(gk, season)]
            i = np.searchsorted(ts, t, "left"); sv, n = csv_[i], cn[i]
        for back in (1, 2):
            e = idx.get((gk, season - 10001 * back))
            if e is not None:
                w = p["gk_decay"] ** back; sv += w * e[1][-1]; n += w * e[2][-1]
        out[(gid, team)] = (sv + p["gk_k"] * p["gk_mu"]) / (n + p["gk_k"])
    return out


# ---------- players and lineups ----------
def player_values(LU, sh, G, p=P):
    """Skater-game table with each skater's value per game entering the game (v) and after it (v_post)."""
    sk = LU[LU.pos != "G"][["game_id", "team_id", "player_id", "pos", "toi_sec", "goals", "assists"]].copy()
    ix = sh[(sh.period_type != "SO") & ~sh.empty_net].groupby(["game_id", "p1"]).xg.sum()
    sk["ixg"] = ix.reindex(list(zip(sk.game_id, sk.player_id))).fillna(0.0).values
    sk = sk.merge(G[["gid", "season", "t"]], left_on="game_id", right_on="gid", how="inner")
    sk["val"] = sk.ixg + 0.5 * sk.assists
    sk["isd"] = (sk.pos == "D").astype(int)
    # replacement prior: pv_rep x the position's mean value per game in EARLIER seasons (the first season uses itself)
    sm = sk.groupby(["season", "isd"]).val.agg(["sum", "size"])
    seasons = sorted(sk.season.unique())
    rep_s = {}
    for i, s_ in enumerate(seasons):
        prev = sm.loc[[x for x in seasons[:i]] or [s_]].groupby(level="isd").sum()
        for isd in (0, 1):
            rep_s[(s_, isd)] = p["pv_rep"] * prev.loc[isd, "sum"] / prev.loc[isd, "size"]
    rep = {isd: rep_s[(seasons[-1], isd)] for isd in (0, 1)}       # for players with no games at all (latest season)
    sk = sk.sort_values(["player_id", "t"]).reset_index(drop=True)
    g = sk.groupby(["player_id", "season"])
    sk["c_val"] = g.val.cumsum() - sk.val
    sk["c_gp"] = g.cumcount()
    tot = sk.groupby(["player_id", "season"]).val.agg(["sum", "size"])
    lv = tot["sum"].to_dict(); lg = tot["size"].to_dict()
    pk = [(pl, s - 10001) for pl, s in zip(sk.player_id, sk.season)]
    sk["l_val"] = [lv.get(k, 0.0) for k in pk]; sk["l_gp"] = [lg.get(k, 0) for k in pk]
    mu = pd.Series([rep_s[(s_, i_)] for s_, i_ in zip(sk.season, sk.isd)], index=sk.index)
    w, K = p["pv_w"], p["pv_k"]
    sk["v"] = (sk.c_val + w * sk.l_val + K * mu) / (sk.c_gp + w * sk.l_gp + K)
    sk["v_post"] = (sk.c_val + sk.val + w * sk.l_val + K * mu) / (sk.c_gp + 1 + w * sk.l_gp + K)
    sk.attrs["rep"] = rep
    return sk


def lineup_inputs(L, sk, lineups=None, actual=True):
    """Per team-game: lu (sum of dressed skaters' values), lu_exp (expected: the team's last-10 regulars weighted by
    how often each dressed, scaled to 18 skaters), miss (players who dressed in 8 of the last 10 and are out).
    `lineups` {(gid, team): [skater ids]} supplies the lineup of a game not played yet; missing ones are projected as
    the team's last lineup. Values: entering the game for players who dress, the latest post-game value otherwise."""
    dressed = {k: list(d.player_id) for k, d in sk.groupby(["gid", "team_id"])}
    vin = dict(zip(zip(sk.gid, sk.player_id), sk.v))
    vpost = dict(zip(zip(sk.gid, sk.player_id), sk.v_post))
    rep = sk.attrs["rep"]
    pos = dict(zip(sk.player_id, sk.isd))
    lu, lue, miss = {}, {}, {}
    for team, d in L.sort_values("t").groupby("team"):
        hist, latest, season = [], {}, None
        for r in d.itertuples():
            if r.season != season:
                hist, season = [], r.season
            key = (r.gid, team)
            today = (lineups or {}).get(key) or (dressed.get(key) if actual else None) or (hist[-1] if hist else None)
            val = lambda pl: vin.get((r.gid, pl), latest.get(pl, rep[pos.get(pl, 0)]))
            if today is not None:
                lu[key] = sum(val(pl) for pl in today)
            if hist:
                last10 = hist[-10:]; k = len(last10)
                cnt = {}
                for h in last10:
                    for pl in h: cnt[pl] = cnt.get(pl, 0) + 1
                wsum = sum(c / k for c in cnt.values())
                lue[key] = sum(c / k * val(pl) for pl, c in cnt.items()) * 18 / max(wsum, 1)
                if today is not None:
                    tset = set(today)
                    miss[key] = sum(1 for pl, c in cnt.items() if c >= 0.8 * k and pl not in tset)
            if key in dressed and r.done:
                hist.append(dressed[key])
                for pl in dressed[key]:
                    latest[pl] = vpost[(r.gid, pl)]
    return lu, lue, miss


# ---------- features ----------
def build(sh=None, sw=None):
    """Everything features_v3 needs, computed once: games, lineups, shots with xG."""
    G = load_games()
    sh = prod_shots() if sh is None else sh
    LU = load_lineups()
    return dict(G=G, sh=sh, LU=LU, sw=sw)


B2B_BACKUP = True   # set False to reproduce the Dec 11 projection


def projected_starters(G, LU, gk_out=None):
    """{(gid, team): goalie} for every game: the team's most frequent starter over its previous 10 games (ties: the
    most recent of them), from games that started earlier. What the model assumes before the NHL confirms a starter.
    gk_out: optional {(gid, team): goalies reported out} (injury report, nhl/game/news.py; or availability.sim_news in
    the backtest); a goalie reported out is never projected while another goalie of the last 10 starts is available."""
    st = LU[(LU.pos == "G") & (LU.starter == 1)].drop_duplicates(["game_id", "team_id"])
    st = dict(zip(zip(st.game_id, st.team_id), st.player_id))
    out = {}
    for team, d in _long(G).groupby("team"):
        hist, prev_day, prev_gid = [], None, None
        for gid, day in zip(d.gid, d.day):      # _long sorts by team, then start time
            if hist:
                last = hist[-10:]
                cnt = {}
                for g_ in last: cnt[g_] = cnt.get(g_, 0) + 1
                gone = set((gk_out or {}).get((gid, team), ()))
                if gone and any(g_ not in gone for g_ in cnt):
                    cnt = {g_: c for g_, c in cnt.items() if g_ not in gone}
                    last = [g_ for g_ in last if g_ not in gone]
                top = max(cnt.values())
                pick = [g_ for g_ in last if cnt[g_] == top][-1]
                # second night of a back-to-back: teams usually rest last night's starter (Model Reviewer, Dec 12: the
                # last-10 mode was right only 18-24% of the time there). Project the most used other goalie instead.
                if B2B_BACKUP and prev_day is not None and (day - prev_day).days == 1 and (prev_gid, team) in st:
                    others = {g_: c for g_, c in cnt.items() if g_ != st[(prev_gid, team)]}
                    if others:
                        o_top = max(others.values())
                        pick = [g_ for g_ in last if others.get(g_) == o_top][-1]
                out[(gid, team)] = pick
            else:
                out[(gid, team)] = np.nan
            if (gid, team) in st: hist.append(st[(gid, team)])
            prev_day, prev_gid = day, gid
    return out


def team_goaltending(LU, Gi, idx, games, p=P, gone=None):
    """{(gid, team): rating} for games whose starter nobody has published: the average rating of the goalies who started
    the team's earlier games this season, each start counting once. It names no goalie and guesses none (Eric, Dec 28 2026).
    gone: {(gid, team): goalies listed out or off the roster}, left out unless nobody else has started (Jan 1 2027: Detroit, John Gibson)."""
    st = LU[(LU.pos == "G") & (LU.starter == 1)].drop_duplicates(["game_id", "team_id"])
    out = {}
    for gid, team in games:
        d = st[(st.team_id == team) & st.game_id.isin(Gi.index[(Gi.season == Gi.season[gid]) & (Gi.t < Gi.t[gid])])]
        here = d[~d.player_id.isin((gone or {}).get((gid, team), ()))]
        w = (here if len(here) else d).player_id.value_counts(normalize=True)
        out[(gid, team)] = sum(s * starter_rating(Gi, idx, {(gid, team): g}, p)[(gid, team)] for g, s in w.items()) if len(w) else p["gk_mu"]
    return out


def features_v3(B, starters=None, lineups=None, p=P, actual=True, news=None, unknown=(), gone=None):
    """One row per game (index gid) with every candidate gap. B from build().
    starters: optional {(gid, team_id): goalie_id} for games not played yet (confirmed starters); finished games use
    the actual starter; anything missing is projected (projected_starters).
    lineups: optional {(gid, team_id): [skater ids]}; missing lineups are projected as the team's last lineup.
    actual=False ignores who actually started and dressed in every game (the review's "projected" check: what the
    number would have been from projections alone); history still uses the real games.
    news: optional {(gid, team_id): (skaters out, skaters back, goalies out)} from the injury report
    (nhl/game/news.py) or its backtest stand-in (availability.sim_news). With news, a game without a known lineup is
    projected by availability.project_lineup instead of repeating the last lineup, and a goalie reported out is not
    projected to start. unknown: (gid, team_id) pairs whose starter is not published: no goalie (gk_id missing), rated by
    team_goaltending, without the goalies in gone. Without news (and with p's default lu_kind and lu_ref) the numbers are v3's as of Dec 12."""
    G, sh, LU = B["G"], B["sh"], B["LU"]
    L = team_inputs(G, sh, p, B.get("sw"))
    Gi = G.set_index("gid")
    starters_all = projected_starters(G, LU, {k: v[2] for k, v in news.items()} if news else None)
    if actual:
        st = LU[(LU.pos == "G") & (LU.starter == 1)].drop_duplicates(["game_id", "team_id"])
        starters_all.update({(g_, t_): pl for g_, t_, pl in zip(st.game_id, st.team_id, st.player_id)})
    starters_all.update(starters or {})
    starters_all.update({k: np.nan for k in unknown})
    gr = goalie_rating(goalie_games(sh), G)
    gk = starter_rating(Gi, gr, starters_all, p)
    gk.update(team_goaltending(LU, Gi, gr, unknown, p, gone))
    L["gk"] = [gk[(g_, t_)] * UNBLK_PER_GAME for g_, t_ in zip(L.gid, L.team)]
    L["gk_id"] = [starters_all.get((g_, t_), np.nan) for g_, t_ in zip(L.gid, L.team)]
    sk = player_values(LU, sh, G, p)
    if p.get("lu_kind", "v3") == "v3" and p.get("lu_ref", "last10") == "last10" and not news:
        lu, lue, miss = lineup_inputs(L, sk, lineups, actual)      # v3 exactly as posted through Dec 12
    else:
        sk = AV.toi_rates(sk, p)
        betas = AV.lineup_betas(sk, L)
        sk = AV.values(sk, p, betas)
        mode = "actual" if actual else ("news" if news else "last")
        lu, lue, miss = AV.lineup_inputs(L, sk, p, AV.replacement(sk, p, betas), lineups, mode, news)
        L.attrs["betas"] = betas
    key = list(zip(L.gid, L.team))
    L["lu"] = [lu.get(k, np.nan) for k in key]
    L["lu_exp"] = [lue.get(k, np.nan) for k in key]
    L["lu_d"] = (L.lu - L.lu_exp).fillna(0.0)
    L["miss"] = [miss.get(k, 0) for k in key]
    cols = ["n", "shr", "shr_sa", "st", "fin", "b2b", "rest", "tz", "road", "gk", "lu", "lu_d", "miss", "ptsp", "gk_id"]
    F = Gi.copy()
    for side in ("h", "a"):
        F = F.join(L[L.side == side].set_index("gid")[cols].add_suffix("_" + side))
    F["xg_gap"] = F.shr_h - F.shr_a
    F["xg_gap_sa"] = F.shr_sa_h - F.shr_sa_a
    F["gk_gap"] = F.gk_h - F.gk_a
    F["st_gap"] = F.st_h - F.st_a
    F["fin_gap"] = F.fin_h - F.fin_a
    F["b2b_gap"] = F.b2b_h - F.b2b_a
    F["rest_gap"] = F.rest_h - F.rest_a
    F["tz_gap"] = F.tz_h - F.tz_a
    F["road_gap"] = F.road_h - F.road_a          # home side's road run is 0
    F["lu_gap"] = F.lu_d_h - F.lu_d_a
    F["lu_lvl_gap"] = F.lu_h - F.lu_a
    F["miss_gap"] = F.miss_h - F.miss_a
    F["pts_gap"] = F.ptsp_h.fillna(0.5) - F.ptsp_a.fillna(0.5)
    return F


# ---------- model ----------
def _train_mask(F, feats, min_n=MIN_N):
    return np.array(F.hw.notna() & (F.n_h >= min_n) & (F.n_a >= min_n) & F[feats].notna().all(axis=1), dtype=bool)


def _lr(c):
    """L2 logistic regression with strength C (sklearn 1.10+ spells it alpha = 1/C)."""
    try:
        return LogisticRegression(alpha=1.0 / c, max_iter=2000)
    except TypeError:
        return LogisticRegression(C=c, max_iter=2000)


# Extra penalty on the secondary inputs (goalie, special teams, lineup, back-to-back): their standardized values are
# divided by SEC_K before the L2 fit, so their penalty is SEC_K^2 heavier than the 5v5 xG rating's. 1.0 = as shipped
# Dec 11. The Dec 12 retest (docs/whitepapers/review/nhl-pregame-v3-retest.md) found 3.0 fixes 2025-26 calibration;
# which one posts is Eric's call.
SEC = ("gk_gap", "st_gap", "lu_gap", "b2b_gap", "miss_gap", "rest_gap", "tz_gap", "road_gap", "lu_lvl_gap", "fin_gap")
SEC_K = 1.0


class Model:
    def __init__(self, feats, c=C, k=None):
        self.feats, self.c, self.k = list(feats), c, SEC_K if k is None else k
        self.scale = np.array([1.0 / self.k if f in SEC else 1.0 for f in self.feats])

    def _z(self, X):
        return (np.asarray(X, float) - self.mu) / self.sd * self.scale

    def fit(self, X, y):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-12
        self.lr = _lr(self.c).fit(self._z(X), y)
        return self

    def predict(self, X):
        return self.lr.predict_proba(self._z(X))[:, 1]

    @property
    def coef_nat(self):
        return dict(zip(self.feats, self.lr.coef_[0] * self.scale / self.sd))

    @property
    def intercept_nat(self):
        return float(self.lr.intercept_[0] - (self.lr.coef_[0] * self.scale * self.mu / self.sd).sum())


def fit(F, feats=None, before=None, c=None):
    """(model, training games) on every finished game on a date before `before` (a Timestamp; all when None)."""
    feats = feats or FEATS
    ok = _train_mask(F, feats)
    if before is not None: ok &= (F.day < before).values
    if ok.sum() < MIN_TRAIN:
        raise ValueError(f"pregame v3: {ok.sum()} training games, need {MIN_TRAIN}")
    return Model(feats, C if c is None else c).fit(F[feats].values[ok], F.hw.values[ok]), int(ok.sum())


def walk_forward(F, feats=None, c=None, seasons=None, refit_days=1):
    """Home win chance for every game from a model fit only on games from earlier dates (all seasons), refit every
    `refit_days` game dates. NaN where fewer than MIN_TRAIN earlier games qualify."""
    feats = feats or FEATS
    c = C if c is None else c
    p = np.full(len(F), np.nan)
    ok = _train_mask(F, feats)
    X, y, day = F[feats].values.astype(float), F.hw.values, F.day.values
    rows = np.isin(F.season.values, seasons) if seasons is not None else np.ones(len(F), bool)
    days = np.unique(day[rows & F.hw.notna().values])
    for i in range(0, len(days), refit_days):
        d0 = days[i]
        blk = np.where(rows & (day >= d0) & (day < (days[i + refit_days] if i + refit_days < len(days) else np.datetime64("2100-01-01"))))[0]
        tr = ok & (day < d0)
        if tr.sum() < MIN_TRAIN: continue
        good = blk[~np.isnan(X[blk]).any(axis=1)]
        if len(good):
            p[good] = Model(feats, c).fit(X[tr], y[tr]).predict(X[good])
    return pd.Series(p, index=F.index, name="p_v3")


def win_prob(model, F, gid):
    """Home win chance for game `gid` (a row of features_v3)."""
    return float(model.predict(F.loc[[gid], model.feats].values)[0])


if __name__ == "__main__":
    B = build(); F = features_v3(B)
    p = walk_forward(F, seasons=[int(F.season.max())])
    d = F.assign(p=p)[p.notna() & F.hw.notna()]
    y, q = d.hw.values, d.p.values
    print(f"walk-forward this season, {len(d)} games: log loss {-np.mean(y*np.log(q)+(1-y)*np.log(1-q)):.4f}")
    m, n = fit(F)
    print(f"production fit: {n} games, {FEATS}, coefficients {m.coef_nat}, intercept {m.intercept_nat:.3f}")


# ---------- production use (the tonight card and the previews, from 2026-12-11) ----------
SHIP = FEATS_ERIC      # Eric chose the five-input model on 2026-12-11 (docs/whitepapers/nhl-pregame-win-chance.md)
_B = {}


def _goalie_id(LU, team_id, who):
    """A goalie id from an id, a full name ("Michael DiPietro", data/players.csv) or a lineup name ("M. DiPietro")."""
    try:
        return int(who)
    except (TypeError, ValueError):
        w = str(who).strip().lower()
        P = pd.read_csv(DATA / "players.csv")
        hit = P[(P.pos == "G") & (P.name.str.lower() == w)]
        if len(hit): return int((hit[hit.team_id == team_id] if (hit.team_id == team_id).any() else hit).player_id.iloc[0])
        g = LU[(LU.pos == "G") & (LU.name.str.lower() == w)]
        if g.empty: raise ValueError(f"pregame v3: no goalie named {who!r}")
        mine = g[g.team_id == team_id]
        return int((mine if len(mine) else g).sort_values("game_id").player_id.iloc[-1])


# Pregame news (nhl/game/news.py, docs/whitepapers/review/nhl-injuries.md). slate() fetches the ESPN injury report
# and computes a second, news-aware number for every game (tonight's lineup = last lineup minus players reported out,
# plus players reported back; goalies reported out are not projected). USE_NEWS False (as of Dec 12): the posted
# number stays v3 as posted through Dec 12 and the news number is only logged (details["news"], the shadow ledger
# data/models/nhl_pregame_news_shadow.csv) until Eric decides. The Dec 12 backtest found no measurable difference
# either way. NEWS False skips the fetch entirely.
# TAKE_OUT (Eric, Dec 31 2026, "Yes, every team"): the posted number takes out players who dressed for the team's last game and
# are now listed out or suspended (newly_out). It never uses the report's "back" players: forcing them in sat better ones.
NEWS = True
USE_NEWS = False
TAKE_OUT = True


def newly_out(B, gids, by, started=()):
    """{(gid, team_id): (skaters out, nobody back, goalies out)} for teams with a skater who dressed last game and is now reported
    out or is no longer on the NHL roster (v3.4). The hole goes to the team's most used recent spare at his position (availability.project_lineup)."""
    G, LU, ids, out = B["G"], B["LU"], {**REV, "UTA": 68}, {}
    for k, gid in gids.items():
        now = G[G.gid == gid].iloc[0]
        for ab in (k[:3], k[4:]):
            t, v = ids[ab], by.get(ab) or {}
            no = set(v.get("out") or []) | set(v.get("off") or [])
            if not no or (gid, t) in started: continue
            prev = G[((G.h == t) | (G.a == t)) & G.hw.notna() & (G.day < now.day) & (G.season == now.season)]
            if prev.empty: continue
            last = set(LU[(LU.game_id == prev.gid.iloc[-1]) & (LU.team_id == t) & (LU.pos != "G")].player_id)
            if no & last: out[(gid, t)] = (no | (set(v.get("doubtful") or []) - last), set(), set(v.get("goalies_out", [])))   # everyone unavailable, so the spare who fills in is available too
    return out


def news_inputs(B, date, gids, by):
    """features_v3's news dict {(gid, team_id): (out, back, goalies_out)} and confirmed starters from news.news_for."""
    ids = {**REV, "UTA": 68}
    nw, st = {}, {}
    for k, gid in gids.items():
        for t in (k[:3], k[4:]):
            v = by.get(t)
            if not v: continue
            nw[(gid, ids[t])] = (set(v["out"]), set(v["back"]), set(v["goalies_out"]))
            if v.get("starter"): st[(gid, ids[t])] = v["starter"]
    return nw, st


CHANGES = DATA / "lineup_changes.json"


def lineup_changes(B, gids):
    """{(gid, team_id): [skater ids]} for games listed in nhl/game/data/lineup_changes.json: the team's last lineup with the
    named players taken out and put in. For a player who dressed last game and is known not to play in this one (Kucherov,
    suspended Dec 30 2026). Only the inputs change; a game not in the file keeps the last lineup."""
    if not CHANGES.exists(): return {}
    ch, G, LU, out = json.loads(CHANGES.read_text()), B["G"], B["LU"], {}
    for gid in gids:
        for ab, c in (ch.get(str(gid)) or {}).items():
            t = {**REV, "UTA": 68}[ab]; now = G[G.gid == gid].iloc[0]
            if t not in (now.h, now.a): raise ValueError(f"lineup_changes.json: {ab} does not play in {gid}")
            prev = G[((G.h == t) | (G.a == t)) & G.hw.notna() & (G.day < now.day) & (G.season == now.season)]
            if prev.empty: continue
            last = [int(x) for x in LU[(LU.game_id == prev.gid.iloc[-1]) & (LU.team_id == t) & (LU.pos != "G")].player_id]
            gone, new = set(c.get("out", [])), [x for x in c.get("in", []) if x not in last]
            out[(gid, t)] = [x for x in last if x not in gone] + new
            if len(out[(gid, t)]) != len(last): raise ValueError(f"lineup_changes.json: {ab} in {gid} would dress {len(out[(gid, t)])} skaters, not {len(last)}")
    return out


def slate(date, matchups, starters=None):
    """Home win chance for each (away, home) abbreviation pair playing on `date` (YYYY-MM-DD, ET game date).
    starters: optional {team abbr: goalie id or full name}, starters the desk has
    from the NHL; they win over the published ones (nhl/game/news.py). A team with no published starter gets its season's
    average goaltending and no name: nobody is projected here (Eric, Dec 28 2026).
    Fit on every finished game from earlier dates. Returns ({"AWY@HOM": p_home}, details) or raises: the callers
    show "win chance unavailable" rather than a stand-in number. details["news"]: the injury report's status line,
    each team's players out and back, and the news-aware number for every game (posted only when USE_NEWS).
    details["games"][key]["starters"] are the goalies the returned number assumes, (missing when not published) and ["known"]
    the teams whose starter is confirmed. A card that names a goalie takes him from there and nowhere else."""
    if "B" not in _B: _B["B"] = build()
    B = _B["B"]
    G, day = B["G"], pd.Timestamp(date)
    ids = {**REV, "UTA": 68}   # Utah Mammoth's current id (59 was Utah Hockey Club)
    gids, st = {}, {}
    for a, h in matchups:
        m = G[(G.day == day) & (G.h == ids[h]) & (G.a == ids[a])]
        if m.empty:
            if len(G[(G.day == day) & (G.h == ids[a]) & (G.a == ids[h])]):
                raise ValueError(f"pregame v3: {a}@{h} on {date} has home and away backwards; the schedule has {h}@{a}")
            raise ValueError(f"pregame v3: {a}@{h} on {date} is not in data/games_*.csv (refresh with fetch_games.py)")
        gids[f"{a}@{h}"] = gid = int(m.gid.iloc[0])
        for t in (a, h):
            if starters and starters.get(t): st[(gid, ids[t])] = _goalie_id(B["LU"], ids[t], starters[t])
    # stale-data guard (Model Reviewer, Dec 12): a team that played on an earlier date needs that game's starter in the
    # lineups file, or the back-to-back goalie projection silently falls back to the regular starter
    LU, prev = B["LU"], G[G.day < day]
    started = set(zip(LU[(LU.pos == "G") & (LU.starter == 1)].game_id, LU[(LU.pos == "G") & (LU.starter == 1)].team_id))
    for k, gid in gids.items():
        for t in (ids[k[:3]], ids[k[4:]]):
            last = prev[(prev.h == t) | (prev.a == t)].tail(1)
            if len(last) and (day - last.day.iloc[0]).days <= 1 and (int(last.gid.iloc[0]), t) not in started:
                raise ValueError(f"pregame v3: {k}: last night's game {int(last.gid.iloc[0])} has no starting goalie in "
                                 "lineups_*.csv.gz (data pull late or failed?); rerun nhl/game/fetch_games.py first")
    nd, by = dict(status="news off (pregame_v3.NEWS False)", used=False), {}
    if NEWS:
        try:
            import news as NW
            by, status = NW.news_for(date, list(matchups), B["LU"], G)
            nd = dict(status=status, used=False, teams=by)
        except Exception as e:  # noqa: BLE001  the posted number never waits on the news
            nd = dict(status=f"news failed ({type(e).__name__}: {e}); lineups are last game's, no starting goalies", used=False)
            print(f"WARNING: pregame v3 {nd['status']}", file=sys.stderr)
    nw, nst = news_inputs(B, date, gids, by) if by else ({}, {})
    sure = set(st) | started | {(g, ids[t]) for k, g in gids.items() for t in (k[:3], k[4:]) if (by.get(t) or {}).get("starter_confirmed")}
    st = {**{k: v for k, v in nst.items() if k not in started}, **st}      # published starters from the news, never over who actually started; the desk's own STARTERS win
    unknown = [(g, ids[t]) for k, g in gids.items() for t in (k[:3], k[4:]) if (g, ids[t]) not in st and (g, ids[t]) not in started]
    gone = {(g, ids[t]): {*((by.get(t) or {}).get("goalies_out") or []), *((by.get(t) or {}).get("goalies_off") or [])} for k, g in gids.items() for t in (k[:3], k[4:])}
    ov = lineup_changes(B, gids.values()); ov = dict(lineups=ov) if ov else {}
    new = newly_out(B, gids, by, started) if TAKE_OUT and by else {}
    if new:
        dressed = lambda g, t: set(LU[(LU.game_id == prev[(prev.h == t) | (prev.a == t)].gid.iloc[-1]) & (LU.team_id == t)].player_id)
        who = lambda pick: {ab: n for k, g in gids.items() for ab in (k[:3], k[4:]) if (g, ids[ab]) in new
                            for n in [sorted(by[ab]["names"].get(p, str(p)) for p in new[(g, ids[ab])][0] & dressed(g, ids[ab]) if pick(ab, p))] if n}
        nd["taken_out"] = who(lambda ab, p: p in by[ab]["out"])        # listed out or suspended
        nd["off_roster"] = who(lambda ab, p: p not in by[ab]["out"])   # sent down or traded since the last game
        for why in ("taken_out", "off_roster"): print(f"pregame v3: {why}: " + "; ".join(f"{t} {', '.join(n)}" for t, n in nd[why].items()), file=sys.stderr)
    F = features_v3(B, starters=st, **ov, **(dict(news=new) if new else {}), unknown=unknown, gone=gone)
    model, n = fit(F, SHIP, before=day)
    out = {k: win_prob(model, F, g) for k, g in gids.items()}
    det = {k: dict(gid=g, **{f: round(float(F.loc[g, f]), 4) for f in SHIP},
                   starters=dict(home=F.loc[g, "gk_id_h"], away=F.loc[g, "gk_id_a"]),
                   known=[t for t in (k[:3], k[4:]) if (g, ids[t]) in sure]) for k, g in gids.items()}
    if nw:
        try:
            Fn = features_v3(B, starters=st, **ov, news=nw, unknown=unknown, gone=gone)
            nd["p_home"] = {k: win_prob(model, Fn, g) for k, g in gids.items()}
            nd["lu_gap"] = {k: round(float(Fn.loc[g, "lu_gap"]), 4) for k, g in gids.items()}
            nd["starters"] = {k: dict(home=Fn.loc[g, "gk_id_h"], away=Fn.loc[g, "gk_id_a"]) for k, g in gids.items()}
            if USE_NEWS:
                out, nd["used"] = dict(nd["p_home"]), True
                for k in gids: det[k]["starters"] = nd["starters"][k]   # always the goalies behind the number returned
        except Exception as e:  # noqa: BLE001
            nd["status"] += f"; news number failed ({type(e).__name__}: {e})"
            print(f"WARNING: pregame v3 {nd['status']}", file=sys.stderr)
    return out, dict(train_games=n, feats=SHIP, coef=model.coef_nat, intercept=model.intercept_nat, games=det, news=nd)
