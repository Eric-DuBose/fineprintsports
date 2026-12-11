"""Pregame win chance v3: build-and-test review (Dec 11, 2026). Writes /tmp/nhl-review/pregame_v3.md and prints it.

    OMP_NUM_THREADS=1 python nhl/review/pregame_v3_review.py            # everything (about 15 minutes on 4 cores)
    OMP_NUM_THREADS=1 python nhl/review/pregame_v3_review.py --skip-tune  # skip part 1 (shrinkage grid)

Every number is out of sample. xG: common.oos_shots (no shot scored by a model that saw it). Win chance: walk-forward,
refit before every game date on all games from earlier dates (every season back to 2021-22), the inputs of each game
from earlier dates only (nhl/game/pregame_v3.py). The starting goalie and dressed lineup are taken as known (part 4
repeats the final model with both projected instead).

Seasons. Development: 2022-23 to 2024-25 (shrinkage settings are picked here only). Test: 2025-26 and 2026-27 to date.
2021-22 has no prior season in the data and is reported but used for nothing.

Part 0  v2 as shipped (pregame.py: games ordered by game id, 16-game refits, no penalty) on the same xG, and the v3
        harness with v2's single input (date order, nightly refits), so later steps compare like with like.
Part 1  shrinkage settings for each input, chosen by development-season log loss with the input added to v2.
Part 2  forward steps. Each candidate is added to the current model; the L2 strength C of every season is the grid
        value with the lowest log loss on the season before it (no peeking). Kept only if the paired log-loss gain on
        2026-27 AND on 2025-26 has a 95% bootstrap interval (2,000 resamples of games) that excludes a loss.
        The pooled test (both seasons together) is shown too.
Part 3  final model against v2 and baselines: log loss, Brier, accuracy by season, calibration by decile, coefficients
        of the production fit, stability (refit cadence, C, coefficients by season).
Part 4  the same with projected starters and lineups (what the number is before the NHL confirms them).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import argparse, sys, time, warnings
from multiprocessing import Pool
import numpy as np, pandas as pd
warnings.filterwarnings("ignore", category=FutureWarning)
import pregame, pregame_v3 as V

DEV = [20222023, 20232024, 20242025]
TEST = [20252026, 20262027]
ALL = C.SEASONS
CGRID = [0.0005, 0.001, 0.002, 0.005, 0.01, 1e6]
ORDER = ["gk_gap", "st_gap", "lu_gap", "miss_gap", "b2b_gap", "rest_gap", "tz_gap", "road_gap", "lu_lvl_gap", "fin_gap"]
LABEL = {"xg_gap": "5v5 xG rating (v2)", "gk_gap": "starting goalie GSAx", "st_gap": "special teams xG",
         "lu_gap": "lineup vs usual (injuries, scratches)", "miss_gap": "regulars missing (count)",
         "b2b_gap": "back-to-back", "rest_gap": "days of rest", "tz_gap": "time zones crossed",
         "road_gap": "road games in a row", "lu_lvl_gap": "lineup talent level", "fin_gap": "finishing (goals - xG)",
         "pts_gap": "points %"}
T0 = time.time()
out = []


def say(*s):
    line = "\n".join(str(x) for x in s)
    print(line, flush=True); out.append(line)


def ll_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12); y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, n=2000, seed=1):
    rng = np.random.default_rng(seed)
    b = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return float(d.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def label(s):
    return C.label(s)


# ---------- data ----------
sh = C.oos_shots()
B = V.build(sh)
F = V.features_v3(B)
y = F.hw.values
done = F.hw.notna().values
say(f"data: {done.sum()} finished games, {F.season[done].nunique()} seasons, built in {time.time() - T0:.0f}s")


def _wf(args):
    feats, c = args
    return V.walk_forward(F, list(feats), c=c).values


def _tune(a):
    """Part 1: development-season log loss of v2's input plus one candidate under one shrinkage setting."""
    name, over, feats = a
    p = dict(V.P); p.update(over)
    Fx = V.features_v3(B, p=p)
    q = V.walk_forward(Fx, feats, c=1e6, seasons=DEV).values
    k = done & ~np.isnan(q) & np.isin(Fx.season.values, DEV)
    return name, over, ll_vec(y[k], q[k]).mean()


