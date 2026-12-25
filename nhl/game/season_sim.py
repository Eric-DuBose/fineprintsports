"""NHL season simulation: the rest of the regular season and the playoffs, 10,000 times, from the house pregame model.

    OMP_NUM_THREADS=1 python3 nhl/game/season_sim.py                 # as of today's morning (games before today)
    OMP_NUM_THREADS=1 python3 nhl/game/season_sim.py --asof 2026-12-01
    OMP_NUM_THREADS=1 python3 nhl/game/season_sim.py --backtest      # past seasons (regular season, playoff series and rounds);
                                                                      # writes docs/whitepapers/review/nhl-season-sim-backtest.md

Paper: docs/whitepapers/nhl-season-simulation.md. Site-only (the /nhl/playoffs/ page and the team pages); nothing
posted reads it.

As of a date D (a morning: every game that started on an earlier date is final, nothing later is known):
  1. Win chance for every remaining game: pregame v3 as shipped (pregame_v3.SHIP, the five inputs), fit on every
     finished game before D, with each game's inputs computed from games before D only (results, shots and lineups
     of later games are hidden). Goalies and lineups are the model's own projections.
  2. Rating uncertainty: each run draws a shift for every team, delta ~ Normal(0, TAU^2) on the log-odds scale, and
     every game of that run uses k logit p + delta_home - delta_away, with k = sqrt(1 + pi TAU^2 / 4) so that the
     game's chance averaged over runs stays the model's. TAU was picked on past seasons (--backtest). A team's next
     game keeps the model's projected starter and lineup; later games use the team's goalie mix (last 20 starts) and
     its expected lineup (far_inputs).
  3. How a game ends: P(overtime or shootout) = logistic(a + b (p - 1/2)^2); the home side's chance to win once tied
     after 60 minutes = logistic(c + d logit p); a shootout share of games past regulation; regulation winning
     margins from their past frequencies. All fit on games before D (the model's walk-forward chances).
  4. Standings with the NHL's tiebreakers in order: points, regulation wins, regulation plus overtime wins, wins,
     points in head-to-head games between the tied clubs, goal differential, then a coin flip (goals for and the
     head-to-head odd-game rule are not modeled).
  5. Playoffs in the current format: top three in each division plus two wild cards per conference; division
     winners meet the wild cards (the better winner plays the second wild card), second meets third; best of seven,
     2-2-1-1-1, home ice to the better regular season. Playoff games use each team's strength (the model's
     xG, goalie and special-teams terms) plus home ice and the same run's shift, all times PO_SCALE (1: the backtest
     of 60 past series and of round odds found no shrinkage toward 50% that helps); no ties. A team with no regular-
     season game left is read at a placeholder game after its last one (placeholders()).
"""
import argparse, json, pathlib, sys
from datetime import date, timedelta
import numpy as np, pandas as pd
from scipy.special import expit, logit

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import pregame_v3 as V  # noqa: E402

ROOT = HERE.parents[1]
N_SIMS = 10000
SEED = 20262027
TAU = 0.20          # team shift sd, log odds (picked on 2022-23 to 2025-26, see --backtest)
PO_SCALE = 1.0      # playoff game log odds multiplier; 1 kept on 2021-22 to 2024-25 playoffs (see --backtest)
STRENGTH_FEATS = ("xg_gap", "gk_gap", "st_gap")   # the terms that describe a team rather than a night
DIV = {"Atlantic": ["BOS", "BUF", "DET", "FLA", "MTL", "OTT", "TBL", "TOR"],
       "Metropolitan": ["CAR", "CBJ", "NJD", "NYI", "NYR", "PHI", "PIT", "WSH"],
       "Central": ["CHI", "COL", "DAL", "MIN", "NSH", "STL", "UTA", "WPG"],
       "Pacific": ["ANA", "CGY", "EDM", "LAK", "SEA", "SJS", "VAN", "VGK"]}
CONF = {"Eastern": ["Atlantic", "Metropolitan"], "Western": ["Central", "Pacific"]}
ABBR = {**V.ID, 53: "UTA", 59: "UTA", 68: "UTA"}   # Arizona's games count for the Central slot Utah took over
MAX_MARGIN = 8


def teams_list():
    return [t for d in DIV.values() for t in d]


TEAMS = teams_list()
TI = {t: i for i, t in enumerate(TEAMS)}
DIV_OF = np.array([[i for i, (d, ts) in enumerate(DIV.items()) if t in ts][0] for t in TEAMS])
CONF_OF = np.array([0 if d < 2 else 1 for d in DIV_OF])


# ---------- inputs as of a morning ----------
def masked(B, D):
    """B (pregame_v3.build) with every game on or after D turned back into an unplayed game."""
    D = pd.Timestamp(D)
    G = B["G"].copy()
    late = G.day >= D
    G.loc[late, ["hg", "ag", "hw"]] = np.nan
    G.loc[late, "decision"] = ""
    G.loc[late, "state"] = "FUT"
    keep = set(G.gid[~late])
    return dict(G=G, sh=B["sh"][B["sh"].game_id.isin(keep)], LU=B["LU"][B["LU"].game_id.isin(keep)], sw=B.get("sw"))


def inputs(B, D, season=None):
    """Everything the simulation needs as of the morning of D: remaining games with the model's home win chance,
    the table so far, head-to-head points so far, team strengths and how games end. B from pregame_v3.build()."""
    D = pd.Timestamp(D)
    Bm = masked(B, D)
    G = Bm["G"]
    season = season or int(G[G.day <= D].season.max() if (G.day <= D).any() else G.season.min())
    Bm["G"] = G = placeholders(G, season, D)
    F = V.features_v3(Bm)
    model, n_train = V.fit(F, V.SHIP, before=D)
    S = G[(G.season == season) & (G.gid < PH_GID)].copy()
    S["H"] = S.h.map(ABBR); S["A"] = S.a.map(ABBR)
    done = S[S.hw.notna()]
    rest = S[S.hw.isna() & (S.day >= D)].copy()
    rest["p"] = model.predict(far_inputs(F, Bm, rest, D, model.feats).values) if len(rest) else []
    # walk-forward chances on earlier games, to fit how games end
    wf = V.walk_forward(F, V.SHIP, refit_days=7)
    hist = F.assign(p=wf)[wf.notna() & F.hw.notna() & (F.day < D)]
    ends = game_endings(hist)
    # strength per team: the model's team terms at the team's next game; a team with no regular-season game left is
    # read at a placeholder game after D (placeholders()), so its strength counts every game it played
    coef = model.coef_nat
    nxt = {}
    ph = G[G.gid >= PH_GID]
    for side, col in (("h", "H"), ("a", "A")):
        for gid, t in zip(list(rest.gid) + list(ph.gid), list(rest[col]) + list(ph[side].map(ABBR))):
            nxt.setdefault(t, (gid, side))
    # the goalie term uses the team's 20-start mix (as far_inputs does past the next game), not tonight's probable
    # starter, so a backup's start tonight does not swing the whole bracket (Model Reviewer finding 3, Dec 23 2026)
    mix = goalie_mix(F, Bm, rest)[1] if len(rest) else {}
    s_t = np.zeros(len(TEAMS))
    for t in TEAMS:
        if t in nxt:
            gid, side = nxt[t]
            tid = next((x for x in (G.loc[G.gid == gid, side].tolist()[:1])), None)
            def val(f):
                if f == "gk_gap" and tid in mix: return mix[tid]
                return float(F.loc[gid, {"xg_gap": "shr", "gk_gap": "gk", "st_gap": "st"}[f] + "_" + side])
            s_t[TI[t]] = sum(coef[f] * val(f) for f in STRENGTH_FEATS)
    s_t -= s_t.mean()
    return dict(asof=D.date().isoformat(), season=season, table=table(done), h2h=h2h(done), rest=rest[["gid", "day", "H", "A", "p"]].reset_index(drop=True),
                strength=s_t, home=float(model.intercept_nat), ends=ends, n_train=n_train, coef={k: float(v) for k, v in coef.items()},
                done=done, wf=wf, F=F)


