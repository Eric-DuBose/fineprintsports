"""Model 5 review: goalie GSAx and percentiles (gamedata.py goalie_line, lines 177-206). Writes /tmp/nhl-review/goalie.md.

GSAx for one goalie in one game = sum of FP-xG of unblocked non-empty-net shots he faced minus goals he allowed.
Percentile "vs NHL" = share of this season's single-game goalie lines with 15+ shots whose GSAx is lower.
Out-of-sample xG throughout, except section 3, which compares with the in-sample model production uses.
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import numpy as np, pandas as pd
import common as C

sh = C.oos_shots()
ne = sh[~sh.empty_net & sh.goalie_id.notna()]
gg = ne.groupby(["season", "game_id", "goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size"),
                                                       var=("xg", lambda p: float(np.sum(p * (1 - p))))).reset_index()
gg["gsax"] = gg.xga - gg.ga
out = ["# Goalie GSAx review", "", __doc__.strip(), ""]
cur = gg[(gg.season == C.CUR)]
st = cur[cur.n >= 15]
noise = np.sqrt(st["var"].mean())
out += ["## 1. Single games (2026-27, 15+ shots)", "",
        f"{len(st)} goalie games. GSAx mean {st.gsax.mean():+.3f}, SD {st.gsax.std():.3f}. SD from shot luck alone (Poisson-binomial, average start) {noise:.3f}, "
        f"so about {100 * max(0, 1 - noise ** 2 / st.gsax.var()):.0f}% of the single-game variance is anything other than shot-level chance. "
        f"Goalie appearances under 15 shots (relief or injury): {int((cur.n < 15).sum())}; they are ranked against the 15+ distribution.", ""]
# 2. reliability
full = gg[gg.season < C.CUR].sort_values(["season", "goalie_id", "game_id"])
full["k"] = full.groupby(["season", "goalie_id"]).cumcount()
recs = []
for (s, g), d in full.groupby(["season", "goalie_id"]):
    if d.n.sum() < 1000: continue
    o, e = d[d.k % 2 == 1], d[d.k % 2 == 0]
    recs.append(dict(season=s, goalie=g, gpp_o=o.gsax.sum() / o.n.sum(), gpp_e=e.gsax.sum() / e.n.sum(),
                     sv_o=1 - o.ga.sum() / o.n.sum(), sv_e=1 - e.ga.sum() / e.n.sum(), gpp=d.gsax.sum() / d.n.sum(), sv=1 - d.ga.sum() / d.n.sum(), n=d.n.sum()))
R = pd.DataFrame(recs)
yy = R.merge(R.assign(season=R.season.map({s: C.SEASONS[i + 1] for i, s in enumerate(C.SEASONS[:-1])})), on=["season", "goalie"], suffixes=("", "_prev"))
out += ["## 2. Is GSAx a repeatable skill? (goalie-seasons with 1,000+ unblocked shots faced, 2021-22 to 2025-26)", "",
        f"{len(R)} goalie-seasons. Odd vs even games: GSAx per shot r = {np.corrcoef(R.gpp_o, R.gpp_e)[0, 1]:.3f}, unblocked save % r = {np.corrcoef(R.sv_o, R.sv_e)[0, 1]:.3f}. "
        f"Season to next season ({len(yy)} pairs): GSAx per shot r = {np.corrcoef(yy.gpp, yy.gpp_prev)[0, 1]:.3f}, save % r = {np.corrcoef(yy.sv, yy.sv_prev)[0, 1]:.3f}.", ""]
# 3. in-sample (production) vs out-of-sample percentiles
try:
    a = pd.read_pickle(C.CACHE / "xg_allseasons_cur.pkl")
    s2 = C.shots().loc[a["idx"]].assign(xg=a["p_all"])
    s2 = s2[~s2.empty_net & s2.goalie_id.notna()]
    g2 = s2.groupby(["game_id", "goalie_id"]).agg(xga=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size")).reset_index()
    g2["gsax"] = g2.xga - g2.ga
    m = cur.merge(g2, on=["game_id", "goalie_id"], suffixes=("_oos", "_prod"))
    m = m[m.n_oos >= 15]
    def pct(v, dist): return np.array([int(round((dist < x).mean() * 100)) for x in v])
    p_oos = pct(m.gsax_oos.values, m.gsax_oos.values); p_prod = pct(m.gsax_prod.values, m.gsax_prod.values)
    out += ["## 3. Production model (all seasons, in sample for this season) vs out-of-sample xG", "",
            f"{len(m)} goalie games in 2026-27. GSAx per game, production minus out-of-sample: mean {np.mean(m.gsax_prod - m.gsax_oos):+.3f}, mean absolute "
            f"{np.mean(np.abs(m.gsax_prod - m.gsax_oos)):.3f}. League percentile moves by {np.mean(np.abs(p_prod - p_oos)):.1f} points on average (largest {np.max(np.abs(p_prod - p_oos))}).",
            f"League mean GSAx per start: production {m.gsax_prod.mean():+.3f}, out of sample {m.gsax_oos.mean():+.3f}.", ""]
except FileNotFoundError:
    out += ["Run xg_review.py first for section 3.", ""]
C.write("goalie.md", "\n".join(out))