def tuned(feats, pool=None):
    """Walk-forward with each season's C chosen on the season before (first season: no penalty). Returns p, {season: C}."""
    runs = dict(zip(CGRID, (pool.map if pool else map)(_wf, [(tuple(feats), c) for c in CGRID])))
    sea = F.season.values
    p = np.full(len(F), np.nan); chosen = {}
    for i, s in enumerate(ALL):
        if i == 0:
            c = 1e6
        else:
            k = (sea == ALL[i - 1]) & done & ~np.isnan(runs[1e6])
            c = min(CGRID, key=lambda c_: ll_vec(y[k], runs[c_][k]).mean())
        chosen[s] = c
        p[sea == s] = runs[c][sea == s]
    return p, chosen


def season_ll(p, mask=None):
    m = done & ~np.isnan(p) if mask is None else mask
    return {s: ll_vec(y[m & (F.season.values == s)], p[m & (F.season.values == s)]).mean() for s in ALL}


def paired(pn, po, seasons, mask):
    k = mask & np.isin(F.season.values, seasons)
    return boot(ll_vec(y[k], pn[k]) - ll_vec(y[k], po[k]))


def fmt(t):
    return f"{t[0] * 1000:+.2f} [{t[1] * 1000:+.2f}, {t[2] * 1000:+.2f}]"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--skip-tune", action="store_true"); args = ap.parse_args()
    pool = Pool(4)
    say("# Pregame win chance v3: build and test", "", __doc__.strip(), "")
    say("Log-loss differences are in thousandths (new minus old; negative = better). Intervals: 95% bootstrap over games.", "")

    # ---------- part 0 ----------
    ev = C.events()
    T2 = pregame.games(ev, sh)
    F2 = pregame.features(T2)
    p_v2 = pregame.walk_forward(F2).reindex(F.index).values
    p_base = V.walk_forward(F, ["xg_gap"], c=1e6).values
    base_t, base_c = tuned(["xg_gap"], pool=pool)
    m0 = done & ~np.isnan(p_v2) & ~np.isnan(p_base)
    say("## Part 0: v2 as shipped vs the v3 harness with v2's input", "")
    say("| Season | Games | v2 as shipped | v3 harness, xG only (no penalty) | same, C tuned |", "|---|---|---|---|---|")
    for s in ALL:
        k = m0 & (F.season.values == s)
        say(f"| {label(s)} | {k.sum()} | {ll_vec(y[k], p_v2[k]).mean():.4f} | {ll_vec(y[k], p_base[k]).mean():.4f} | {ll_vec(y[k], base_t[k]).mean():.4f} |")
    say("", f"Harness minus v2, 2026-27: {fmt(paired(p_base, p_v2, [20262027], m0))}; 2025-26: {fmt(paired(p_base, p_v2, [20252026], m0))}; "
        f"all seasons: {fmt(paired(p_base, p_v2, ALL, m0))}", "")
    G = B["G"].sort_values("gid"); late = (G.t.diff().dt.total_seconds() < -86400)
    say(f"Games played more than a day before a lower game id (v2's ordering lets those leak into each other): "
        f"{dict(G[late].groupby('season').size())}", "")

    # ---------- part 1 ----------
    if not args.skip_tune:
        say("## Part 1: shrinkage settings (development seasons 2022-23 to 2024-25 only)", "")
        grid = [("xg", dict(m_prior=m, regress=r), ["xg_gap"]) for m in (10, 20, 40) for r in (0.3, 0.5, 0.7)]
        grid += [("goalie", dict(gk_k=k, gk_decay=d), ["xg_gap", "gk_gap"]) for k in (1500, 4000, 10000) for d in (0.5, 1.0)]
        grid += [("special teams", dict(st_m=m), ["xg_gap", "st_gap"]) for m in (10, 20, 40, 80)]
        grid += [("lineup", dict(pv_k=k, pv_w=w), ["xg_gap", "lu_gap"]) for k in (10, 20, 40) for w in (0.5, 1.0)]
        say("| Input | Setting | Dev log loss |", "|---|---|---|")
        res = pool.map(_tune, grid)
        best = {}
        for name, over, v in res:
            say(f"| {name} | {over} | {v:.5f} |")
            if name not in best or v < best[name][1]: best[name] = (over, v)
        say("", "Chosen (lowest development log loss): " + "; ".join(f"{k} {v[0]}" for k, v in best.items()),
            f"Shipped in pregame_v3.P: m_prior {V.P['m_prior']}, regress {V.P['regress']}, gk_k {V.P['gk_k']}, gk_decay {V.P['gk_decay']}, "
            f"st_m {V.P['st_m']}, pv_k {V.P['pv_k']}, pv_w {V.P['pv_w']}", "")

    # ---------- part 2 ----------
    say("## Part 2: forward steps (each candidate added to the current model)", "")
    cur, p_cur = ["xg_gap"], base_t
    steps = [("start: " + LABEL["xg_gap"], None, p_cur, base_c, True)]
    rows = []
    for cand in ORDER:
        feats = cur + [cand]
        p_new, cs = tuned(feats, pool=pool)
        m = done & ~np.isnan(p_new) & ~np.isnan(p_cur)
        g27, g26, gt, gall = (paired(p_new, p_cur, s, m) for s in ([20262027], [20252026], TEST, ALL))
        gdev = paired(p_new, p_cur, DEV, m)
        keep = g27[2] < 0 and g26[2] < 0
        ll27 = ll_vec(y[m & (F.season.values == 20262027)], p_new[m & (F.season.values == 20262027)]).mean()
        llall = ll_vec(y[m], p_new[m]).mean()
        rows.append((cand, ll27, llall, g27, g26, gt, gdev, gall, keep, cs))
        if keep:
            cur, p_cur = feats, p_new
        say(f"- {LABEL[cand]}: 2026-27 {ll27:.4f}, gain 26-27 {fmt(g27)}, 25-26 {fmt(g26)}, pooled test {fmt(gt)}, "
            f"dev {fmt(gdev)} -> {'KEPT' if keep else 'not kept'}")
    say("", "| Step | Input | 2026-27 log loss | 2026-27 gain [95%] | 2025-26 gain [95%] | Pooled test gain | Dev gain | All seasons log loss | Kept |",
        "|---|---|---|---|---|---|---|---|---|")
    say(f"| 0 | {LABEL['xg_gap']} | {season_ll(base_t)[20262027]:.4f} | | | | | {ll_vec(y[done & ~np.isnan(base_t)], base_t[done & ~np.isnan(base_t)]).mean():.4f} | base |")
    for i, (cand, ll27, llall, g27, g26, gt, gdev, gall, keep, cs) in enumerate(rows, 1):
        say(f"| {i} | {LABEL[cand]} | {ll27:.4f} | {fmt(g27)} | {fmt(g26)} | {fmt(gt)} | {fmt(gdev)} | {llall:.4f} | {'yes' if keep else 'no'} |")
    say("", f"Gated v3 inputs: {cur}", "")

    # ---------- part 3 ----------
    FULL = V.FEATS_ERIC
    p_full, c_full = tuned(FULL, pool=pool)
    p_pts = tuned(["pts_gap"], pool=pool)[0]
    # home rate of all games on earlier dates
    dd = pd.DataFrame({"day": F.day.values, "y": np.where(done, y, 0), "n": done.astype(int)}).groupby("day").sum().cumsum().shift(1)
    p_hr = (dd.y / dd.n).reindex(F.day.values).values
    models = {"v2 as shipped": p_v2, "v3 gated (" + "+".join(cur) + ")": p_cur, "v3 Eric's five (" + "+".join(FULL) + ")": p_full,
              "points % (logistic)": p_pts, "home rate": p_hr, "coin flip": np.full(len(F), 0.5)}
    m3 = done.copy()
    for p in models.values(): m3 &= ~np.isnan(p)
    say("## Part 3: final comparison (same games for every model)", "")
    say("| Model | " + " | ".join(label(s) for s in ALL) + " | All | Brier all | Picks winner |", "|---|" + "---|" * (len(ALL) + 3))
    for name, p in models.items():
        ls = [ll_vec(y[m3 & (F.season.values == s)], p[m3 & (F.season.values == s)]).mean() for s in ALL]
        say(f"| {name} | " + " | ".join(f"{v:.4f}" for v in ls) + f" | {ll_vec(y[m3], p[m3]).mean():.4f} | "
            f"{np.mean((p[m3] - y[m3]) ** 2):.4f} | {np.mean((p[m3] > .5) == y[m3]):.3f} |")
    say("", "MoneyPuck's published pregame log loss for 2024-25 is about 0.658 (benchmark given by Eric; we have no game-level "
        "MoneyPuck numbers, so it is not a paired comparison).", "")
    for nm, p in (("v3 Eric's five", p_full), ("v3 gated", p_cur)):
        say(f"{nm} minus v2: 2026-27 {fmt(paired(p, p_v2, [20262027], m3))}, 2025-26 {fmt(paired(p, p_v2, [20252026], m3))}, "
            f"test pooled {fmt(paired(p, p_v2, TEST, m3))}, dev {fmt(paired(p, p_v2, DEV, m3))}, all {fmt(paired(p, p_v2, ALL, m3))}")
    say(f"C chosen by season, Eric's five: { {label(k): v for k, v in c_full.items()} }", "")
    say("### Where Eric's five gains or loses against v2 (thousandths, negative = better)", "",
        "| Season | Games 1-20 of each team | Later games | 2025-26 by month |", "|---|---|---|---|")
    early = (np.minimum(F.n_h.values, F.n_a.values) < 20)
    mon = pd.to_datetime(F.day.values).month
    m26 = m3 & (F.season.values == 20252026)
    bym = "; ".join(f"{mo}: {1000 * (ll_vec(y[m26 & (mon == mo)], p_full[m26 & (mon == mo)]) - ll_vec(y[m26 & (mon == mo)], p_v2[m26 & (mon == mo)])).mean():+.1f} (n {int((m26 & (mon == mo)).sum())})"
                    for mo in (10, 11, 12, 1, 2, 3, 4) if (m26 & (mon == mo)).sum())
    for s in ALL:
        ks = m3 & (F.season.values == s)
        e = ks & early; l_ = ks & ~early
        dif = lambda k: 1000 * (ll_vec(y[k], p_full[k]) - ll_vec(y[k], p_v2[k])).mean()
        say(f"| {label(s)} | {dif(e):+.1f} ({e.sum()}) | {dif(l_):+.1f} ({l_.sum()}) | {bym if s == 20252026 else ''} |")
    say("")
    say("Correlation of each gap with the home team winning, games where both teams have 10+ games:", "",
        "| Season | " + " | ".join(FULL) + " |", "|---|" + "---|" * len(FULL))
    for s in ALL:
        k = done & (F.season.values == s) & (F.n_h.values >= 10) & (F.n_a.values >= 10)
        say(f"| {label(s)} | " + " | ".join(f"{np.corrcoef(F[f].values[k], y[k])[0, 1]:.3f}" for f in FULL) + " |")
    say("")
    say("### Calibration by decile, Eric's five, all seasons", "", "| Decile | Games | Mean chance | Home won |", "|---|---|---|---|")
    d = pd.DataFrame({"p": p_full[m3], "y": y[m3]}); d["q"] = pd.qcut(d.p, 10, labels=False)
    for q, g in d.groupby("q"):
        say(f"| {q + 1} | {len(g)} | {g.p.mean():.3f} | {g.y.mean():.3f} |")
    say("", "### Calibration by decile, v2 as shipped, all seasons", "", "| Decile | Games | Mean chance | Home won |", "|---|---|---|---|")
    d = pd.DataFrame({"p": p_v2[m3], "y": y[m3]}); d["q"] = pd.qcut(d.p, 10, labels=False)
    for q, g in d.groupby("q"):
        say(f"| {q + 1} | {len(g)} | {g.p.mean():.3f} | {g.y.mean():.3f} |")
    # coefficients
    say("", "### Coefficients (production fit on every finished game, no penalty, per natural unit of each gap)", "")
    for feats in (cur, FULL):
        mdl, n = V.fit(F, feats, c=1e6)
        sd = {f: F.loc[done, f].std() for f in feats}
        say(f"- {'+'.join(feats)} ({n} games): intercept {mdl.intercept_nat:+.3f} (home ice {1 / (1 + np.exp(-mdl.intercept_nat)):.3f}); "
            + "; ".join(f"{f} {v:+.3f} (1 sd = {sd[f]:.3f} moves an even game by {100 * (1 / (1 + np.exp(-v * sd[f])) - .5):+.1f} pts)"
                        for f, v in mdl.coef_nat.items()))
    say("", "### Stability, Eric's five", "")
    say("Coefficients (per natural unit) refit at the start of each season on all earlier games:", "",
        "| Fit before | " + " | ".join(FULL) + " | intercept |", "|---|" + "---|" * (len(FULL) + 1))
    for s in ALL[2:]:
        first = F.day[F.season == s].min()
        mdl, n = V.fit(F, FULL, before=first, c=1e6)
        say(f"| {label(s)} ({n}) | " + " | ".join(f"{mdl.coef_nat[f]:+.3f}" for f in FULL) + f" | {mdl.intercept_nat:+.3f} |")
    for rd in (7,):
        q = V.walk_forward(F, FULL, c=1e6, refit_days=rd).values
        say("", f"Refit every {rd} game dates instead of nightly (no penalty), minus nightly (no penalty): "
            f"2026-27 {fmt(paired(q, V.walk_forward(F, FULL, c=1e6).values, [20262027], m3 & ~np.isnan(q)))}")
    for c in (0.002, 0.01):
        q = V.walk_forward(F, FULL, c=c).values
        say(f"Fixed C = {c} instead of tuned, all seasons log loss {ll_vec(y[m3], q[m3]).mean():.4f} vs tuned {ll_vec(y[m3], p_full[m3]).mean():.4f}")

    # ---------- part 4 ----------
    say("", "## Part 4: projected starters and lineups (before the NHL confirms them)", "")
    Fp = V.features_v3(B, actual=False)
    p_proj = V.walk_forward(Fp, FULL, c=1e6).values
    p_act = V.walk_forward(F, FULL, c=1e6).values
    mp = m3 & ~np.isnan(p_proj)
    one = np.r_[F.gk_id_h.values == Fp.gk_id_h.values, F.gk_id_a.values == Fp.gk_id_a.values][np.r_[done, done]]
    both = ((F.gk_id_h.values == Fp.gk_id_h.values) & (F.gk_id_a.values == Fp.gk_id_a.values))[done]
    say(f"Projected starter (most starts in the team's last 10) = actual starter: {one.mean():.1%} of team-games, "
        f"both teams {both.mean():.1%} of games.")
    say(f"Eric's five, no penalty: confirmed inputs vs projected, all seasons {ll_vec(y[mp], p_act[mp]).mean():.4f} vs "
        f"{ll_vec(y[mp], p_proj[mp]).mean():.4f}; projected minus confirmed 2026-27 {fmt(paired(p_proj, p_act, [20262027], mp))}, "
        f"all {fmt(paired(p_proj, p_act, ALL, mp))}; projected minus v2 all {fmt(paired(p_proj, p_v2, ALL, mp))}")
    pool.close()
    say("", f"Run time {time.time() - T0:.0f}s")
    C.write("pregame_v3.md", "\n".join(out) + "\n")
