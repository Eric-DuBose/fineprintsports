"""The Fine Print's NBA house models. Built from the season tables in nba/data/ (see parse.py).

  team_games()        one row per team-game: possessions, Four Factors, ratings
  rating(asof)        THE team rating (points per 100 vs average, home court, pace) from games before `asof`. The
                      recap, the tonight card (predict.py) and the season simulation (season_sim.py) all read it.
  pregame_wp(h, a)    house pregame win probability and margin from the rating gap, home court and back-to-backs
  ingame(gid)         every play with house win probability (home) and WPA credited to a player
  fine_print_margin   margin with normal 3PT and FT shooting (the "deserved" margin)
  four_factor_points  the margin split into shooting / turnovers / offensive boards / free throws, in points
  game_score          Hollinger Game Score
Run `python nba/models.py` to print the validation report (rating accuracy walk-forward, WP calibration, box checks).
"""
import json, re, math, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "data"
GAMES = pd.read_csv(DATA / "games.csv", dtype={"game_id": str})
GAMES["date_et"] = (pd.to_datetime(GAMES.date) - pd.Timedelta(hours=5)).dt.date.astype(str)
TB = pd.read_csv(DATA / "team_box.csv", dtype={"game_id": str})
PB = pd.read_csv(DATA / "player_box.csv", dtype={"game_id": str, "player_id": str})
_PL = None
# ---- the shared pregame rating (one rating for recap, card and season sim since Dec 9 2026; whitepaper nba-power-ratings.md)
SIGMA = 11.5        # pregame win chance = Phi(margin / SIGMA). Fitted by log loss on 2017-18, 2018-19 and 2021-22,
                    # tested on 2022-23 to 2025-26. Smaller than the 13.5-point spread of real margins around the
                    # forecast because the ridge shrinks forecasts: real margins move about 1.18 points per forecast point.
RESID_SD = 13.5     # spread of real margins around the forecast (season_sim uses it for the ratings' standard error)
B2B = 2.5           # points off for a team on the second night of a back-to-back (held-out residual 2.7, se 0.5)
HCA_FIXED = 2.5     # long-run NBA home edge, points per 100; the home edge used is half this, half this season's fit
HALF_LIFE = 40      # days: recency weight of each game in the rating
PRIOR_CSV = ROOT / "ref" / "prior_2025_26.csv"   # last season's adjusted net rating (Basketball-Reference NRtg/A)
PRIOR_REG = 0.5     # regress last season halfway
AVAILABILITY = True # rate teams by who played (model 14 v3, Dec 12 2026): each past game's margin is first corrected
                    # for the players a team was missing that night relative to its full-strength roster
                    # (availability.past_adjustment x availability.K_R), so the rating means "at full strength" and
                    # tonight's absences are charged once, in predict.py. False = the rating as it was before.
LAM_PRIOR = 6.0     # ridge weight on that prior at opening night, in games
FADE_GP = 25        # the prior fades to nothing by this many games played (league average)
LAM_FLOOR = 8.0     # after that: plain shrink toward an average team
SIGMA_LIVE, TAU_EXP = 16.0, 0.45   # in-game: fit by log-loss on every 2026-27 play (Dec 2026)
# League averages for opening night, when no game of the season has been played yet: 2025-26 mean possessions per
# team-game and points per 100 possessions, from ESPN box scores (computed in the Dec 2026 review, nba/review/).
PACE_LAST_SEASON, ORTG_LAST_SEASON = 102.5, 112.8


def plays():
    """Every play of the season. ESPN's running-score columns are wrong on some rows (on free-throw rows the home score
    often repeats an earlier value), so home_score / away_score are rebuilt here from the scoring plays themselves
    (team and points, file order). The feed's own columns are kept as home_score_feed / away_score_feed.
    Rebuilt finals match the official final in 341 of 342 games through Dec 8 (Dec 2026 review, finding 4);
    recap.py holds any game where they do not."""
    global _PL
    if _PL is None:
        _PL = pd.read_csv(DATA / "plays.csv.gz", dtype={"game_id": str, "p1": str, "p2": str})
        for c in ("p1", "p2"):
            _PL[c] = _PL[c].str.replace(r"\.0$", "", regex=True)
        g = GAMES.set_index("game_id")
        v = pd.to_numeric(_PL.value, errors="coerce").fillna(0) * _PL.scoring.astype(str).eq("True")
        home = (_PL.team == _PL.game_id.map(g.home)).values
        away = (_PL.team == _PL.game_id.map(g.away)).values
        _PL["home_score_feed"], _PL["away_score_feed"] = _PL.home_score, _PL.away_score
        _PL["home_score"] = (v * home).groupby(_PL.game_id).cumsum().round().astype(int)
        _PL["away_score"] = (v * away).groupby(_PL.game_id).cumsum().round().astype(int)
    return _PL


