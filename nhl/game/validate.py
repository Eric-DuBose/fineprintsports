"""Out-of-sample checks for the NHL game models other than xG (xG has its own report, XG_REPORT.md).

Writes nhl/game/VALIDATION.md. Every number on the Methods pages for live win probability, deserve-to-win and
faceoff value comes from here.
"""
import pathlib, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, brier_score_loss, roc_auc_score

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import xg, gamedata  # noqa: E402

ev = xg.load()
ev = ev[pd.to_numeric(ev.situation, errors="coerce").notna() | (ev.type == "faceoff")]
seasons = sorted(ev.season.unique())
out = ["# NHL game models: validation", "", "All numbers are out of sample: each season is scored by models fit without it.", ""]

# ---------- live win probability: leave one season out ----------
def states(e):
    e = e[(e.period <= 3) & pd.to_numeric(e.situation, errors="coerce").notna()].sort_values(["game_id", "idx"]).copy()
    g = e.type == "goal"
    e["hg"] = (g & (e.team_id == e.home_id)).groupby(e.game_id).cumsum()
    e["ag"] = (g & (e.team_id != e.home_id)).groupby(e.game_id).cumsum()
    sit = pd.to_numeric(e.situation).astype(int).astype(str).str.zfill(4)
    e["sk"] = sit.str[2].astype(int) - sit.str[1].astype(int)
    e["minute"] = (e.period - 1) * 20 + e.sec / 60
    return e

def results(e):
    g = e[e.type == "goal"]
    so = g.period_type == "SO"
    h = (g.team_id == g.home_id)
    r = pd.DataFrame({"h": (h & ~so).groupby(g.game_id).sum(), "a": (~h & ~so).groupby(g.game_id).sum(),
                      "sh": (h & so).groupby(g.game_id).sum(), "sa": (~h & so).groupby(g.game_id).sum()})
    r = r.reindex(e.game_id.unique()).fillna(0)
    return ((r.h > r.a) | ((r.h == r.a) & (r.sh > r.sa))).astype(int)

out += ["## Live win probability v0", "", "| Season tested | Game states | Log loss | Brier | Calibration slope | Baseline log loss (home rate only) |", "|---|---|---|---|---|---|"]
cal_all = []
for s in seasons:
    tr, te = ev[ev.season != s], ev[ev.season == s]
    m, ot = gamedata.fit_wp(tr)
    st = states(te); y = results(te).reindex(st.game_id).values
    # one row per minute per game so long games and busy periods don't dominate
    st = st.assign(y=y, mb=st.minute.astype(int)).groupby(["game_id", "mb"]).last().reset_index()
    p = np.array([gamedata.wp_home(m, ot, mi, d, k) for mi, d, k in zip(st.minute, st.hg - st.ag, st.sk)])
    p = np.clip(p, 1e-4, 1 - 1e-4)
    base = np.full(len(p), results(tr).mean())
    lp = np.log(p / (1 - p))
    slope = LogisticRegression(C=1e6).fit(lp.reshape(-1, 1), st.y).coef_[0, 0]   # 1.0 = perfectly calibrated spread
    out.append(f"| {s // 10000}-{str(s % 10000)[2:]} | {len(p):,} | {log_loss(st.y, p):.4f} | {brier_score_loss(st.y, p):.4f} | {slope:.2f} | {log_loss(st.y, base):.4f} |")
    cal_all.append(pd.DataFrame({"p": p, "y": st.y}))
cal = pd.concat(cal_all)
cal["bin"] = pd.cut(cal.p, [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1])
out += ["", "Calibration, all seasons pooled:", "", "| Predicted | States | Mean predicted | Home won |", "|---|---|---|---|"]
for b, g in cal.groupby("bin", observed=True):
    out.append(f"| {b} | {len(g):,} | {g.p.mean():.3f} | {g.y.mean():.3f} |")

