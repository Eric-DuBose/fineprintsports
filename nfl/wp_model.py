"""House NFL win probability (FP-WP), Dec 2026.  Methods: methods/nfl-house-win-probability.md

Train:   python nfl/wp_model.py train      fits on 2016-25 (late model 2006-25), validates on 2025 and 2026 (fit through the season before),
                                           writes data/house_wp.pkl and data/wp_validation.json
Apply:   import wp_model; wp_model.apply(pbp)  adds wp_h (offense, pre-snap), home_wp_h, home_wpa_h, wpa_h

Features, from the team with the ball (on kickoffs nflverse lists the receiving team):
  sd       score differential                    esd   sd + house EP of the snap (expected score differential)
  gsr/hsr  game / half seconds remaining         h2, ot  second half, overtime
  dtr      sd / exp(-4 * elapsed share)  (nflfastR's diff-time ratio)
  spt      pregame spread for the offense * exp(-4 * elapsed share)   (market prior that fades with the clock)
  down, ytg, yl, pto, dto, rko (offense receives the 2nd-half kickoff), ko (kickoff state)
Monotone constraints: win chance never goes down as sd, esd, dtr or spt go up.

Last 10 minutes of regulation (v3, Dec 27 2026): a second model, trained only on late snaps from 2006 on, takes over. It
adds four features (late_feats):
  pahead  chance the next score of the half leaves the offense ahead, counting a tie as half
  ptie    chance the next score of the half leaves the game tied
  slack   seconds left after the offense has kneeled away all the clock it can (below 0: it can run the game out)
  desp    seconds left, signed by who leads
From 12:00 to 10:00 the two models are blended, so the chart has no step. A leader who can kneel out the clock is set to KNEEL_WP.
Games of 2026 played before LATE_SINCE keep the model they were posted with.

Field goal tries (v3.1, Dec 29 2026) are not read off the trees. The chance before the kick is
P(make) * value after a make + P(miss) * value after a miss, both values from this same model (kick_value). The trees rated
a try too high for leaders, so a team's own made kick could lower its chance. Applies to games from KICK_SINCE on.

Late model, second fit (v3.2, Dec 29 2026). The late model was too high on third down for a team up 1 to 5 in field goal
range, so the play before a try cost too much. fit_late2 learns from the win chances that followed each snap as well as from
who won, with tries priced as above, and is an average of three fits with more detail. It is used when the offense leads;
tied and trailing teams keep the first fit. Applies to games from STEP_SINCE on.

Run down and kick (v3.3, Jan 1 2027). Inside 2:00, a team that is tied or down 1 or 2 can kneel until fourth down and then try
the field goal. Its chance is never below what that plan is worth (run_down_value). The trees rated those teams too low, most of
all in easy range with the clock nearly gone. Applies to games from RUN_SINCE on.
"""
import json, os, pickle, sys, pathlib
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

ROOT = pathlib.Path(__file__).resolve().parent
VAL = np.array([7, 3, 2, 0, -2, -3, -7])
FEATS = ["sd", "esd", "dtr", "spt", "spread", "el", "gsr", "hsr", "h2", "ot", "down", "ytg", "yl", "pto", "dto", "rko", "ko"]
MONO = [1 if f in ("sd", "esd", "dtr", "spt", "spread") else 0 for f in FEATS]
LATE_FEATS = FEATS + ["pahead", "ptie", "slack", "desp"]
LATE_MONO = MONO + [1, 0, 0, 0]
LATE_FULL, LATE_START = 600, 720     # late model alone from 10:00, blended in from 12:00 (it is trained on the last 12:00)
KNEEL_WP = .999                      # 2006-26: 1,553 games with a lead of 8 or less, all won
LATE_FROM = 2006                     # first training season of the late model (the full-game model starts in 2016)
LATE_SEASON, LATE_SINCE = 2026, "2026-12-28"
KICK_SINCE = "2026-12-28"
STEP_SINCE = "2026-12-29"
RUN_SINCE = "2027-01-01"
NO_KICK = 70          # yards; longest make since 2006 is 68, and the house curve still gives 29% at 70
STEP_LAMBDA = .9                    # fit_late2: weight on what came later in the game rather than on the next snap alone
LONG_KICK = 60                       # from here the make chance is the lower of the house curve and long_curve()
KICK_SECONDS = 4                     # a field goal try takes about 4 seconds off the clock
SCRIM = ["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"]
COLS = ["game_id", "play_id", "season", "home_team", "away_team", "posteam", "defteam", "game_half", "qtr", "down", "ydstogo",
        "yardline_100", "goal_to_go", "half_seconds_remaining", "game_seconds_remaining", "posteam_timeouts_remaining",
        "defteam_timeouts_remaining", "play_type", "score_differential", "posteam_score", "defteam_score", "spread_line", "home_opening_kickoff",
        "kickoff_attempt", "game_date", "home_score", "away_score", "result", "vegas_wp", "vegas_home_wp", "desc", "field_goal_attempt", "field_goal_result", "kick_distance"]