def pbp_final_matches(gid):
    """(True if the rebuilt play-by-play final equals the official final, (home, away) rebuilt, (home, away) official)."""
    p = plays()[plays().game_id == str(gid)]
    g = GAMES.set_index("game_id").loc[str(gid)]
    got = (int(p.home_score.iloc[-1]), int(p.away_score.iloc[-1])) if len(p) else (0, 0)
    want = (int(g.home_score), int(g.away_score))
    return got == want, got, want


def mk(s):
    m, a = str(s).split("-"); return int(m), int(a)


# ---------------------------------------------------------------- team box -> possessions, Four Factors
def team_games():
    t = TB.copy()
    t[["fgm", "fga"]] = t["fieldGoalsMade-fieldGoalsAttempted"].apply(lambda s: pd.Series(mk(s)))
    t[["tpm", "tpa"]] = t["threePointFieldGoalsMade-threePointFieldGoalsAttempted"].apply(lambda s: pd.Series(mk(s)))
    t[["ftm", "fta"]] = t["freeThrowsMade-freeThrowsAttempted"].apply(lambda s: pd.Series(mk(s)))
    t["orb"], t["drb"] = t.offensiveRebounds.astype(int), t.defensiveRebounds.astype(int)
    t["tov"] = t.totalTurnovers.astype(int)
    t["pts"] = 2 * t.fgm + t.tpm + t.ftm
    g = GAMES.set_index("game_id")
    t["home"] = t.apply(lambda r: g.loc[r.game_id, "home"] == r.team, axis=1)
    t["date"] = t.game_id.map(g.date_et)
    o = t.merge(t[["game_id", "team", "pts", "orb", "drb", "fga", "fgm", "tpm", "fta", "ftm", "tov"]], on="game_id", suffixes=("", "_o"))
    o = o[o.team != o.team_o].rename(columns={"team_o": "opp"})
    o["poss"] = 0.5 * ((o.fga - o.orb + o.tov + 0.44 * o.fta) + (o.fga_o - o.orb_o + o.tov_o + 0.44 * o.fta_o))
    o["efg"] = (o.fgm + 0.5 * o.tpm) / o.fga
    o["tovr"] = o.tov / (o.fga + 0.44 * o.fta + o.tov)
    o["orbr"] = o.orb / (o.orb + o.drb_o)
    o["ftr"] = o.ftm / o.fga
    o["ortg"], o["drtg"] = 100 * o.pts / o.poss, 100 * o.pts_o / o.poss
    o["net"] = o.ortg - o.drtg
    # validate: box score points must equal the final
    fin = o.apply(lambda r: g.loc[r.game_id, "home_score" if r.home else "away_score"], axis=1)
    bad = o[o.pts != fin]
    if len(bad):
        raise SystemExit(f"box/final mismatch: {bad[['game_id', 'team', 'pts']].values.tolist()[:5]}")
    return o.reset_index(drop=True)


TG = None
def tg():
    global TG
    if TG is None: TG = team_games()
    return TG


# ---------------------------------------------------------------- the shared team rating
_PRIOR = None
def prior():
    """{ESPN code: last season's adjusted net rating x PRIOR_REG}, centered on zero."""
    global _PRIOR
    if _PRIOR is None:
        import csv
        from teams import ESPN_ABBR
        raw = {r["team"]: float(r["nrtg_adj"]) for r in csv.DictReader(open(PRIOR_CSV))}
        codes = sorted(set(GAMES.home) | set(GAMES.away))
        p = pd.Series({c: PRIOR_REG * raw.get(ESPN_ABBR.get(c, c), 0.0) for c in codes})
        _PRIOR = p - p.mean()
    return _PRIOR


