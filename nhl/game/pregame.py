"""Pregame win chance and form lines for the tonight card, from our own FP-xG (no outside odds).

Model v2 (2026-12-09). For each team before a game:
  xG rating = 5v5 xG share this season, shrunk toward a prior: (xG for + M x prior) / (xG for + xG against + M),
              M = 20 xG; prior = last season's final 5v5 xG share regressed halfway to .500 (.500 with no last season).
Win chance = logistic on the home-minus-away gaps in FEATS, intercept = home ice, fit on every earlier game in the data
(all seasons; rows where both teams have played 3+ games this season), without a penalty term.
Validation: nhl/review/upgrade_review.py (walk-forward, paired against the Dec 9 v1.1 model) and the paper
docs/whitepapers/nhl-pregame-win-chance.md. `python nhl/game/pregame.py` prints a walk-forward check on the data at hand.

The same code serves the tonight card (xG from data/xg_model.pkl) and the recap (gamedata.py: the pregame chance of
the recapped game from the games before it, and every earlier game's walk-forward chance as the live model's prior).
"""
import pathlib, pickle, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import xg

ID = {1: "NJD", 2: "NYI", 3: "NYR", 4: "PHI", 5: "PIT", 6: "BOS", 7: "BUF", 8: "MTL", 9: "OTT", 10: "TOR", 12: "CAR", 13: "FLA",
      14: "TBL", 15: "WSH", 16: "CHI", 17: "DET", 18: "NSH", 19: "STL", 20: "CGY", 21: "COL", 22: "EDM", 23: "VAN", 24: "ANA",
      25: "DAL", 26: "LAK", 28: "SJS", 29: "CBJ", 30: "MIN", 52: "WPG", 68: "UTA", 54: "VGK", 55: "SEA"}
LAST = 10          # last-10 window: shown on the card, not a model input
M_PRIOR = 20.0     # prior weight, in 5v5 xG
REGRESS = 0.5      # last season's share is regressed this far toward .500
MIN_N = 3          # a game trains the model once both teams have played this many games in the season
MIN_TRAIN = 100    # fewer earlier training games than this: no chance (only the first weeks of the first season in the data)
BLOCK = 16         # walk-forward: refit every 16 games, about one night
FEATS = ["xg_gap"]   # points % was tested and left out (upgrade_review.py: worse in the first weeks of a season)


def current_season():
    """Latest NHL season in the play-by-play data: the season files plus games added by live.py (named by game id)."""
    files = [int(f.name[7:15]) for f in xg.DATA.glob("events_*.csv.gz")]
    live = [xg.season_of(f.name[:10]) for f in (xg.DATA / "live").glob("*.csv.gz")]
    return max(files + live)


SEASON = current_season()


# ---------- one row per game ----------
def official():
    """{game id: 1.0 home won, 0.0 away won} from the league's final scores (games_<season>.csv)."""
    G = pd.concat([pd.read_csv(f, usecols=["game_id", "state", "home_score", "away_score"]) for f in sorted(xg.DATA.glob("games_*.csv"))])
    G = G[G.state.isin(["OFF", "FINAL"]) & (G.home_score != G.away_score) & G.home_score.notna() & G.away_score.notna()]
    return dict(zip(G.game_id, (G.home_score > G.away_score).astype(float)))


