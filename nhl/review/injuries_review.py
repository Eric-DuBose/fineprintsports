"""Injuries, lineups and goalie availability in NHL pregame v3 (Eric, Dec 12: "how much do our models factor in
current injuries and each missing player's contribution?"). Results: docs/whitepapers/review/nhl-injuries.md.
Run from the repo root, in order (about 10 minutes on 4 cores; out-of-sample xG cache built first if missing):

    OMP_NUM_THREADS=1 python3 nhl/review/injuries_review.py values   # part 1: which skater stats predict a lineup change
    OMP_NUM_THREADS=1 python3 nhl/review/injuries_review.py build    # features: 6 variants x 3 input modes
    OMP_NUM_THREADS=1 python3 nhl/review/injuries_review.py wf       # walk-forward predictions
    OMP_NUM_THREADS=1 python3 nhl/review/injuries_review.py report   # every table in the review note

Variants (nhl/game/availability.py): skater value kind v3 (individual xG + .5 x assists), toi (ice time, fit to xG
differential) or blend; lineup reference last10 (v3) or season (the lineup behind the team's xG rating).
Input modes, each scored by a model trained on actual inputs (as production does):
  actual  who dressed and who started (the backtest v3 was accepted on);
  last    last game's lineup and the projected goalie (production through Dec 12: slate() got no lineups or starters);
  news    what an injury report would have said by late morning (availability.sim_news): IR-type absences and
          returns known, healthy scratches and day-to-day calls unknown; goalies reported out are not projected;
  conf    news lineups plus the confirmed (actual) starting goalies: production once a confirmed-starter source runs;
  newsrep news, with a reported absence filled at replacement level instead of by the most frequent spare.
Development seasons 2022-23 to 2024-25 choose; 2025-26 and 2026-27 test. Intervals: 95% bootstrap over game dates.
Writes only under $NHL_REVIEW_OUT (default /tmp/nhl-review)/injuries.
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("NHL_REVIEW_OUT", "/tmp/nhl-review")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "game"))
import numpy as np, pandas as pd
from multiprocessing import Pool
import pregame_v3 as V
import availability as AV

TMP = os.environ["NHL_REVIEW_OUT"] + "/injuries"
SE = [20222023, 20232024, 20242025, 20252026, 20262027]
DEV, TEST = [20222023, 20232024, 20242025], [20252026, 20262027]
KINDS, REFS, MODES = ("v3", "toi", "blend"), ("last10", "season"), ("actual", "last", "news", "conf", "newsrep")
KEEP = ["season", "day", "hw", "n_h", "n_a", "h", "a", "gk_id_h", "gk_id_a", "lu_h", "lu_a", "lu_d_h", "lu_d_a",
        "xg_gap", "gk_gap", "st_gap", "lu_gap", "b2b_gap", "miss_gap"]


def _scratches():
    return pd.concat([pd.read_csv(f) for f in sorted(V.DATA.glob("scratches_*.csv.gz"))], ignore_index=True)


# ---------- part 1: skater values ----------
def values():
    """Within team-season regressions: does a change in the summed (pre-game) rates of the 18 dressed skaters predict
    the team's 5v5 xG differential, for, and against? Forward by season (fit on earlier seasons, score the next)."""
    import common as C
    from sklearn.linear_model import LinearRegression, Ridge
    import scipy.sparse as sps
    B = V.build(C.oos_shots()); G, LU, sh = B["G"], B["LU"], B["sh"]
    L = V.team_inputs(G, sh, V.P)
    sk = V.player_values(LU, sh, G, V.P)
    extra = LU[LU.pos != "G"].set_index(["game_id", "player_id"])[["blocks", "hits", "plus_minus"]]
    for c in extra.columns:
        sk[c] = extra[c].reindex(list(zip(sk.gid, sk.player_id))).values
    sk = AV.toi_rates(sk, V.P)
    g = sk.groupby(["player_id", "season"]); K, W = V.P["pv_k"], V.P["pv_w"]
    for c in ("blocks", "hits", "plus_minus"):           # same shrinkage toward the season-position mean
        mu = sk.groupby(["season", "isd"])[c].transform("mean")
        tot = g[c].agg(["sum", "size"]); lv, lg = tot["sum"].to_dict(), tot["size"].to_dict()
        pk = list(zip(sk.player_id, sk.season - 10001))
        sk["r_" + c] = ((g[c].cumsum() - sk[c]) + W * np.array([lv.get(k, 0.0) for k in pk]) + K * mu) / (
            sk.c_gp + W * np.array([lg.get(k, 0) for k in pk]) + K)
    sk["off"] = sk.v
    feats = ["off", "r_toi", "r_blocks", "r_hits", "r_plus_minus"]
    for f in feats:
        sk[f + "_F"] = sk[f] * (1 - sk.isd); sk[f + "_D"] = sk[f] * sk.isd
    cols = [f + s for f in feats for s in ("_F", "_D")]
    T = sk.groupby(["gid", "team_id"])[cols].sum(); T["n"] = sk.groupby(["gid", "team_id"]).size()
    Li = L.set_index(["gid", "team"])
    for c in ("x5", "x5_a", "done", "season"):
        T[c] = Li[c].reindex(T.index).values
    T = T[(T.n == 18) & T.done.astype(bool)].reset_index()
    T["y"] = T.x5 - T.x5_a; T["off"] = T.off_F + T.off_D
    ts = T.season.astype(str) + "_" + T.team_id.astype(str)
    D = T.copy()
    for c in cols + ["off", "y", "x5", "x5_a"]:
        D[c] = T[c] - T.groupby(ts)[c].transform("mean")
    SETS = {"v3 offense (ixG + .5 A)": ["off"], "ice time F/D": ["r_toi_F", "r_toi_D"],
            "offense + ice time": ["off_F", "off_D", "r_toi_F", "r_toi_D"],
            "+ blocks, hits, plus-minus": cols}
    seas = sorted(D.season.unique()); lines = []
    lines.append("| Skater value | Target | OOS R2 (x1000) | Corr by season 2022-23..2026-27 |\n|---|---|---|---|")
    for tgt, lab in (("y", "xG differential"), ("x5", "xG for"), ("x5_a", "xG against")):
        for name, X in SETS.items():
            sse = sse0 = 0; cs = []
            for s in seas[1:]:
                tr, te = D.season < s, D.season == s
                m = LinearRegression(fit_intercept=False).fit(D.loc[tr, X], D.loc[tr, tgt])
                pr = m.predict(D.loc[te, X]); yy = D.loc[te, tgt].values
                sse += ((yy - pr) ** 2).sum(); sse0 += (yy ** 2).sum(); cs.append(np.corrcoef(pr, yy)[0, 1])
            lines.append(f"| {name} | {lab} | {1000 * (1 - sse / sse0):+.2f} | {' / '.join(f'{c:+.3f}' for c in cs)} |")
    # bootstrap the R2 gain of ice time over v3 offense (xG differential), team-season clusters
    preds = {}
    for name in ("v3 offense (ixG + .5 A)", "ice time F/D"):
        pr = np.full(len(D), np.nan)
        for s in seas[1:]:
            tr, te = (D.season < s).values, (D.season == s).values
            pr[te] = LinearRegression(fit_intercept=False).fit(D.loc[tr, SETS[name]], D.loc[tr, "y"]).predict(D.loc[te, SETS[name]])
        preds[name] = pr
    ok = ~np.isnan(preds["ice time F/D"]); yy = D.y.values[ok]
    d_se = (yy - preds["ice time F/D"][ok]) ** 2 - (yy - preds["v3 offense (ixG + .5 A)"][ok]) ** 2
    cl = ts.values[ok]; u = np.unique(cl); idx = {c: np.where(cl == c)[0] for c in u}; rng = np.random.default_rng(3)
    bs = [np.concatenate([d_se[idx[c]] for c in rng.choice(u, len(u))]).sum() / (yy ** 2).sum() for _ in range(1000)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    lines.append(f"\nIce time minus v3 offense, OOS R2 gain on xG differential (x1000): {-1000 * d_se.sum() / (yy ** 2).sum():+.2f} "
                 f"[{-1000 * hi:+.2f}, {-1000 * lo:+.2f}] (team-season bootstrap)")
    # player-level ridge (with-or-without-you) on top of ice time
    pid = {p_: j for j, p_ in enumerate(sk.player_id.unique())}
    rowid = {k: i for i, k in enumerate(zip(T.gid, T.team_id))}
    s2 = sk[[k in rowid for k in zip(sk.gid, sk.team_id)]]
    r = np.array([rowid[k] for k in zip(s2.gid, s2.team_id)]); c_ = s2.player_id.map(pid).values
    Xc = sps.csr_matrix((np.ones(len(r)), (r, c_)), shape=(len(T), len(pid)))
    tsr = ts.values; rr_, cc_, vv_ = [], [], []
    for t_ in np.unique(tsr):                              # dress indicators, demeaned within team-season
        rows = np.where(tsr == t_)[0]
        sub = Xc[rows].toarray(); m_ = sub.mean(0); nz = np.nonzero(m_)[0]
        blk = sub[:, nz] - m_[nz]
        rr_.append(np.repeat(rows, len(nz))); cc_.append(np.tile(nz, len(rows))); vv_.append(blk.ravel())
    Xd = sps.csr_matrix((np.concatenate(vv_), (np.concatenate(rr_), np.concatenate(cc_))), shape=Xc.shape)
    for a in (300, 1000, 3000):
        sse = sse0 = sseb = 0
        for s in seas[1:]:
            tr, te = (D.season < s).values, (D.season == s).values
            base = LinearRegression(fit_intercept=False).fit(D.loc[tr, ["r_toi_F", "r_toi_D"]], D.y[tr])
            pb_tr, pb_te = base.predict(D.loc[tr, ["r_toi_F", "r_toi_D"]]), base.predict(D.loc[te, ["r_toi_F", "r_toi_D"]])
            m = Ridge(alpha=a, fit_intercept=False).fit(Xd[tr], D.y.values[tr] - pb_tr)
            yy2 = D.y.values[te]; pr = pb_te + m.predict(Xd[te])
            sse += ((yy2 - pr) ** 2).sum(); sseb += ((yy2 - pb_te) ** 2).sum(); sse0 += (yy2 ** 2).sum()
        lines.append(f"\nPlayer ridge (penalty {a}) on top of ice time: OOS R2 x1000 {1000 * (1 - sse / sse0):+.2f} "
                     f"vs ice time alone {1000 * (1 - sseb / sse0):+.2f}")
    betas = AV.lineup_betas(sk, L)
    lines.append("\nFitted betas by season (fit on earlier seasons): " + "; ".join(
        f"{s}: F {b[0]:.4f}, D {b[1]:.4f} xG diff per minute, offense {b[2]:.3f}" for s, b in betas.items()))
    os.makedirs(TMP, exist_ok=True)
    open(f"{TMP}/values.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


# ---------- part 2: features ----------
def _build_one(a):
    kind, ref = a
    B = _B["B"]; news = _B["news"]
    p = dict(V.P); p["lu_kind"], p["lu_ref"] = kind, ref
    for mode in MODES:
        p["lu_fill"] = "rep" if mode == "newsrep" else "freq"
        F = V.features_v3(B, p=p, actual=(mode == "actual"), news=news if mode in ("news", "conf", "newsrep") else None,
                          starters=_B["starters"] if mode == "conf" else None)
        F[KEEP].to_pickle(f"{TMP}/F_{kind}_{ref}_{mode}.pkl")
    return a


_B = {}


def build():
    import common as C
    os.makedirs(TMP, exist_ok=True)
    B = V.build(C.oos_shots())
    _B["B"] = B
    _B["news"] = AV.sim_news(B["LU"], _scratches(), B["G"])
    st = B["LU"][(B["LU"].pos == "G") & (B["LU"].starter == 1)].drop_duplicates(["game_id", "team_id"])
    _B["starters"] = dict(zip(zip(st.game_id, st.team_id), st.player_id))
    pd.to_pickle(_B["news"], f"{TMP}/news.pkl")
    with Pool(4) as pool:
        for a in pool.imap_unordered(_build_one, [(k, r) for k in KINDS for r in REFS]):
            print("built", a, flush=True)


# ---------- part 3: walk-forward ----------
def _run(a):
    name, kind, ref, mode, feats = a
    F = pd.read_pickle(f"{TMP}/F_{kind}_{ref}_actual.pkl"); Fp = pd.read_pickle(f"{TMP}/F_{kind}_{ref}_{mode}.pkl")
    p = np.full(len(F), np.nan); ok = V._train_mask(F, feats)
    X, y, day = F[feats].values.astype(float), F.hw.values, F.day.values
    Xp = Fp[feats].values.astype(float); rows = np.isin(F.season.values, SE)
    for d0 in np.unique(day[rows & F.hw.notna().values]):
        blk = np.where(rows & (day == d0))[0]; tr = ok & (day < d0)
        if tr.sum() < V.MIN_TRAIN: continue
        good = blk[~np.isnan(Xp[blk]).any(axis=1)]
        if len(good): p[good] = V.Model(feats, V.C, 1.0).fit(X[tr], y[tr]).predict(Xp[good])
    return name, p


def wf():
    jobs = [(f"{k}_{r}_{m}", k, r, m, V.SHIP) for k in KINDS for r in REFS for m in MODES]
    jobs += [("nolu_actual", "v3", "last10", "actual", [f for f in V.SHIP if f != "lu_gap"]),
             ("nolu_last", "v3", "last10", "last", [f for f in V.SHIP if f != "lu_gap"]),
             ("nolu_news", "v3", "last10", "news", [f for f in V.SHIP if f != "lu_gap"])]
    with Pool(4) as pool: R = dict(pool.map(_run, jobs))
    F = pd.read_pickle(f"{TMP}/F_v3_last10_actual.pkl")
    pd.DataFrame(R, index=F.index).assign(season=F.season.values, hw=F.hw.values, day=F.day.values).to_pickle(f"{TMP}/preds.pkl")


# ---------- part 4: report ----------
def _ll(y, p): return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def _lg(p): return np.log(p / (1 - p))


def _boot(diff, days, n=2000, seed=1):
    u = np.unique(days); idx = {d: np.where(days == d)[0] for d in u}; rng = np.random.default_rng(seed)
    return np.percentile([np.concatenate([diff[idx[d]] for d in rng.choice(u, len(u))]).mean() for _ in range(n)], [2.5, 97.5])


def _slope(p, y):
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression(C=1e6).fit(_lg(p).reshape(-1, 1), y)
    return m.coef_[0][0], m.intercept_[0]


def _slope_ci(p, y, days, n=300, seed=2):
    u = np.unique(days); idx = {d: np.where(days == d)[0] for d in u}; rng = np.random.default_rng(seed)
    return np.percentile([_slope(p[i], y[i])[0] for i in (np.concatenate([idx[d] for d in rng.choice(u, len(u))]) for _ in range(n))], [2.5, 97.5])


def _pair(D, a, b, mask):
    y = D.hw.values[mask]; d = _ll(y, D[a].values[mask]) - _ll(y, D[b].values[mask]); lo, hi = _boot(d, D.day.values[mask])
    return f"{1000 * d.mean():+.2f} [{1000 * lo:+.2f}, {1000 * hi:+.2f}]"


def report():
    D = pd.read_pickle(f"{TMP}/preds.pkl"); D = D[D.hw.notna()]
    cols = [c for c in D.columns if c not in ("season", "hw", "day")]
    D = D.dropna(subset=cols); y = D.hw.values
    S = {s: (D.season == s).values for s in SE}
    dev = np.isin(D.season, DEV); tst = np.isin(D.season, TEST)
    out = [f"Games scored: {len(D)} ({', '.join(f'{s}: {m.sum()}' for s, m in S.items())})\n"]
    out.append("## Log loss by variant and input mode\n\n| Variant | Mode | Dev 2022-25 | 2025-26 | 2026-27 |\n|---|---|---|---|---|")
    for c in cols:
        k = c.rsplit("_", 1)
        out.append(f"| {k[0]} | {k[1]} | {_ll(y[dev], D[c].values[dev]).mean():.5f} | {_ll(y[S[20252026]], D[c].values[S[20252026]]).mean():.5f} | {_ll(y[S[20262027]], D[c].values[S[20262027]]).mean():.5f} |")
    base_p, base_a = "v3_last10_last", "v3_last10_actual"
    out.append("\n## Paired log-loss change, thousandths (negative = better)\n")
    out.append("| Comparison | Dev 2022-25 | 2025-26 | 2026-27 | Both test seasons |\n|---|---|---|---|---|")
    comps = [("News instead of last lineup (v3 model, production-like)", "v3_last10_news", base_p),
             ("News plus confirmed goalies vs production today (v3)", "v3_last10_conf", base_p),
             ("Confirmed goalies given news (v3)", "v3_last10_conf", "v3_last10_news"),
             ("Absences filled at replacement level vs by the most used spare (v3, news)", "v3_last10_newsrep", "v3_last10_news"),
             ("Production gap today: last lineup vs actual (v3)", base_p, base_a),
             ("Production gap with news: news vs actual (v3)", "v3_last10_news", base_a),
             ("Lineup input at all (v3, actual)", base_a, "nolu_actual"),
             ("Lineup input at all (v3, production today)", base_p, "nolu_last")]
    for k in ("toi", "blend"):
        comps.append((f"Value {k} vs v3 offense (actual inputs)", f"{k}_last10_actual", base_a))
    for k in KINDS:
        comps.append((f"Season reference vs last-10 ({k}, actual inputs)", f"{k}_season_actual", f"{k}_last10_actual"))
    for k in KINDS:
        for r in REFS:
            if (k, r) != ("v3", "last10"):
                comps.append((f"Candidate {k}/{r} with news vs v3 production today", f"{k}_{r}_news", base_p))
    for k in KINDS:
        for r in REFS:
            if (k, r) != ("v3", "last10"):
                comps.append((f"Candidate {k}/{r} with news + confirmed goalies vs v3 with the same inputs", f"{k}_{r}_conf", "v3_last10_conf"))
    for name, a, b in comps:
        out.append(f"| {name} | {_pair(D, a, b, dev)} | {_pair(D, a, b, S[20252026])} | {_pair(D, a, b, S[20262027])} | {_pair(D, a, b, tst)} |")
    out.append("\n## Calibration (slope [95%], intercept) per test season\n\n| Variant | 2025-26 | 2026-27 | worst 100+ bin miss |\n|---|---|---|---|")
    for c in [base_p, base_a, "v3_last10_news", "v3_last10_conf"] + [f"{k}_{r}_news" for k in KINDS for r in REFS if (k, r) != ("v3", "last10")]:
        cells = []; worst = 0
        for s in TEST:
            m = S[s]; p = D[c].values[m]; b_, a_ = _slope(p, y[m]); lo, hi = _slope_ci(p, y[m], D.day.values[m])
            cells.append(f"{b_:.2f} [{lo:.2f}, {hi:.2f}], {a_:+.2f}")
            bins = pd.cut(p, np.arange(0, 1.01, 0.1)); t = pd.DataFrame({"p": p, "y": y[m], "b": bins}).groupby("b", observed=True).agg(n=("y", "size"), p=("p", "mean"), y=("y", "mean"))
            t = t[t.n >= 100]
            if len(t): worst = max(worst, (t.p - t.y).abs().max())
        out.append(f"| {c} | {cells[0]} | {cells[1]} | {100 * worst:.1f} pts |")
    open(f"{TMP}/report.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


def push():
    """Each input's push on an even game (logit) at its 1st and 99th percentile gap in 2026-27, model fit on every game
    before 2026-12-12 (the Dec 12 measurement fixed by the Model Reviewer), and the lineup coefficient by refit season."""
    lines = ["| Variant | Lineup coef (per unit) | Lineup push 1st/99th | Goalie | Special teams | Back-to-back |\n|---|---|---|---|---|---|"]
    for k in KINDS:
        for r in REFS:
            F = pd.read_pickle(f"{TMP}/F_{k}_{r}_actual.pkl")
            m, n = V.fit(F, V.SHIP, before=pd.Timestamp("2026-12-12"))
            cur = F[F.season == 20262027]; co = m.coef_nat
            pu = lambda f: "/".join(f"{co[f] * np.nanpercentile(cur[f], q):+.2f}" for q in (1, 99))
            lines.append(f"| {k}/{r} | {co['lu_gap']:.3f} | {pu('lu_gap')} | {pu('gk_gap')} | {pu('st_gap')} | {pu('b2b_gap')} |")
    stab = ["\n| Refit before | " + " | ".join(f"{k}/{r}" for k in KINDS for r in REFS) + " |\n|---" * 1 + "|---" * 6 + "|"]
    for d in ("2023-10-01", "2024-10-01", "2025-10-01", "2026-10-01", "2026-12-12"):
        row = []
        for k in KINDS:
            for r in REFS:
                F = pd.read_pickle(f"{TMP}/F_{k}_{r}_actual.pkl"); m, n = V.fit(F, V.SHIP, before=pd.Timestamp(d))
                sd = np.nanstd(F[F.season == 20262027].lu_gap)
                row.append(f"{m.coef_nat['lu_gap'] * sd:+.3f}")
        stab.append(f"| {d} | " + " | ".join(row) + " |")
    txt = "\n".join(lines) + "\n\nLineup coefficient x one SD of this season's gap (logit), by refit date:\n" + "\n".join(stab)
    print(txt); open(f"{TMP}/push.md", "w").write(txt + "\n")


def examples(n=12):
    """2026-27 games where an injury report would have moved the posted number most (v3, production today vs news),
    with the actual-inputs number and the result, and the players behind the change."""
    import pregame_v3 as V_
    D = pd.read_pickle(f"{TMP}/preds.pkl")
    news = pd.read_pickle(f"{TMP}/news.pkl")
    P = pd.read_csv(V.DATA / "players.csv").set_index("player_id").name
    G = V.load_games().set_index("gid"); LU = V.load_lineups()
    d = D[(D.season == 20262027) & D.hw.notna()].copy()
    d["chg"] = d.v3_last10_news - d.v3_last10_last
    lines = ["| Game | Date | Home chance: posted way | with news | with news + confirmed goalies | actual inputs | ice-time value, news | Home won | What the report changes |\n|---|---|---|---|---|---|---|---|---|"]
    for gid, r in d.reindex(d.chg.abs().sort_values(ascending=False).index).head(n).iterrows():
        g = G.loc[gid]
        names = []
        for t in (g.a, g.h):
            o = news.get((gid, t), (set(), set(), set()))
            past = G[((G.h == t) | (G.a == t)) & (G.index < gid) & (G.season == g.season)]
            last = set(LU[(LU.game_id == past.index[-1]) & (LU.team_id == t)].player_id) if len(past) else set()
            chg = [f"{P.get(x, x)} out" for x in sorted(o[0] & last)] + [f"{P.get(x, x)} back" for x in sorted(o[1])]
            chg += [f"G {P.get(x, x)} out" for x in sorted(o[2])]
            names.append(f"{V_.ID[t]}: " + (", ".join(chg) or "no change"))
        lines.append(f"| {V_.ID[g.a]}@{V_.ID[g.h]} | {g.day.date()} | {100 * r.v3_last10_last:.0f}% | {100 * r.v3_last10_news:.0f}% | "
                     f"{100 * r.v3_last10_conf:.0f}% | {100 * r.v3_last10_actual:.0f}% | {100 * r.toi_last10_news:.0f}% | {'yes' if r.hw == 1 else 'no'} | {'; '.join(names)} |")
    s = d.chg.abs()
    txt = "\n".join(lines) + f"\n\n2026-27: news moves the home chance by {100 * s.mean():.2f} points on average, more than 2 points in {100 * (s > .02).mean():.1f}% of games, max {100 * s.max():.1f}."
    print(txt); open(f"{TMP}/examples.md", "w").write(txt + "\n")


def slate_demo(date="2026-12-12"):
    """Tonight's card (tonight.py GAMES) with the production code: the posted number, the regulars already missing from
    each team's last lineup (priced in today), and the number if each side's most valuable skater were reported out
    (one run with every away star out, one with every home star out; a stand-in injury report fed to news.py)."""
    import news as NW, ast
    src = open(os.path.join(HERE, "..", "..", "tonight.py")).read()
    games = [(g.elts[0].value, g.elts[1].value) for g in ast.parse(src).body
             for g in ([] if not (isinstance(g, ast.Assign) and getattr(g.targets[0], "id", "") == "GAMES") else g.value.elts)]
    V.NEWS = False
    p0, d0 = V.slate(date, games)
    B = V._B["B"]; G, LU = B["G"], B["LU"]
    sk = V.player_values(LU, B["sh"], G, V.P)
    P = pd.read_csv(V.DATA / "players.csv").set_index("player_id").name
    ids = {**V.REV, "UTA": 68}; star = {}; missing = {}
    for a, h in games:
        for t in (a, h):
            past = G[((G.h == ids[t]) | (G.a == ids[t])) & G.hw.notna() & (G.day < pd.Timestamp(date))]
            lg = int(past.gid.iloc[-1]); last = set(LU[(LU.game_id == lg) & (LU.team_id == ids[t]) & (LU.pos != "G")].player_id)
            mine = sk[(sk.team_id == ids[t]) & (sk.season == past.season.iloc[-1])]
            v = mine.groupby("player_id").v_post.last()
            gp = mine.groupby("player_id").size(); share = gp / len(past[past.season == past.season.iloc[-1]])
            star[t] = int(v[v.index.isin(last)].idxmax())
            missing[t] = [P.get(x, x) for x in v[(share >= 0.5) & ~v.index.isin(last)].sort_values(ascending=False).index[:3]]
    res = {}
    V.NEWS = True
    for side in (0, 1):
        rep = dict(date=date, fetched_utc="stand-in", source="stand-in report (review only)", rosters={},
                   injuries=[dict(team=g[side], name=P[star[g[side]]], status="Out", fantasy="") for g in games])
        NW.load_report = lambda d_, fetch=True, r=rep: r
        _, d = V.slate(date, games)
        res[side] = d["news"]["p_home"]
    lines = ["| Game | Posted (home) | Regulars already out (priced in) | Away star out | Home star out |\n|---|---|---|---|---|"]
    for a, h in games:
        k = f"{a}@{h}"
        lines.append(f"| {k} | {100 * p0[k]:.0f}% | {a}: {', '.join(map(str, missing[a])) or 'none'}; {h}: {', '.join(map(str, missing[h])) or 'none'} | "
                     f"{P[star[a]]}: {100 * res[0][k]:.0f}% ({100 * (res[0][k] - p0[k]):+.1f}) | {P[star[h]]}: {100 * res[1][k]:.0f}% ({100 * (res[1][k] - p0[k]):+.1f}) |")
    txt = "\n".join(lines); print(txt); open(f"{TMP}/slate_demo.md", "w").write(txt + "\n")


def accuracy():
    """How often the projected lineup and goalie match who actually played, per mode."""
    F = {m: pd.read_pickle(f"{TMP}/F_v3_last10_{m}.pkl") for m in ("actual", "last", "news")}
    A = F["actual"]; done = A.hw.notna() & np.isin(A.season, SE)
    lines = ["| Season | Goalie right: last-10 rule | with news | Lineup value error SD (last) | (news) |\n|---|---|---|---|---|"]
    for s in SE:
        m = done & (A.season == s)
        g = lambda f: np.mean(np.r_[(f.gk_id_h[m] == A.gk_id_h[m]).values, (f.gk_id_a[m] == A.gk_id_a[m]).values])
        e = lambda f: np.r_[(f.lu_h[m] - A.lu_h[m]).values, (f.lu_a[m] - A.lu_a[m]).values]
        lines.append(f"| {s} | {100 * g(F['last']):.1f}% | {100 * g(F['news']):.1f}% | {np.nanstd(e(F['last'])):.3f} | {np.nanstd(e(F['news'])):.3f} |")
    print("\n".join(lines))
    open(f"{TMP}/accuracy.md", "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    {"values": values, "build": build, "wf": wf, "report": report, "accuracy": accuracy, "push": push,
     "examples": examples, "slate_demo": slate_demo}[sys.argv[1]](*sys.argv[2:])
