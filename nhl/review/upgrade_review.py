"""Acceptance test for the Dec 9, 2026 NHL upgrades (findings section C, items 6 and 7). Writes /tmp/nhl-review/upgrade.md.

Every candidate is scored only on games it never saw, against the models merged on Dec 9 (pregame v1.1, live win
probability v1). A part ships only if it is no worse and the 95% interval of the paired difference excludes a loss.

Part 1, pregame win chance (walk-forward, production code: pregame.games / features / walk_forward). xG is out of
sample (common.oos_shots). Each model is refit every 16 games on games before the prediction.
  A   v1.1 as merged: rating 0.6 x season 5v5 xG share + 0.4 x last 10, fit on this season's games (both teams 8+)
  B   A trained on all earlier games, earlier seasons included
  C0  the xG rating shrunk toward last season's share (pregame.features: shr), this season's games only, rows from 3 games
  C   C0 trained on all earlier games (= B with the shrunk rating)
  D   C plus the points-% gap
Scored: games where A has a number (both teams 8+ games, 100+ training games this season) and every model has one.
Paired differences in log loss, 2,000 bootstrap resamples of games. Early-season games (before A has a number) are
reported separately against the home rate, a coin flip and A_any (v1.1 as production runs it: a fit as soon as 10
training games exist, a number for any game whose teams have played).

Part 2, live win probability (leave one season out, as nhl/game/validate.py): one state per game per minute, the last
event in that minute, regulation only. The prior is the shipped pregame model's walk-forward chance (part 1 data).
  v1       as merged (score, time, effective skater edge, pulled goalies; sklearn C = 10, intercept)
  v2_free  v1 + logit(pregame) and logit(pregame) x time left, free intercept (the review's v1_prior form)
  v2       production gamedata.fit_wp / wp_home: the same terms with the start pinned to the pregame chance
Scored on states of games with a pregame chance (all but the first weeks of 2021-22). Intervals: 2,000 bootstrap
resamples of games (states of one game move together).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import os, sys, time
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
import common as C
import pregame, gamedata

T0 = time.time()
out = ["# Upgrade acceptance (Dec 9, 2026)", "", __doc__.strip(), ""]
rng = np.random.default_rng(1)


def ll_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_mean(d, n=2000):
    bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n)]
    return float(d.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def slope(y, p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); lp = np.log(p / (1 - p))
    return float(LogisticRegression(C=1e6).fit(lp.reshape(-1, 1), y).coef_[0, 0])


# ================= Part 1: pregame =================
sh = C.oos_shots()
ev = C.events()
T = pregame.games(ev, sh)
F = pregame.features(T)
print(f"  pregame table {len(T)} games, {time.time() - T0:.0f}s", flush=True)

SPECS = {"A": dict(feats=["gap"], min_n=8, season_only=True), "B": dict(feats=["gap"], min_n=8),
         "C0": dict(feats=["xg_gap"], min_n=3, season_only=True), "C": dict(feats=["xg_gap"], min_n=3),
         "D": dict(feats=["xg_gap", "pts_gap"], min_n=3), "pts_lr": dict(feats=["pts_gap"], min_n=8, season_only=True)}
P = pd.DataFrame({k: pregame.walk_forward(F, **v) for k, v in SPECS.items()})
A_any = pregame.walk_forward(F, feats=["gap"], min_n=8, season_only=True, min_train=10)
C0_any = pregame.walk_forward(F, feats=["xg_gap"], min_n=3, season_only=True, min_train=10)
# home team at the home win rate of all earlier games (same blocks)
hr = np.full(len(F), np.nan); y_all = F.hw.values; sea = F.season.values
for s in np.unique(sea):
    idx = np.where(sea == s)[0]
    for b in range(0, len(idx), pregame.BLOCK):
        blk = idx[b:b + pregame.BLOCK]
        if blk[0] > 0: hr[blk] = np.nanmean(y_all[:blk[0]])
P["home_rate"] = hr; P["coin"] = 0.5
P.index = F.index
ok8 = (F.n_h >= 8) & (F.n_a >= 8)
S = F[ok8 & P.notna().all(axis=1)].join(P)
y = S.hw.values
names = ["coin", "home_rate", "pts_lr", "A", "B", "C0", "C", "D"]
rows = []
for s in sorted(S.season.unique()) + ["all"]:
    d = S if s == "all" else S[S.season == s]
    for n in names:
        rows.append(dict(season="all" if s == "all" else C.label(s), model=n, games=len(d), brier=C.brier(d.hw, d[n]),
                         logloss=C.logloss(d.hw, d[n]), acc=np.nan if n == "coin" else float(np.mean((d[n] > .5) == d.hw))))
R1 = pd.DataFrame(rows)
out += ["## Part 1. Pregame win chance, walk-forward", "", C.md_table(R1, "{:.4f}"), ""]
pairs = [("B", "A", "train on all earlier games (v1.1 rating)"), ("C0", "A", "shrink the xG rating (this season only)"),
         ("C", "C0", "train on all earlier games (shrunk rating)"), ("C", "B", "shrink the xG rating (all earlier games)"),
         ("D", "C", "add points %"), ("C", "A", "shrink and all earlier games"), ("D", "A", "all three"),
         ("C", "pts_lr", "C vs the points % baseline"), ("D", "pts_lr", "D vs the points % baseline")]
out += ["Paired differences in log loss (negative = first model better), all scored games:", "",
        "| Step | Comparison | Mean difference | 95% interval | Seasons better |", "|---|---|---|---|---|"]
PAIR = {}
for a, b, what in pairs:
    d = ll_vec(y, S[a]) - ll_vec(y, S[b])
    m, lo, hi = boot_mean(d); PAIR[(a, b)] = (m, lo, hi)
    bys = S.assign(d=d).groupby("season").d.mean()
    out.append(f"| {what} | {a} vs {b} | {m:+.4f} | {lo:+.4f} to {hi:+.4f} | {(bys < 0).sum()} of {len(bys)} |")
out.append("")
for n in ("A", "C", "D"):
    t = C.cal_table(S.hw, S[n], [0, .3, .35, .4, .45, .5, .55, .6, .65, .7, 1]).reset_index(); t["bin"] = t["bin"].astype(str)
    out += [f"Calibration, {n} (slope {slope(y, S[n]):.3f}):", "", C.md_table(t, "{:.3f}"), ""]
spread = S[["A", "C", "D"]].describe(percentiles=[.05, .5, .95]).T[["5%", "50%", "95%", "std"]].reset_index()
out += ["Spread of the home chances:", "", C.md_table(spread, "{:.3f}"), ""]

# early season: games A cannot score, where the new models have a number
E = F[~ok8 | P.A.isna()].join(P).assign(A_any=A_any, C0_any=C0_any)
E = E[E.C.notna() & E.D.notna() & E.home_rate.notna()]
er = []
for n in ("coin", "home_rate", "C", "D"):
    er.append(dict(model=n, games=len(E), logloss=C.logloss(E.hw, E[n]), brier=C.brier(E.hw, E[n])))
out += [f"Early-season games that v1.1 cannot score on the main test ({len(E)} games, from each season's first games "
        "through mid-November):", "", C.md_table(pd.DataFrame(er), "{:.4f}"), ""]
for a, b in (("C", "home_rate"), ("D", "home_rate"), ("D", "C")):
    m, lo, hi = boot_mean(ll_vec(E.hw, E[a]) - ll_vec(E.hw, E[b]))
    out.append(f"- {a} vs {b}: {m:+.4f} ({lo:+.4f} to {hi:+.4f})")
Ea = E[E.A_any.notna()]
m, lo, hi = boot_mean(ll_vec(Ea.hw, Ea.C) - ll_vec(Ea.hw, Ea.A_any))
out.append(f"- C vs A_any on the {len(Ea)} early games where v1.1 as run in production would have shown a number "
           f"(A_any log loss {C.logloss(Ea.hw, Ea.A_any):.4f}, C {C.logloss(Ea.hw, Ea.C):.4f}): {m:+.4f} ({lo:+.4f} to {hi:+.4f})")
# the deciding test for each part: every game both versions publish a number for (main test plus early season)
ALL = pd.concat([S[["hw", "C", "D"]].assign(C0_any=S.C0), E[["hw", "C", "D", "C0_any"]]])
m, lo, hi = boot_mean(ll_vec(ALL.hw, ALL.D) - ll_vec(ALL.hw, ALL.C))
out.append(f"- Points %, D vs C on every game either publishes ({len(ALL)} games, main test plus early season): {m:+.4f} ({lo:+.4f} to {hi:+.4f})")
Ae = E[E.C0_any.notna()]
m, lo, hi = boot_mean(ll_vec(Ae.hw, Ae.C) - ll_vec(Ae.hw, Ae.C0_any))
out.append(f"- All earlier games, C vs C0_any on the {len(Ae)} early games where a this-season-only fit run as production runs it "
           f"would have a number: {m:+.4f} ({lo:+.4f} to {hi:+.4f}); {int(E.C0_any.isna().sum())} early games have a number only from C")
Al = ALL[ALL.C0_any.notna()]
m, lo, hi = boot_mean(ll_vec(Al.hw, Al.C) - ll_vec(Al.hw, Al.C0_any))
out.append(f"- All earlier games, C vs C0 on every game both publish ({len(Al)} games): {m:+.4f} ({lo:+.4f} to {hi:+.4f})")
for lo_n, hi_n in ((0, 2), (3, 7), (8, 99)):
    d = E[(E[["n_h", "n_a"]].min(axis=1) >= lo_n) & (E[["n_h", "n_a"]].min(axis=1) <= hi_n)]
    if len(d):
        out.append(f"- fewer games of the two teams {lo_n} to {hi_n}: {len(d)} games, log loss C {C.logloss(d.hw, d.C):.4f}, "
                   f"D {C.logloss(d.hw, d.D):.4f}, home rate {C.logloss(d.hw, d.home_rate):.4f}")
out.append("")

# stability: prior weight, regression to .500, refit block
SHIP = pregame.FEATS
st = []
for m_ in (10, 20, 40):
    for rg in (0.33, 0.5, 0.67):
        Fx = pregame.features(T, m_prior=m_, regress=rg)
        px = pregame.walk_forward(Fx, feats=SHIP).reindex(S.index)
        st.append(dict(prior_weight_xG=m_, regress=rg, logloss=C.logloss(y, px)))
pb = pregame.walk_forward(F, feats=SHIP, block=8).reindex(S.index)
out += [f"Stability of the shipped features {SHIP} (same scored games):", "", C.md_table(pd.DataFrame(st), "{:.4f}"), "",
        f"Refit every 8 games instead of 16: log loss {C.logloss(y, pb):.4f}.", ""]
print(f"  part 1 done, {time.time() - T0:.0f}s", flush=True)

# ================= Part 2: live win probability =================
PRE = pregame.walk_forward(F, feats=SHIP)            # shipped pregame model, walk-forward, every game
ev2 = ev[pd.to_numeric(ev.situation, errors="coerce").notna()].copy()
ev2 = ev2[ev2.period_type != "SO"].sort_values(["game_id", "idx"])
g = ev2.type == "goal"
ev2["hg"] = (g & (ev2.team_id == ev2.home_id)).groupby(ev2.game_id).cumsum()
ev2["ag"] = (g & (ev2.team_id != ev2.home_id)).groupby(ev2.game_id).cumsum()
sit = pd.to_numeric(ev2.situation).astype(int).astype(str).str.zfill(4)
a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
ev2["sk"] = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)
ev2["en_h"], ev2["en_a"] = (h_g == 0).astype(int), (a_g == 0).astype(int)
ev2["minute"] = (ev2.period - 1) * 20 + ev2.sec / 60
res = C.results()
ev2["y"] = res.home_win.reindex(ev2.game_id).values
ev2["lpre"] = gamedata.logit_pre(PRE.reindex(ev2.game_id).values)
reg = ev2[ev2.period <= 3].copy()
reg["rem"] = (3600 - ((reg.period - 1) * 1200 + reg.sec)).clip(lower=0) / 3600


def X_v1(d):
    r = np.sqrt(d.rem + 0.01); D = d.hg - d.ag
    return np.column_stack([D / r, d.sk / r * 0.1, D, d.rem, d.sk, d.en_h, d.en_a])


def X_free(d):
    return np.column_stack([X_v1(d), d.lpre, d.lpre * d.rem])


rows, A_all = [], []
for s in C.SEASONS:
    tr_all = reg[reg.season != s]
    tr = tr_all[tr_all.lpre.notna()]
    te = reg[(reg.season == s) & reg.lpre.notna()]
    stt = te.assign(mb=te.minute.astype(int)).groupby(["game_id", "mb"]).last().reset_index()
    m1 = LogisticRegression(C=10, max_iter=2000).fit(X_v1(tr_all), tr_all.y)          # merged v1 trains on every game
    mf = LogisticRegression(C=10, max_iter=2000).fit(X_free(tr), tr.y)
    m2, ot = gamedata.fit_wp(ev[ev.season != s], PRE)                                  # production code path
    pv = {"v1": m1.predict_proba(X_v1(stt))[:, 1], "v2_free": mf.predict_proba(X_free(stt))[:, 1],
          "v2": np.array([gamedata.wp_home(m2, ot, mi, d, k, eh, ea, lp) for mi, d, k, eh, ea, lp in
                          zip(stt.minute, stt.hg - stt.ag, stt.sk, stt.en_h, stt.en_a, stt.lpre)])}
    pv["home_rate"] = np.full(len(stt), res[res.season != s].home_win.mean())
    for k, p in pv.items():
        rows.append(dict(season=C.label(s), model=k, states=len(stt), brier=C.brier(stt.y, p), logloss=C.logloss(stt.y, p)))
    A_all.append(pd.DataFrame({"season": s, "game_id": stt.game_id.values, "y": stt.y.values, "rem": 1 - stt.minute.values / 60,
                               "lpre": stt.lpre.values, **pv}))
    print(f"  wp fold {C.label(s)} {time.time() - T0:.0f}s", flush=True)
W = pd.DataFrame(rows)
A2 = pd.concat(A_all, ignore_index=True)
allrow = [dict(season="all", model=k, states=int(d.states.sum()), brier=float(np.average(d.brier, weights=d.states)),
               logloss=float(np.average(d.logloss, weights=d.states))) for k, d in W.groupby("model", sort=False)]
W = pd.concat([W, pd.DataFrame(allrow)], ignore_index=True)
out += ["## Part 2. Live win probability, leave one season out", "", C.md_table(W, "{:.4f}"), ""]


def boot_games(a, b, n=2000):
    d = pd.DataFrame({"g": A2.game_id, "d": ll_vec(A2.y, A2[a]) - ll_vec(A2.y, A2[b])}).groupby("g").d.agg(["sum", "size"])
    s_, k_ = d["sum"].values, d["size"].values
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(s_), len(s_)); bs.append(s_[i].sum() / k_[i].sum())
    return s_.sum() / k_.sum(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


out += ["Paired differences in log loss per state (negative = first model better), bootstrap over games:", "",
        "| Comparison | Mean difference | 95% interval | Seasons better |", "|---|---|---|---|"]
for a, b in (("v2", "v1"), ("v2_free", "v1"), ("v2", "v2_free")):
    m, lo, hi = boot_games(a, b)
    bys = A2.assign(d=ll_vec(A2.y, A2[a]) - ll_vec(A2.y, A2[b])).groupby("season").d.mean()
    out.append(f"| {a} vs {b} | {m:+.4f} | {lo:+.4f} to {hi:+.4f} | {(bys < 0).sum()} of {len(bys)} |")
out.append("")
for k in ("v1", "v2"):
    t = C.cal_table(A2.y, A2[k], [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]).reset_index(); t["bin"] = t["bin"].astype(str)
    out += [f"Calibration, {k}, all folds (slope {slope(A2.y.values, A2[k].values):.3f}):", "", C.md_table(t, "{:.3f}"), ""]
out += ["By stage of the game (log loss):", "", "| Stage | States | v1 | v2 |", "|---|---|---|---|"]
for nm, msk in (("first period", A2.rem > 2 / 3), ("second period", (A2.rem <= 2 / 3) & (A2.rem > 1 / 3)),
                ("third period", A2.rem <= 1 / 3), ("last 5 minutes", A2.rem <= 5 / 60)):
    d = A2[msk]; out.append(f"| {nm} | {len(d):,} | {C.logloss(d.y, d.v1):.4f} | {C.logloss(d.y, d.v2):.4f} |")
out.append("")

# full-data production fit: sanity values
m2, ot = gamedata.fit_wp(ev, PRE)
names_w = ["lead/sqrt(r)", "0.1 edge/sqrt(r)", "lead", "1 - r", "edge", "home goalie pulled", "away goalie pulled", "lpre x (1 - r)"]
out += ["## Sanity, v2 fit on all seasons", "", "Coefficients: " + ", ".join(f"{n} {c:+.3f}" for n, c in zip(names_w, m2.coef_)) +
        f". Overtime home rate {ot:.3f}. Pregame weight: 1 at puck drop, {m2.coef_[7]:.3f} at the final horn.", "",
        "| Pregame home chance | Minute | Home lead | Edge | Home win |", "|---|---|---|---|---|"]
for pp in (0.35, 0.5, 0.65):
    for mi, d, k in ((0, 0, 0), (20, 0, 0), (40, 0, 0), (55, 0, 0), (30, 1, 0), (55, 1, 0), (58, 0, 1), (59, -1, 0)):
        out.append(f"| {pp:.2f} | {mi} | {d:+d} | {k:+d} | {gamedata.wp_home(m2, ot, mi, d, k, 0, 0, gamedata.logit_pre(pp)):.3f} |")
out.append("")
start_ok = all(abs(gamedata.wp_home(m2, ot, 0, 0, 0, 0, 0, gamedata.logit_pre(pp)) - pp) < 1e-12 for pp in np.linspace(.02, .98, 49))
mono = all(gamedata.wp_home(m2, ot, mi, d + 1, 0, 0, 0, lp) > gamedata.wp_home(m2, ot, mi, d, 0, 0, 0, lp)
           for mi in range(0, 60) for d in range(-4, 4) for lp in (-1, 0, 1))
mono_p = all(gamedata.wp_home(m2, ot, mi, d, 0, 0, 0, 0.3) > gamedata.wp_home(m2, ot, mi, d, 0, 0, 0, -0.3)
             for mi in range(0, 60) for d in range(-3, 4))
out += [f"- Puck-drop chance equals the pregame chance for 49 values from 2% to 98%: {start_ok}.",
        f"- Win chance rises with the lead at every minute 0 to 59, leads -4 to +3, three priors: {mono}.",
        f"- Win chance rises with the pregame chance at every minute and lead -3 to +3: {mono_p}.",
        f"- Home and away chances add to 1 by construction (the card and recap print p and 1 - p).", ""]
out.append(f"Run time {time.time() - T0:.0f}s.")
C.write("upgrade.md", "\n".join(out))