_RATING = {}
def rating(asof=None):
    """(rating by ESPN code in points per 100 vs an average team, home edge per 100, league pace) from games before asof
    (every final when asof is None).

    Ridge regression of each game's real per-100 margin on home court plus home team minus away team, each game weighted
    by 0.5 ** (age in days / HALF_LIFE). The ridge pulls each team toward last season's rating (PRIOR_REG of
    Basketball-Reference's adjusted net rating) with the weight of LAM_PRIOR games on opening night; the prior fades
    linearly to nothing by FADE_GP games played, after which teams are pulled toward an average team with weight
    LAM_FLOOR. The home edge used is half this season's fitted edge and half HCA_FIXED, since a few hundred games pin
    the edge down poorly. Opening night: the ratings are the prior and pace is last season's.

    With AVAILABILITY (default), each game's margin is first corrected for the players each team was missing that
    night, valued as of `asof` against the team's full-strength roster as of `asof` (availability.past_adjustment):
    net - K_R x (home missing value - away missing value) x 100 / possessions. A team that has played without its
    star is rated as it is with him, and a player traded away is taken out of his old team's past games."""
    key = (asof or "all", AVAILABILITY)
    if key in _RATING:
        return _RATING[key]
    x = tg()[tg().home]
    if asof:
        x = x[x.date < asof]
    teams = sorted(set(GAMES.home) | set(GAMES.away)); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    X = np.zeros((len(x), n + 1))
    X[np.arange(len(x)), x.team.map(ix).values] = 1; X[np.arange(len(x)), x.opp.map(ix).values] = -1; X[:, n] = 1
    end = pd.to_datetime(asof) if asof else pd.to_datetime(x.date.max()) + pd.Timedelta(days=1)
    w = 0.5 ** ((end - pd.to_datetime(x.date)).dt.days.values / HALF_LIFE)
    fade = max(0.0, 1 - 2 * len(x) / n / FADE_GP)               # average games played = 2 x home games / teams
    pr = np.r_[fade * prior().reindex(teams).fillna(0.0).values, 0.0]
    Pm = np.eye(n + 1) * (LAM_PRIOR * fade + LAM_FLOOR * (1 - fade)); Pm[n, n] = 0.1
    y = x.net.values
    if AVAILABILITY and len(x):
        import availability as AV                     # imported here: availability imports this module
        adj = AV.past_adjustment(asof)
        zh = np.array([adj.get((g, t), 0.0) for g, t in zip(x.game_id.astype(str), x.team)])
        za = np.array([adj.get((g, t), 0.0) for g, t in zip(x.game_id.astype(str), x.opp)])
        y = y - AV.K_R * (zh - za) * 100 / x.poss.values
    b = np.linalg.solve(X.T @ (X * w[:, None]) + Pm, X.T @ (w * y) + Pm @ pr)
    r = pd.Series(b[:n], index=teams); r -= r.mean()
    pace = float(x.poss.mean()) if len(x) else PACE_LAST_SEASON   # opening night: last season's pace
    _RATING[key] = (r, 0.5 * float(b[n]) + 0.5 * HCA_FIXED, pace)
    return _RATING[key]


def power(asof=None):
    """Same as rating(); the name the recap and the review scripts have always used."""
    return rating(asof)


def back_to_back(team, date):
    """True if `team` (ESPN code) has a final on the day before `date` (YYYY-MM-DD, Eastern)."""
    y = (pd.Timestamp(date) - pd.Timedelta(days=1)).date().isoformat()
    G = GAMES[GAMES.date_et == y]
    return bool(((G.home == team) | (G.away == team)).any())


def win_prob(margin):
    """Pregame home win chance from the expected home margin in points."""
    return float(0.5 * (1 + math.erf(margin / (SIGMA * math.sqrt(2)))))


def pregame_wp(home, away, ratings=None, asof=None, b2b_home=False, b2b_away=False, neutral=False):
    """(home win chance, expected home margin in points) before injuries: rating gap plus home edge, scaled by pace,
    minus B2B for a team on the second night of a back-to-back. neutral=True drops the home edge (NBA Cup final)."""
    r, hca, pace = ratings or rating(asof)
    margin = (r[home] - r[away] + (0 if neutral else hca)) * pace / 100 - B2B * b2b_home + B2B * b2b_away
    return win_prob(margin), float(margin)


# ---------------------------------------------------------------- in-game win probability (Stern-style random walk)
def secs_left(period, clock):
    c = str(clock)
    s = float(c.split(":")[0]) * 60 + float(c.split(":")[1]) if ":" in c else float(c)
    return (max(0, 4 - period) * 720 + s) if period <= 4 else s


POSS_VAL = 0.55  # edge of having the ball vs a neutral spot: half of the ~1.1 points a possession yields (log-loss fit, Dec 2026)