def state_rows(p):
    return p.posteam.notna() & ((p.down.notna() & p.play_type.isin(SCRIM)) | (p.kickoff_attempt == 1))


def feats(p, ep_m, ko_ep):
    X, ep, _ = _feats(p, ep_m, ko_ep)
    return X, ep


def _feats(p, ep_m, ko_ep):
    """feats() plus the next-score chances behind the expected points (one column per value in VAL)."""
    ko = (p.kickoff_attempt == 1).astype(int).values
    yl = np.where(ko == 1, 75, p.yardline_100.fillna(75)); down = np.where(ko == 1, 1, p.down.fillna(1)); ytg = np.where(ko == 1, 10, p.ydstogo.fillna(10))
    hsr = p.half_seconds_remaining.fillna(0).values.astype(float); h2 = (p.game_half != "Half1").astype(int).values
    X = pd.DataFrame({"yl": yl, "down": down, "ytg": ytg, "lytg": np.log1p(np.clip(ytg, 1, None)),
                      "g2g": np.where(ko == 1, 0, p.goal_to_go.fillna(0)), "hsr": hsr, "pto": p.posteam_timeouts_remaining.values,
                      "dto": p.defteam_timeouts_remaining.values, "h2": h2})
    ns = ep_m.predict_proba(X)
    ep = np.where(ko == 1, ko_ep, ns @ VAL)
    # score_differential is missing on kickoffs in nflverse: rebuild it from the running score
    sd = (p.posteam_score - p.defteam_score).values.astype(float)
    sd = np.where(np.isnan(sd), p.score_differential.values, sd)
    gsr = p.game_seconds_remaining.fillna(0).values.astype(float)
    ot = (p.qtr >= 5).astype(int).values
    el = np.where(ot == 1, 1.0, 1 - gsr / 3600)
    home = (p.posteam == p.home_team).values
    spread = np.where(home, p.spread_line.fillna(0), -p.spread_line.fillna(0))
    rko = np.where(h2 == 1, 0, (home & (p.home_opening_kickoff == 0)) | (~home & (p.home_opening_kickoff == 1))).astype(int)
    return pd.DataFrame({"sd": sd, "esd": sd + ep, "dtr": sd / np.exp(-4 * el), "spt": spread * np.exp(-4 * el), "spread": spread, "el": el, "gsr": gsr, "hsr": hsr,
                         "h2": h2, "ot": ot, "down": down, "ytg": ytg, "yl": yl, "pto": X.pto, "dto": X.dto, "rko": rko, "ko": ko}), ep, ns


def kneel_slack(X):
    """Seconds left after the offense kneels on every down before fourth: 3 seconds a kneel, plus 40 for each one the
    defense has no timeout to stop."""
    n = (4 - X["down"]).clip(lower=0)
    return X.gsr - (3 * n + 40 * (n - X.dto).clip(lower=0))


def late_feats(X, ns):
    """The late model's columns from feats()'s X and the next-score chances."""
    sd = X.sd.values[:, None] + VAL[None, :]
    tie = (ns * (sd == 0)).sum(1); ahead = (ns * (sd > 0)).sum(1) + .5 * tie
    s = X.sd.values
    in_reg2 = (X.ko == 0) & (X.h2 == 1) & (X.ot == 0)
    return X.assign(pahead=ahead, ptie=tie, slack=np.where(in_reg2, kneel_slack(X), 9999.0), desp=np.sign(s) * X.gsr.values)[LATE_FEATS]


def can_kneel_out(X):
    """The offense leads and can run out the clock. Only inside 2:00: before that the two-minute warning stops it. A kneel
    loses about a yard, so a team too close to its own goal line has no room to do it and keeps the model's number."""
    return ((X.sd > 0) & (X.ko == 0) & (X.h2 == 1) & (X.ot == 0) & (X["down"] < 4) & (X.gsr <= 120) & (kneel_slack(X) <= 0)
            & (100 - X.yl > 4 - X["down"])).values


