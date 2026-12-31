"""The worth model's 5-on-5 value cut finer, for the rating card: offense, passing, finishing, defense and transition. Nothing here changes a player's total.

Eric's list, Dec 30 2026. The NHL publishes no zone entries, so transition is measured from what follows them: a QUICK chance is a 5-on-5 shot whose last recorded event before it was in the
shooter's own end or the neutral zone, 15 seconds earlier or less (19% of 5-on-5 expected goals). The same regression as offense and defense (ratings.ridge), run on quick chances alone, says how many
more his team gets and how many fewer it gives up with him, given who else is on the ice. The regression is a straight line in its target, so quick plus the rest equals the old rating exactly; offense
and defense on the card are the rest, and nothing counts twice. Tested on five seasons it had not seen, the transition rating cut the error each time and its slope was .71 to .97 (1 is perfect).
At 8 seconds it predicted almost nothing; at 30 it predicted better but no longer means transition.
Finishing and passing are the two halves ratings.touch already had: goals beyond expected from his own shots, and the goals beyond expected that come with a high assist rate.

python3 nhl/worth/parts.py --learn DIR       rebuild both data files from DIR/shifts_<season>.csv.gz (kept out of the repo). About two minutes.
"""
import argparse, functools, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/worth"), str(ROOT / "nhl/players"), str(ROOT / "nhl/game")]
import numpy as np, pandas as pd   # noqa: E402
from scipy.linalg import cho_factor, cho_solve   # noqa: E402
import ratings as B, xg   # noqa: E402

GAP, MIN_EV = 15, 200
PAST, SEASONS = B.DATA / "quick_past.npz", B.DATA / "parts.csv.gz"
PARTS = ["offense", "passing", "finishing", "defense", "transition", "penalties", "pp_", "pk_"]


def quick(sh, ev):
    """True for a shot GAP seconds or less after the puck was last recorded outside the shooter's attacking end, with nothing recorded in between."""
    e = ev[ev.type.isin(["faceoff", "hit", "giveaway", "takeaway", "shot-on-goal", "missed-shot", "blocked-shot", "goal"])].sort_values(["game_id", "period", "sec", "idx"], kind="stable")
    p = e.groupby(["game_id", "period"])[["type", "team_id", "zone", "sec", "reason"]].shift(); mine = (p.team_id == e.team_id) ^ ((p.type == "blocked-shot") & (p.reason.fillna("") != "teammate-blocked"))   # a block is written from the blocker's side
    z = p.zone.where(mine, p.zone.map({"O": "D", "D": "O", "N": "N"})); q = pd.Series((z.isin(["N", "D"]) & (e.sec - p.sec <= GAP)).values, pd.MultiIndex.from_frame(e[["game_id", "idx"]]))
    return q.reindex(pd.MultiIndex.from_frame(sh[["game_id", "idx"]])).fillna(False).values.astype(bool)


def sums(files):
    """{month: the regression's sums, with quick expected goals where goals usually go}."""
    L, sh, _ = B.CF.league(); L = L.drop(columns=["ev", "xgf", "xga5"], errors="ignore"); ev = xg.load(); when = B.C.D.drop_duplicates("game_id").set_index("game_id").day; of = lambda d, s: d[d.season == s]; now = sh.season.isin(list(files)); sh = sh[now]
    sh = sh.assign(goal=sh.xg * quick(sh, ev[ev.season.isin(list(files))])); out = {}
    for s, f in files.items(): out |= B.equations(B.stints(f, of(sh, s), of(L, s), of(ev, s)), s, B.C.ids, when)["ev"]
    return out


def effect(on, Q, b, box):
    """Each skater's effect on quick chances for and against an hour: ratings.ridge with another target."""
    phi, lo, ld, _ = Q["set"]["ev"]; n = len(B.C.ids); A, _ = B.past("ev", on, phi); j = np.r_[np.where(A.diagonal()[:2 * n] > 0)[0], 2 * n + np.arange(B.NC)]; prior = B.columns(on, Q) @ box
    pen = np.r_[np.full(n, lo), np.full(n, ld), np.ones(B.NC)][j]; M = A[j][:, j].toarray(); M[np.diag_indices(len(j))] += pen
    x = prior.copy(); x[j[:-B.NC]] = cho_solve(cho_factor(M, check_finite=False), b[j] + pen * np.r_[prior, np.zeros(B.NC)][j])[:-B.NC]; return x[:n], -x[n:]


