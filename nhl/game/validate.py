"""Out-of-sample checks for the NHL game models other than xG (xG has its own report, XG_REPORT.md).
Run it after any change to gamedata.py, xg.py or this file; about 20 minutes on one core.

Writes nhl/game/VALIDATION.md. Every number on the Methods pages for live win probability, deserve-to-win and
faceoff value comes from here.

xG here is always out of sample: from 2024-25 on, each season is scored by a model fit on the three seasons before it
(the production recipe); 2021-22 to 2023-24 have no three earlier seasons in the data, so each is scored by a model fit
on the three nearest other completed seasons (used only for the live model's pregame prior, never for Deserve to Win).
"""
import pathlib, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, brier_score_loss

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import xg, gamedata, pregame  # noqa: E402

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
    a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
    e["sk"] = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)   # effective edge, as gamedata.wp_at
    e["en_h"], e["en_a"] = (h_g == 0).astype(int), (a_g == 0).astype(int)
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

# ---------- out-of-sample xG for every season (see the module doc) ----------
sh = xg.features(ev[ev.type != "faceoff"])
done = [x for x in seasons if x != seasons[-1]]
te_by_season = {}
for i, s_ in enumerate(seasons):
    tr_s = seasons[i - xg.WINDOW:i] if i >= xg.WINDOW else sorted(sorted([x for x in done if x != s_], key=lambda x: (abs(seasons.index(x) - i), x))[:xg.WINDOW])
    m = xg.fit(sh[sh.season.isin(tr_s)])
    te_s = sh[sh.season == s_].copy(); te_s["xg"] = xg.predict(m, te_s); te_by_season[s_] = te_s
# pregame chance of every game, walk-forward (pregame.py v2 on the out-of-sample xG): the live model's prior
PRE = pregame.walk_forward(pregame.features(pregame.games(ev, pd.concat(te_by_season.values()))))

out += ["## Live win probability v2", "",
        "Skater edge counts a pulled goalie's extra attacker as even strength; each pulled goalie has its own term. The pregame "
        "chance (pregame.py, walk-forward, from games before each one) sets the chance at puck drop and fades as the game goes on. "
        f"Games scored: those with a pregame chance ({int(PRE.notna().sum()):,} of {len(PRE):,}; the first weeks of "
        f"{seasons[0] // 10000}-{str(seasons[0] % 10000)[2:]} have too few earlier games).", "", "| Season tested | Game states | Log loss | Brier | Calibration slope | Baseline log loss (home rate only) |", "|---|---|---|---|---|---|"]
cal_all = []
for s in seasons:
    tr, te = ev[ev.season != s], ev[ev.season == s]
    m, ot = gamedata.fit_wp(tr, PRE)
    st = states(te[te.game_id.isin(PRE.dropna().index)]); y = results(te).reindex(st.game_id).values
    # one row per minute per game so long games and busy periods don't dominate
    st = st.assign(y=y, mb=st.minute.astype(int)).groupby(["game_id", "mb"]).last().reset_index()
    lpre = gamedata.logit_pre(PRE.reindex(st.game_id).values)
    p = np.array([gamedata.wp_home(m, ot, mi, d, k, eh, ea, l) for mi, d, k, eh, ea, l in zip(st.minute, st.hg - st.ag, st.sk, st.en_h, st.en_a, lpre)])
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

# ---------- deserve to win: forward xG, each season scored by a model fit on the three seasons before it ----------
cur = seasons[-1]
allres = results(ev)
ot_ids = set(ev[ev.period >= 4].game_id.unique())
rows = []
for s_ in seasons[xg.WINDOW:]:
    te_s = te_by_season[s_]   # forward: fit on the three seasons before it
    others = allres[allres.index.isin(list(ot_ids)) & ~allres.index.isin(te_s.game_id.unique())]
    ot_s = float(others.mean())   # home overtime/shootout win rate in the other seasons
    for gid, g in te_s[~te_s.empty_net].groupby("game_id"):
        hm = (g.team_id == g.home_id).values
        ph, pa = g.xg.values[hm], g.xg.values[~hm]
        gh, ga = int(g.goal.values[hm].sum()), int(g.goal.values[~hm].sum())
        v = np.sum(ph * (1 - ph)) + np.sum(pa * (1 - pa))
        rows.append((gid, s_, g.home_id.iloc[0], g.away_id.iloc[0], gamedata.deserve(ph, pa, ot_s), ph.sum(), pa.sum(), gh, ga,
                     (gh - ga - ph.sum() + pa.sum()) / np.sqrt(v)))
    if s_ == cur: ot_home = ot_s