PH_GID = 9_000_000_000   # placeholder game ids start here (never a real NHL id)


def placeholders(G, season, D):
    """G plus one unplayed placeholder game, dated after D and after the season's last game, for every team of `season`
    with no regular-season game left on or after D. features_v3 then gives each such team its inputs after every game
    it played (the playoff strengths at the end of a season, and the backtest of playoff series). Placeholders are never
    simulated: inputs() drops them from the schedule."""
    S = G[G.season == season]
    ids = sorted(set(S.h) | set(S.a))
    left = S[S.day >= D]
    need = [t for t in ids if not ((left.h == t) | (left.a == t)).any()]
    if not need:
        return G
    day = max(pd.Timestamp(D), S.day.max() + pd.Timedelta(days=1))
    if len(need) % 2: need = need + [next(t for t in ids if t not in need)]
    rows = [dict(gid=PH_GID + season % 10000 * 100 + i, season=season, day=day, t=pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=23),
                 h=need[2 * i], a=need[2 * i + 1], venue="", state="FUT", hg=np.nan, ag=np.nan, hw=np.nan, decision="")
            for i in range(len(need) // 2)]
    return pd.concat([G, pd.DataFrame(rows)], ignore_index=True).sort_values(["t", "gid"]).reset_index(drop=True)


GK_WINDOW = 20      # starts that set a team's goalie mix for games past its next one


def far_inputs(F, Bm, rest, D, feats):
    """The model's inputs for every remaining game. A team's next game keeps the model's own projection (likely
    starter, last lineup). Past it, nobody knows who dresses or starts, so: lineup gap 0 (the expected lineup), and the
    goalie input is the team's mix, each goalie's rating weighted by his share of the team's last GK_WINDOW starts.
    Without this, one night's scratches or a backup's start would be copied into all of a team's remaining games."""
    X = F.loc[rest.gid, feats].copy()
    first, mix = goalie_mix(F, Bm, rest)
    for i, (gid, h, a) in enumerate(zip(rest.gid, rest.h, rest.a)):
        hn, an = first[h] == gid, first[a] == gid
        if "lu_gap" in X:
            X.iat[i, X.columns.get_loc("lu_gap")] = (F.at[gid, "lu_d_h"] if hn else 0.0) - (F.at[gid, "lu_d_a"] if an else 0.0)
        if "gk_gap" in X:
            gh = F.at[gid, "gk_h"] if hn or h not in mix else mix[h]
            ga = F.at[gid, "gk_a"] if an or a not in mix else mix[a]
            X.iat[i, X.columns.get_loc("gk_gap")] = gh - ga
    return X


def goalie_mix(F, Bm, rest):
    """Each team's first remaining game, and its goalie input as a mix: each goalie's rating weighted by his share of
    the team's last GK_WINDOW starts (games past the next one, and the playoff strength, use it)."""
    first = {}
    for gid, h, a in zip(rest.gid, rest.h, rest.a):
        first.setdefault(h, gid); first.setdefault(a, gid)
    G, LU, sh = Bm["G"], Bm["LU"], Bm["sh"]
    Gi = G.set_index("gid")
    idx = V.goalie_rating(V.goalie_games(sh), G)
    st = LU[(LU.pos == "G") & (LU.starter == 1)].merge(G[["gid", "t", "season"]], left_on="game_id", right_on="gid")
    st = st[st.season == G[G.gid.isin(rest.gid)].season.max()].sort_values("t")
    mix = {}
    for team in set(rest.h) | set(rest.a):
        last = st[st.team_id == team].tail(GK_WINDOW)
        if last.empty: continue
        w = last.player_id.value_counts(normalize=True)
        ref = first[team]
        mix[team] = sum(wt * V.starter_rating(Gi, idx, {(ref, team): g})[(ref, team)] for g, wt in w.items()) * V.UNBLK_PER_GAME
    return first, mix


def game_endings(hist):
    """How a game ends, from earlier games with the model's walk-forward chance p: P(past regulation), the home win
    chance once past regulation, the shootout share, regulation winning margins."""
    from sklearn.linear_model import LogisticRegression
    ot = hist.decision.isin(["OT", "SO"]).values
    x1 = ((hist.p.values - 0.5) ** 2).reshape(-1, 1)
    m1 = LogisticRegression(C=1e6, max_iter=1000).fit(x1, ot)
    o = hist[ot]
    x2 = logit(np.clip(o.p.values, .01, .99)).reshape(-1, 1)
    m2 = LogisticRegression(C=1e6, max_iter=1000).fit(x2, o.hw.values)
    reg = hist[~ot]
    mg = (reg.hg - reg.ag).abs().clip(1, MAX_MARGIN).astype(int).value_counts(normalize=True).reindex(range(1, MAX_MARGIN + 1)).fillna(0)
    return dict(ot_a=float(m1.intercept_[0]), ot_b=float(m1.coef_[0, 0]), q_c=float(m2.intercept_[0]), q_d=float(m2.coef_[0, 0]),
                so=float((o.decision == "SO").mean()), margin=[float(v) for v in mg.values], n=int(len(hist)))


def table(done):
    """Season so far per team: gp, pts, rw, row, w, gd (shootout winner credited one goal, as in the NHL feed's score)."""
    t = {k: np.zeros(len(TEAMS)) for k in ("gp", "pts", "rw", "row", "w", "gd", "otl", "l", "gf", "ga")}
    for r in done.itertuples():
        h, a = TI[r.H], TI[r.A]
        hg, ag = float(r.hg), float(r.ag)
        for me, gf, ga in ((h, hg, ag), (a, ag, hg)):
            t["gp"][me] += 1; t["gd"][me] += gf - ga; t["gf"][me] += gf; t["ga"][me] += ga
            if gf > ga:
                t["w"][me] += 1; t["pts"][me] += 2
                if r.decision == "REG": t["rw"][me] += 1
                if r.decision != "SO": t["row"][me] += 1
            elif r.decision in ("OT", "SO"):
                t["otl"][me] += 1; t["pts"][me] += 1
            else:
                t["l"][me] += 1
    return t


def h2h(done):
    """Points each team took off each other team so far: M[i, j] = points i earned in games against j."""
    M = np.zeros((len(TEAMS), len(TEAMS)))
    for r in done.itertuples():
        h, a = TI[r.H], TI[r.A]
        if r.hg > r.ag: M[h, a] += 2; M[a, h] += r.decision in ("OT", "SO")
        else: M[a, h] += 2; M[h, a] += r.decision in ("OT", "SO")
    return M


# ---------- the simulation ----------
OUT = ("HR", "HO", "AO", "AR")   # home in regulation, home past regulation, away past regulation, away in regulation


def draws(n_games, n, seed):
    rng = np.random.default_rng(seed)
    return dict(delta=rng.standard_normal((n, len(TEAMS))), u=rng.random((n, n_games)), so=rng.random((n, n_games)),
                mg=rng.random((n, n_games)), tie=rng.random((n, len(TEAMS))), po=rng.random((n, 15, 1)))


def stretch(tau):
    """E[logistic(l + d)] for d ~ N(0, 2 tau^2) is about logistic(l / k) with k = sqrt(1 + pi 2 tau^2 / 8)."""
    return float(np.sqrt(1 + np.pi * 2 * tau ** 2 / 8))


def outcome_probs(p, e):
    """Per game: probabilities of the four endings from the home win chance p (any shape)."""
    pot = expit(e["ot_a"] + e["ot_b"] * (p - 0.5) ** 2)
    q = expit(e["q_c"] + e["q_d"] * logit(np.clip(p, 1e-4, 1 - 1e-4)))
    hr = np.clip(p - pot * q, 1e-6, None)
    ar = np.clip((1 - p) - pot * (1 - q), 1e-6, None)
    ho, ao = pot * q, pot * (1 - q)
    s = hr + ho + ao + ar
    return hr / s, ho / s, ao / s, ar / s


def simulate(I, n=N_SIMS, seed=SEED, tau=TAU, playoffs=True, R=None, po_scale=None):
    """Run the rest of the season n times (force() then fixes one game's ending in the same runs: common random
    numbers, so a difference is that game's effect and not simulation noise). Returns per-run arrays: pts, final order inside the league, playoff seed, division and conference place, rounds."""
    rest, e = I["rest"], I["ends"]
    g = len(rest)
    R = R or draws(g, n, seed)
    hi, ai = rest.H.map(TI).values, rest.A.map(TI).values
    # the shifts make each game's chance, averaged over runs, closer to 50% than the model's (a logistic of a normal);
    # stretching the log odds by the probit-approximation factor keeps that average at the model's chance
    lp = logit(np.clip(rest.p.values.astype(float), 1e-4, 1 - 1e-4)) * stretch(tau)
    dl = R["delta"] * tau
    p = expit(lp[None, :] + dl[:, hi] - dl[:, ai]) if g else np.zeros((n, 0))
    hr, ho, ao, ar = outcome_probs(p, e)
    u = R["u"]
    res = np.where(u < hr, 0, np.where(u < hr + ho, 1, np.where(u < hr + ho + ao, 2, 3))).astype(np.int8)
    so = R["so"] < e["so"]
    cm = np.cumsum(e["margin"]); cm = cm / cm[-1]
    margin = 1 + (R["mg"][:, :, None] > cm[None, None, :-1]).sum(2)
    hw = res <= 1
    hpts = np.where(hw, 2, np.where(res == 2, 1, 0)); apts = np.where(~hw, 2, np.where(res == 1, 1, 0))
    hgd = np.where(res == 0, margin, np.where(res == 1, 1, np.where(res == 2, -1, -margin)))
    oneh = np.zeros((g, len(TEAMS))); oneh[np.arange(g), hi] = 1
    onea = np.zeros((g, len(TEAMS))); onea[np.arange(g), ai] = 1
    T = I["table"]
    add = lambda xh, xa: xh @ oneh + xa @ onea
    pts = T["pts"] + add(hpts, apts)
    w = T["w"] + add(hw * 1.0, ~hw * 1.0)
    rw = T["rw"] + add((res == 0) * 1.0, (res == 3) * 1.0)
    row = T["row"] + add(((res == 0) | ((res == 1) & ~so)) * 1.0, ((res == 3) | ((res == 2) & ~so)) * 1.0)
    gd = T["gd"] + add(hgd * 1.0, -hgd * 1.0)
    comp = dict(pts=pts, w=w, rw=rw, row=row, gd=gd, res=res, so=so, margin=margin, hi=hi, ai=ai, R=R, dl=dl, tau=tau,
                po_scale=PO_SCALE if po_scale is None else po_scale)
    return finish(I, comp, playoffs)


def finish(I, c, playoffs=True):
    key = c["pts"] * 1e9 + c["rw"] * 1e7 + c["row"] * 1e5 + c["w"] * 1e3
    val = key + tiebreak(key, c["gd"], I, c["res"], c["hi"], c["ai"], c["R"]["tie"])
    out = dict(pts=c["pts"], w=c["w"], rw=c["rw"], val=val, res=c["res"], comp=c)
    out.update(seeding(val))
    if playoffs:
        out.update(bracket(out, I, c["dl"], c["R"]["po"], c["tau"], c.get("po_scale", PO_SCALE)))
    return out


def force(I, base, k, ending):
    """The same runs as `base` (a simulate() result) with game k's ending fixed: only the two teams' totals change."""
    c = base["comp"]
    h, a = c["hi"][k], c["ai"][k]
    old, new = c["res"][:, k], np.full(c["res"].shape[0], OUT.index(ending), np.int8)
    so, mg = c["so"][:, k], c["margin"][:, k]

    def parts(r):
        hw = r <= 1
        hp = np.where(hw, 2, np.where(r == 2, 1, 0)); ap = np.where(~hw, 2, np.where(r == 1, 1, 0))
        hg = np.where(r == 0, mg, np.where(r == 1, 1, np.where(r == 2, -1, -mg)))
        hrow = (r == 0) | ((r == 1) & ~so); arow = (r == 3) | ((r == 2) & ~so)
        return dict(pts=(hp, ap), w=(hw, ~hw), rw=(r == 0, r == 3), row=(hrow, arow), gd=(hg, -hg))
    po, pn = parts(old), parts(new)
    c2 = dict(c)
    for key in ("pts", "w", "rw", "row", "gd"):
        x = c[key].copy()
        x[:, h] += pn[key][0] * 1.0 - po[key][0]
        x[:, a] += pn[key][1] * 1.0 - po[key][1]
        c2[key] = x
    res = c["res"].copy(); res[:, k] = new; c2["res"] = res
    return finish(I, c2, playoffs=False)


def tiebreak(key, gd, I, res, hi, ai, tie):
    """Fraction in [0, 0.9] that orders teams level on points, RW, ROW and wins: head-to-head points among the tied
    clubs (this season so far plus this run), then goal differential, then a coin flip. Ties are rare, so this loops."""
    n, k = key.shape
    frac = np.zeros_like(key)
    srt = np.sort(key, axis=1)
    sims = np.where((srt[:, 1:] == srt[:, :-1]).any(1))[0]
    H0 = I["h2h"]
    pair = {}
    for j, (h, a) in enumerate(zip(hi, ai)):
        pair.setdefault((min(h, a), max(h, a)), []).append(j)
    for s in sims:
        row = key[s]
        vals, inv, cnt = np.unique(row, return_inverse=True, return_counts=True)
        for gi in np.where(cnt > 1)[0]:
            grp = np.where(inv == gi)[0]
            hp = np.zeros(len(grp))
            for x, i in enumerate(grp):
                for j in grp:
                    if i == j: continue
                    hp[x] += H0[i, j]
                    for gidx in pair.get((min(i, j), max(i, j)), []):
                        r = res[s, gidx]; home_is_i = hi[gidx] == i
                        mine = (2 if r <= 1 else (1 if r == 2 else 0)) if home_is_i else (2 if r >= 2 else (1 if r == 1 else 0))
                        hp[x] += mine
            order = np.lexsort((tie[s, grp], gd[s, grp], hp))   # ascending: last = best
            frac[s, grp[order]] = np.arange(len(grp)) / len(grp) * 0.9
    return frac


def seeding(val):
    """Per run: division place (1-8), conference place (1-16), league place (1-32), and playoff seed code per team:
    0 = out, 1-3 = division place in a playoff spot, 4 = first wild card, 5 = second wild card."""
    n = val.shape[0]
    lg = np.argsort(np.argsort(-val, axis=1), axis=1) + 1
    divp = np.zeros_like(lg); confp = np.zeros_like(lg); seed = np.zeros_like(lg)
    for d in range(4):
        idx = np.where(DIV_OF == d)[0]
        divp[:, idx] = np.argsort(np.argsort(-val[:, idx], axis=1), axis=1) + 1
    for c in range(2):
        idx = np.where(CONF_OF == c)[0]
        confp[:, idx] = np.argsort(np.argsort(-val[:, idx], axis=1), axis=1) + 1
        top = divp[:, idx] <= 3
        seed[:, idx] = np.where(top, divp[:, idx], 0)
        rest_val = np.where(top, -np.inf, val[:, idx])
        wr = np.argsort(np.argsort(-rest_val, axis=1), axis=1) + 1
        seed[:, idx] = np.where(~top & (wr <= 2), 3 + wr, seed[:, idx])
    return dict(lg=lg, divp=divp, confp=confp, seed=seed)


SCHED = np.array([1, 1, 0, 0, 1, 0, 1], bool)   # 2-2-1-1-1: games at the higher seed's rink


def series_win(ph, pa):
    """Chance the team with home ice wins a best of seven, given its chance to win a home game (ph) and a road game (pa)."""
    st = {(0, 0): np.ones_like(ph)}
    win = np.zeros_like(ph)
    for gno in range(7):
        q = ph if SCHED[gno] else pa
        nxt = {}
        for (a, b), pr in st.items():
            for (a2, b2), pp in (((a + 1, b), pr * q), ((a, b + 1), pr * (1 - q))):
                if a2 == 4: win = win + pp
                elif b2 < 4: nxt[(a2, b2)] = nxt.get((a2, b2), 0) + pp
        st = nxt
    return win


def bracket(o, I, dl, po, tau=TAU, po_scale=PO_SCALE):
    """Four rounds per run. Returns rounds won per team (0 = lost in round 1, ... 4 = Stanley Cup)."""
    n = o["val"].shape[0]
    k_ = stretch(tau)
    s = I["strength"][None, :] * k_ + dl
    val = o["val"]
    wins = np.full(val.shape, -1, dtype=np.int8)    # -1 = missed the playoffs
    rows = np.arange(n)
    k = [0]

    def play(x, y):
        """x, y: team index per run. Home ice: better regular season. Returns the winner per run."""
        xh = val[rows, x] >= val[rows, y]
        top = np.where(xh, x, y); low = np.where(xh, y, x)
        d = s[rows, top] - s[rows, low]
        ph, pa = expit(po_scale * (k_ * I["home"] + d)), expit(po_scale * (-k_ * I["home"] + d))
        w = series_win(ph, pa)
        u = po[:, k[0], 0]; k[0] += 1
        return np.where(u < w, top, low)

    finalists = []
    for c in range(2):
        cidx = np.where(CONF_OF == c)[0]
        seed = o["seed"]
        def pick(code, divno=None):
            m = (seed == code) & (CONF_OF[None, :] == c)
            if divno is not None: m &= DIV_OF[None, :] == divno
            return m.argmax(1)
        d0, d1 = [d for d in range(4) if (DIV_OF == d).any() and CONF_OF[DIV_OF == d][0] == c]
        w0, w1 = pick(1, d0), pick(1, d1)
        best0 = val[rows, w0] >= val[rows, w1]
        wc1, wc2 = pick(4), pick(5)
        opp0 = np.where(best0, wc2, wc1); opp1 = np.where(best0, wc1, wc2)
        for t in np.where(CONF_OF == c)[0]:
            wins[:, t] = np.where(seed[:, t] > 0, 0, -1)
        r1 = [play(w0, opp0), play(pick(2, d0), pick(3, d0)), play(w1, opp1), play(pick(2, d1), pick(3, d1))]
        for x in r1: wins[rows, x] = 1
        r2 = [play(r1[0], r1[1]), play(r1[2], r1[3])]
        for x in r2: wins[rows, x] = 2
        cf = play(r2[0], r2[1]); wins[rows, cf] = 3
        finalists.append(cf)
    champ = play(finalists[0], finalists[1]); wins[rows, champ] = 4
    return dict(rounds=wins)


# ---------- summaries ----------
def summary(I, o):
    pts, seed, rounds = o["pts"], o["seed"], o.get("rounds")
    out = {}
    for t in TEAMS:
        i = TI[t]
        q = np.percentile(pts[:, i], [10, 50, 90])
        d = dict(playoffs=float((seed[:, i] > 0).mean()), division=float((o["divp"][:, i] == 1).mean()),
                 conference=float((o["confp"][:, i] == 1).mean()), presidents=float((o["lg"][:, i] == 1).mean()),
                 pts=float(pts[:, i].mean()), p10=float(q[0]), p50=float(q[1]), p90=float(q[2]),
                 seeds=[float((seed[:, i] == k).mean()) for k in range(6)],
                 confp=[float((o["confp"][:, i] == k).mean()) for k in range(1, 17)])
        if rounds is not None:
            d.update(r2=float((rounds[:, i] >= 1).mean()), r3=float((rounds[:, i] >= 2).mean()),
                     final=float((rounds[:, i] >= 3).mean()), cup=float((rounds[:, i] >= 4).mean()))
        out[t] = d
    return out


def run(B, D, n=N_SIMS, seed=SEED, tau=TAU):
    I = inputs(B, D)
    o = simulate(I, n, seed, tau)
    return I, o, summary(I, o)


# ---------- rooting guide ----------
def rooting(I, n=N_SIMS, seed=SEED, tau=TAU, day=None):
    """For the next game day: each game's four endings forced in turn (same draws otherwise), every team's playoff
    chance under each. Returns (day, [{gid, H, A, p, probs: {ending: chance}, odds: {ending: {team: playoff %}}}])."""
    rest = I["rest"]
    if not len(rest): return None, [], {}
    day = day or rest.day.min()
    base = simulate(I, n, seed, tau, playoffs=False)
    games = []
    for k in np.where(rest.day == day)[0]:
        r = rest.iloc[k]
        pr = outcome_probs(np.array([r.p]), I["ends"])
        odds = {}
        for o_ in OUT:
            sim = force(I, base, int(k), o_)
            odds[o_] = {t: float((sim["seed"][:, TI[t]] > 0).mean()) for t in TEAMS}
        games.append(dict(gid=int(r.gid), H=r.H, A=r.A, p=float(r.p), probs={o_: float(v[0]) for o_, v in zip(OUT, pr)}, odds=odds))
    return pd.Timestamp(day).date().isoformat(), games, {t: float((base["seed"][:, TI[t]] > 0).mean()) for t in TEAMS}


# ---------- backtest ----------
BT_SEASONS = [20222023, 20232024, 20242025, 20252026]
BT_DATES = ["11-15", "12-23", "02-01", "03-15"]
BT_TAUS = [0.0, 0.1, 0.2, 0.3, 0.4]


def final_truth(B, season):
    G = B["G"]; S = G[G.season == season].copy()
    S["H"] = S.h.map(ABBR); S["A"] = S.a.map(ABBR)
    I = dict(table=table(S), h2h=h2h(S), rest=S.iloc[:0].assign(p=[]), ends=dict(so=0.3, margin=[1.0] + [0.0] * (MAX_MARGIN - 1)))
    rng = np.zeros((1, len(TEAMS)))
    key = I["table"]["pts"] * 1e9 + I["table"]["rw"] * 1e7 + I["table"]["row"] * 1e5 + I["table"]["w"] * 1e3
    val = key[None, :] + tiebreak(key[None, :], I["table"]["gd"][None, :], I, np.zeros((1, 0), np.int8), np.array([], int), np.array([], int), np.full((1, 32), .5))
    sd = seeding(val)
    return dict(pts=I["table"]["pts"], playoffs=(sd["seed"][0] > 0).astype(float), division=(sd["divp"][0] == 1).astype(float))


def backtest(B, n=4000):
    """Regular season (BT_SEASONS) and playoff rounds (every season in PLAYOFF_CSV) from the same mornings."""
    rows, naive, rounds = [], [], []
    po_seasons = playoff_seasons()
    for season in sorted(set(BT_SEASONS) | set(po_seasons)):
        truth = final_truth(B, season)
        won = playoff_truth(B, season) if season in po_seasons else None
        y0 = season // 10000
        for md in BT_DATES:
            D = f"{y0 + (md < '07')}-{md}"
            I = inputs(B, D, season)
            R = draws(len(I["rest"]), n, SEED)
            gp = I["table"]["gp"]; left = np.array([((I["rest"].H == t) | (I["rest"].A == t)).sum() for t in TEAMS])
            if won is not None:
                rounds += round_odds(I, R, n, season, D, won)
            if season not in BT_SEASONS:
                print(season, D, "done (playoff rounds only)", flush=True)
                continue
            for tau in BT_TAUS:
                o = simulate(I, n, SEED, tau, playoffs=False, R=R)
                pp = (o["seed"] > 0).mean(0); pdv = (o["divp"] == 1).mean(0)
                lo, hi = np.percentile(o["pts"], 10, axis=0), np.percentile(o["pts"], 90, axis=0)
                rows.append(dict(season=season, asof=D, tau=tau, brier=float(np.mean((pp - truth["playoffs"]) ** 2)),
                                 ll=float(-np.mean(truth["playoffs"] * np.log(np.clip(pp, 1e-3, 1)) + (1 - truth["playoffs"]) * np.log(np.clip(1 - pp, 1e-3, 1)))),
                                 brier_div=float(np.mean((pdv - truth["division"]) ** 2)),
                                 mae=float(np.mean(np.abs(o["pts"].mean(0) - truth["pts"]))),
                                 cover=float(np.mean((truth["pts"] >= lo) & (truth["pts"] <= hi))), left=float(left.mean()),
                                 pp=pp.tolist(), y=truth["playoffs"].tolist()))
            # baselines: home ice only (every game a coin flip with home ice), and points pace
            Ic = dict(I, rest=I["rest"].assign(p=float(expit(I["home"]))))
            oc = simulate(Ic, n, SEED, 0.0, playoffs=False, R=R)
            ppc = (oc["seed"] > 0).mean(0)
            pace = I["table"]["pts"] / np.maximum(gp, 1) * (gp + left)
            naive.append(dict(season=season, asof=D, brier_coin=float(np.mean((ppc - truth["playoffs"]) ** 2)),
                              mae_coin=float(np.mean(np.abs(oc["pts"].mean(0) - truth["pts"]))),
                              mae_pace=float(np.mean(np.abs(pace - truth["pts"])))))
            print(season, D, "done", flush=True)
    return pd.DataFrame(rows), pd.DataFrame(naive), pd.DataFrame(rounds)


# ---------- playoff backtest ----------
PLAYOFF_CSV = HERE / "data/playoff_series.csv"
BT_PO_SCALES = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0]
BT_PO_NOISE = [0.2, 0.4]
_GH = np.polynomial.hermite_e.hermegauss(41)