def ingame(gid, pre_margin=0.0):
    """Plays of one game with home WP after each play, possession, and WPA credited to p1."""
    p = plays()[plays().game_id == str(gid)].copy()   # file order: ESPN's sequenceNumber has late inserts
    g = GAMES.set_index("game_id").loc[str(gid)]
    H, A = g.home, g.away
    p["t"] = [secs_left(a, b) for a, b in zip(p.period, p.clock)]
    p["_o"] = range(len(p))   # keep file order within the same clock, but fix rows filed out of time order
    p = p.sort_values(["period", "t", "_o"], ascending=[True, False, True], kind="stable").drop(columns="_o")
    p["margin"] = p.home_score - p.away_score
    poss, out, ftx = 0, [], []   # +1 home ball, -1 away ball, 0 loose / dead; ftx = free-throw points still to come (home +)
    FT_PTS = 0.77
    rows = list(p.itertuples())
    def ft_trip(i):   # (shooting team sign, n) if row i starts a free-throw trip before any live play
        for r2 in rows[i + 1:i + 8]:
            t2 = str(r2.type)
            if t2.startswith("Free Throw") and "Technical" not in t2:
                m2 = re.search(r"(\d) of (\d)", t2)
                if m2 and m2.group(1) == "1": return (1 if r2.team == H else -1, int(m2.group(2)))
                return None
            if "Substitution" in t2 or "Timeout" in t2 or "Foul" in t2 or "Review" in t2 or "Challenge" in t2: continue
            return None
        return None
    pend = 0.0
    for i, r in enumerate(rows):
        ty = str(r.type); team = r.team
        s = 1 if team == H else -1 if team == A else 0
        made = bool(r.scoring)
        if "Jumpball" in ty: poss = 0
        elif "Turnover" in ty or ty == "Offensive Foul": poss = -s
        elif ty == "Defensive Rebound" or ty == "Offensive Rebound": poss = s
        elif ty.startswith("Free Throw") and "Technical" not in ty:
            m_ = re.search(r"(\d) of (\d)", ty)
            left = int(m_.group(2)) - int(m_.group(1)) if m_ else 0
            poss = s if "Flagrant" in ty else -s   # after the trip the other side usually has the ball; an offensive rebound flips it back
            pend = s * FT_PTS * left
        elif r.shooting and (r.pts_att or 0) >= 2: poss = -s if made else 0
        elif "End Period" in ty: poss = 0
        if not ty.startswith("Free Throw") and "Foul" in ty:
            trip = ft_trip(i)
            if trip: poss, pend = -trip[0], trip[0] * FT_PTS * trip[1]
        elif not ty.startswith("Free Throw") and not ("Substitution" in ty or "Timeout" in ty):
            pend = 0.0
        out.append(poss); ftx.append(pend)
    p["poss"] = out; p["ftx"] = ftx
    tau = np.maximum(p.t.values, 1) / 2880                       # fraction of regulation left
    pv = POSS_VAL * np.sqrt(np.clip(p.t.values / 24, 0, 1))      # a possession is worth less as the clock dies
    # pregame margin scaled by SIGMA_LIVE / SIGMA so the curve's first point equals the pregame chance printed in the
    # header (pregame_wp uses SIGMA); fixed Dec 9 2026, the curve used to start at Phi(pre_margin / SIGMA_LIVE)
    mu = p.margin.values + p.ftx.values + p.poss.values * pv + pre_margin * (SIGMA_LIVE / SIGMA) * tau
    sd = SIGMA_LIVE * tau ** TAU_EXP
    hw = 0.5 * (1 + np.vectorize(math.erf)(mu / (sd * math.sqrt(2))))
    end = p.t.values <= 0
    hw[end] = np.where(p.margin.values[end] > 0, 1.0, np.where(p.margin.values[end] < 0, 0.0, 0.5))
    p["hwp"] = hw
    p["dwp"] = np.diff(np.r_[0.5 * (1 + math.erf(pre_margin / (SIGMA * math.sqrt(2)))), hw])
    # credit: the play's actor gets the change, signed for their team
    p["wpa"] = np.where(p.team == H, p.dwp, np.where(p.team == A, -p.dwp, 0.0))
    return p


def player_wpa(gid, pre_margin=0.0):
    p = ingame(gid, pre_margin)
    w = p[p.p1.notna() & (p.p1 != "") & (p.type != "Substitution")].groupby(["p1", "team"]).wpa.sum().reset_index()
    return w.rename(columns={"p1": "player_id"})


# ---------------------------------------------------------------- Fine Print Margin and Four Factor points
def ft_pct_season():
    x = PB.dropna(subset=["FT"]).copy()
    x[["ftm", "fta"]] = x.FT.apply(lambda s: pd.Series(mk(s)))
    s = x.groupby("player_id")[["ftm", "fta"]].sum()
    lg = s.ftm.sum() / s.fta.sum()
    return ((s.ftm + 20 * lg) / (s.fta + 20)), lg      # shrunk toward league average


_FTP = None
def fine_print_margin(gid):
    """Actual points with every 3PA valued at league 3P% and every FTA at the shooter's season FT%."""
    global _FTP
    t = tg(); lg3 = t.tpm.sum() / t.tpa.sum()
    if _FTP is None: _FTP = ft_pct_season()
    ftp, lgft = _FTP
    x = PB[(PB.game_id == str(gid)) & PB.FT.notna()].copy()
    x[["ftm", "fta"]] = x.FT.apply(lambda s: pd.Series(mk(s)))
    x["xft"] = x.fta * x.player_id.map(ftp).fillna(lgft)
    out = {}
    for r in t[t.game_id == str(gid)].itertuples():
        xs = x[x.team == r.team]
        out[r.team] = r.pts - 3 * r.tpm + 3 * lg3 * r.tpa - xs.ftm.sum() + xs.xft.sum()
    return out, lg3


# ---------------------------------------------------------------- shot quality (house expected FG%)
FAMILIES = [("dunk", "Dunk"), ("tip", "Tip|Putback"), ("layup", "Layup|Finger Roll"), ("hook", "Hook"),
            ("float", "Float"), ("step", "Step Back"), ("fade", "Fade|Turnaround"), ("pull", "Pullup|Pull-up"), ("jump", "Jump|Shot")]
