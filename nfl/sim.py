"""NFL season simulation: plays out every remaining regular-season game 10,000 times, then the playoffs.

    from sim import run;  R = run("nfl/raw/games.csv", S=10000)

Method (full write-up: site/src/content/methods/nfl-season-simulation.md):
  1. Ratings. Ridge regressions on this season's games give each team a power rating (points of margin vs an average
     team, adjusted for opponent and home field) plus offense and defense scoring ratings for the game total.
     The power ratings start from half of last season's rating (PRIOR_CARRY) and this season's games pull them away
     from it (LAM_TEAM sets how hard), so Week 1 has a real opinion instead of picking every home team.
     Tuned walk-forward on 2021-25 (lowest margin error); see prior_ratings().
  2. Each game: expected margin = home edge + rating gap (+ small rest-days adjustment), minus each side's availability
     loss (expected_margins). Posted: the flat QB_PTS rule for a listed starter who is not the usual one (AVAIL off).
     In shadow (SHADOW, logged by weekly.py, never posted): the coming week priced per player by availability.py on
     ratings refit with past quarterback losses added back; it did not pass the Dec 12 Wednesday-listing retest. Expected total
     from scoring ratings that start from part of last season's, the league's scoring level, a roof and backup
     quarterbacks (expected_totals; + weather when the schedule file has it). Margin ~ Normal(m, 13), total ~ Normal(t, 13.5).
  3. Each simulated season first draws one rating shock per team (sd 2 points: "we may have this team wrong"), so a
     team's good or bad luck carries across all its games. Then every remaining game is drawn.
  4. Seeds follow the NFL's tiebreaking procedure (Standings, order, seeds below; weekly.py's seed badges use the same
     code): head-to-head, division and conference record, common games, strength of victory and schedule, points
     rankings and net points, with team order standing in for net touchdowns and the coin toss. Win percentage
     uses each team's own number of games. Replays 2020-25 final standings: 84 of 84 seeds right
     (nfl/review/sim_seeding.py). Playoffs: 7 per conference, seed 1 byes, higher seed hosts, reseeded each round,
     Super Bowl on a neutral field.
Outputs: per team final record, playoff / division / #1 seed / conference / Super Bowl odds; per upcoming game the most likely
final score and each team's playoff-odds swing (win vs loss), which drives the high-leverage ranking and the clinch flags.
"""
import math
import numpy as np, pandas as pd

DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAMS = sorted(t for ts in DIVS.values() for t in ts)
IX = {t: i for i, t in enumerate(TEAMS)}
DIV_ID = np.array([next(i for i, ts in enumerate(DIVS.values()) if t in ts) for t in TEAMS])
CONF_ID = DIV_ID // 4
SD_MARGIN, SD_TOTAL, RATING_SD, HFA_PRIOR = 13.0, 13.5, 2.0, 1.5   # SD_TOTAL: how far real totals land from ours (13.5, 2019-26)
PRIOR_CARRY = 0.5    # share of last season's power rating carried into this season
LAM_TEAM = 8.0       # ridge weight pulling each team toward that start (was 3.0 toward zero, before the carryover)
PRIOR_LAM = 3.0      # ridge weight used when rating last season itself
# Expected total (expected_totals). Settings picked on 2013-18, coefficients fitted on 2010-25, tested walk-forward on
# 2019-26: nfl/review/totals_review.py prints every number here.
TOT_LAM, TOT_LAM_LAST = 25.0, 15.0   # ridge weight of the scoring ratings, this season's and last season's
TOT_CARRY, TOT_LEAGUE = 0.2, 20.0    # share of last season's scoring ratings carried in; games of last season's league scoring blended in
TOT_B0, TOT_B, TOT_ROOF, TOT_QB = 0.34, 1.14, 2.06, -1.50   # base points, weight on the ratings, roofed stadium, each backup quarterback
RETRACTABLE = {"ARI", "ATL", "DAL", "HOU", "IND"}   # the schedule file leaves their roof blank until game day
REST_PTS = 0.35      # points per day of rest advantage (capped at 3 days)
QB_PTS = 3.3         # the flat rule before the availability model: points off a team whose listed starter is not its usual one
AVAIL = False        # posted line: player availability (availability.py) instead of the flat QB_PTS rule. Off: the Dec 12 2026
                     # production-faithful retest did not clear the acceptance test (docs/whitepapers/review/nfl-injuries.md)
SHADOW = True        # with AVAIL off, run() also prices the coming week with availability and returns it under "shadow"
                     # (weekly.py stores it in the posted preview's JSON); it never changes a posted number