def playoff_seasons():
    return sorted(pd.read_csv(PLAYOFF_CSV).season.unique().tolist()) if PLAYOFF_CSV.exists() else []


def final_val(B, season):
    """Final regular-season standings value per team (points, then the tiebreakers), as in finish()."""
    G = B["G"]; S = G[(G.season == season) & G.hw.notna()].copy()
    S["H"] = S.h.map(ABBR); S["A"] = S.a.map(ABBR)
    T = table(S)
    key = T["pts"] * 1e9 + T["rw"] * 1e7 + T["row"] * 1e5 + T["w"] * 1e3
    return key + tiebreak(key[None, :], T["gd"][None, :], dict(h2h=h2h(S)), np.zeros((1, 0), np.int8), np.array([], int), np.array([], int), np.full((1, 32), .5))[0]


def playoff_truth(B, season):
    """Rounds won per team (-1 missed, 0 lost in round 1, ... 4 Stanley Cup) from PLAYOFF_CSV. Checks the file against
    the regular-season games on disk first: the eight first-round pairings must be exactly the ones the final standings
    give (seeding() and the bracket rules), and each later round must hold the previous round's winners. Raises on a
    mismatch, so a typo in the file cannot reach a backtest."""
    P = pd.read_csv(PLAYOFF_CSV); P = P[P.season == season]
    val = final_val(B, season)
    seed = seeding(val[None, :])["seed"][0]
    want = set()
    for c in range(2):
        d0, d1 = [d for d in range(4) if CONF_OF[DIV_OF == d][0] == c]
        pick = lambda code, dv=None: next(i for i in range(len(TEAMS)) if CONF_OF[i] == c and seed[i] == code and (dv is None or DIV_OF[i] == dv))
        w0, w1 = pick(1, d0), pick(1, d1); best0 = val[w0] >= val[w1]
        for x, y in ((w0, pick(5) if best0 else pick(4)), (w1, pick(4) if best0 else pick(5)), (pick(2, d0), pick(3, d0)), (pick(2, d1), pick(3, d1))):
            want.add(frozenset((TEAMS[x], TEAMS[y])))
    got = set(frozenset(x) for x in zip(P[P["round"] == 1].winner, P[P["round"] == 1].loser))
    if got != want:
        raise ValueError(f"{PLAYOFF_CSV.name} {season}: first round {sorted(map(sorted, got))} is not what the standings give {sorted(map(sorted, want))}")
    for r in (2, 3, 4):
        if set(P[P["round"] == r - 1].winner) != set(P[P["round"] == r].winner) | set(P[P["round"] == r].loser):
            raise ValueError(f"{PLAYOFF_CSV.name} {season}: round {r} teams are not round {r - 1}'s winners")
    won = np.where(seed > 0, 0, -1)
    for x in P.itertuples(): won[TI[x.winner]] = max(won[TI[x.winner]], x.round)
    return won