_SH = None
def box_shots(gid):
    """One game's field-goal tries as the box score counts them, and {team: True if they add up to its shots}.

    The play-by-play lists every missed end-of-quarter heave ("Heave Jump Shot"); the box score leaves them out, so the
    two disagreed in 324 of 477 games (Dec 28 2026). Without them, 454 of 477 agree. For the rest, print makes only."""
    sh = shots(); sh = sh[sh.game_id.astype(str) == str(gid)]
    sh = sh[sh.made | (sh.type.astype(str) != "Heave Jump Shot")]
    box = tg(); box = box[box.game_id.astype(str) == str(gid)].set_index("team").fga
    return sh, {t: int((sh.team == t).sum()) == int(n) for t, n in box.items()}


def shots():
    """Every field-goal try with distance, family, corner-three flag and made flag."""
    global _SH
    if _SH is not None: return _SH
    p = plays(); sh = p[(p.shooting == True) & (p.pts_att >= 2)].copy()
    d_txt = sh.text.str.extract(r"(\d+)-foot", expand=False).astype(float)
    if "x" in sh and sh.x.notna().any():
        xx, yy = pd.to_numeric(sh.x, errors="coerce"), pd.to_numeric(sh.y, errors="coerce")
        ok = xx.between(0, 50) & yy.between(-5, 94)
        d_xy = np.sqrt((xx - 25) ** 2 + yy.clip(lower=0) ** 2).where(ok)
        sh["corner"] = ((sh.pts_att == 3) & (yy < 9) & ok)
    else:
        d_xy = pd.Series(np.nan, index=sh.index); sh["corner"] = False
    sh["dist"] = d_txt.fillna(d_xy)
    sh.loc[sh.dist.isna(), "dist"] = np.where(sh.pts_att[sh.dist.isna()] == 3, 25, 2)
    ty = sh.type.astype(str) + " " + sh.text.astype(str)
    sh["fam"] = "other"
    for name, pat in reversed(FAMILIES):
        sh.loc[ty.str.contains(pat, case=False, regex=True), "fam"] = name
    sh["made"] = sh.scoring.astype(bool)
    sh["is3"] = sh.pts_att == 3
    sh["db"] = np.select([sh.dist < 4, sh.dist < 10, sh.dist < 16, sh.is3 == False, sh.corner, sh.dist < 27, sh.dist < 35],
                         ["0-3", "4-9", "10-15", "16-3pt", "corner3", "above3", "deep3"], "heave")
    _SH = sh
    return sh


def fit_xfg(k=40):
    """Expected FG% by shot family and distance band, shrunk toward the distance band's rate (k shots of prior)."""
    sh = shots(); band = sh.groupby("db").made.mean()
    c = sh.groupby(["db", "fam"]).made.agg(["sum", "count"]).reset_index()
    c["xfg"] = (c["sum"] + k * c.db.map(band)) / (c["count"] + k)
    return c.set_index(["db", "fam"]).xfg, band


# The rates behind expected points are locked for the season, so a finished game's number never changes as later games
# are added (nba/replay_rates.py writes the file; no file, no number: it stops with an error).
SEASON = "2026-27"
RATES_FILE = ROOT / "ref" / f"replay_rates_{SEASON.replace('-', '_')}.json"
_RATES = None
def rates():
    global _RATES
    if _RATES is None: _RATES = json.loads(RATES_FILE.read_text())
    return _RATES


_XFG = None
def xfg_table():
    """The season's locked expected FG%: ({(distance band, shot family): rate}, {distance band: rate})."""
    global _XFG
    if _XFG is None: _XFG = ({(d, f): v for d, f, v in rates()["cells"]}, rates()["band"])
    return _XFG


def ft_rates():
    """The season's locked free throw rates: ({player_id: rate}, league rate for anyone not listed)."""
    return rates()["ft"], rates()["ft_league"]


def expected_points(gid):
    """Points each team 'should' have scored from the shots it took (house xFG) and its free throws (each shooter's locked FT%)."""
    tab, band = xfg_table()
    sh = shots(); sh = sh[sh.game_id == str(gid)].copy()
    sh["xfg"] = [tab.get((d, f), band[d]) for d, f in zip(sh.db, sh.fam)]
    sh["xpts"] = sh.xfg * sh.pts_att
    ftp, lgft = ft_rates()
    pb = PB[(PB.game_id == str(gid)) & PB.FT.notna()].copy()
    pb[["ftm", "fta"]] = pb.FT.apply(lambda s_: pd.Series(mk(s_)))
    pb["xft"] = pb.fta * pb.player_id.map(ftp).fillna(lgft)
    out = {}
    for t in sh.team.unique():
        if not t: continue
        s_ = sh[sh.team == t]; f_ = pb[pb.team == t]
        out[t] = {"xpts": float(s_.xpts.sum() + f_.xft.sum()), "shot_x": float(s_.xpts.sum()),
                  "shot_pts": float((s_.made * s_.pts_att).sum()), "fga": int(len(s_)), "xfg": float(s_.xfg.mean()),
                  "fg": float(s_.made.mean()), "ft_x": float(f_.xft.sum()), "ftm": int(f_.ftm.sum()), "fta": int(f_.fta.sum())}
    return out