te = te_by_season[cur]
d = pd.DataFrame(rows, columns=["game_id", "season", "home_id", "away_id", "dtw", "xh", "xa", "gh", "ga", "z"]).set_index("game_id").join(allres.rename("y")).dropna()
d["dec_ot"] = d.index.isin(ot_ids)
lab = lambda s_: f"{s_ // 10000}-{str(s_ % 10000)[2:]}"
out += ["", "## Deserve to win", "",
        "Each game's unblocked shots (empty net excluded) replayed at average goaltending, worked out exactly. "
        "The test that fits this measure is whether the replay's spread matches what happens, and whether a team's average over "
        "half its games says more about its other half than its results do. Picking the actual winner is not the goal: a team "
        "can deserve to win and lose.", "",
        "### Replay calibration", "",
        "Actual goal difference (empty net excluded) minus the replay's expected difference, over the replay's standard deviation. "
        "If the replay spread is right this has SD 1.00 and about 80% of games fall inside the replay's central 80%.", "",
        "| Season tested | Games | SD of standardized goal difference | Inside central 80% (normal approximation) |", "|---|---|---|---|"]
for s_, g in d.groupby("season"):
    out.append(f"| {lab(s_)} | {len(g)} | {g.z.std():.3f} | {100 * np.mean(np.abs(g.z) < 1.2816):.1f}% |")
out.append(f"| All | {len(d)} | {d.z.std():.3f} | {100 * np.mean(np.abs(d.z) < 1.2816):.1f}% |")
# split-half: full seasons only
L = pd.concat([pd.DataFrame({"season": d.season, "team": d.home_id, "dtw": d.dtw, "xf": d.xh, "xa": d.xa, "win": d.y, "ot": d.dec_ot}),
               pd.DataFrame({"season": d.season, "team": d.away_id, "dtw": 1 - d.dtw, "xf": d.xa, "xa": d.xh, "win": 1 - d.y, "ot": d.dec_ot})])
L = L[L.season < cur].sort_index()
L["pts"] = (2 * L.win + (1 - L.win) * L.ot) / 2
L["k"] = L.groupby(["season", "team"]).cumcount()
R = []
for (s_, t_), g in L.groupby(["season", "team"]):
    a_, b_ = g[g.k % 2 == 0], g[g.k % 2 == 1]
    R.append((a_.dtw.mean(), a_.xf.sum() / (a_.xf.sum() + a_.xa.sum()), a_.pts.mean(), b_.pts.mean()))
R = pd.DataFrame(R, columns=["dtw", "xshare", "pts", "y"])
out += ["", f"### Split half ({', '.join(lab(s_) for s_ in sorted(L.season.unique()))}, {len(R)} team-seasons)", "",
        "Correlation with points % in a team's other games (odd-numbered games predicting even-numbered ones):", "",
        "| Predictor (odd games) | r with points % (even games) |", "|---|---|",
        f"| Average Deserve to Win | {np.corrcoef(R.dtw, R.y)[0, 1]:.3f} |", f"| xG share (empty net excluded) | {np.corrcoef(R.xshare, R.y)[0, 1]:.3f} |",
        f"| Points % | {np.corrcoef(R.pts, R.y)[0, 1]:.3f} |"]
dc = d[d.season == cur]
out += ["", f"For reference only, {lab(cur)} ({len(dc)} games): the side under 50% won {((dc.dtw > .5) != (dc.y == 1)).mean():.0%} of games; "
        f"Brier against the winner {brier_score_loss(dc.y, dc.dtw):.4f} (coin flip 0.2500). Overtime home win rate used for replayed ties: {ot_home:.3f} "
        "(the recap recomputes it from all games each run)."]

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
        msk = (ts > t0) & (ts <= min(t0 + 20, t1))   # a shot in the draw's own second is the stoppage shot before it (as gamedata.py)
        recs.append((z, x[msk & (tm == w)].sum(), x[msk & (tm != w)].sum()))
fr = pd.DataFrame(recs, columns=["zone", "xf", "xa"])
fr["net"] = fr.xf - fr.xa
# Value of winning a draw = winner's net xG minus what that same team nets when it loses a draw at the same dot.
# Losing an offensive-zone draw means the opponent won a defensive-zone draw, so swing(O) = net(O) + net(D); neutral: 2*net(N).
net = fr.groupby("zone").net.mean(); cnt = fr.zone.value_counts()
sw = {"O": net.O + net.D, "D": net.O + net.D, "N": 2 * net.N}
avg = sum(sw[z] * cnt[z] for z in sw) / cnt.sum()
out += ["", f"## Faceoff value ({lab(cur)} to date)", "",
        "Net xG for the team that won the draw, in the 20 seconds after it (or until the next draw), by zone from the winner's view. "
        "Shots logged in the same second as the draw are left out (they are the shot that caused the stoppage). "
        "The value of a win is the swing: what a team nets when it wins a draw at that dot minus what it nets when it loses one there.", "",
        "| Zone (winner's view) | Draws | xG for | xG against | Winner's net | Swing per win | Wins per goal |", "|---|---|---|---|---|---|---|"]
for z in ["O", "N", "D"]:
    g = fr[fr.zone == z]
    out.append(f"| {dict(O='Offensive', N='Neutral', D='Defensive')[z]} | {len(g):,} | {g.xf.mean():.4f} | {g.xa.mean():.4f} | {g.net.mean():+.4f} | {sw[z]:.4f} | {1 / sw[z]:.0f} |")
out.append(f"| All draws | {len(fr):,} | | | | {avg:.4f} | {1 / avg:.0f} |")
(HERE / "VALIDATION.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