def series_prob(ds, home, tau=TAU, po_scale=PO_SCALE):
    """Chance the team with home ice wins a best of seven, as bracket() plays it, averaged over the run shifts: ds is
    the strength gap (home-ice team minus the other), home the model's home-ice log odds. Exact up to 41-point
    Gauss-Hermite quadrature over delta_top - delta_low ~ N(0, 2 tau^2)."""
    k = stretch(tau); ds = np.asarray(ds, float); home = np.asarray(home, float); out = 0.0
    for x, w in zip(_GH[0], _GH[1] / _GH[1].sum()):
        m = k * ds + x * np.sqrt(2) * tau
        out = out + w * series_win(expit(po_scale * (m + k * home)), expit(po_scale * (m - k * home)))
    return out


def round_odds(I, R, n, season, D, won):
    """One morning: chance of winning at least r rounds (r = 1..4) per team under each playoff scale and two
    baselines, with the regular season run once (same draws) and only the bracket replayed."""
    base = simulate(I, n, SEED, playoffs=False, R=R)
    dl = base["comp"]["dl"]
    I0 = dict(I, strength=np.zeros(len(TEAMS)))
    variants = {f"scale {lam:g}": _replay(base, I, dl, R, lam) for lam in BT_PO_SCALES}
    eps = np.random.default_rng(SEED + 1).standard_normal(dl.shape)
    for sg in BT_PO_NOISE:       # extra strength drift between the morning and the playoffs, playoff games only
        variants[f"extra noise {sg:g}"] = _replay(base, I, dl + sg * eps, R, 1.0)
    variants["home ice only"] = _replay(base, I0, dl * 0, R, 1.0)
    oc = simulate(dict(I0, rest=I["rest"].assign(p=float(expit(I["home"])))), n, SEED, 0.0, R=R)
    variants["coin-flip season"] = oc["rounds"]
    out = []
    for v, rd in variants.items():
        for r in range(1, 5):
            p = (rd >= r).mean(0); y = (won >= r).astype(float)
            out.append(dict(season=season, asof=D, v=v, r=r, p=p, y=y))
    return out


