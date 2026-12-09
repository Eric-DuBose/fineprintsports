"""Model 7 review: faceoff value (validate.py season table; gamedata.py per-game impact). Writes /tmp/nhl-review/faceoff.md.

Season value: net xG for the draw winner in the window after each draw, by zone from the winner's view, swing
V_O = V_D = N_O + N_D, V_N = 2 N_N, wins per goal = 1 / weighted mean swing (validate.py). Out-of-sample xG.
Checks: every season with a bootstrap interval (games resampled), window length, the window boundary (validate.py
counts a shot at the draw's own second, gamedata.py does not), 5-on-5 draws only, and per-game impact on the recap
(Deserve to Win with and without chances off won draws): production Monte Carlo vs exact, and whether the noise flips
the recap's faceoff headline (thresholds at 2 and 5 points).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import numpy as np, pandas as pd
import common as C

sh = C.oos_shots(); ev = C.events(); res = C.results()
OT = float(res[res.decision != "REG"].home_win.mean())
sh = sh.assign(t=(sh.period - 1) * 1200 + sh.sec)
fo = ev[(ev.type == "faceoff") & (ev.period_type != "SO")].assign(t=lambda d: (d.period - 1) * 1200 + d.sec)
sh_by = {k: v for k, v in sh.groupby("game_id")}

def windows(season, W=20, incl=True, five=False):
    recs = []
    f = fo[fo.season == season]
    for gid, fg in f.groupby("game_id"):
        s = sh_by.get(gid)
        if s is None: continue
        ts, tm, x = s.t.values, s.team_id.values, s.xg.values
        ft = fg.t.values; nxt = np.r_[ft[1:], 1e9]
        for t0, t1, w, z, sit in zip(ft, nxt, fg.team_id.values, fg.zone.values, fg.situation.values):
            if five and sit != 1551: continue
            lo = (ts >= t0) if incl else (ts > t0)
            msk = lo & (ts <= min(t0 + W, t1))
            recs.append((gid, z, x[msk & (tm == w)].sum(), x[msk & (tm != w)].sum()))
    fr = pd.DataFrame(recs, columns=["game_id", "zone", "xf", "xa"]); fr["net"] = fr.xf - fr.xa
    return fr

def swing(fr):
    net = fr.groupby("zone").net.mean(); cnt = fr.zone.value_counts()
    sw = {"O": net.O + net.D, "D": net.O + net.D, "N": 2 * net.N}
    avg = sum(sw[z] * cnt[z] for z in sw) / sum(cnt[z] for z in sw)
    return sw, avg

def boot(fr, n=300, seed=1):
    rng = np.random.default_rng(seed)
    gids = fr.game_id.unique(); by = {g: d for g, d in fr.groupby("game_id")}
    vals = []
    for _ in range(n):
        pick = rng.choice(gids, len(gids))
        vals.append(swing(pd.concat([by[g] for g in pick]))[1])
    return np.percentile(vals, [2.5, 97.5])

out = ["# Faceoff value review", "", __doc__.strip(), ""]
rows = []
for s in C.SEASONS:
    fr = windows(s)
    sw, avg = swing(fr); lo, hi = boot(fr)
    rows.append(dict(season=C.label(s), draws=len(fr), swing_O=sw["O"], swing_N=sw["N"], swing_all=avg, wins_per_goal=1 / avg, ci_wins_per_goal=f"{1 / hi:.0f} to {1 / lo:.0f}"))
    print("  season", s, flush=True)
out += ["## By season (20-second window, validate.py rules)", "", C.md_table(pd.DataFrame(rows), "{:.4f}"), ""]
cur = C.CUR
wrows = []
for W in (10, 20, 30, 45):
    for incl in (True, False):
        sw, avg = swing(windows(cur, W, incl)); wrows.append(dict(window_s=W, counts_same_second=incl, swing_all=avg, wins_per_goal=1 / avg))
sw5, avg5 = swing(windows(cur, five=True))
out += ["## Window and boundary (2026-27)", "", C.md_table(pd.DataFrame(wrows), "{:.4f}"), "",
        f"5-on-5 draws only (2026-27): swing {avg5:.4f}, {1 / avg5:.0f} wins per goal.", ""]

# per-game impact on the recap, exact vs Monte Carlo
def mc(ph, pa, n=10000, seed=7):
    rng = np.random.default_rng(seed)
    gh = (rng.random((n, len(ph))) < ph).sum(1); ga = (rng.random((n, len(pa))) < pa).sum(1)
    return float(((gh > ga).sum() + (gh == ga).sum() * OT) / n)
def cat(imp):
    m = abs(imp); return "none" if m < 2 else ("small" if m < 5 else "large")
rows = []
for gid, s in sh[(sh.season == cur) & ~sh.empty_net].groupby("game_id"):
    fg = fo[fo.game_id == gid]
    ft, fw = fg.t.values, fg.team_id.values; nxt = np.r_[ft[1:], 1e9]
    def off(team, t):
        return any(w == team and t0 < t <= min(t0 + 20, t1) for t0, t1, w in zip(ft, nxt, fw))
    hm = (s.team_id == s.home_id).values
    keep = np.array([not off(tm, t) for tm, t in zip(s.team_id.values, s.t.values)])
    ph, pa = s.xg.values[hm], s.xg.values[~hm]
    ph0, pa0 = s.xg.values[hm & keep], s.xg.values[~hm & keep]
    ex = 100 * (C.dtw_exact(ph, pa, OT) - C.dtw_exact(ph0, pa0, OT))
    m_ = 100 * (mc(ph, pa) - mc(ph0, pa0))
    rows.append((gid, ex, m_))
I = pd.DataFrame(rows, columns=["game_id", "exact", "mc"])
flip = (I.exact.map(cat) != I.mc.map(cat)) | (np.sign(I.exact) != np.sign(I.mc))
out += ["## Recap faceoff impact (2026-27 games)", "",
        f"{len(I)} games. Impact in win-chance points, exact: mean absolute {I.exact.abs().mean():.2f}, 90th percentile {I.exact.abs().quantile(.9):.2f}. "
        f"Monte Carlo minus exact: SD {np.std(I.mc - I.exact):.2f} points, largest {np.max(np.abs(I.mc - I.exact)):.2f}. "
        f"The headline category (under 2, 2 to 5, 5+ points, and which team) differs from the exact one in {int(flip.sum())} games ({100 * flip.mean():.1f}%).", ""]
C.write("faceoff.md", "\n".join(out))