def late_chance(W, F):
    """The late model's chance: the second fit when the offense leads, the first fit when it is tied or behind."""
    p = W["late"].predict_proba(F)[:, 1]; ahead = (F.sd > 0).values
    if W.get("late2") and ahead.any(): p[ahead] = np.mean([m.predict_proba(F[ahead])[:, 1] for m in W["late2"]], axis=0)
    return p


def predict(W, X, ns, old=None):
    """Offense's win chance from the pieces in house_wp.pkl. old: rows that keep the pre-v3 model (all of them if there is
    no late model in W)."""
    w = W["wp"].predict_proba(X[FEATS])[:, 1]
    if "late" not in W: return w
    share = np.where((X.h2 == 1) & (X.ot == 0), np.clip((LATE_START - X.gsr) / (LATE_START - LATE_FULL), 0, 1), 0.0)
    if old is not None: share = np.where(old, 0.0, share)
    use = share > 0
    if use.any():
        w[use] = (1 - share[use]) * w[use] + share[use] * late_chance(W, late_feats(X[use], ns[use]))
        k = use & can_kneel_out(X); w[k] = np.maximum(w[k], KNEEL_WP)
    return w


def _after_kick(s, made):
    """The snap after a field goal try, from the other team's side: a kickoff to them after a make, their ball where the
    kick was held (their 20 at worst) after a miss."""
    q = s.copy()
    q["posteam"], q["defteam"] = s.defteam, s.posteam
    q["posteam_score"], q["defteam_score"] = s.defteam_score, s.posteam_score + (3 if made else 0)
    q["posteam_timeouts_remaining"], q["defteam_timeouts_remaining"] = s.defteam_timeouts_remaining, s.posteam_timeouts_remaining
    for c in ("half_seconds_remaining", "game_seconds_remaining"): q[c] = (s[c] - KICK_SECONDS).clip(lower=0)
    q["kickoff_attempt"], q["play_type"] = (1, "kickoff") if made else (0, "run")
    q["yardline_100"] = 35.0 if made else 100 - np.maximum(s.yardline_100 + 7, 20)
    return q.assign(down=1.0, ydstogo=10.0, goal_to_go=0, score_differential=q.posteam_score - q.defteam_score)


def _new_half(s, receiver, pts, ot):
    """The kickoff that opens the second half or overtime. receiver: True where the kicking team of s gets the ball."""
    q = s.copy()
    q["posteam"], q["defteam"] = np.where(receiver, s.posteam, s.defteam), np.where(receiver, s.defteam, s.posteam)
    own = s.posteam_score + pts
    q["posteam_score"], q["defteam_score"] = np.where(receiver, own, s.defteam_score), np.where(receiver, s.defteam_score, own)
    left, tos = (600, 2) if ot else (1800, 3)
    return q.assign(qtr=5 if ot else 3, game_half="Overtime" if ot else "Half2", game_seconds_remaining=left, half_seconds_remaining=left,
                    posteam_timeouts_remaining=tos, defteam_timeouts_remaining=tos, kickoff_attempt=1, play_type="kickoff",
                    down=1.0, ydstogo=10.0, goal_to_go=0, score_differential=q.posteam_score - q.defteam_score)


def long_curve(p):
    """(intercept, slope) of a make chance that only falls with distance. The house curve flattens near 50% past 63 yards,
    where kickers made 13 of 41 (2019-26)."""
    f = p[(p.field_goal_attempt == 1) & p.kick_distance.notna()]
    m = LogisticRegression().fit(f[["kick_distance"]].values, (f.field_goal_result == "made").astype(int))
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def make_curve(m, cap=np.inf, long=None):
    """Make chance by distance: the house field goal model, flat past its low point (models.py); from LONG_KICK yards the
    lower of that and long, long_curve()'s pair."""
    def f(yards):
        d = np.minimum(yards, cap)
        p = m.predict_proba(np.c_[d, d ** 2])[:, 1]
        if long is None: return p
        return np.where(np.asarray(yards) >= LONG_KICK, np.minimum(p, 1 / (1 + np.exp(-(long[0] + long[1] * np.asarray(yards))))), p)
    return f