def games(ev, sh):
    """One row per completed game in game-id order: gid, season, h, a, 5v5 xG for each side (from sh.xg), goals
    without the shootout (hg, ag), decision (REG, OT, SO) and hw (home won, shootout included). A game level after
    overtime with no shootout events is unfinished in the data and is left out."""
    gid = ev.game_id
    meta = ev.groupby("game_id").agg(season=("season", "first"), h=("home_id", "first"), a=("away_id", "first"),
                                     maxper=("period", "max"))
    so = (ev.period_type == "SO").groupby(gid).any()
    gl = ev[ev.type == "goal"]
    home = gl.team_id == gl.home_id
    sog = gl.period_type == "SO"
    cnt = lambda m: m.groupby(gl.game_id).sum().reindex(meta.index, fill_value=0).astype(int)
    hg, ag, sh_, sa_ = cnt(home & ~sog), cnt(~home & ~sog), cnt(home & sog), cnt(~home & sog)
    s5 = sh[pd.to_numeric(sh.situation, errors="coerce") == 1551]
    x5 = s5.groupby(["game_id", "team_id"]).xg.sum()
    T = meta.assign(hg=hg, ag=ag, so=so.reindex(meta.index, fill_value=False))
    T["xh"] = [x5.get((g, h), 0.0) for g, h in zip(T.index, T.h)]
    T["xa"] = [x5.get((g, a), 0.0) for g, a in zip(T.index, T.a)]
    T["decision"] = np.where(T.so, "SO", np.where(T.maxper >= 4, "OT", "REG"))
    T["hw"] = ((T.hg > T.ag) | ((T.hg == T.ag) & (sh_ > sa_))).astype(float)
    real = pd.Series(T.index.map(official()), index=T.index)   # the league's own winner settles it: a shootout's events can be incomplete (FLA at PHI, Dec 14 2026)
    T["hw"] = real.where(real.notna(), T.hw).astype(float)
    T = T[(T.hg != T.ag) | T.so]
    T = T.reset_index().rename(columns={"game_id": "gid"})
    T[["gid", "season", "h", "a"]] = T[["gid", "season", "h", "a"]].astype(int)
    return T[["gid", "season", "h", "a", "xh", "xa", "hg", "ag", "decision", "hw"]].sort_values("gid").reset_index(drop=True)


# ---------- features: everything from games before each one ----------
def features(T, m_prior=M_PRIOR, regress=REGRESS):
    """Per game, each side's numbers from its earlier games this season (suffix _h, _a):
    n games played, shr (shrunk 5v5 xG share, the model's xG rating), sea and rec (raw season and last-10 shares, shown on
    the card), ptsp (points %), and the v1.1 blended rating (0.6 sea + 0.4 rec, kept for comparison).
    Gaps (home minus away): xg_gap, pts_gap, gap. Rows with no result (hw NaN) are games to predict; they add nothing to
    any team's history."""
    T = T.sort_values("gid").reset_index(drop=True)
    otl_h = ((T.hw == 0) & (T.decision != "REG")).astype(float)
    otl_a = ((T.hw == 1) & (T.decision != "REG")).astype(float)
    L = pd.concat([pd.DataFrame({"gid": T.gid, "season": T.season, "team": T.h, "side": "h", "xf": T.xh, "xa": T.xa,
                                 "pts": 2 * T.hw + otl_h}),
                   pd.DataFrame({"gid": T.gid, "season": T.season, "team": T.a, "side": "a", "xf": T.xa, "xa": T.xh,
                                 "pts": 2 * (1 - T.hw) + otl_a})], ignore_index=True)
    L = L.sort_values(["season", "team", "gid"]).reset_index(drop=True)
    g = L.groupby(["season", "team"])
    for c in ("xf", "xa", "pts"):
        L["c_" + c] = g[c].transform(lambda s: s.shift(1).fillna(0).cumsum())                       # season to date, before this game
        L["l_" + c] = g[c].transform(lambda s: s.shift(1).rolling(LAST, min_periods=1).sum()).fillna(0)  # last 10, before this game
    L["n"] = g.cumcount()
    tot = L.groupby(["season", "team"])[["xf", "xa"]].sum()
    fin = (tot.xf / (tot.xf + tot.xa)).to_dict()                                                     # final share of each season
    last = [fin.get((s - 10001, t)) for s, t in zip(L.season, L.team)]                                # 20262027 -> 20252026
    L["prior"] = [0.5 if v is None or v != v else 0.5 + (1 - regress) * (v - 0.5) for v in last]
    L["shr"] = (L.c_xf + m_prior * L.prior) / (L.c_xf + L.c_xa + m_prior)
    L["sea"] = L.c_xf / (L.c_xf + L.c_xa).replace(0, np.nan)
    L["rec"] = L.l_xf / (L.l_xf + L.l_xa).replace(0, np.nan)
    L["rating"] = 0.6 * L.sea + 0.4 * L.rec
    L["ptsp"] = L.c_pts / (2 * L.n).replace(0, np.nan)
    cols = ["n", "shr", "sea", "rec", "rating", "ptsp", "prior"]
    F = T.set_index("gid")
    for side in ("h", "a"):
        F = F.join(L[L.side == side].set_index("gid")[cols].add_suffix("_" + side))
    F["xg_gap"] = F.shr_h - F.shr_a
    F["pts_gap"] = F.ptsp_h.fillna(0.5) - F.ptsp_a.fillna(0.5)   # a team with no games yet counts as .500
    F["gap"] = F.rating_h - F.rating_a
    return F


