#!/usr/bin/env python3
"""Should the recap's win-probability chart start from the Tonight card's number (pregame v3.1) instead of v2?
(Eric, Dec 24 2026: build and test before anything touches a post.) Nothing here writes to the repo.

    OMP_NUM_THREADS=1 python nhl/review/recap_prior_review.py

Live win probability is scored leave-one-season-out (and, as a check, forward only: train on earlier seasons), one state
per game per minute, on the same states for every arm, paired by game:
  today     live model fit on v2 priors, started from the v2 number (what posts now)
  proposed  live model refit on v3.1 priors, started from the v3.1 number
  no_refit  today's live model started from the v3.1 number
v3.1 priors are walk-forward with projected goalies and lineups (actual=False), which is what a morning card knows."""
import numpy as np, pandas as pd
import common as C
import pregame, pregame_v3 as V, gamedata

ev, sh = C.events(), C.oos_shots()
T = pregame.games(ev, sh)
P2 = pregame.walk_forward(pregame.features(T))
B = V.build(sh)
F = V.features_v3(B, actual=False)
P3 = V.walk_forward(F, feats=V.FEATS_ERIC)
P3.index = F.index
both = P2.dropna().index.intersection(P3.dropna().index)
P2, P3 = P2.loc[both], P3.loc[both]
res = C.results()

e = ev[pd.to_numeric(ev.situation, errors="coerce").notna() & (ev.period_type != "SO")].sort_values(["game_id", "idx"]).copy()
g = e.type == "goal"
e["hg"] = (g & (e.team_id == e.home_id)).groupby(e.game_id).cumsum()
e["ag"] = (g & (e.team_id != e.home_id)).groupby(e.game_id).cumsum()
sit = pd.to_numeric(e.situation).astype(int).astype(str).str.zfill(4)
a_g, a_s, h_s, h_g = (sit.str[i].astype(int) for i in range(4))
e["sk"] = ((h_s - (h_g == 0)) - (a_s - (a_g == 0))).clip(-2, 2)
e["en_h"], e["en_a"] = (h_g == 0).astype(int), (a_g == 0).astype(int)
e["minute"] = (e.period - 1) * 20 + e.sec / 60
reg = e[(e.period <= 3) & e.game_id.isin(both)].copy()
states = reg.assign(mb=reg.minute.astype(int)).groupby(["game_id", "mb"]).last().reset_index()
states["y"] = res.home_win.reindex(states.game_id).values


def score(model, ot, d, prior):
    lp = gamedata.logit_pre(prior.reindex(d.game_id).values)
    return np.array([gamedata.wp_home(model, ot, *r) for r in zip(d.minute, d.hg - d.ag, d.sk, d.en_h, d.en_a, lp)])


def ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def run(forward):
    out = []
    for s in C.SEASONS:
        train = (ev.season < s) if forward else (ev.season != s)
        d = states[states.game_id // 1000000 == s // 10000].copy()
        if not len(d) or (forward and ev[train].game_id.isin(both).sum() == 0):
            continue
        m2, ot2 = gamedata.fit_wp(ev[train], P2)
        m3, ot3 = gamedata.fit_wp(ev[train], P3)
        d["today"] = score(m2, ot2, d, P2)
        d["proposed"] = score(m3, ot3, d, P3)
        d["no_refit"] = score(m2, ot2, d, P3)
        d["season"] = s
        out.append(d)
    return pd.concat(out, ignore_index=True)


def paired(A, a, b, mask=None, n=4000):
    A = A if mask is None else A[mask]
    x = pd.DataFrame({"g": A.game_id, "d": ll(A.y, A[a]) - ll(A.y, A[b])}).groupby("g").d.agg(["sum", "size"])
    s_, k_ = x["sum"].values, x["size"].values
    rng = np.random.default_rng(1)
    i = rng.integers(0, len(s_), (n, len(s_)))
    bs = s_[i].sum(1) / k_[i].sum(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return f"{1000 * s_.sum() / k_.sum():+.2f} [{1000 * lo:+.2f}, {1000 * hi:+.2f}]"


def main():
    print(f"games with both priors: {len(both):,}")
    pg = pd.DataFrame({"y": res.home_win.reindex(both), "v2": P2, "v3": P3, "s": both // 1000000}).dropna()
    for nm, m in [("all", pg.s > 0), ("2025-26", pg.s == 2025), ("2026-27", pg.s == 2026)]:
        d = pg[m]
        print(f"puck drop {nm}: games {len(d)} v2 {ll(d.y, d.v2).mean():.4f} v3.1 {ll(d.y, d.v3).mean():.4f}")
    for forward in (False, True):
        A = run(forward)
        print("\n" + ("forward only (train on earlier seasons)" if forward else "leave one season out"))
        for nm, m in [("all", None), ("2025-26", A.season == 20252026), ("2026-27", A.season == 20262027),
                      ("first period", A.minute < 20), ("third period", A.minute >= 40)]:
            d = A if m is None else A[m]
            print(f"  {nm:12s} states {len(d):>7,}  logloss today {ll(d.y, d.today).mean():.4f}  proposed {ll(d.y, d.proposed).mean():.4f}"
                  f"  diff x1000 {paired(A, 'proposed', 'today', m)}  | no refit {paired(A, 'no_refit', 'today', m)}")


if __name__ == "__main__":
    main()