def is_try(p):
    return ((p.play_type == "field_goal") & p.down.notna()).values


def next_score_wins(p):
    """Overtime snaps where the defense has already had the ball, so a score that breaks a tie ends the game (every rule set
    since 2012). p: whole games, in game order."""
    ot = (p.qtr >= 5) & p.down.notna() & p.posteam.notna()
    out = np.zeros(len(p), bool); had = {}
    for i in np.flatnonzero(ot.values):
        g, a, b = p.game_id.iat[i], p.posteam.iat[i], p.defteam.iat[i]
        out[i] = b in had.setdefault(g, set()); had[g].add(a)
    return out


def kick_value(W, E, fg, s, sudden=None):
    """Kicking team's win chance before each field goal try in s (rows of the play-by-play). fg(yards): make chance.
    A try that ends the game is a win, a loss or an even split of who gets the ball first in overtime.
    sudden: next_score_wins() for these rows."""
    sudden = np.zeros(len(s), bool) if sudden is None else sudden
    if s.posteam_score.isna().any() or s.defteam_score.isna().any():   # keep the lead when a feed leaves the scores out
        gone = s.posteam_score.isna() | s.defteam_score.isna()
        s = s.assign(posteam_score=s.posteam_score.where(~gone, s.score_differential), defteam_score=s.defteam_score.where(~gone, 0))
    def value(q):
        X, _, ns = _feats(q, E, W["ko_ep"])
        return predict(W, X, ns)
    yes, no = np.ones(len(s), bool), np.zeros(len(s), bool)
    receives = np.where(s.posteam == s.home_team, s.home_opening_kickoff == 0, s.home_opening_kickoff == 1)
    out = []
    for pts in (3, 0):
        q = _after_kick(s, pts == 3); v = 1 - value(q)
        over = (q.half_seconds_remaining <= 0).values
        lead = (s.posteam_score + pts - s.defteam_score).values
        half, game = over & (s.qtr == 2).values, over & (s.qtr == 4).values
        if half.any():
            h = value(_new_half(s, receives, pts, False)); v = np.where(half, np.where(receives, h, 1 - h), v)
        if (game & (lead == 0)).any():
            v = np.where(game & (lead == 0), (value(_new_half(s, yes, pts, True)) + 1 - value(_new_half(s, no, pts, True))) / 2, v)
        v = np.where(game & (lead != 0), (lead > 0).astype(float), v)
        late_ot = (s.qtr >= 5).values & over                       # overtime clock out: the leader wins, a tie stays even
        v = np.where(late_ot, np.where(lead == 0, .5, lead > 0), v)
        out.append(np.where(sudden & (pts == 3) & (lead > 0), 1.0, v))
    p = fg(s.yardline_100.values.astype(float) + 18)
    return p * out[0] + (1 - p) * out[1]


def can_run_down(s, X):
    """Snaps run_down_value() covers: last 2:00 of regulation, tied or down 1 or 2 (a field goal takes the lead),
    any down. Fourth down is a penalty before the kick, a punt or a play from scrimmage; the try itself is priced by kick_value()."""
    return ((X.ot == 0) & (X.h2 == 1) & (X.ko == 0) & (X.gsr <= 120) & X.sd.between(-2, 0) & X["down"].between(1, 4)).values & (s.play_type != "field_goal").values


def run_down_value(W, E, fg, s, X):
    """Win chance of a plain plan: kneel on every down before fourth, a yard lost each time, then try the field goal with the time
    left (3 seconds at least). On fourth down, kick now. The defense uses a timeout on each kneel while it has one. Nobody makes a
    try longer than NO_KICK yards. s and X: the same rows, from can_run_down()."""
    n = (4 - X["down"]).values; t = np.maximum(kneel_slack(X).values, 3.0)
    return kick_value(W, E, lambda d: np.where(np.asarray(d) > NO_KICK, 0.0, fg(d)), s.assign(down=4.0, play_type="field_goal", yardline_100=np.minimum(s.yardline_100 + n, 99), game_seconds_remaining=t,
                                         half_seconds_remaining=t, defteam_timeouts_remaining=np.maximum(s.defteam_timeouts_remaining - n, 0)))