def _replay(base, I, dl, R, lam):
    return bracket(base, I, dl, R["po"], TAU, lam)["rounds"]


def series_backtest(B):
    """Every past playoff series, scored from the morning after that regular season ended (placeholders() gives every
    team its strength after all of its games): the model's pre-series chance for the home-ice team under each playoff
    scale, plus the two baselines."""
    G = B["G"]; rows = []
    for season in playoff_seasons():
        playoff_truth(B, season)
        D = (G[(G.season == season) & G.hw.notna()].day.max() + pd.Timedelta(days=1)).date().isoformat()
        I = inputs(B, D, season)
        val = final_val(B, season)
        for x in pd.read_csv(PLAYOFF_CSV).query("season == @season").itertuples():
            a, b = TI[x.winner], TI[x.loser]
            top, low = (a, b) if val[a] >= val[b] else (b, a)
            rows.append(dict(season=season, round=x.round, top=TEAMS[top], low=TEAMS[low], y=float(top == a), ds=float(I["strength"][top] - I["strength"][low]),
                             home=I["home"], games=x.winner_wins + x.loser_wins))
        print(season, "series", D, flush=True)
    S = pd.DataFrame(rows)
    for lam in BT_PO_SCALES:
        S[f"scale {lam:g}"] = series_prob(S.ds.values, S.home.values, TAU, lam)
    S["home ice only"] = series_prob(0 * S.ds.values, S.home.values, 0.0, 1.0)
    S["coin flips"] = 0.5
    return S


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _boot(d, cl=None, B=20000, seed=SEED):
    """Mean of d with a 95% bootstrap interval; resamples whole clusters when cl is given."""
    d = np.asarray(d, float); rng = np.random.default_rng(seed)
    if cl is None:
        m = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    else:
        u = np.unique(cl); g = [np.where(cl == c)[0] for c in u]
        m = np.array([d[np.concatenate([g[j] for j in rng.integers(0, len(u), len(u))])].mean() for _ in range(B)])
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def _loso(score, units, cols):
    """Leave one season out: for each season, the column with the lowest mean score on the other seasons. score: a
    DataFrame of per-unit losses with a season column. Returns (per-unit loss of the picked columns, picks)."""
    out = pd.Series(np.nan, index=score.index); picks = {}
    for s in sorted(units.unique()):
        tr = units != s
        b = min(cols, key=lambda c: score.loc[tr, c].mean()); picks[int(s)] = b
        out[~tr] = score.loc[~tr, b]
    return out, picks