STALE_DAYS = 8       # older availability files than this after a failed download are not used
FETCH_BUDGET_S = 180     # seconds the posted line (AVAIL on) may spend pulling availability files, 3 tries a file
SHADOW_BUDGET_S = 45     # the shadow's pull: one try a file and 45 seconds in all, so a hung host cannot hold up a post
                         # (Model Reviewer re-review, Dec 12 2026, finding 2); past it the shadow uses older copies or stops


def usual_qb(done):
    """{team: (quarterback id, starts)}: each team's most frequent starter in its finished games, in schedule order
    (on equal starts, the one who started first)."""
    c = {}
    for x in done.sort_values("week", kind="stable").itertuples():
        for t, q in ((x.home_team, getattr(x, "home_qb_id", None)), (x.away_team, getattr(x, "away_qb_id", None))):
            if isinstance(q, str): c.setdefault(t, {}); c[t][q] = c[t].get(q, 0) + 1
    return {t: max(v.items(), key=lambda kv: kv[1]) for t, v in c.items()}


def qb_change(usual, team, qb):
    """1 when the schedule file names a starter (nflverse games.csv lists the coming week's starters before kickoff)
    who is not the team's usual starter, and the usual one has at least 3 starts; otherwise 0."""
    u = usual.get(team)
    return 1.0 if isinstance(qb, str) and u is not None and u[1] >= 3 and qb != u[0] else 0.0


def ridge(X, y, lam, prior=None):
    prior = np.zeros(X.shape[1]) if prior is None else prior
    return np.linalg.solve(X.T @ X + np.diag(lam), X.T @ y + lam * prior)


def margin_ratings(done, prior=None, lam_team=LAM_TEAM, y=None):
    """Ridge: home margin = hfa*(not neutral) + r_home - r_away, each r pulled toward prior (zeros if None).
    y: the home margins to fit (default: the scores; the availability model passes margins with missing players'
    losses added back, so the ratings describe each team with its regulars)."""
    k = len(TEAMS)
    pr = np.r_[np.zeros(k) if prior is None else np.asarray(prior, float), HFA_PRIOR]
    if not len(done):
        return pr[:k] - pr[:k].mean(), HFA_PRIOR
    n = len(done)
    h = done.home_team.map(IX).to_numpy(); a = done.away_team.map(IX).to_numpy()
    X = np.zeros((n, k + 1)); X[np.arange(n), h] = 1; X[np.arange(n), a] = -1; X[:, -1] = (done.location != "Neutral").to_numpy()
    y = (done.home_score - done.away_score).to_numpy(float) if y is None else np.asarray(y, float)
    b = ridge(X, y, np.r_[np.full(k, lam_team), 20.0], pr)
    return b[:k] - b[:k].mean(), b[-1]


def prior_ratings(games, season):
    """PRIOR_CARRY x last season's power ratings (regular season, rated with PRIOR_LAM toward zero). Zeros if missing."""
    last = games[(games.season == season - 1) & (games.game_type == "REG") & games.home_score.notna() & games.away_score.notna()]
    if not len(last):
        return np.zeros(len(TEAMS))
    r, _ = margin_ratings(last, None, PRIOR_LAM)
    return PRIOR_CARRY * r


def fit(done, prior=None):
    """Margin ratings r, home edge, scoring ratings (off, dfn), league mean points per team-game."""
    n, k = len(done), len(TEAMS)
    h = done.home_team.map(IX).to_numpy(); a = done.away_team.map(IX).to_numpy()
    neutral = (done.location == "Neutral").to_numpy()
    hs, as_ = done.home_score.to_numpy(float), done.away_score.to_numpy(float)
    r, hfa = margin_ratings(done, prior)
    # scoring: pts = mu + off[team] + dfn[opp] + hfa_pts*home   (dfn > 0 = leaky defense)
    mu = (hs.sum() + as_.sum()) / (2 * n) if n else 22.0   # no games yet: a typical NFL team-game
    X2 = np.zeros((2 * n, 2 * k + 1)); y2 = np.r_[hs, as_] - mu
    X2[np.arange(n), h] = 1; X2[np.arange(n), k + a] = 1; X2[np.arange(n), -1] = ~neutral
    X2[n + np.arange(n), a] = 1; X2[n + np.arange(n), k + h] = 1
    b2 = ridge(X2, y2, np.r_[np.full(2 * k, 15.0), 20.0])
    return r, hfa, b2[:k], b2[k:2 * k], mu