def _train_mask(F, feats, min_n):
    return np.array(F.hw.notna() & (F.n_h >= min_n) & (F.n_a >= min_n) & F[feats].notna().all(axis=1), dtype=bool)


def fit_features(F, before=None, feats=FEATS, min_n=MIN_N, season=None):
    """Logistic fit (no penalty) on the games before game id `before` (all when None), optionally one season only."""
    ok = _train_mask(F, feats, min_n)
    if before is not None: ok &= F.index.values < before
    if season is not None: ok &= F.season.values == season
    if ok.sum() < MIN_TRAIN:
        raise ValueError(f"pregame model: {ok.sum()} training games before {before}, need {MIN_TRAIN}")
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(F[feats].values[ok], F.hw.values[ok])
    return lr, int(ok.sum())


def walk_forward(F, feats=FEATS, min_n=MIN_N, block=BLOCK, season_only=False, min_train=MIN_TRAIN):
    """Home win chance for every game from a model fit only on earlier games, refit every `block` games within a
    season (on all earlier seasons too unless season_only). NaN where fewer than min_train earlier games qualify."""
    p = np.full(len(F), np.nan)
    ok = _train_mask(F, feats, min_n)
    X, y, gid, sea = F[feats].values, F.hw.values, F.index.values, F.season.values
    for s in np.unique(sea):
        idx = np.where(sea == s)[0]
        for b in range(0, len(idx), block):
            blk = idx[b:b + block]
            tr = ok & (gid < gid[blk[0]]) & ((sea == s) if season_only else True)
            if tr.sum() < min_train: continue
            good = blk[~np.isnan(X[blk]).any(axis=1)]
            if len(good):
                p[good] = LogisticRegression(C=1e6, max_iter=1000).fit(X[tr], y[tr]).predict_proba(X[good])[:, 1]
    return pd.Series(p, index=F.index, name="p_pre")


def chance_before(T, gid, h, a, season):
    """Home win chance for game `gid` (h at home to a) from the games before it only: ratings from each team's earlier
    games, model fit on every earlier game. The recap's pregame number (and its win-chance chart starts here)."""
    T0 = T[T.gid < gid]
    row = pd.DataFrame([dict(gid=gid, season=season, h=h, a=a, xh=np.nan, xa=np.nan, hg=np.nan, ag=np.nan, decision="", hw=np.nan)])
    F = features(pd.concat([T0, row], ignore_index=True))
    lr, _ = fit_features(F)
    return float(lr.predict_proba(F.loc[[gid], FEATS].values)[0, 1])


# ---------- tonight card ----------
_CACHE = {}


def _season_events():
    if "ev" not in _CACHE:
        _CACHE["ev"] = xg.load()
    return _CACHE["ev"]


def table():
    """Every game in the data (all seasons), 5v5 xG from the production model data/xg_model.pkl."""
    if "T" not in _CACHE:
        ev = _season_events()
        sh = xg.features(ev)
        sh["xg"] = xg.predict(pickle.load(open(xg.DATA / "xg_model.pkl", "rb")), sh)
        _CACHE["T"] = games(ev, sh)
    return _CACHE["T"]


def ratings(t, upto=None):
    """team -> (xG rating, season 5v5 xG share, last-10 share, games, points %) going into its next game this season,
    from games before `upto` (a game id) or all games. The card shows the season and last-10 shares."""
    t = t if upto is None else t[t.gid < upto]
    season = int(t.season.max())
    teams = sorted(set(t[t.season == season].h) | set(t[t.season == season].a))
    base = int(t.gid.max()) + 1
    rows = pd.DataFrame([dict(gid=base + i, season=season, h=tm, a=-1, xh=np.nan, xa=np.nan, hg=np.nan, ag=np.nan,
                              decision="", hw=np.nan) for i, tm in enumerate(teams)])
    F = features(pd.concat([t, rows], ignore_index=True)).loc[rows.gid]
    return {int(r.h): (r.shr_h, r.sea_h, r.rec_h, int(r.n_h), r.ptsp_h) for r in F.itertuples()}


def fit(t, before=None):
    """(model, training games) on every game in t before `before` (all when None)."""
    return fit_features(features(t), before=before)