def playoff_report(S, RD):
    """Markdown lines for the playoff sections of the backtest report."""
    scales = [f"scale {lam:g}" for lam in BT_PO_SCALES]
    cur = f"scale {PO_SCALE:g}"
    y = S.y.values
    L = pd.DataFrame({c: _ll(S[c].values, y) for c in scales + ["home ice only", "coin flips"]})
    L["season"] = S.season.values
    seasons = sorted(S.season.unique())
    span = f"{seasons[0] // 10000}-{str(seasons[0] % 10000)[2:]} to {seasons[-1] // 10000}-{str(seasons[-1] % 10000)[2:]}"
    lines = ["", "## Playoff series", "",
             f"Every series of the {len(seasons)} playoffs from {span} ({len(S)} series, results in "
             "`nhl/game/data/playoff_series.csv`, checked against the standings on disk: every first-round pairing is the "
             "one the final regular-season table gives). Each series is scored from the morning after that regular "
             "season ended, with every team's strength after all of its games: the model's chance that the team with home "
             "ice wins, averaged over the run shifts as `bracket()` plays it. Playoff scale: every playoff game's log "
             "odds multiplied by this number (1 = the regular-season chance; 0 = every game a coin flip). Home ice only: "
             "both teams even, home ice as fit on the regular season. Coin flips: every series 50%.", "",
             f"The home-ice team won {S.y.mean():.1%} of these series.", "",
             "| Model | Log loss | Brier | Mean chance, home-ice team | Highest chance |", "|---|---|---|---|---|"]
    for c in ["coin flips", "home ice only"] + scales:
        lines.append(f"| {c}{' (shipped)' if c == cur else ''} | {L[c].mean():.4f} | {np.mean((S[c] - y) ** 2):.4f} | {S[c].mean():.1%} | {S[c].max():.1%} |")
    tot = np.array([L[c].sum() for c in scales]); grid = np.array(BT_PO_SCALES)
    inside = grid[tot - tot.min() <= 1.92]
    lo_s, picks = _loso(L, L.season, scales)
    lines += ["", f"Best scale on all {len(S)} series: {grid[tot.argmin()]:g}. Values within the 95% likelihood interval (log "
              f"likelihood within 1.92 of the best, on this grid): {inside.min():g} to {inside.max():g}"
              f"{' (the top of the grid)' if inside.max() == grid.max() else ''}. "
              f"Leave one season out, the scale picked on the other seasons: "
              + ", ".join(f"{s // 10000}-{str(s % 10000)[2:]} {v.split()[1]}" for s, v in picks.items()) + ".", "",
              "Paired differences in log loss per series against the shipped scale (negative = better than shipped), "
              "with 95% bootstrap intervals over series and over whole seasons:", "",
              "| Against the shipped model | Difference | 95% interval, series | 95% interval, seasons |", "|---|---|---|---|"]
    for nm, d in [("leave one season out", lo_s.values - L[cur].values)] + [(c, L[c].values - L[cur].values) for c in scales if c != cur] + \
            [("home ice only", L["home ice only"].values - L[cur].values), ("coin flips", L["coin flips"].values - L[cur].values)]:
        m, a, b = _boot(d); _, ca, cb = _boot(d, L.season.values, B=4000)
        lines.append(f"| {nm} | {m:+.4f} | {a:+.4f} to {b:+.4f} | {ca:+.4f} to {cb:+.4f} |")
    fav = np.maximum(S[cur], 1 - S[cur]); yf = np.where(S[cur] >= .5, y, 1 - y)
    cal = pd.DataFrame(dict(b=pd.cut(fav, [.5, .6, .7, 1.0001], right=False), p=fav, y=yf)).groupby("b", observed=True).agg(n=("y", "size"), p=("p", "mean"), y=("y", "mean"))
    lines += ["", "Calibration at the shipped scale (the model's favorite in each series):", "",
              "| Favorite's chance | Series | Mean chance | Favorite won |", "|---|---|---|---|"]
    lines += [f"| {b} | {int(r.n)} | {r.p:.1%} | {r.y:.1%} |" for b, r in cal.iterrows()]
    by_r = []
    for nm, m in (("first round", S["round"] == 1), ("later rounds", S["round"] > 1)):
        by_r.append(f"{nm} ({int(m.sum())} series): " + ", ".join(f"scale {lam:g} {L.loc[m.values, f'scale {lam:g}'].mean():.4f}" for lam in (0.5, 1.0, 1.5))
                    + f", coin flips {L.loc[m.values, 'coin flips'].mean():.4f}")
    lines += ["", "Log loss by round: " + "; ".join(by_r) + "."]
    # rounds from in-season mornings
    if len(RD):
        RD = RD.assign(ll=[_ll(p, y_).mean() for p, y_ in zip(RD.p, RD.y)], br=[float(np.mean((p - y_) ** 2)) for p, y_ in zip(RD.p, RD.y)],
                       top=[float(np.max(p)) for p in RD.p])
        rs = sorted(RD.season.unique())
        lines += ["", "## Playoff rounds and the Cup from in-season mornings", "",
                  f"The same four mornings per season as above, {len(rs)} seasons with playoff results ({len(rs) * 4} mornings; "
                  "2021-22 runs on a model fit on that season's games alone). Each morning plays the rest of the regular "
                  "season once (4,000 runs, the same draws) and replays the bracket under each playoff scale. Extra noise: the "
                  "scale stays 1 and every team gets a second shift, sd 0.2 or 0.4, for its playoff games only (the case that "
                  "a December rating says less about April than TAU allows). Scored per team: "
                  "won round 1, won round 2, reached and won the conference final, won the Cup (yes or no), against what "
                  "happened. Scale 0 is the every-series-50/50 baseline (the model's regular season, then coin-flip series). Home "
                  "ice only: the model's regular season, then both teams even in every series with home ice. Coin-flip "
                  "season: every remaining regular-season game and every playoff game a coin flip with home ice. Log loss "
                  "averaged over 32 teams and the mornings; Brier in brackets.", "",
                  "| Model | Won round 1 | Won round 2 | Won conference final | Won the Cup | All four | Top team's Cup chance (avg) |", "|---|---|---|---|---|---|---|"]
        noise = [f"extra noise {sg:g}" for sg in BT_PO_NOISE]
        order = ["coin-flip season", "home ice only"] + scales + noise
        for v in order:
            d = RD[RD.v == v]
            cells = [f"{d[d.r == r].ll.mean():.4f} ({d[d.r == r].br.mean():.4f})" for r in range(1, 5)]
            lines.append(f"| {v}{' (shipped)' if v == cur else ''} | " + " | ".join(cells) + f" | {d.ll.mean():.4f} | {d[d.r == 4].top.mean():.1%} |")
        K = RD.pivot_table(index=["season", "asof"], columns="v", values="ll", aggfunc="mean")
        lo_r, picks_r = _loso(K.reset_index(), K.reset_index().season, scales)
        lo_r.index = K.index
        cl = K.index.get_level_values(0).values
        lines += ["", "Leave one season out, the scale picked on the other seasons' mornings: "
                  + ", ".join(f"{s // 10000}-{str(s % 10000)[2:]} {v.split()[1]}" for s, v in picks_r.items()) + ".", "",
                  "Paired differences against the shipped scale, log loss per team and round, averaged per morning "
                  "(negative = better than shipped), 95% bootstrap intervals over mornings and over whole seasons:", "",
                  "| Against the shipped model | Difference | 95% interval, mornings | 95% interval, seasons |", "|---|---|---|---|"]
        for nm, d in [("leave one season out", lo_r.values - K[cur].values)] + [(c, K[c].values - K[cur].values) for c in scales + noise if c != cur] + \
                [("home ice only", K["home ice only"].values - K[cur].values), ("coin-flip season", K["coin-flip season"].values - K[cur].values)]:
            m, a, b = _boot(d); _, ca, cb = _boot(d, cl, B=4000)
            lines.append(f"| {nm} | {m:+.5f} | {a:+.5f} to {b:+.5f} | {ca:+.5f} to {cb:+.5f} |")
        sel = RD[(RD.v == cur) & (RD.r == 4)]
        p = np.concatenate(sel.p.values); yy = np.concatenate(sel.y.values)
        cal = pd.DataFrame(dict(b=pd.cut(p, [0, .02, .05, .1, .2, 1.0001], right=False), p=p, y=yy)).groupby("b", observed=True).agg(n=("y", "size"), p=("p", "mean"), y=("y", "mean"))
        lines += ["", "Calibration of Cup chances at the shipped scale (team-mornings pooled):", "",
                  "| Cup chance | Team-mornings | Mean chance | Won the Cup |", "|---|---|---|---|"]
        lines += [f"| {b} | {int(r.n)} | {r.p:.1%} | {r.y:.1%} |" for b, r in cal.iterrows()]
        sel = RD[(RD.v == cur)]
        p = np.concatenate(sel.p.values); yy = np.concatenate(sel.y.values)
        cal = pd.DataFrame(dict(b=pd.cut(p, [0, .05, .1, .2, .35, .5, .7, 1.0001], right=False), p=p, y=yy)).groupby("b", observed=True).agg(n=("y", "size"), p=("p", "mean"), y=("y", "mean"))
        lines += ["", "All four round events pooled:", "", "| Chance | Team-rounds | Mean chance | Happened |", "|---|---|---|---|"]
        lines += [f"| {b} | {int(r.n)} | {r.p:.1%} | {r.y:.1%} |" for b, r in cal.iterrows()]
        top = []
        for (s, d), g in RD[RD.v == cur].groupby(["season", "asof"]):
            p = g[g.r == 4].p.iloc[0]; i = int(np.argmax(p))
            top.append(f"| {s} | {d} | {TEAMS[i]} | {p[i]:.1%} | {int(sum(y_[i] for y_ in g.y))} |")
        lines += ["", "The model's Cup favorite on each morning (rounds won: 0 = out in round 1 or missed the playoffs, 4 = Cup):", "",
                  "| Season | As of | Favorite | Cup chance | Rounds won |", "|---|---|---|---|---|"] + top
    lines += ["", "Series within a playoff year share teams, and mornings within a season share the same playoffs, so the "
              "season-level intervals are the honest ones. With four playoffs they are wide."]
    return lines


