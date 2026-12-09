"""Model 3 review: live win probability v0 (gamedata.fit_wp / wp_home). Writes /tmp/nhl-review/wp.md.

Leave one season out (each season scored by models fit on the other five, as nhl/game/validate.py), one state per
game per minute (the last event in that minute). Production clips the skater edge to [-1, 1] (gamedata.wp_at), and so
does this script. Models compared on identical states:
  v0           the recipe shipped until Dec 9 (raw skater edge, no prior), kept below as fit_v0 / wp_v0 since gamedata
               now runs v2 (pregame prior; tested in upgrade_review.py)
  score_time   baseline: logistic on D/sqrt(r+.01), D, r (no skaters)
  home_rate    baseline: training-fold home win rate
  coin         0.5
  v1_eff       v0 terms, but the skater edge counts a pulled goalie's extra attacker as even strength, plus
               indicators for each goalie pulled
  v1_prior     v1_eff + walk-forward pregame strength (logit of pregame_review's 'multi' probability), entering
               as logit_pre and logit_pre x r so it fades as the game goes on
  v1_ppleft    v1_prior + seconds left in the current manpower state (capped at 120) times the edge
Also: the overtime rule (home OT win rate + 0.12 x sign of the edge) checked against overtime states.
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
import common as C


def fit_v0(ev_all):
    """Live win probability v0 as shipped Dec 7 to Dec 9, 2026 (gamedata.fit_wp at that time)."""
    e = ev_all.sort_values(["game_id", "idx"])
    r = C.results(); y = r.home_win
    reg = e[e.period <= 3]
    isg = reg.type == "goal"
    reg = reg.assign(hg=(isg & (reg.team_id == reg.home_id)).groupby(reg.game_id).cumsum(),
                     ag=(isg & (reg.team_id != reg.home_id)).groupby(reg.game_id).cumsum())
    reg = reg[pd.to_numeric(reg.situation, errors="coerce").notna()]
    sit = pd.to_numeric(reg.situation).astype(int).astype(str).str.zfill(4)
    sk = sit.str[2].astype(int) - sit.str[1].astype(int)
    rem = (3600 - ((reg.period - 1) * 1200 + reg.sec)).clip(lower=0) / 3600
    rr = np.sqrt(rem + 0.01); D = reg.hg - reg.ag
    m = LogisticRegression(C=10, max_iter=500).fit(np.column_stack([D / rr, sk / rr * 0.1, D, rem]), y.reindex(reg.game_id).values)
    games = e.game_id.unique(); ot_games = e[e.period >= 4].game_id.unique()
    return m, float(y.reindex(games)[np.isin(games, ot_games)].mean())


def wp_v0(model, ot_home, minute, diff, sk):
    if minute >= 60:
        if diff: return 1.0 if diff > 0 else 0.0
        return float(min(.95, max(.05, ot_home + 0.12 * np.sign(sk))))
    rem = max(0.0, (60 - minute) / 60); rr = np.sqrt(rem + 0.01)
    return float(model.predict_proba([[diff / rr, sk / rr * 0.1, diff, rem]])[0, 1])


ev = C.events()
res = C.results()
ev = ev[pd.to_numeric(ev.situation, errors="coerce").notna()].copy()
ev = ev[ev.period_type != "SO"].sort_values(["game_id", "idx"])
g = ev.type == "goal"
ev["hg"] = (g & (ev.team_id == ev.home_id)).groupby(ev.game_id).cumsum()
ev["ag"] = (g & (ev.team_id != ev.home_id)).groupby(ev.game_id).cumsum()
sit = ev.situation.astype(int).astype(str).str.zfill(4)
a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
ev["sk"] = h_s - a_s
ev["en_h"], ev["en_a"] = (h_g == 0).astype(int), (a_g == 0).astype(int)
ev["pp"] = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)
ev["t"] = (ev.period - 1) * 1200 + ev.sec
chg = (ev.situation != ev.groupby("game_id").situation.shift(1)) | (ev.game_id != ev.game_id.shift(1))
ev["t_state"] = ev.t.where(chg).groupby(ev.game_id).ffill()
ev["pp_left"] = (120 - (ev.t - ev.t_state)).clip(0, 120) / 120 * np.sign(ev.pp)
ev["minute"] = ev.t / 60
ev["y"] = res.home_win.reindex(ev.game_id).values
pre = pd.read_pickle(C.CACHE / "pregame_all.pkl").set_index("gid")
p_pre = pre.p_multi.fillna(pre.p_home_rate).clip(.05, .95)
ev["lpre"] = np.log(p_pre / (1 - p_pre)).reindex(ev.game_id).fillna(0.1).values

reg = ev[ev.period <= 3].copy()
reg["r"] = (3600 - reg.t).clip(lower=0) / 3600

def X(d, kind):
    rr = np.sqrt(d.r + 0.01); D = d.hg - d.ag
    base = [D / rr, D, d.r]
    if kind == "score_time": return np.column_stack(base)
    eff = [d.pp / rr * 0.1, d.pp, d.en_h, d.en_a]
    if kind == "v1_eff": return np.column_stack(base + eff)
    pri = [d.lpre, d.lpre * d.r]
    if kind == "v1_prior": return np.column_stack(base + eff + pri)
    return np.column_stack(base + eff + pri + [d.pp_left / rr * 0.1])

KINDS = ["score_time", "v1_eff", "v1_prior", "v1_ppleft"]
rows, cal, late = [], [], []
for s in C.SEASONS:
    tr_ev = C.events()[C.events().season != s]
    m0, ot = fit_v0(tr_ev)
    tr, te = reg[reg.season != s], reg[reg.season == s]
    st = te.assign(mb=te.minute.astype(int)).groupby(["game_id", "mb"]).last().reset_index()
    P = {"v0": np.array([wp_v0(m0, ot, mi, d, max(-1, min(1, k))) for mi, d, k in zip(st.minute, st.hg - st.ag, st.sk)])}
    for k in KINDS:
        m = LogisticRegression(C=10, max_iter=2000).fit(X(tr, k), tr.y)
        P[k] = m.predict_proba(X(st, k))[:, 1]
    P["home_rate"] = np.full(len(st), res[res.season != s].home_win.mean()); P["coin"] = np.full(len(st), .5)
    for k, p in P.items():
        p = np.clip(p, 1e-4, 1 - 1e-4)
        rows.append(dict(season=C.label(s), model=k, states=len(st), brier=C.brier(st.y, p), logloss=C.logloss(st.y, p)))
    cal.append(pd.DataFrame({"y": st.y.values, "v0": P["v0"], "v1_prior": P["v1_prior"], "r": st.r.values, "season": s, "game_id": st.game_id.values, "pp": st.pp.values, "sk": st.sk.values, "en": (st.en_h + st.en_a).values}))
    print("  wp fold", C.label(s), flush=True)
T = pd.DataFrame(rows)
A = pd.concat(cal)
# pooled over all folds: Brier and log loss are means over states, so the pooled value is the state-weighted mean of the folds
allrow = [dict(season="all", model=k, states=int(d.states.sum()), brier=float(np.average(d.brier, weights=d.states)),
               logloss=float(np.average(d.logloss, weights=d.states))) for k, d in T.groupby("model", sort=False)]
T = pd.concat([T, pd.DataFrame(allrow)], ignore_index=True)
out = ["# Live win probability review", "", __doc__.strip(), "", "## Leave one season out", "", C.md_table(T, "{:.4f}"), ""]

def slope(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4); lp = np.log(p / (1 - p))
    m = LogisticRegression(C=1e6).fit(lp.reshape(-1, 1), y); return m.coef_[0, 0], m.intercept_[0]
for k in ("v0", "v1_prior"):
    t = C.cal_table(A.y, A[k], [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1]).reset_index(); t["bin"] = t["bin"].astype(str)
    b, a = slope(A.y.values, A[k].values)
    out += [f"## Calibration, {k}, all folds pooled (slope {b:.3f}, intercept {a:+.3f})", "", C.md_table(t, "{:.3f}"), ""]
# late game and special states
sub = {"last 5 minutes of regulation": A.r <= 5 / 60, "home on a power play (edge +1)": A.pp == 1, "a goalie pulled": A.en > 0,
       "first period": A.r > 2 / 3}
out += ["## Subsets (all folds)", "", "| Subset | States | v0 log loss | v1_prior log loss | v0 slope | v1_prior slope |", "|---|---|---|---|---|---|"]
for n, msk in sub.items():
    d = A[msk]
    out.append(f"| {n} | {len(d):,} | {C.logloss(d.y, d.v0):.4f} | {C.logloss(d.y, d.v1_prior):.4f} | {slope(d.y.values, d.v0.values)[0]:.2f} | {slope(d.y.values, d.v1_prior.values)[0]:.2f} |")
out.append("")

# full-data fit for sanity values
m0, ot = fit_v0(C.events())
san = []
for (mi, d, k) in [(0, 0, 0), (30, 1, 0), (50, 1, 0), (55, 1, 0), (59, 1, 0), (59.9, 1, 0), (59.98, 1, 0), (55, 0, 1), (59, 0, 1), (59.5, 0, 1), (59, -1, 1), (40, 2, 0), (40, -2, 0), (59, 3, 0)]:
    san.append(f"| {mi} | {d:+d} | {k:+d} | {wp_v0(m0, ot, mi, d, k):.3f} |")
out += ["## Sanity values, v0 fit on all seasons", "", f"Coefficients (D/sqrt(r), 0.1 k/sqrt(r), D, r): {np.round(m0.coef_[0], 3).tolist()}, intercept {m0.intercept_[0]:.3f}. Overtime home rate {ot:.3f}.", "",
        "| Minute | Home lead | Skater edge | Home win |", "|---|---|---|---|"] + san + [""]
mono = all(wp_v0(m0, ot, mi, d + 1, 0) > wp_v0(m0, ot, mi, d, 0) for mi in np.arange(0, 60, 1) for d in range(-4, 4))
out += [f"Win chance rises with the lead at every minute 0 to 59 and every lead -4 to +3: {mono}.", ""]
# PP effect on a tied game by minute, v0 vs v1_eff (full fit)
m1 = LogisticRegression(C=10, max_iter=2000).fit(X(reg, "v1_eff"), reg.y)
def v1(mi, d, pp, enh=0, ena=0):
    r = max(0, (60 - mi) / 60)
    dd = pd.DataFrame({"r": [r], "hg": [d], "ag": [0], "pp": [pp], "en_h": [enh], "en_a": [ena]})
    return m1.predict_proba(X(dd, "v1_eff"))[0, 1]
out += ["Gain from a home power play in a tied game (win-chance points), v0 vs v1_eff:", "", "| Minute | v0 | v1_eff |", "|---|---|---|"]
for mi in (5, 30, 50, 55, 58, 59.5):
    out.append(f"| {mi} | {100 * (wp_v0(m0, ot, mi, 0, 1) - wp_v0(m0, ot, mi, 0, 0)):+.1f} | {100 * (v1(mi, 0, 1) - v1(mi, 0, 0)):+.1f} |")
out.append("")
# empirical: tied, home PP (both goalies in), minutes 50-59: home win rate vs not
e5 = reg[(reg.hg == reg.ag) & (reg.minute >= 50) & (reg.minute < 59.5)]
e5 = e5.assign(mb=e5.minute.astype(int)).groupby(["game_id", "mb"]).last()
for k, lab in ((1, "home power play"), (0, "even"), (-1, "away power play")):
    d = e5[(e5.pp == k) & (e5.en_h == 0) & (e5.en_a == 0)]
    out.append(f"- Tied, minutes 50 to 59, {lab}: {len(d):,} game-minutes, home won {d.y.mean():.3f}")
out.append("")
# overtime rule
ot_ev = ev[(ev.period >= 4) & (ev.period_type == "OT")]
otst = ot_ev.groupby(["game_id"]).apply(lambda d: d.assign(mb=(d.minute * 2).astype(int)).groupby("mb").last(), include_groups=False).reset_index()
otst = otst[otst.hg == otst.ag]
for k, lab in ((1, "home power play"), (0, "even"), (-1, "away power play")):
    d = otst[np.sign(otst.pp) == k]
    rule = min(.95, max(.05, ot + .12 * k))
    out.append(f"- Overtime, {lab}: {len(d):,} half-minute states, home won {d.y.mean():.3f}; the rule says {rule:.3f}")
out.append("")
C.write("wp.md", "\n".join(out))