def posted_before(p, since):
    """2026 games played before since: they were posted with an earlier version and keep it, so a rebuild matches what was printed."""
    day = p.game_date if "game_date" in p else pd.Series(np.nan, index=p.index, dtype=object)
    if day.isna().any() and (ROOT / "raw/games.csv").exists():
        day = day.astype(object).fillna(p.game_id.map(pd.read_csv(ROOT / "raw/games.csv", low_memory=False).set_index("game_id").gameday))
    return (p.game_id.astype(str).str.startswith(f"{LATE_SEASON}_") & day.notna() & (day.astype(str) < since)).values


def stalled_before_try(p, keep_posted=None):
    """Snaps the recap does not list as a key swing: a play that cost the offense, with its own field goal try next. The model
    rates the snap before a try too high, so an ordinary incompletion can read as a drop of 10 points or more. A sack stays
    listed unless it came in the last 12:00 with the offense ahead by 1 to 5: 15 such sacks from 2019 to 2026 were overstated by
    6.2 points on average against nflverse's model [3.5, 8.6].
    p: whole games, in game order, after apply(). Games from before KICK_SINCE keep the list they were posted with."""
    if keep_posted is None: keep_posted = os.environ.get("FPWP_KEEP_POSTED", "1") != "0"
    s = p[p.home_wp_h.notna()]
    n = s.assign(is_try=is_try(s)).groupby("game_id")[["posteam", "is_try"]].shift(-1)
    lead = (s.posteam_score - s.defteam_score).fillna(s.score_differential)
    late_lead = (s.qtr == 4) & (s.game_seconds_remaining <= LATE_START) & lead.between(1, 5)
    sack = (s.sack.fillna(0) == 1) & ~late_lead if "sack" in s else False   # a listed sack: not a late one by a narrow leader
    out = pd.Series(False, index=p.index)
    out[s.index] = (n.is_try == True) & (n.posteam == s.posteam) & (s.wpa_h < 0) & ~is_try(s) & ~sack  # noqa: E712
    return out & ~posted_before(p, KICK_SINCE) if keep_posted else out


def label(p):
    r = p.home_score - p.away_score
    home = p.posteam == p.home_team
    return np.where(r == 0, np.nan, np.where(home, r > 0, r < 0).astype(float))


def fit(p, ep_m, ko_ep):
    s = p[state_rows(p)]
    X, _ = feats(s, ep_m, ko_ep); y = label(s); ok = ~np.isnan(y)
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=1.0,
                                       monotonic_cst=MONO, random_state=0)
    m.fit(X[ok], y[ok].astype(int))
    return m


def fit_late(p, ep_m, ko_ep):
    """The last-12:00 model. Fewer trees and a smaller leaf than fit(): these snaps are few and the situations specific.
    Inputs and settings were chosen on 2019-22. Using it only late, the kneel rule and the blend were settled after 2023-26
    had been scored, so the clean test is games from LATE_SINCE on (nfl/review/wp_late.py)."""
    s = p[state_rows(p)]
    s = s[(s.game_half == "Half2") & (s.game_seconds_remaining <= LATE_START)]
    X, _, ns = _feats(s, ep_m, ko_ep); y = label(s); ok = ~np.isnan(y)
    m = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=1000, l2_regularization=1.0,
                                       monotonic_cst=LATE_MONO, random_state=0, early_stopping=False)
    m.fit(late_feats(X, ns)[ok], y[ok].astype(int))
    return m


def later_value(game, home, v, y, lam=STEP_LAMBDA):
    """What fit_late2 learns, from the offense's side: (1 - lam) x the next snap's value + lam x the same thing one snap on,
    ending at the result. game, home (the offense is the home team), v (value) and y (won) in game order."""
    v, y = np.where(home, v, 1 - v), np.where(home, y, 1 - y); out = np.empty(len(v))
    for i in range(len(v) - 1, -1, -1):
        out[i] = y[i] if i == len(v) - 1 or game[i + 1] != game[i] else (1 - lam) * v[i + 1] + lam * out[i + 1]
    return np.where(home, out, 1 - out)