def backtest_report(B, path):
    R, N, RD = backtest(B)
    S = series_backtest(B) if playoff_seasons() else pd.DataFrame()
    return write_report(R, N, RD, S, path)


def write_report(R, N, RD, S, path):
    by = R.groupby("tau")[["brier", "ll", "brier_div", "mae", "cover"]].mean()
    best = float(by.ll.idxmin())
    # calibration of playoff chances at the chosen tau, pooled
    sel = R[R.tau == best]
    pp = np.concatenate(sel.pp.values); y = np.concatenate(sel.y.values)
    bins = [0, .05, .2, .4, .6, .8, .95, 1.0001]
    cal = pd.DataFrame(dict(pp=pp, y=y)).assign(b=lambda d: pd.cut(d.pp, bins, right=False)).groupby("b", observed=True).agg(n=("y", "size"), mean_pred=("pp", "mean"), observed=("y", "mean"))
    per = sel.set_index(["season", "asof"])[["brier", "mae", "cover", "left"]].join(N.set_index(["season", "asof"]))
    lines = ["# NHL season simulation: backtest", "",
             f"Generated by `python3 nhl/game/season_sim.py --backtest` ({n_label()}). Each row reruns the simulation as of that "
             "morning using only games played before it (results, shots and lineups of later games hidden), then compares "
             "with how the season ended. 4,000 runs per point here; the site uses 10,000.", "",
             "## Choosing the rating uncertainty (TAU)", "",
             "Averages over 16 season-dates (4 seasons x 4 dates). Brier and log loss: playoff spot (32 teams per date). "
             "MAE: expected final points against actual. Cover: share of teams whose final points fell inside the 80% range.", "",
             "| TAU | Brier, playoffs | Log loss, playoffs | Brier, division | Points MAE | 80% range cover |", "|---|---|---|---|---|---|"]
    lines += [f"| {t:.1f} | {r.brier:.4f} | {r.ll:.4f} | {r.brier_div:.4f} | {r.mae:.2f} | {r.cover:.1%} |" for t, r in by.iterrows()]
    lines += ["", f"Lowest log loss: TAU = {best:.1f}. The shipped value is `TAU = {TAU}` in nhl/game/season_sim.py.", "",
              f"## Every date at TAU = {best:.1f}, with baselines", "",
              "Coin flip: every remaining game a coin flip with home ice (the same OT, tiebreak and playoff rules), added to "
              "the real standings so far. It is a standings-aware baseline, not a flat 50% guess for every team: a flat "
              "50% would score a Brier of 0.25 on every date. Pace: each team keeps its points per game.", "",
              "| Season | As of | Games left (avg) | Brier | Brier, coin flip | Points MAE | MAE, coin flip | MAE, pace | 80% cover |", "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {s} | {d} | {r.left:.0f} | {r.brier:.4f} | {r.brier_coin:.4f} | {r.mae:.2f} | {r.mae_coin:.2f} | {r.mae_pace:.2f} | {r.cover:.0%} |" for (s, d), r in per.iterrows()]
    lines += ["", f"Averages: Brier {per.brier.mean():.4f} against {per.brier_coin.mean():.4f} for the coin-flip schedule; points MAE "
              f"{per.mae.mean():.2f} against {per.mae_coin.mean():.2f} (coin flip) and {per.mae_pace.mean():.2f} (pace).", "",
              f"## Calibration of playoff chances at TAU = {best:.1f} (all {len(pp)} team-dates pooled)", "",
              "| Predicted | Teams | Mean predicted | Made the playoffs |", "|---|---|---|---|"]
    lines += [f"| {b} | {int(r.n)} | {r.mean_pred:.1%} | {r.observed:.1%} |" for b, r in cal.iterrows()]
    lines += ["", "Team-dates within a season are not independent (the same 32 teams, four dates), so read the bins as a check, "
              "not a test."]
    if len(S):
        lines += playoff_report(S, RD)
    pathlib.Path(path).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return R, N, RD, S


def n_label():
    return f"seed {SEED}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof"); ap.add_argument("--n", type=int, default=N_SIMS); ap.add_argument("--backtest", action="store_true")
    A = ap.parse_args()
    B = V.build()
    if A.backtest:
        backtest_report(B, ROOT / "docs/whitepapers/review/nhl-season-sim-backtest.md")
        sys.exit()
    D = A.asof or date.today().isoformat()
    I, o, S = run(B, D, A.n)
    print(f"as of {D}: {len(I['rest'])} games left, {I['n_train']} training games, strengths sd {I['strength'].std():.3f}, home {I['home']:.3f}")
    for t, d in sorted(S.items(), key=lambda kv: -kv[1]["playoffs"]):
        print(f"{t} playoffs {d['playoffs']:6.1%} div {d['division']:6.1%} cup {d['cup']:5.1%} pts {d['pts']:5.1f} ({d['p10']:.0f}-{d['p90']:.0f})")