# ---------------------------------------------------------------- the replay: a finished game's shots at average shooting
# Second chances only exist if the first try misses, so the game is replayed possession by possession: a putback counts
# only in replays where the shot before it missed. When a shot that really went in misses in the replay, its team gets the
# league's average second chance (points scored after a real miss). Model Reviewer, Dec 22 2026: replaying every shot
# separately counted both and was overconfident (calibration slope 0.54).
_CH = None
def chances():
    """{game_id: {team: [possession, ...]}}, each possession a list of (kind, make rate, points, made) in order."""
    global _CH
    if _CH is not None: return _CH
    tab, band = xfg_table(); ftp, lgft = ft_rates(); sh = shots()
    xf = {i: tab.get((d, f), band[d]) for i, d, f in zip(sh.index, sh.db, sh.fam)}
    out, gid, cur, orb = {}, None, None, None; p = plays()
    for ix, g, t, ty, who, v, made in zip(p.index, p.game_id, p.team, p.type.astype(str), p.p1, p.pts_att, p.scoring):
        if g != gid: gid, cur, orb = g, None, None; out[g] = {}
        if ty == "Offensive Rebound": orb = t; continue
        if ty == "Defensive Rebound" or "Turnover" in ty: cur = orb = None; continue
        if ix in xf:
            if cur is None or orb != t or cur[0] != t: cur = (t, []); out[g].setdefault(t, []).append(cur[1])
            cur[1].append(("s", xf[ix], int(v), made == True)); orb = None
        elif "Free Throw" in ty and t:
            it = ("f", float(ftp.get(who, lgft)), 1, made == True)
            if "Technical" in ty or "Flagrant" in ty: out[g].setdefault(t, []).append([it])
            elif cur is None or cur[0] != t: cur = (t, [it]); out[g].setdefault(t, []).append(cur[1])
            else: cur[1].append(it)
    _CH = out; return out


def fit_second_chance():
    """League points scored later in the same possession after a missed shot, per miss."""
    n = pts = 0
    for g in chances().values():
        for poss in (q for t in g.values() for q in t):
            for k, z in enumerate(poss):
                if z[0] == "s" and not z[3]: n += 1; pts += sum(y[2] for y in poss[k + 1:] if y[3])
    return pts / n


def _replay(poss, extra):
    """Exact chance of 0, 1, 2 ... points from one possession when its tries are replayed at their make rates."""
    size = sum(z[2] for z in poss) + 4; done = np.zeros(size); live = np.zeros(size); live[0] = 1
    up = lambda q, v: np.concatenate([np.zeros(v), q[:-v]])
    k = 0
    while k < len(poss):
        kind, x, v, made = poss[k]
        if kind == "f":
            if k + 1 < len(poss) and poss[k + 1][0] == "s": done += up(live, 1) * x; live = live * (1 - x)      # a putback needs the miss
            else: live = live * (1 - x) + up(live, 1) * x
            k += 1; continue
        hit, live = up(live, v) * x, live * (1 - x)
        if made:
            if k + 1 < len(poss) and poss[k + 1][0] == "f":            # and-one: the free throw comes with the make
                f = poss[k + 1][1]; hit = hit * (1 - f) + up(hit, 1) * f; k += 1
            e = extra / 2.1; live = live * (1 - e) + up(live, 2) * e * .9 + up(live, 3) * e * .1      # an average second chance
        done += hit; k += 1
    return done + live


def replay_points(gid):
    """Average points each team scores when the game's shots are replayed possession by possession."""
    ex = rates()["second_chance"]
    return {t: float(sum((d := _replay(q, ex)) @ np.arange(len(d)) for q in qs)) for t, qs in chances()[str(gid)].items()}


def replay_margin(gid, team):
    """Every final margin the replay can produce and its exact chance, from `team`'s side, and the share of replays `team`
    wins (ties count half)."""
    ex = rates()["second_chance"]; score = {}
    for t, qs in chances()[str(gid)].items():
        tot = np.array([1.0])
        for q in qs: tot = np.convolve(tot, _replay(q, ex))
        score[t] = np.trim_zeros(tot, "b")
    me = score[team]; op = next(v for t, v in score.items() if t != team)
    prob = np.convolve(me, op[::-1]); margin = np.arange(len(prob)) - (len(op) - 1)
    return margin, prob, float(prob[margin > 0].sum() + .5 * prob[margin == 0].sum())


def replay_luck():
    """Actual margin minus replayed margin, from the home side, for every final."""
    rows = []
    for r in GAMES.itertuples():
        e = replay_points(r.game_id); rows.append((r.game_id, (r.home_score - r.away_score) - (e[r.home] - e[r.away])))
    return pd.DataFrame(rows, columns=["game_id", "luck"])