def scoring_ratings(d, lam, prior, mu):
    """Ridge on points: pts = mu + off[team] + dfn[opponent] + edge*home. Returns [off (32), dfn (32), edge]."""
    k, n = len(TEAMS), len(d)
    if not n: return np.array(prior, float)
    h = d.home_team.map(IX).to_numpy(int); a = d.away_team.map(IX).to_numpy(int); i = np.arange(n)
    X = np.zeros((2 * n, 2 * k + 1)); y = np.r_[d.home_score, d.away_score].astype(float) - mu
    X[i, h] = 1; X[i, k + a] = 1; X[i, -1] = (d.location != "Neutral").to_numpy()
    X[n + i, a] = 1; X[n + i, k + h] = 1
    return ridge(X, y, np.r_[np.full(2 * k, float(lam)), 20.0], np.asarray(prior, float))


def roofed(x):
    """1 for a dome or a retractable-roof stadium, open or closed; both are known before the week starts."""
    r = getattr(x, "roof", None)
    if isinstance(r, str): return float(r != "outdoors")
    return float(x.home_team in RETRACTABLE and x.location != "Neutral")


def total_inputs(allg, season, done, left, lam=None, carry=None, league=None):
    """What the expected total is built from, one row per game in `left`: base (two teams at the league's scoring level),
    rate (both offenses and both defenses, points above it), roof and qb (backup starters listed, 0 to 2). Uses games in
    `done` and last season only."""
    lam, carry, league = (TOT_LAM if lam is None else lam), (TOT_CARRY if carry is None else carry), (TOT_LEAGUE if league is None else league)
    k = len(TEAMS); last = allg[(allg.season == season - 1) & (allg.game_type == "REG") & allg.home_score.notna() & allg.away_score.notna()]
    pts = lambda d: float(d.home_score.sum() + d.away_score.sum())
    mu1 = pts(last) / (2 * len(last)) if len(last) else 22.0
    n = len(done); mu = (pts(done) / 2 + league * mu1) / (n + league) if n + league else mu1
    prior = np.zeros(2 * k + 1)
    if len(last) and carry:
        prior[:-1] = carry * scoring_ratings(last, TOT_LAM_LAST, np.zeros(2 * k + 1), mu1)[:-1]
    b = scoring_ratings(done, lam, prior, pts(done) / (2 * n) if n else mu1)
    usual = usual_qb(done); rows = []
    for x in left.itertuples():
        h, a = IX[x.home_team], IX[x.away_team]
        rows.append((2 * mu, b[h] + b[k + a] + b[a] + b[k + h], roofed(x),
                     qb_change(usual, x.home_team, getattr(x, "home_qb_id", None)) + qb_change(usual, x.away_team, getattr(x, "away_qb_id", None))))
    return pd.DataFrame(rows, columns=["base", "rate", "roof", "qb"], index=left.index)


def expected_totals(allg, season, done, left):
    """Expected total points of every game in `left`, before weather and the simulation's noise."""
    X = total_inputs(allg, season, done, left)
    return (X.base + TOT_B0 + TOT_B * X.rate + TOT_ROOF * X.roof + TOT_QB * X.qb).to_numpy()


class Standings:
    """Results in the form the NFL tiebreakers need, for one season (played games, or a full simulated season).

    W[i, j] = games team i won against team j, T[i, j] = ties between them, PF[i, j] = points i scored against j
    (PF may be a function that returns the matrix; it is only built when a tie gets as far as the points steps).
    Win percentage uses each team's own games, so a canceled game (2022 Buffalo at Cincinnati) is handled."""

    def __init__(self, W, T, PF):
        self.W = np.asarray(W, float); self.T = np.asarray(T, float)
        self._PF = PF
        self.G = self.W + self.W.T + self.T
        self.wins = self.W.sum(1); self.ties = self.T.sum(1); self.gp = self.G.sum(1)
        self.wu = self.wins + self.ties / 2
        self.pct = self.wu / np.maximum(self.gp, 1)
        self._cache = {}

    @classmethod
    def from_games(cls, home, away, hs, as_):
        """Build from per-game team indices and scores (ties allowed)."""
        W = np.zeros((32, 32)); T = np.zeros((32, 32)); PF = np.zeros((32, 32))
        for h, a, x, y in zip(home, away, hs, as_):
            PF[h, a] += x; PF[a, h] += y
            if x > y: W[h, a] += 1
            elif y > x: W[a, h] += 1
            else: T[h, a] += 1; T[a, h] += 1
        return cls(W, T, PF)

    def _get(self, k, f):
        if k not in self._cache: self._cache[k] = f()
        return self._cache[k]

    @property
    def PF(self):
        return self._get("PF", lambda: np.asarray(self._PF() if callable(self._PF) else self._PF, float))

    def pct_vs(self, i, opps):
        """Win percentage of team i in its games against opps (ties count half); None if it played none of them."""
        n = self.G[i, opps].sum()
        return (self.W[i, opps].sum() + self.T[i, opps].sum() / 2) / n if n else None

    def _pct_in(self, key, mask):
        def f():
            n = (self.G * mask).sum(1)
            return np.where(n > 0, ((self.W + self.T / 2) * mask).sum(1) / np.maximum(n, 1), 0.0)
        return self._get(key, f)

    def div_pct(self, i): return self._pct_in("div", _SAME_DIV)[i]
    def conf_pct(self, i): return self._pct_in("conf", _SAME_CONF)[i]

    def sov(self):   # strength of victory: combined percentage of the teams beaten (once per win)
        return self._get("sov", lambda: (self.W @ self.wu) / np.maximum(self.W @ self.gp, 1))

    def sos(self):   # strength of schedule: combined percentage of every opponent (once per game)
        return self._get("sos", lambda: (self.G @ self.wu) / np.maximum(self.G @ self.gp, 1))

    def ranks(self):
        """(conference rank of points scored + allowed, league rank of the same); lower is better."""
        def f():
            pf, pa = self.PF.sum(1), self.PF.sum(0)
            conf = np.zeros(32)
            for c in (0, 1):
                m = np.where(CONF_ID == c)[0]
                conf[m] = _rank(-pf[m]) + _rank(pa[m])
            return conf, _rank(-pf) + _rank(pa)
        return self._get("ranks", f)

    def net(self, i, opps=None):
        PF = self.PF
        return float(PF[i].sum() - PF[:, i].sum()) if opps is None else float(PF[i, opps].sum() - PF[opps, i].sum())


