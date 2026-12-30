"""Per-game checks of the recap facts (gamedata.build) on the saved target games: models 5 (goalies), 6 (Game Score and
stars), 7 (faceoff impact), 8 (zone time), plus box-score reconciliation. Writes /tmp/nhl-review/recap_facts.md.

gamedata.build is run unmodified. To keep run time sane, xg.load / xg.features / gamedata.fit_wp are memoized in this
process (same return values), and the xG model is fit once the way live.py does it (every season, the target games
left out) and handed over through NHL_XG_MODEL, exactly as production does.
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import glob, json, os, pickle, sys
import numpy as np, pandas as pd
import common as C
import xg, gamedata

EV = C.events(); SH = C.shots()
xg.load = lambda seasons=None: EV
xg.features = lambda ev: SH.copy()
_wp = {}
_fit_wp = gamedata.fit_wp
gamedata.fit_wp = lambda ev, pre, late=False: _wp[late] if late in _wp else _wp.setdefault(late, _fit_wp(ev, pre, late))

ids = sorted(int(f.split("/")[-1].split("_")[0]) for f in glob.glob(str(C.GAME / "data/target/*_box.json")))
mf = C.CACHE / "xg_live_targets.pkl"
if not mf.exists():
    pickle.dump(xg.fit(SH[~SH.game_id.isin(ids)]), open(mf, "wb"))
os.environ["NHL_XG_MODEL"] = str(mf)

rows, star_rows, gk_rows = [], [], []
for gid in ids:
    F = gamedata.build(gid)
    box = json.load(open(C.GAME / f"data/target/{gid}_box.json"))
    hid, aid = F["hid"], F["aid"]
    # goals and assists per player vs box
    pg, pa = {}, {}
    for gl in F["goals"]:
        pg[gl["scorer"]] = pg.get(gl["scorer"], 0) + 1
        for k in ("a1", "a2"):
            if gl[k]: pa[gl[k]] = pa.get(gl[k], 0) + 1
    bad_g = bad_a = 0
    for side in ("homeTeam", "awayTeam"):
        for p in box["playerByGameStats"][side]["forwards"] + box["playerByGameStats"][side]["defense"]:
            bad_g += p["goals"] != pg.get(p["playerId"], 0); bad_a += p["assists"] != pa.get(p["playerId"], 0)
    # goalies
    for t in (hid, aid):
        for g in F["goalies"][t]:
            bx = next(x for s in ("homeTeam", "awayTeam") for x in box["playerByGameStats"][s]["goalies"] if x["playerId"] == g["pid"])
            gk_rows.append(dict(game=gid, goalie=g["name"], ga_box=bx["goalsAgainst"], ga_used=round(g["xga"] - g["gsax"]), xga=g["xga"], gsax=g["gsax"], pct=g["pct"], shots_box=bx["shotsAgainst"]))
    # stars
    for i, s in enumerate(F["stars"][:4]):
        star_rows.append(dict(game=gid, star=i + 1, goalie=s["goalie"], gs=s["gs"], name=s["name"]))
    # DTW exact vs production MC
    ph = np.array([s[3] for s in F["SH"] if s[4] != "EN"]); pa_ = np.array([s[3] for s in F["SA"] if s[4] != "EN"])
    ex = C.dtw_exact(ph, pa_, F["ot_home"])
    # power-play windows: back-to-back windows for the same team with no gap (5-on-3 to 5-on-4 split into two)
    pps = F["pps"]; split = sum(1 for (s0, t0, e0), (s1, t1, e1) in zip(pps, pps[1:]) if t0 == t1 and abs(s1 - e0) < 1e-9)
    oz_h = F["oz"][hid] / (F["oz"][hid] + F["oz"][aid])
    rows.append(dict(game=gid, teams=f"{F['ab'][aid]}@{F['ab'][hid]}", goal_mismatch=bad_g, assist_mismatch=bad_a,
                     dtw_mc=100 * F["dtw_home"], dtw_exact=100 * ex, fo_impact_home=100 * F["fo_impact_home"],
                     pp_windows=sum(1 for s0, t0, e0 in pps if e0 - s0 > .2), pp_split=split, oz_home=100 * oz_h))
    print("  game", gid, flush=True)
R = pd.DataFrame(rows); S = pd.DataFrame(star_rows); G = pd.DataFrame(gk_rows)
out = ["# Recap facts on the saved target games", "", __doc__.strip(), "",
       f"{len(R)} games. Players whose goals differ from the box score: {int(R.goal_mismatch.sum())}; whose assists differ: {int(R.assist_mismatch.sum())}.", "",
       C.md_table(R, "{:.1f}"), "",
       f"Deserve to Win, production Monte Carlo minus exact: mean absolute {np.mean(np.abs(R.dtw_mc - R.dtw_exact)):.2f} points, largest {np.max(np.abs(R.dtw_mc - R.dtw_exact)):.2f}.",
       f"Power-play windows split in two by a change in the skater gap (for example 5-on-3 to 5-on-4): {int(R.pp_split.sum())} across these games.", "",
       "## Goalies", "", C.md_table(G, "{:.2f}"), "",
       f"Goals against used for GSAx equal the box score for {int((G.ga_box == G.ga_used).sum())} of {len(G)} goalie lines.", "",
       "## Three stars", "", f"Stars that are goalies: {int(S[S.star <= 3].goalie.sum())} of {int((S.star <= 3).sum())} ({100 * S[S.star <= 3].goalie.mean():.0f}%); first stars that are goalies: {int(S[S.star == 1].goalie.sum())} of {len(R)}.", ""]
gap = S.pivot(index="game", columns="star", values="gs")
out += [f"Game Score gap between the third and fourth best player: median {(gap[3] - gap[4]).median():.3f}, smallest {(gap[3] - gap[4]).min():.3f}; "
        f"between first and second: median {(gap[1] - gap[2]).median():.3f}, smallest {(gap[1] - gap[2]).min():.3f}.", "",
        C.md_table(S.round(3)), ""]
C.write("recap_facts.md", "\n".join(out))