def season_luck():
    """Home-side shot-making luck (actual margin minus expected margin from shots taken) for every final."""
    rows = []
    for r in GAMES.itertuples():
        e = expected_points(r.game_id)
        rows.append((r.game_id, (r.home_score - r.away_score) - (e[r.home]["xpts"] - e[r.away]["xpts"])))
    return pd.DataFrame(rows, columns=["game_id", "luck"])


FF = ["efg", "tovr", "orbr", "ftr"]
def ff_weights():
    h = tg()[tg().home].merge(tg()[~tg().home][["game_id"] + FF], on="game_id", suffixes=("", "_a"))
    X = np.c_[[h[f] - h[f + "_a"] for f in FF]].T; X = np.c_[X, np.ones(len(h))]
    b, *_ = np.linalg.lstsq(X, h.net.values, rcond=None)
    return dict(zip(FF, b[:4]))


def four_factor_points(gid, team):
    """Points of the margin each factor explains, from `team`'s side (season-fit weights)."""
    w = ff_weights(); t = tg()
    me = t[(t.game_id == str(gid)) & (t.team == team)].iloc[0]; op = t[(t.game_id == str(gid)) & (t.team != team)].iloc[0]
    return {f: float(w[f] * (me[f] - op[f]) * me.poss / 100) for f in FF}


def game_score(row):
    fgm, fga = mk(row.FG); ftm, fta = mk(row.FT)
    return (row.PTS + 0.4 * fgm - 0.7 * fga - 0.4 * (fta - ftm) + 0.7 * row.OREB + 0.3 * row.DREB + row.STL
            + 0.7 * row.AST + 0.7 * row.BLK - 0.4 * row.PF - row.TO)


def comeback(gid):
    """Largest deficit the winner overcame."""
    p = plays()[plays().game_id == str(gid)]
    g = GAMES.set_index("game_id").loc[str(gid)]
    m = (p.home_score - p.away_score).values
    return int(max(0, -m.min())) if g.home_score > g.away_score else int(max(0, m.max()))


# ---------------------------------------------------------------- deployment: who was on the floor
def elapsed(period, t):
    """Game minutes elapsed at a play (overtimes are 5 minutes)."""
    return 48 - t / 60 if period <= 4 else 48 + 5 * (period - 4) - t / 60


def stints(gid, pre_margin=0.0):
    """One row per player stint: on/off minute, points for/against and team-signed win probability while on court.
    Lineups start from the box score's starters and follow every substitution (between-period subs are logged at 12:00)."""
    gid = str(gid); g = GAMES.set_index("game_id").loc[gid]
    p = ingame(gid, pre_margin)
    box = PB[(PB.game_id == gid)]
    on = {t: set(box[(box.team == t) & (box.starter == True)].player_id) for t in (g.home, g.away)}
    start = {pid: 0.0 for t in on for pid in on[t]}
    acc = {pid: [0.0, 0, 0] for pid in start}             # wp, pts for, pts against
    out, prev_h, prev_a = [], 0, 0
    team_of = dict(zip(box.player_id, box.team))
    for r in p.itertuples():
        m = elapsed(r.period, r.t)
        dh, da = r.home_score - prev_h, r.away_score - prev_a; prev_h, prev_a = r.home_score, r.away_score
        for t in on:
            sgn = 1 if t == g.home else -1
            for pid in on[t]:
                a = acc.setdefault(pid, [0.0, 0, 0])
                a[0] += sgn * r.dwp; a[1] += dh if t == g.home else da; a[2] += da if t == g.home else dh
        if r.type == "Substitution" and isinstance(r.p1, str) and isinstance(r.p2, str):
            t = team_of.get(r.p1) or team_of.get(r.p2)
            if t in on and r.p2 in on[t]:
                on[t].discard(r.p2); a = acc.pop(r.p2, [0.0, 0, 0])
                out.append((t, r.p2, start.pop(r.p2, 0.0), m, *a))
            if t in on:
                on[t].add(r.p1); start[r.p1] = m; acc[r.p1] = [0.0, 0, 0]
    end = elapsed(int(p.period.max()), 0)
    for t in on:
        for pid in on[t]:
            out.append((t, pid, start.get(pid, 0.0), end, *acc.get(pid, [0.0, 0, 0])))
    d = pd.DataFrame(out, columns=["team", "player_id", "on", "off", "wp", "pf", "pa"])
    d["starter"] = d.player_id.map(dict(zip(box.player_id, box.starter))).fillna(False).astype(bool)
    return d