_SAME_DIV = (DIV_ID[:, None] == DIV_ID[None, :]) & ~np.eye(32, dtype=bool)
_SAME_CONF = (CONF_ID[:, None] == CONF_ID[None, :]) & ~np.eye(32, dtype=bool)
_CONF_MATES = [np.array([j for j in range(32) if CONF_ID[j] == CONF_ID[i] and j != i]) for i in range(32)]


def _rank(v):
    """1 = best (smallest value); tied values share the better rank (the NFL's 'combined ranking')."""
    v = np.asarray(v, float); order = np.argsort(v, kind="stable"); r = np.empty(len(v)); cur = 1
    for k, idx in enumerate(order):
        if k and v[order[k]] != v[order[k - 1]]: cur = k + 1
        r[idx] = cur
    return r


def _steps(st, grp, division):
    """The NFL tiebreaking steps in order, one {team: value} per step (larger is better; None = step does not apply).
    Division ties: head-to-head, division record, common games, conference record, strength of victory, strength of
    schedule, conference rank in points scored and allowed, league rank in the same, net points in common games, net
    points. Wild-card ties: head-to-head (only a sweep counts with three or more teams), conference record, common
    games (at least four), strength of victory, strength of schedule, the two ranks, net points in conference games,
    net points. Net touchdowns and the coin toss are replaced by team order (deterministic)."""
    def common():
        c = np.all(st.G[grp] > 0, axis=0); c[grp] = False
        return np.where(c)[0]
    others = {i: [j for j in grp if j != i] for i in grp}
    if division or len(grp) == 2:
        v = {i: st.pct_vs(i, others[i]) for i in grp}
        yield None if any(x is None for x in v.values()) else v
    else:   # three or more wild-card teams: one team swept all the others, or was swept by all of them
        def sw(i):
            if not all(st.G[i, j] > 0 for j in others[i]): return 0
            if all(st.W[i, j] >= st.G[i, j] for j in others[i]): return 1
            if all(st.W[j, i] >= st.G[i, j] for j in others[i]): return -1
            return 0
        v = {i: sw(i) for i in grp}
        yield v if any(x != 0 for x in v.values()) else None
    if division:
        yield {i: st.div_pct(i) for i in grp}
        c = common(); yield {i: st.pct_vs(i, c) or 0 for i in grp} if len(c) else None
        yield {i: st.conf_pct(i) for i in grp}
    else:
        yield {i: st.conf_pct(i) for i in grp}
        c = common()
        ok = len(c) and all(st.G[i, c].sum() >= 4 for i in grp)
        yield {i: st.pct_vs(i, c) or 0 for i in grp} if ok else None
    sv = st.sov(); yield {i: sv[i] for i in grp}
    ss = st.sos(); yield {i: ss[i] for i in grp}
    cr, lr = st.ranks()
    yield {i: -cr[i] for i in grp}
    yield {i: -lr[i] for i in grp}
    if division:
        c = common(); yield {i: st.net(i, c) for i in grp} if len(c) else None
    else:
        yield {i: st.net(i, _CONF_MATES[i]) for i in grp}
    yield {i: st.net(i) for i in grp}
    yield {i: -i for i in grp}