def fit_late2(p, W, ep_m, fg):
    """The late model again, trained on later_value() of the first fit's values (W, without late2) instead of only on who
    won. The settings were picked on 2019-22 and checked on 2023-26 (nfl/review/wp_step.py)."""
    r = state_rows(p) & (((p.qtr == 4) & (p.game_seconds_remaining <= LATE_START)) | (p.qtr >= 5))
    s = p[r]; X, _, ns = _feats(s, ep_m, W["ko_ep"]); v = predict(W, X, ns); k = is_try(s); y = label(s)
    v[k] = kick_value(W, ep_m, fg, s[k], next_score_wins(p)[r.values][k])
    t = later_value(s.game_id.values, (s.posteam == s.home_team).values, v, y)
    ok = (s.qtr == 4).values & ~np.isnan(y); F = late_feats(X, ns)[ok]; t = t[ok]
    XX = pd.concat([F, F]); yy = np.r_[np.ones(len(F)), np.zeros(len(F))].astype(int); w = np.r_[t, 1 - t]   # a soft label
    return [HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=600, l2_regularization=1.0, max_features=.4,
                                           monotonic_cst=LATE_MONO, random_state=i, early_stopping=False).fit(XX, yy, sample_weight=w) for i in range(3)]


def make_fg(p):
    """make_curve() fit on the tries in p, the way models.py fits the house one."""
    f = p[(p.field_goal_attempt == 1) & p.kick_distance.notna()]
    m = LogisticRegression().fit(np.c_[f.kick_distance, f.kick_distance ** 2], (f.field_goal_result == "made").astype(int))
    b1, b2 = m.coef_[0]
    return make_curve(m, float(-b1 / (2 * b2)) if b2 > 0 else np.inf, long_curve(p))


def kickoff_ep(p, ep_m):
    """Average house EP the receiving team has on its first snap after a non-onside kickoff (touchbacks included)."""
    from refresh import feats as ef
    p = p.reset_index(drop=True)
    ko = p.index[(p.kickoff_attempt == 1) & p.posteam.notna()]
    nxt = []
    for i in ko:
        j = i + 1
        while j < len(p) and j < i + 4 and not (p.loc[j, "down"] == 1 and p.loc[j, "game_id"] == p.loc[i, "game_id"]): j += 1
        if j < len(p) and p.loc[j, "down"] == 1 and p.loc[j, "posteam"] == p.loc[i, "posteam"]: nxt.append(j)
    q = p.loc[nxt]
    return float((ep_m.predict_proba(ef(q)) @ VAL).mean())


class NoSpread(ValueError):
    """A game has no pregame spread in the play-by-play or in raw/games.csv."""


def apply(p, models=None, missing="raise", keep_posted=None):
    """Adds wp_h, home_wp_h (pre-snap), home_wpa_h, wpa_h (offense's view) for every play. In place; returns p.
    The pregame spread is a model input. A game with no spread in the feed or in raw/games.csv is never scored as a
    pick'em (spread 0): missing="raise" raises NoSpread; missing="skip" leaves that game's win probability empty
    (recap.py then refuses to build it) and lists it in p.attrs["no_spread"], so one game cannot stop the others.
    keep_posted: 2026 games from before LATE_SINCE stay on the model they were posted with. validate.py turns this off
    (FPWP_KEEP_POSTED=0) so it grades today's model on every game."""
    if keep_posted is None: keep_posted = os.environ.get("FPWP_KEEP_POSTED", "1") != "0"
    W = models or pickle.load(open(ROOT / "data/house_wp.pkl", "rb"))
    HM = pickle.load(open(ROOT / "data/house_models.pkl", "rb")); E = HM["ep"]
    # p must already be in game order (refresh.chrono)
    if p.spread_line.isna().any() and (ROOT / "raw/games.csv").exists():   # live feed builds can lack the line
        gl = pd.read_csv(ROOT / "raw/games.csv").set_index("game_id").spread_line
        p["spread_line"] = p.spread_line.fillna(p.game_id.map(gl))
    bad = sorted(p.loc[p.spread_line.isna(), "game_id"].unique())
    if bad and missing == "raise":
        raise NoSpread(f"FP-WP: no pregame spread for {bad}")
    p.attrs["no_spread"] = bad
    s = state_rows(p) & ~p.game_id.isin(bad)
    p["wp_h"] = np.nan
    if s.any():
        fg, sudden = make_curve(HM["fg"], HM.get("fg_cap", np.inf), W.get("fg_long")), next_score_wins(p)
        first = posted_before(p, STEP_SINCE) if keep_posted else np.zeros(len(p), bool)
        for rows, w in ((s.values & first, {k: v for k, v in W.items() if k != "late2"}), (s.values & ~first, W)):
            if not rows.any(): continue
            X, _, ns = _feats(p[rows], E, w["ko_ep"])
            p.loc[rows, "wp_h"] = predict(w, X, ns, posted_before(p[rows], LATE_SINCE) if keep_posted else None)
            k = can_run_down(p[rows], X)
            if keep_posted: k &= ~posted_before(p[rows], RUN_SINCE)
            if k.any():
                i = p.index[rows][k]; p.loc[i, "wp_h"] = np.maximum(p.loc[i, "wp_h"], run_down_value(w, E, fg, p.loc[i], X[k]))
            k = rows & is_try(p)
            if keep_posted: k &= ~posted_before(p, KICK_SINCE)
            if k.any(): p.loc[k, "wp_h"] = kick_value(w, E, fg, p[k], sudden[k])
    home = p.posteam == p.home_team
    p["home_wp_h"] = np.where(home, p.wp_h, 1 - p.wp_h)
    p.loc[~s, "home_wp_h"] = np.nan
    p["home_wpa_h"] = 0.0
    for gid, g in p.groupby("game_id", sort=False):
        idx = g.index[g.home_wp_h.notna()]
        if not len(idx): continue
        final = g.home_score.iloc[0] - g.away_score.iloc[0]
        done = g.desc.astype(str).str.contains("END GAME").any()
        end = (1.0 if final > 0 else 0.0 if final < 0 else .5) if done else g.loc[idx[-1], "home_wp_h"]
        v = g.loc[idx, "home_wp_h"].values
        p.loc[idx, "home_wpa_h"] = np.append(v[1:], end) - v
    p["wpa_h"] = np.where(home, p.home_wpa_h, -p.home_wpa_h)
    return p