# ---------- deserve to win and faceoffs on 2026-27 with forward xG ----------
sh = xg.features(ev[ev.type != "faceoff"])
cur = seasons[-1]
m = xg.fit(sh[sh.season.isin(seasons[-4:-1])])
te = sh[sh.season == cur].copy(); te["xg"] = xg.predict(m, te)
_, ot_home = gamedata.fit_wp(ev[ev.season != cur])
res = results(ev[ev.season == cur])
rng = np.random.default_rng(7)
rows = []
for gid, g in te[te.empty_net == 0].groupby("game_id"):
    ph = g.xg[g.team_id == g.home_id].values; pa = g.xg[g.team_id != g.home_id].values
    n = 10000
    gh = (rng.random((n, len(ph))) < ph).sum(1); ga = (rng.random((n, len(pa))) < pa).sum(1)
    rows.append((gid, ((gh > ga).sum() + (gh == ga).sum() * ot_home) / n, ph.sum() - pa.sum()))
d = pd.DataFrame(rows, columns=["game_id", "dtw", "xgd"]).set_index("game_id").join(res.rename("y")).dropna()
out += ["", f"## Deserve to win ({cur // 10000}-{str(cur % 10000)[2:]} games to date, {len(d)} games)", "",
        f"Home deserve-to-win vs actual home win: AUC {roc_auc_score(d.y, d.dtw):.3f}, Brier {brier_score_loss(d.y, d.dtw):.4f} "
        f"(coin flip 0.2500, home-rate-only {brier_score_loss(d.y, np.full(len(d), d.y.mean())):.4f}). Overtime home win rate used for replayed ties: {ot_home:.3f}.", "",
        "| Deserve-to-win (home) | Games | Mean | Home won |", "|---|---|---|---|"]
for b, g in d.groupby(pd.cut(d.dtw, [0, .2, .35, .5, .65, .8, 1]), observed=True):
    out.append(f"| {b} | {len(g)} | {g.dtw.mean():.3f} | {g.y.mean():.3f} |")
flip = ((d.dtw > .5) != (d.y == 1)).mean()
out += ["", f"The side under 50% won {flip:.0%} of games."]

# faceoffs: xG for and against in the 20 seconds after each draw, by zone of the draw (from the winner's view)
f = ev[(ev.season == cur) & (ev.type == "faceoff") & (ev.period_type != "SO")].copy()
f["t"] = (f.period - 1) * 1200 + f.sec
te["t"] = (te.period - 1) * 1200 + te.sec
te_by = {k: v for k, v in te.groupby("game_id")}
recs = []
for gid, fg in f.groupby("game_id"):
    s = te_by.get(gid)
    if s is None: continue
    ts, tm, x = s.t.values, s.team_id.values, s.xg.values
    ft = fg.t.values; nxt = np.r_[ft[1:], 1e9]
    for t0, t1, w, z in zip(ft, nxt, fg.team_id.values, fg.zone.values):
        msk = (ts >= t0) & (ts <= min(t0 + 20, t1))
        recs.append((z, x[msk & (tm == w)].sum(), x[msk & (tm != w)].sum()))
fr = pd.DataFrame(recs, columns=["zone", "xf", "xa"])
fr["net"] = fr.xf - fr.xa
# Value of winning a draw = winner's net xG minus what that same team nets when it loses a draw at the same dot.
# Losing an offensive-zone draw means the opponent won a defensive-zone draw, so swing(O) = net(O) + net(D); neutral: 2*net(N).
net = fr.groupby("zone").net.mean(); cnt = fr.zone.value_counts()
sw = {"O": net.O + net.D, "D": net.O + net.D, "N": 2 * net.N}
avg = sum(sw[z] * cnt[z] for z in sw) / cnt.sum()
out += ["", "## Faceoff value (2026-27 to date)", "",
        "Net xG for the team that won the draw, in the 20 seconds after it (or until the next draw), by zone from the winner's view. "
        "The value of a win is the swing: what a team nets when it wins a draw at that dot minus what it nets when it loses one there.", "",
        "| Zone (winner's view) | Draws | xG for | xG against | Winner's net | Swing per win | Wins per goal |", "|---|---|---|---|---|---|---|"]
for z in ["O", "N", "D"]:
    g = fr[fr.zone == z]
    out.append(f"| {dict(O='Offensive', N='Neutral', D='Defensive')[z]} | {len(g):,} | {g.xf.mean():.4f} | {g.xa.mean():.4f} | {g.net.mean():+.4f} | {sw[z]:.4f} | {1 / sw[z]:.0f} |")
out.append(f"| All draws | {len(fr):,} | | | | {avg:.4f} | {1 / avg:.0f} |")
(HERE / "VALIDATION.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