def _best_of(st, grp, division):
    """The team that wins a tie among grp. When a step drops some teams but leaves two or more, the procedure starts
    again from its first step with the teams left (two-team or multi-team format, as the league's rules say)."""
    grp = list(grp)
    while len(grp) > 1:
        n0 = len(grp)
        for v in _steps(st, grp, division):
            if v is None: continue
            top = max(v.values())
            keep = [i for i in grp if abs(v[i] - top) < 1e-12]
            if len(keep) < len(grp):
                grp = keep
                break
        if len(grp) == n0: return grp[0]
    return grp[0]


def order(st, teams, division, limit=None):
    """Rank teams by win percentage and the NFL tiebreakers. division=True: teams of one division. Otherwise
    (division winners, wild cards) a tie first keeps only the best tied team of each division (by the division
    tiebreakers), then applies the wild-card steps. After each team is placed, the rest start over."""
    teams = sorted(teams, key=lambda i: -st.pct[i]); out = []
    n = len(teams) if limit is None else min(limit, len(teams))
    while len(out) < n:
        top = st.pct[teams[0]]
        tied = [i for i in teams if st.pct[i] == top]
        if len(tied) == 1:
            b = tied[0]
        elif division:
            b = _best_of(st, tied, True)
        else:
            reps = []
            for d in sorted({DIV_ID[i] for i in tied}):
                same = [i for i in tied if DIV_ID[i] == d]
                reps.append(same[0] if len(same) == 1 else _best_of(st, same, True))
            b = reps[0] if len(reps) == 1 else _best_of(st, reps, False)
        out.append(b); teams.remove(b)
    return out


def conference_order(st, c, wildcards=None):
    """(division ranks {div id: [teams]}, conference order: 4 division winners then the rest; wildcards=k stops after
    k wild cards, which is all the simulation needs)."""
    divs, winners, rest = {}, [], []
    for d in range(4 * c, 4 * c + 4):
        o = order(st, [i for i in range(32) if DIV_ID[i] == d], True, limit=None if wildcards is None else 1)
        divs[d] = o; winners.append(o[0]); rest += [i for i in range(32) if DIV_ID[i] == d and i != o[0]]
    return divs, order(st, winners, False) + order(st, rest, False, limit=wildcards)


def seeds(st):
    """{team index: seed 1-7} for both conferences."""
    seed = {}
    for c in (0, 1):
        for s, i in enumerate(conference_order(st, c, wildcards=3)[1], 1):
            seed[i] = s
    return seed


def load_availability(season, fetch=True, max_stale_days=STALE_DAYS, budget_s=FETCH_BUDGET_S, tries=3):
    """(Avail tables, fitted parameters) for the season, pulling this season's nflverse files when they are missing or
    more than 6 hours old, within budget_s seconds and `tries` attempts a file. A failed or rejected pull keeps the
    older files (availability.fetch swaps a file only after a complete download that passes its header and row
    checks): they are used, and the status says how old they are, unless one is missing or older than max_stale_days.
    Returns ((A, P), "on" or "on (stale: ...)") or (None, reason); with None, run() uses the flat QB_PTS rule and says
    so in its output and on stdout."""
    try:
        import availability as AV
        note = ""
        if fetch:
            st = AV.ensure(season, budget_s=budget_s, tries=tries)
            lim = f"; time limit of {budget_s:g} s reached" if st.get("timed_out") else ""
            if st["missing"]: return None, "download failed and no earlier copy of " + ", ".join(st["missing"]) + lim
            if st["failed"]:
                old = max(st["age_h"].get(f, 0.0) for f in st["failed"])
                if old > 24 * max_stale_days: return None, f"download failed and the last good copy is {old / 24:.0f} days old{lim}"
                note = f" (stale: download failed for {', '.join(st['failed'])}{lim}; using the copy from {old:.0f} hours ago)"
        A = AV.Avail([season - 1, season]); P = AV.load_params()
        if not any(k[0] == season for k in A.played) and len(A.snap):
            return None, f"no {season} snap counts"
        return (A, P), "on" + note
    except Exception as e:   # noqa: BLE001 - reported, never silent
        return None, f"error: {e}"


def avail_used(status):
    """True when the availability model priced the coming week (fresh or stale files); False means the flat rule."""
    return isinstance(status, str) and status.startswith("on")