def metrics(y, w):
    y = np.asarray(y, float); w = np.clip(np.asarray(w, float), 1e-6, 1 - 1e-6)
    from sklearn.metrics import roc_auc_score
    bins = np.clip((w * 10).astype(int), 0, 9)
    cal = [[float(w[bins == b].mean()), float(y[bins == b].mean()), int((bins == b).sum())] for b in range(10) if (bins == b).any()]
    return {"brier": float(((w - y) ** 2).mean()), "logloss": float(-(y * np.log(w) + (1 - y) * np.log(1 - w)).mean()),
            "auc": float(roc_auc_score(y, w)), "calibration": cal, "n": int(len(y))}


def train():
    sys.path.insert(0, str(ROOT))
    E = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))["ep"]
    load = lambda y: pd.read_csv(ROOT / f"raw/pbp_{y}.csv.gz", low_memory=False, usecols=lambda c: c in COLS)
    from refresh import chrono
    P = {y: chrono(load(y)) for y in range(LATE_FROM, 2027)}
    out = {}
    for test, tr in ((2025, list(range(2016, 2025))), (2026, list(range(2016, 2026)))):
        T = pd.concat([P[y] for y in tr]); ko_ep = kickoff_ep(T, E)
        m = fit(T, E, ko_ep)
        s = P[test][state_rows(P[test])]
        W = {"wp": m, "late": fit_late(pd.concat([P[y] for y in range(LATE_FROM, test)]), E, ko_ep), "ko_ep": ko_ep, "feats": FEATS,
             "fg_long": long_curve(pd.concat([P[y] for y in range(test - 4, test)]))}
        W["late2"] = fit_late2(pd.concat([P[y] for y in range(LATE_FROM, test)]), W, E, make_fg(pd.concat([P[y] for y in range(test - 4, test)])))
        X, _, ns = _feats(s, E, ko_ep); y = label(s); ok = ~np.isnan(y) & s.vegas_wp.notna().values
        house = predict(W, X[ok], ns[ok])
        out[str(test)] = {"house": metrics(y[ok], house), "nflverse_vegas": metrics(y[ok], s.vegas_wp.values[ok]),
                          "start_of_game_mean_abs_gap_vs_vegas": float(np.abs(house - s.vegas_wp.values[ok])[X[ok].gsr.values >= 3590].mean()),
                          "trained_on": tr}
        print(test, {k: round(v, 4) for k, v in out[str(test)]["house"].items() if k != "calibration"},
              "vegas", {k: round(v, 4) for k, v in out[str(test)]["nflverse_vegas"].items() if k != "calibration"})
        if test == 2026:
            pickle.dump(W, open(ROOT / "data/house_wp.pkl", "wb"))
            out["ko_ep"] = ko_ep
    json.dump(out, open(ROOT / "data/wp_validation.json", "w"), indent=1)


if __name__ == "__main__":
    train()