def _x(r, home, away):
    gaps = {"xg_gap": r[home][0] - r[away][0],
            "pts_gap": (0.5 if r[home][4] != r[home][4] else r[home][4]) - (0.5 if r[away][4] != r[away][4] else r[away][4])}
    return [[gaps[f] for f in FEATS]]


def win_prob(lr, r, home, away):
    """Home win probability. The intercept carries home ice."""
    return float(lr.predict_proba(_x(r, home, away))[0, 1])



def team_stats():
    """team abbr -> {metric: (YTD, last 10)} for the tonight card, plus league (min, max) per metric over YTD and L10.
    Metrics: gf, ga (per game), sf (shots on goal per game), pp, pk (%), xg (5v5 xG share, %).
    Power plays = opponent minors (2 or 4 min), offsetting same-second minors dropped. PP goal = the scorer's team had more
    skaters, counting a pulled goalie's extra attacker as even strength and leaving out penalty shots; an empty-net goal
    scored with the man advantage counts, as in the NHL's own count."""
    ev = _season_events(); ev = ev[ev.season == SEASON]
    T = table().set_index("gid")
    rows = []
    for gid, g in ev.groupby("game_id"):
        if gid not in T.index: continue
        h, a = int(g.home_id.iloc[0]), int(g.away_id.iloc[0])
        gl = g[(g.type == "goal") & (g.period_type != "SO")]
        sog = g[g.type.isin(["shot-on-goal", "goal"]) & (g.period_type != "SO")]
        pn = g[(g.type == "penalty") & g.pen_min.isin([2, 4])]
        keys = pn.groupby(["period", "sec"]).team_id.nunique(); off = set(keys[keys > 1].index)
        pn = pn[[(p, s) not in off for p, s in zip(pn.period, pn.sec)]]
        sk = lambda s, home: (int(s) // 10 % 10) if home else (int(s) // 100 % 10)
        gk = lambda s, home: (int(s) % 10) if home else (int(s) // 1000 % 10)
        eff = lambda s, home: sk(s, home) - (gk(s, home) == 0)   # extra attacker counts as even strength
        pp = lambda s, home: eff(s, home) > eff(s, not home) and not (sk(s, home) == 1 and sk(s, not home) == 0)   # not a penalty shot
        for tm, opp, home in ((h, a, True), (a, h, False)):
            mine, theirs = gl[gl.team_id == tm], gl[gl.team_id == opp]
            ppg = sum(pp(s, home) for s in mine.situation)
            ppga = sum(pp(s, not home) for s in theirs.situation)
            x = T.loc[gid]
            rows.append(dict(gid=gid, team=ID[tm], gf=len(mine), ga=len(theirs), sf=int((sog.team_id == tm).sum()),
                             ppg=ppg, ppo=int((pn.team_id == opp).sum()), ppga=ppga, pko=int((pn.team_id == tm).sum()),
                             xf=x.xh if home else x.xa, xa=x.xa if home else x.xh))
    R = pd.DataFrame(rows).sort_values("gid")
    def calc(g):
        pct = lambda n, d: 100 * n.sum() / d.sum() if d.sum() else 0.0
        return dict(gf=g.gf.mean(), ga=g.ga.mean(), sf=g.sf.mean(), pp=pct(g.ppg, g.ppo), pk=100 - pct(g.ppga, g.pko),
                    xg=pct(g.xf, g.xf + g.xa))
    out = {tm: {k: (v, calc(g.tail(LAST))[k]) for k, v in calc(g).items()} for tm, g in R.groupby("team")}
    lg = {k: (min(v[k][0] for v in out.values()), max(v[k][0] for v in out.values())) for k in ("gf", "ga", "sf", "pp", "pk", "xg")}  # YTD range sets the axis
    return out, lg


if __name__ == "__main__":
    t = table(); F = features(t)
    p = walk_forward(F)
    d = F.assign(p=p)[p.notna() & (F.n_h >= 8) & (F.n_a >= 8)]
    y, q = d.hw.values, d.p.values
    ll = -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))
    print(f"walk-forward, {len(d)} games with both teams 8+ games: log loss {ll:.4f} (coin .6931), "
          f"picks the winner {np.mean((q > .5) == y):.3f}")
    lr, n = fit(t)
    print(f"production fit: {n} games, coefficients {dict(zip(FEATS, np.round(lr.coef_[0], 3)))}, intercept {lr.intercept_[0]:.3f}")
