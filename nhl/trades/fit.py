"""What adding a player would do to every team's season: Stanley Cup and playoff chances with and without him.

    OMP_NUM_THREADS=1 python3 nhl/trades/fit.py "Kucherov" --asof 2026-12-30 --out out/fit.json

A hypothetical, on call only; nothing here posts. Built Dec 30 2026 for Eric (Kucherov's suspension and trade).
His play comes from the worth model (nhl/worth: wins above replacement per game). On a new team he takes the lineup spot of its 12th best
forward by that model (6th best defenseman), so the gain is the gap between the two, per game. That gap in win chance is turned into log odds
at an even game (times 4) and applied to every game left and to the playoffs in the season simulation (nhl/game/season_sim.py), same
random draws for every team, so the differences are the player and not luck. His old team loses him for its 13th forward (7th defenseman)
in every run, including the ones used as each team's "without him". No cap, price, trade list or who goes back the other way.
"""
import argparse, json, multiprocessing as mp, os, pathlib, sys
import numpy as np, pandas as pd
from scipy.special import expit, logit

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT / "nhl/worth")]
import season_sim as S, pregame_v3 as V, worth as W   # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("who"); ap.add_argument("--asof", required=True); ap.add_argument("--n", type=int, default=10000); ap.add_argument("--out", required=True); ap.add_argument("--teams", help="only these teams, comma separated"); ap.add_argument("--seed", type=int, default=S.SEED)
A = ap.parse_args()
P, M = W.tables(); pid = W.find(A.who); p = P.loc[pid]; group = "D" if p.G == "D" else "F"; spot = 12 if group == "F" else 6
P["pg"] = P.war / P.games.clip(lower=1); P["ab"] = P.team.map(S.ABBR); old = P.ab[pid]
B = V.build(); I = S.inputs(B, A.asof); rest = I["rest"]; R = S.draws(len(rest), A.n, A.seed)


def spare(t, k):
    q = P[(P.ab == t) & (P.G == group) & (P.index != pid)].sort_values("war", ascending=False)
    return float(q.pg.iloc[k - 1]), q.name.index[k - 1]


def run(shift):
    d = np.array([shift.get(t, 0.) for t in S.TEAMS]); J = dict(I); r = rest.copy()
    r["p"] = expit(logit(r.p.astype(float).values) + d[r.H.map(S.TI)] - d[r.A.map(S.TI)]); J["rest"] = r; J["strength"] = I["strength"] + d
    s = S.summary(J, S.simulate(J, A.n, R=R)); return {t: {k: s[t][k] for k in ("playoffs", "cup", "final", "pts")} for t in S.TEAMS}


loss = -4 * (P.pg[pid]) + 4 * spare(old, 12 if group == "F" else 6)[0]
gone = {old: loss}; new = [t for t in S.TEAMS if t != old and (not A.teams or t in A.teams.split(","))]; gain = {t: 4 * (P.pg[pid] - spare(t, spot)[0]) for t in new}; out = {}
with mp.get_context("fork").Pool(max(1, min(4, os.cpu_count() - 1))) as pool: asis, base, *each = pool.map(run, [{}, gone] + [{**gone, t: gain[t]} for t in new], chunksize=1)
top = max(base, key=lambda t: base[t]["cup"]); st = I["strength"]   # the team to beat: the Cup favorite once he is gone from his old team
for t, r in zip(new, each):
    g, w = gain[t], r[t]
    out[t] = dict(before=base[t], after=w, gain=round(g, 4), replaces=P.loc[spare(t, spot)[1], "name"], cup_gain=w["cup"] - base[t]["cup"], po_gain=w["playoffs"] - base[t]["playoffs"],
                  top_cup=r[top]["cup"], behind=round(float(st[S.TI[top]] - st[S.TI[t]]), 4))   # the favorite's Cup chance with him on this team, and how far behind it the team is now (log odds)
res = dict(top=top, player=p["name"], asof=A.asof, n=A.n, per_game=float(P.pg[pid]), games_left=int(len(rest)), old=dict(team=old, with_him=asis[old], without=base[old], loss=round(loss, 4)), teams=out, worth_through=M["through"])
pathlib.Path(A.out).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(A.out).write_text(json.dumps(res, indent=1))
print(res["old"], res["per_game"])
for t, d in sorted(out.items(), key=lambda kv: -kv[1]["cup_gain"]):
    print(f"{t} cup {d['before']['cup']:.1%} -> {d['after']['cup']:.1%} (+{d['cup_gain']:.1%})  playoffs {d['before']['playoffs']:.1%} -> {d['after']['playoffs']:.1%} (+{d['po_gain']:.1%}) d={d['gain']} for {d['replaces']}")