def expected_margins(allg, season, done, left, avail=None, info_max=None, listed_max=None, carry=True):
    """Expected home margin of every game in `left`, before the simulation's noise: home edge + rating gap + rest, minus
    the home side's availability loss plus the away side's. sim.run and pick_record call this one function, so the
    posted line and its graded record use the same rule.

    avail=None: ratings on raw margins and the flat QB_PTS rule for a listed starter who is not the usual one (the line
    before the availability model). avail=(Avail, params): for the coming week's games (the earliest week in `left`),
    ratings fit on margins with each past game's measured losses added back (a rating describes the team with its
    regulars) and each side's expected loss from availability.py. Later weeks and the playoffs keep the flat rule on
    raw ratings: carrying absences past the next week did not pass the held-out test (whitepaper, Player availability).
    Returns {"r", "hfa", "r_raw", "hfa_raw", "m", "lh", "la", "detail", "past", "prior"}: lh/la are the sides' losses in
    points (positive = weaker), detail the per-side breakdown by group and player (coming week only)."""
    prior = prior_ratings(allg, season) if carry else None
    lam = LAM_TEAM if carry else PRIOR_LAM
    n = len(left); lh = np.zeros(n); la = np.zeros(n); detail = [None] * n; past = {}
    r0, h0 = margin_ratings(done, prior, lam)
    usual = usual_qb(done)
    first = int(left.week.min()) if n else 0
    now = np.zeros(n, bool)
    for k, x in enumerate(left.itertuples()):
        lh[k] = QB_PTS * qb_change(usual, x.home_team, getattr(x, "home_qb_id", None))
        la[k] = QB_PTS * qb_change(usual, x.away_team, getattr(x, "away_qb_id", None))
    r, hfa = r0, h0
    if avail is not None and n:
        import availability as AV
        A, P = avail
        now = (left.week == first).to_numpy()
        past, pre = AV.losses(A, P, season, done, left[now], info_max, listed_max)
        r, hfa = margin_ratings(done, prior, lam, y=AV.adjusted_margins(done, past))
        for k in np.where(now)[0]:
            d = pre[left.game_id.iloc[k]]; lh[k], la[k] = d["home"][0], d["away"][0]; detail[k] = d
    m = np.zeros(n)
    for k, x in enumerate(left.itertuples()):
        rr, hh = (r, hfa) if now[k] else (r0, h0)
        rest = np.clip(float(x.home_rest) - float(x.away_rest), -3, 3) if pd.notna(getattr(x, "home_rest", np.nan)) and pd.notna(getattr(x, "away_rest", np.nan)) else 0
        m[k] = (0 if x.location == "Neutral" else hh) + rr[IX[x.home_team]] - rr[IX[x.away_team]] + REST_PTS * rest - (lh[k] - la[k])
    return {"r": r, "hfa": hfa, "r_raw": r0, "hfa_raw": h0, "m": m, "lh": lh, "la": la, "detail": detail, "past": past, "prior": prior, "now": now}


def win_prob(r, hfa, h, a, neutral=False):
    return 0.5 * (1 + math.erf(((0 if neutral else hfa) + r[h] - r[a]) / SD_MARGIN / math.sqrt(2)))


def playoffs(seed_of, r, hfa, rng):
    """One playoff run. seed_of: {team index: seed}. Returns (conference champs [afc, nfc], champion)."""
    champs = []
    for c in (0, 1):
        by = {s: i for i, s in seed_of.items() if CONF_ID[i] == c}
        def play(hi, lo):  # higher seed hosts
            return hi if rng.random() < win_prob(r, hfa, hi, lo) else lo
        wc = [play(by[2], by[7]), play(by[3], by[6]), play(by[4], by[5])]
        pool = sorted([by[1]] + wc, key=lambda i: next(s for s, t in by.items() if t == i))
        sd = lambda i: next(s for s, t in by.items() if t == i)
        a = play(pool[0], pool[3]); b = play(pool[1], pool[2])
        hi, lo = (a, b) if sd(a) < sd(b) else (b, a)
        champs.append(play(hi, lo))
    f, n = champs
    champ = f if rng.random() < win_prob(r, hfa, f, n, neutral=True) else n
    return champs, champ


