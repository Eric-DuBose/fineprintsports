"""The next goalie rating, frozen on Dec 27, 2026 so that later games can judge it. It prints nowhere: it is the simple rating that goalie_skill.py, which the cards use, is compared with.

python3 nhl/worth/goalie_candidate.py --freeze    write data/goalie_candidate.csv (done once; do not redo it)
python3 nhl/worth/goalie_candidate.py             grade it on the games played since

Rating = goals saved above expected / (expected goals faced + 400), a season losing 30% of its weight a year, back to 2005-06. Before 2021-22 saves above the
league's average rate stand in. The Model Reviewer's bar: the slope's interval holds 1 and the error it removes has an interval above 0.
It is graded once, after the 2026-27 regular season (DUE), on every goalie who played from FROZEN on; one with no record counts as average. If that is inconclusive, the same
rule is frozen again before 2027-28 and the two are pooled. A pass does not release dollars: goalies still need an aging curve of their own.
"""
import pathlib, sys
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent; sys.path[:0] = [str(HERE.parent / "contracts"), str(HERE.parent / "players")]
import card_facts as CF, goalies as G  # noqa: E402

FROZEN, MEMORY, MIX, FACED, SHOTS = "2026-12-27", .7, 400, 2.9, 28; DUE = "2027-05-01"; FILE = HERE / "data/goalie_candidate.csv"


def games(): L = CF.league()[0]; d = L[L.pos == "G"]; return d.assign(day=pd.to_datetime(d.date))[["player_id", "day", "gsae", "xga"]]


def freeze():
    d = games(); s, lg, _ = G.seasons(); o = s[(s.season < 2021) & (s.gp > 0)]; t = pd.Timestamp(FROZEN)
    o = pd.DataFrame(dict(player_id=o.player_id, day=pd.to_datetime((o.season + 1).astype(str) + "-01-15"), gsae=o.gp * SHOTS * (o.sv_pct - o.season.map(lg)), xga=o.gp * FACED)); d = pd.concat([o, d[d.day < t]]); w = MEMORY ** ((t - d.day).dt.days / 365.25)
    q = d[["gsae", "xga"]].mul(w, axis=0).groupby(d.player_id).sum(); (q.gsae / (q.xga + MIX)).round(5).rename("rating").to_csv(FILE); print(len(q), "goalies frozen")


def grade():
    if pd.Timestamp.now() < pd.Timestamp(DUE): return print(f"Not graded before {DUE}, so nobody can look early and stop when it passes")
    d = games(); d = d[(d.day >= FROZEN) & (d.day < DUE)]; r = pd.read_csv(FILE).set_index("player_id").rating; q = d.groupby("player_id")[["gsae", "xga"]].sum().join(r).fillna(dict(rating=0.)); w = q.xga.values
    if w.sum() < 2000: return print(f"{len(d)} goalie games since {FROZEN}: too few to grade")
    def score(i): a, b, c = q.rating.values[i], (q.gsae / q.xga).values[i], w[i]; a, b = a - np.average(a, weights=c), b - np.average(b, weights=c); return (c * a * b).sum() / (c * a * a).sum(), 1 - (c * (b - a) ** 2).sum() / (c * b * b).sum()
    g = np.random.default_rng(0); B = np.array([score(g.integers(0, len(q), len(q))) for _ in range(2000)]); lo, hi = np.percentile(B, [2.5, 97.5], axis=0); s = score(np.arange(len(q)))
    print(f"{len(q)} goalies, {w.sum():.0f} expected goals: slope {s[0]:.2f} [{lo[0]:.2f}, {hi[0]:.2f}], error removed {s[1]:.1%} [{lo[1]:.1%}, {hi[1]:.1%}]")


if __name__ == "__main__": freeze() if "--freeze" in sys.argv else grade()
