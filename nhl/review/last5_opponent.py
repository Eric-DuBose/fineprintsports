"""Does restating a team's last 5 games for the next opponent (nhl/lookin/opponent.py) get closer to what happened next than the plain average?

    python3 nhl/review/last5_opponent.py        # about 20 seconds, needs the cached xG model or fits it

Walk-forward: from November 10 each week's games are predicted with ratings from earlier games only. Compared through 1, 2 and 3 periods:
the plain last-5 average, one factor per game, one factor per period, and the league average. Regulation only, empty-net xG left out."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nhl/lookin", ROOT / "nhl/game", ROOT): sys.path.insert(0, str(p))
import numpy as np, pandas as pd, xg, lookin, opponent  # noqa: E402,E401
from pregame_v3 import ID  # noqa: E402

SEASON, START = "20262027", "2026-11-10"
g = pd.read_csv(ROOT / f"nhl/game/data/games_{SEASON}.csv"); g = g[(g.state == "OFF") & (g.game_id // 10000 % 100 == 2)]
ev = xg.load([SEASON]); q = xg.features(ev[ev.game_id.isin(g.game_id)]); q["xg"] = xg.predict(lookin.model(), q); q = q[q.period <= 3]
q = q.assign(sog=(q.type != "missed-shot").astype(int), xg=q.xg.where(~q.empty_net.astype(bool), 0.0))
d = q.pivot_table(index=["game_id", "home_id", "away_id", "team_id"], columns="period", values=["xg", "sog"], aggfunc="sum", fill_value=0)
d.columns = [f"{a}{int(b)}" for a, b in d.columns]; d = d.reset_index(); ab = lambda i: ID.get(int(i), "UTA")
d["team"], d["home"] = d.team_id.map(ab), d.team_id == d.home_id; d["opp"] = d.away_id.where(d.home, d.home_id).map(ab)
d["date"] = d.game_id.map(g.set_index("game_id").date.astype(str)); d = d.sort_values(["date", "game_id"]).reset_index(drop=True); d["h"] = np.where(d.home, .5, -.5)
for k in ("xg", "sog"): d[k] = d[[k + p for p in "123"]].sum(axis=1)
T = sorted(d.team.unique()); ix = {t: i for i, t in enumerate(T)}
weeks = pd.date_range(START, pd.Timestamp(d.date.max()) + pd.Timedelta(days=7), freq="7D").strftime("%Y-%m-%d"); rng = np.random.default_rng(5)
fit = lambda tr, c: opponent.ratings(tr[c].values, tr.h.values, tr.team.map(ix).values, tr.opp.map(ix).values, len(T))
for k in ("xg", "sog"):
    rec = []
    for a, b in zip(weeks, weeks[1:]):
        tr = d[d.date < a]; full = fit(tr, k); per = [fit(tr, k + p) for p in "123"]; mu = [tr[k + p].mean() for p in "123"]
        for r in d[(d.date >= a) & (d.date < b)].itertuples():
            for kind in ("for", "against"):
                L = d[((d.team if kind == "for" else d.opp) == r.team) & (d.date < r.date)].tail(5)
                if len(L) < 5: continue
                act = r if kind == "for" else d[(d.game_id == r.game_id) & (d.opp == r.team)].iloc[0]; foe = act.opp if kind == "for" else act.team
                def fac(m):
                    e = m[2] if kind == "for" else m[1]; past = L.opp if kind == "for" else L.team
                    return np.exp(e[ix[foe]] - e[past.map(ix).values] + m[0] * (act.h - L.h.values))
                F, cum, row = fac(full), np.zeros(5), [r.game_id, kind]
                for i, p in enumerate("123"):
                    v = L[k + p].values; cum = cum + [getattr(act, k + p), v.mean(), (v * F).mean(), (v * fac(per[i])).mean(), mu[i]]; row += cum.tolist()
                rec.append(row)
    R = pd.DataFrame(rec)
    for kind, s in R.groupby(1):
        gi = pd.factorize(s[0])[0]; ng = gi.max() + 1; W = rng.multinomial(ng, np.ones(ng) / ng, 3000)
        for j in range(3):
            A = s.iloc[:, 2 + 5 * j:7 + 5 * j].values; E = (A[:, [0]] - A[:, 1:]) ** 2
            def gain(u, v):
                x = E[:, u] - E[:, v]; z = W @ np.bincount(gi, x) / (W @ np.bincount(gi)); lo, hi = np.quantile(z, [.025, .975])
                return "%+.1f%% [%+.1f, %+.1f]" % tuple(100 * c / E[:, u].mean() for c in (x.mean(), lo, hi))
            print(f"{k} {kind} through {j + 1}, {len(s)} team-games: mean squared error plain/game/period/league", E.mean(0).round(3), "| game vs plain", gain(0, 1), "| period vs plain", gain(0, 2), "| period vs game", gain(1, 2))