def run(games_csv, season=2026, S=10000, seed=7, upcoming_from=None, avail="auto"):
    """avail="auto": player availability when AVAIL is on and its data loads (else the flat QB_PTS rule, reported in
    the output's "availability" field); None: the flat rule; or an (Avail, params) pair."""
    rng = np.random.default_rng(seed)
    allg = pd.read_csv(games_csv, low_memory=False)
    g = allg[(allg.season == season) & (allg.game_type == "REG")].copy()
    g["done"] = g.home_score.notna() & g.away_score.notna()
    done, left = g[g.done], g[~g.done].sort_values(["week", "gameday", "gametime"]).reset_index(drop=True)
    status, shadow = "off", None
    if isinstance(avail, str):
        if AVAIL:
            avail, status = load_availability(season)
            if not avail_used(status): print(f"WARNING player availability {status}; using the flat quarterback rule")
            elif status != "on": print(f"WARNING player availability {status}")
        else:
            avail, status = None, "off (flat quarterback rule; sim.AVAIL is False)"
            if SHADOW and len(left):
                shadow = shadow_margins(allg, season, done, left)
    elif avail is not None:
        status = "on"
    E = expected_margins(allg, season, done, left, avail)
    tot = expected_totals(allg, season, done, left)
    r0, hfa = E["r_raw"], E["hfa_raw"]   # playoff games: raw ratings, as before (absences are not carried that far)

    # played games: wins, ties and points by opponent (the tiebreakers need them pairwise)
    W0 = np.zeros((32, 32)); T0 = np.zeros((32, 32)); PF0 = np.zeros((32, 32))
    for x in done.itertuples():
        h, a = IX[x.home_team], IX[x.away_team]
        PF0[h, a] += x.home_score; PF0[a, h] += x.away_score
        if x.home_score > x.away_score: W0[h, a] += 1
        elif x.home_score < x.away_score: W0[a, h] += 1
        else: T0[h, a] += 1; T0[a, h] += 1
    ties0 = T0.sum(1)
    hi = left.home_team.map(IX).to_numpy(int); ai = left.away_team.map(IX).to_numpy(int)
    GP = (W0 + W0.T + T0).sum(1) + np.bincount(np.r_[hi, ai], minlength=32)   # games each team plays this season
    wins = np.tile(W0.sum(1), (S, 1))

    # per-sim rating shocks (one per team), carried through every game of that simulated season
    shock = rng.normal(0, RATING_SD, (S, 32))
    G = len(left)
    hw = np.zeros((S, G), bool); M = np.zeros((S, G)); T = np.zeros((S, G))
    for k, x in enumerate(left.itertuples()):
        h, a = hi[k], ai[k]
        neutral = x.location == "Neutral"
        m = E["m"][k] + (shock[:, h] - shock[:, a])   # home edge, ratings, rest and availability (expected_margins)
        t = float(tot[k])
        if pd.notna(getattr(x, "wind", np.nan)) and x.roof not in ("dome", "closed"):
            t -= min(5.0, max(0.0, (x.wind - 12) * .25))
        if pd.notna(getattr(x, "temp", np.nan)) and x.roof not in ("dome", "closed"):
            t -= min(3.0, max(0.0, (40 - x.temp) * .08))
        t = float(np.clip(t, 34, 60))
        mm = rng.normal(m, SD_MARGIN); tt = np.maximum(rng.normal(t, SD_TOTAL, S), 20)   # one total per simulation (was a single draw shared by all)
        T[:, k] = tt; M[:, k] = mm
        homewin = mm > 0
        hw[:, k] = homewin
        wins[:, h] += homewin; wins[:, a] += ~homewin
    # simulated points for the tiebreak steps that use them: margin rounded (at least 1 for the winner), total split around it
    MR = np.where(hw, np.maximum(np.round(M), 1), np.minimum(np.round(M), -1))
    HP, AP = (T + MR) / 2, (T - MR) / 2

    def season_of(s):
        """Standings for simulated season s: played games plus this simulation's results (points built only if needed)."""
        W = W0.copy(); w = hw[s]
        np.add.at(W, (hi[w], ai[w]), 1); np.add.at(W, (ai[~w], hi[~w]), 1)
        def pf():
            P = PF0.copy(); np.add.at(P, (hi, ai), HP[s]); np.add.at(P, (ai, hi), AP[s]); return P
        return Standings(W, T0, pf)

    made = np.zeros((S, 32), bool); divw = np.zeros((S, 32), bool); s1 = np.zeros((S, 32), bool)
    conf = np.zeros((S, 32), bool); sb = np.zeros((S, 32), bool)
    for s in range(S):
        sd = seeds(season_of(s))
        for i, v in sd.items():
            made[s, i] = True; divw[s, i] = v <= 4; s1[s, i] = v == 1
        rr = r0 + shock[s]
        champs, champ = playoffs(sd, rr, hfa, rng)
        for c in champs: conf[s, c] = True
        sb[s, champ] = True

    out = {"teams": {}, "games": [], "S": S, "ratings": {t: float(r0[IX[t]]) for t in TEAMS}, "hfa": float(hfa),
           "availability": status, "ratings_full_strength": {t: float(E["r"][IX[t]]) for t in TEAMS}, "shadow": shadow}
    for t in TEAMS:
        i = IX[t]
        w = int(round(wins[:, i].mean()))
        out["teams"][t] = dict(proj_w=w, proj_l=int(GP[i]) - w - int(ties0[i]), proj_t=int(ties0[i]), proj_mean=float(wins[:, i].mean()),
                               playoffs=float(made[:, i].mean()), division=float(divw[:, i].mean()), seed1=float(s1[:, i].mean()),
                               conf=float(conf[:, i].mean()), sb=float(sb[:, i].mean()))
    for k, x in enumerate(left.itertuples()):
        h, a = IX[x.home_team], IX[x.away_team]
        win_h = hw[:, k]
        p = float(win_h.mean())
        fav = h if p >= .5 else a
        # most likely final score: modal (winner points, loser points) among simulated games the favorite won
        fw = win_h if fav == h else ~win_h
        tot, mar = T[fw, k], np.abs(M[fw, k])
        wpts, lpts = np.round((tot + mar) / 2).astype(int), np.round((tot - mar) / 2).astype(int)
        ok = (wpts > lpts) & (lpts >= 3) & (wpts != 1)
        pairs, counts = np.unique(np.c_[wpts[ok], lpts[ok]], axis=0, return_counts=True)
        mode = pairs[counts.argmax()] if len(pairs) else np.array([24, 20])
        swing = {}
        for tm, mine in ((h, win_h), (a, ~win_h)):
            sw = {}
            for nm_, arr in (("playoffs", made), ("division", divw), ("seed1", s1), ("sb", sb)):
                sw[nm_] = (float(arr[mine, tm].mean()) if mine.any() else 0.0, float(arr[~mine, tm].mean()) if (~mine).any() else 0.0)
            swing[TEAMS[tm]] = sw
        out["games"].append(dict(game_id=x.game_id, week=int(x.week), away=x.away_team, home=x.home_team, p_home=p,
                                 m_exp=float(E["m"][k]), loss_home=float(E["lh"][k]), loss_away=float(E["la"][k]),
                                 avail=_brief(E["detail"][k], avail),
                                 fav=TEAMS[fav], score=[int(mode[0]), int(mode[1])], margin_med=float(np.median(M[:, k])),
                                 total_med=float(np.median(T[:, k])), swing=swing))
    return out