# ---------------------------------------------------------------- how swingy each game was (for rarity, game by game)
def swing_profile(gid, pre_margin=0.0):
    """Comeback depth, total swing, last-5-minute swing and biggest single play, from the winner's side.
    Plays at the same clock (a miss and its rebound, two free throws) are netted into one moment."""
    g = GAMES.set_index("game_id").loc[str(gid)]
    p = ingame(gid, pre_margin); p = p[p.type != "Substitution"]
    w = p.hwp if g.home_score > g.away_score else 1 - p.hwp
    key = p.period.astype(str) + "|" + p.clock.astype(str)
    mom = p.groupby(key, sort=False).dwp.sum().abs()
    late = p[(p.period >= 4) & (p.t <= 300)]
    return {"game_id": str(gid), "low": float(w[p.t > 0].min()), "swing": float(mom.sum()),
            "late": float(late.groupby(key[late.index], sort=False).dwp.sum().abs().sum()), "big": float(mom.max())}


# Everything the swing values depend on. Change SWING_DATA_VERSION when the play-by-play cleaning or the pregame margin
# changes (v2: running scores rebuilt from scoring plays; v3: shared rating with back-to-backs and the day's cached
# injury report, every game from opening night; both Dec 9 2026; v4: rating by who played and the availability
# layer, Dec 12 2026; v5: the availability layer as retested after the Model Reviewer's block, same day). The cache
# rebuilds whenever this key differs.
SWING_DATA_VERSION = 5
def swing_key():
    return (f"sigma={SIGMA}|b2b={B2B}|hca={HCA_FIXED}|sigma_live={SIGMA_LIVE}|tau_exp={TAU_EXP}|poss_val={POSS_VAL}"
            f"|data=v{SWING_DATA_VERSION}")


def season_swings(refresh=False):
    """Every final's swing profile, each from the same pregame margin its recap uses (predict.pregame); cached in
    raw/swings.csv with the model key."""
    f = ROOT / "raw/swings.csv"
    if f.exists() and not refresh:
        d = pd.read_csv(f, dtype={"game_id": str})
        if "key" in d and (d.key == swing_key()).all() and set(d.game_id) >= set(GAMES.game_id):
            return d.drop(columns="key")
    import predict                                   # imported here: predict imports this module
    rows = []
    for gid, g in GAMES.set_index("game_id").iterrows():
        rows.append(swing_profile(gid, predict.pregame(g.home, g.away, g.date_et)["margin"]))
    d = pd.DataFrame(rows); f.parent.mkdir(exist_ok=True); d.assign(key=swing_key()).to_csv(f, index=False); return d


def rarity(gid):
    """Share of this season's games that were at least this extreme, per swing measure (lower = rarer)."""
    d = season_swings(); x = d[d.game_id == str(gid)].iloc[0]
    return {**x.to_dict(), "n": len(d), "p_low": float((d.low <= x.low).mean()), "p_swing": float((d.swing >= x.swing).mean()),
            "p_late": float((d.late >= x.late).mean()), "p_big": float((d.big >= x.big).mean()),
            "n_low": int((d.low <= x.low).sum())}


# ---------------------------------------------------------------- validation report
if __name__ == "__main__":
    t = tg(); print(f"{t.game_id.nunique()} games: every box score matches its final")
    h = t[t.home].sort_values("date"); dates = sorted(h.date.unique())
    rows = []
    for d in dates:
        if d < "2026-11-10": continue
        rt = rating(d)
        for r in h[h.date == d].itertuples():
            wp, m = pregame_wp(r.team, r.opp, rt, b2b_home=back_to_back(r.team, d), b2b_away=back_to_back(r.opp, d))
            rows.append((wp, m, int(r.pts > r.pts_o), r.pts - r.pts_o))
    v = pd.DataFrame(rows, columns=["wp", "m", "win", "act"])
    print(f"walk-forward since Nov 10: {len(v)} games, picks {((v.wp > .5) == v.win).mean():.1%}, "
          f"Brier {((v.wp - v.win) ** 2).mean():.3f} (coin flip .250), margin MAE {abs(v.m - v.act).mean():.1f}, "
          f"resid sd {(v.act - v.m).std():.1f}")
    # in-game calibration
    cal = []; r, hca, pace = rating()
    for gid in GAMES.game_id:
        gg = GAMES.set_index("game_id").loc[gid]
        p = ingame(gid, (r[gg.home] - r[gg.away] + hca) * pace / 100); hw = (GAMES.set_index("game_id").loc[gid, "home_score"] > GAMES.set_index("game_id").loc[gid, "away_score"])
        cal.append(pd.DataFrame({"wp": p.hwp.values, "win": int(hw)}))
    c = pd.concat(cal); c["b"] = (c.wp * 10).clip(0, 9.99).astype(int)
    print("in-game WP calibration (bucket, predicted, actual, n):")
    print(c.groupby("b").agg(pred=("wp", "mean"), act=("win", "mean"), n=("win", "size")).round(3).to_string())
    print("Four Factor weights (per-100 margin per unit gap):", {k: round(v, 1) for k, v in ff_weights().items()})
    print(f"home court {hca:+.1f}/100, pace {pace:.1f}")
    print(r.sort_values(ascending=False).round(1).to_string())