def split(on, M, b, box):
    """season_value with the parts cut as on the card, in goals a season against the average player at his position."""
    Q = M["weights"]; W = B.season_value(on, Q, M["win"]["per_goal"]); r = B.rates(on, Q); gm = 82 * r.share; ev = B.sums(on, B.BOX).ev.values * r.ev.values; ids = r.index
    zero = lambda v: v - np.select([r.G == g for g in "FD"], [np.average(v[r.G == g], weights=ev[r.G == g]) for g in "FD"]); hours = (gm * r.ev).values
    o, d = (hours * zero(v) for v in effect(on, Q, b, box)); t = B.touch("ev", on, Q)[:len(ids)] * np.array(Q["touch"]["ev"]); fin, pas = hours * zero(t[:, 0]), hours * zero(t[:, 1] + t[:, 2])
    W = W.loc[ids].copy(); assert np.allclose(fin + pas, W.finishing), "finishing and passing do not add up to the old number"
    W["all"] = W.goals; W["offense"] -= o; W["defense"] -= d; W["transition"], W["finishing"], W["passing"] = o + d, fin, pas; W["pp_"], W["pk_"] = gm * r.pp * (r.ppo + r.ptouch), gm * r.pk * r.pkd
    assert np.allclose(W[PARTS].sum(axis=1), W["all"]), "the parts do not add up"; return W


def rated(on, W):
    """The players the card ranks: 200 or more 5-on-5 minutes in the latest season before that day."""
    d = B.C.D[B.C.D.day < on]; m = d[d.season == d.season.max()].groupby("player_id").ev.sum(); return W[m.reindex(W.index).fillna(0) >= MIN_EV * 60]


@functools.lru_cache(None)
def now(on):
    """Every ranked skater today. Call ratings.load() first."""
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); z = np.load(PAST); phi = M["weights"]["set"]["ev"][0]; t = pd.Timestamp(on); n, C = len(B.C.ids), B.C; old = np.searchsorted(C.ids, z["ids"]); m = len(old); assert (C.ids[old] == z["ids"]).all()
    b = np.zeros(2 * n + B.NC); b[np.r_[old, n + old, 2 * n + np.arange(B.NC)]] = z["b"] * phi ** ((t - pd.Timestamp(B.REF)).days / 365.25); assert abs(float(z["phi"]) - phi) < 1e-9
    for k, v in sums({B.CUR: B.this_season()}).items():
        if B.day(k) < t: b = b + v[2] * phi ** (((t - B.day(k)).days - 15) / 365.25)
    return rated(on, split(on, M, b, z["box"]))


def learn(folder):
    """quick_past.npz: the finished seasons' sums on REF and the box-score weights. parts.csv.gz: every ranked skater after each finished season, from games up to then only."""
    files = {s: B.this_season() if s == B.CUR else folder / f"shifts_{s}.csv.gz" for s in B.SEASONS}; M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); Q = M["weights"]; phi, _, _, g = Q["set"]["ev"]
    B.load(files); N = sums(files); real = B.C.N["ev"]; fade = lambda on: sum(N[k][2] * phi ** (((pd.Timestamp(on) - B.day(k)).days - 15) / 365.25) for k in N if B.day(k) < pd.Timestamp(on))
    V = [B.columns(p[0], Q) for p in B.PAIRS]; B.C.N["ev"] = {k: (v[0], v[2], v[2]) for k, v in N.items()}; B.target.cache_clear(); box = B.solve([B.regress(v, "ev", i) for i, v in enumerate(V)], g, V[0].shape[1])
    B.C.N["ev"] = real; B.clear(); np.savez_compressed(PAST, ids=B.C.ids, b=np.round(fade(B.REF), 3), box=box, phi=phi); out = []
    for i in range(1, 6): on = B.PAIRS[i][0]; W = rated(on, split(on, M, fade(on), box)); out.append(W[["G", *PARTS]].round(4).assign(season=B.SEASONS[i - 1])); print(on, len(W), flush=True)
    pd.concat(out).reset_index().to_csv(SEASONS, index=False)


if __name__ == "__main__": ap = argparse.ArgumentParser(); ap.add_argument("--learn", metavar="DIR", required=True); learn(pathlib.Path(ap.parse_args().learn))