def shadow_margins(allg, season, done, left):
    """The availability model's coming-week lines next to the flat rule's, for the shadow log. Never raises: any failure
    comes back as {"status": reason}."""
    try:
        av, st = load_availability(season, budget_s=SHADOW_BUDGET_S, tries=1)
        if av is None: return {"status": st}
        E1 = expected_margins(allg, season, done, left, av); E0 = expected_margins(allg, season, done, left, None)
        rows = []
        for k, x in enumerate(left.itertuples()):
            if not E1["now"][k]: continue
            rows.append({"game_id": x.game_id, "away": x.away_team, "home": x.home_team,
                         "away_qb": getattr(x, "away_qb_name", None), "home_qb": getattr(x, "home_qb_name", None),
                         "m_flat": round(float(E0["m"][k]), 2), "m_avail": round(float(E1["m"][k]), 2),
                         "loss_home": round(float(E1["lh"][k]), 2), "loss_away": round(float(E1["la"][k]), 2),
                         "avail": _brief(E1["detail"][k], av)})
        return {"status": st, "params": {k: av[1].get(k) for k in ("beta_qbflag", "beta_qbflag_bins", "beta_qb", "qb_flag_bins", "qb_n0", "qb_prior", "fit_seasons", "version")},
                "games": rows}
    except Exception as e:   # noqa: BLE001 - the shadow must never stop a post
        return {"status": f"error: {e}"}


def _brief(d, avail):
    """Per side: points lost by group and the missing players worth half a point or more (names from nflverse)."""
    if d is None: return None
    A = avail[0]
    return {side: {"loss": round(float(L), 2), "by": {g: round(float(v), 2) for g, v in by.items() if abs(v) >= 0.05},
                   "players": [(A.names.get(gs, A.inj_names.get(gs, gs)), grp, round(float(p), 2)) for gs, grp, p in sorted(who, key=lambda z: -abs(z[2])) if abs(p) >= 0.5]}
            for side, (L, by, who) in d.items()}


if __name__ == "__main__":
    import sys, time, json
    t0 = time.time()
    R = run(sys.argv[1] if len(sys.argv) > 1 else "nfl/raw/games.csv", S=int(sys.argv[2]) if len(sys.argv) > 2 else 2000)
    print(f"{time.time() - t0:.0f}s")
    for t, v in sorted(R["teams"].items(), key=lambda kv: -kv[1]["sb"])[:10]:
        print(t, f"{v['proj_w']}-{v['proj_l']}", f"PO {v['playoffs']:.0%} SB {v['sb']:.1%}")
    for gm in R["games"][:3]: print(gm["away"], gm["home"], round(gm["p_home"], 2), gm["score"])
