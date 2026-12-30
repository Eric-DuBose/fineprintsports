"""What an NHL game page needs to follow a game in progress: the xG model as JSON, and each team's last five games to compare with.

    OMP_NUM_THREADS=1 python3 site/scripts/export/nhl_live.py OUT_DIR TODAY

Writes OUT_DIR/live/model.json (FP-xG, the same fit the recaps use: xg.fit on xg.window, every game on file) and
OUT_DIR/live/teams/<ABBR>.json (shots, blocks and turnovers from the team's last five finished games before TODAY, shots
scored by that same model). live/inks.json has each matchup's team colors. The browser runs the model (site/public/app/nhl-live-model.js), so nothing is computed on a server.
The other NHL exports use an older fit on purpose (scored out of sample over two weeks), so this step fits its own and leaves
nhl/game/data/xg_model.pkl alone.
"""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
for p in (ROOT / "site/scripts/export", ROOT / "nhl/game", ROOT): sys.path.insert(0, str(p))
import fpjson, logo_ink, xg  # noqa: E402

LAST = 5


def flat(m):
    """(cuts, trees): the fitted trees as plain numbers. cuts holds each feature's distinct thresholds. A tree is one list in
    reading order: a split is [feature, which threshold, 1 if a missing value goes left, place of its right side], with its left
    side next; a leaf is [-1, value]. Same walk as scikit-learn: value <= threshold goes left."""
    cuts = [[] for _ in xg.FEATS]
    for (tree,) in m._predictors:
        for n in tree.nodes:
            if not n["is_leaf"]: cuts[n["feature_idx"]].append(float(n["num_threshold"]))
    cuts = [sorted(set(c)) for c in cuts]
    place, out = [{v: i for i, v in enumerate(c)} for c in cuts], []
    for (tree,) in m._predictors:
        nodes, row = tree.nodes, []

        def walk(i):
            n = nodes[i]
            if n["is_leaf"]: row.extend((-1, float(f"{n['value']:.8g}"))); return
            assert not n["is_categorical"]
            row.extend((int(n["feature_idx"]), place[n["feature_idx"]][float(n["num_threshold"])], int(n["missing_go_to_left"]), 0))
            hole = len(row) - 1
            walk(n["left"]); row[hole] = len(row); walk(n["right"])
        walk(0); out.append(row)
    return cuts, out


def hands():
    h = xg._hands()
    return {s: sorted(int(p) for p, v in h.items() if v == s) for s in "LR"}


def odd_lengths(n=210):
    """Distances between whole-foot spots where numpy's last digit differs from a plain square root. The trees can split two copies
    of one speed that differ only there, so the browser is told which they are."""
    a, b = np.meshgrid(np.arange(n + 1.0), np.arange(n + 1.0)); h = np.hypot(a, b)
    return [[int(a[i]), int(b[i]), float(h[i])] for i in zip(*np.where((h != np.sqrt(a * a + b * b)) & (a >= b)))]


def model_json(m, **about):
    cuts, trees = flat(m)
    return dict(about, features=xg.FEATS, base=float(np.ravel(m._baseline_prediction)[0]), cuts=cuts, trees=trees, hands=hands(), lengths=odd_lengths())


def compact(ev, m):
    """One game's events the comparison needs, from both sides: shots, blocks and pucks given away. Shootouts are left out."""
    sh = xg.features(ev)
    p = dict(zip(sh.idx, xg.predict(m, sh))) if len(sh) else {}
    out = dict(shots=[], blocks=[], turnovers=[])
    for e in ev[ev.period_type != "SO"].itertuples():
        at, home = int((e.period - 1) * 1200 + e.sec), int(e.team_id == e.home_id) if pd.notna(e.team_id) else None
        if e.type in xg.SHOTS:
            s = str(int(e.situation)).zfill(4) if pd.notna(e.situation) else "1551"
            out["shots"].append([at, home, round(float(p[e.idx]), 5) if e.idx in p else None, int(e.type != "missed-shot"), int(e.type == "goal"), int((s[0] if home else s[3]) == "0")])
        elif e.type == "blocked-shot" and e.reason != "teammate-blocked": out["blocks"].append([at, 1 - home])      # listed under the shooter's team
        elif e.type == "giveaway": out["turnovers"].append([at, home])
        elif e.type == "takeaway": out["turnovers"].append([at, 1 - home])      # the other team lost it
    return out


def length(ev):
    """Seconds actually played, overtime included."""
    e = ev[ev.period_type != "SO"]; last = e.period.max()
    return int((last - 1) * 1200 + e[e.period == last].sec.max())


def main():
    out, today = pathlib.Path(sys.argv[1]) / "live", sys.argv[2]
    (out / "teams").mkdir(parents=True, exist_ok=True)
    ev = xg.load(); sh = xg.features(ev); use = sh[xg.window(sh)]
    m = xg.fit(use)
    G = pd.concat(pd.read_csv(f) for f in sorted(xg.DATA.glob("games_*.csv"))[-2:])
    G = G[(G.state == "OFF") & (G.date.astype(str) < today)].sort_values(["date", "game_id"])
    fpjson.dump(out / "model.json", model_json(m, made=today, shots=len(use), through=str(G.date.max())))
    byg, seen = {int(g): e for g, e in ev[ev.game_id.isin(G.game_id)].groupby("game_id")}, {}
    for t in sorted(set(G.home) | set(G.away)):
        games = []
        for r in G[(G.home == t) | (G.away == t)].tail(LAST).itertuples():
            gid, home = int(r.game_id), r.home == t
            if gid not in byg: print(f"::warning::no play-by-play for {gid} ({t})"); continue
            if gid not in seen: seen[gid] = dict(compact(byg[gid], m), secs=length(byg[gid]))
            games.append(dict(id=gid, date=str(r.date), home=home, opp=r.away if home else r.home, gf=int(r.home_score if home else r.away_score),
                              ga=int(r.away_score if home else r.home_score), end=r.last_period, **seen[gid]))
        fpjson.dump(out / "teams" / f"{t}.json", dict(team=t, games=games))
    # the two colors for every matchup where a team can't simply wear its first one (logo_ink.py)
    pairs = {f"{a}@{h}": logo_ink.inks("nhl", a, h) for a in logo_ink.NHL for h in logo_ink.NHL if a != h}
    fpjson.dump(out / "inks.json", dict(teams={t: c[0] for t, c in logo_ink.NHL.items()}, pairs={k: v for k, v in pairs.items() if v != tuple(logo_ink.NHL[t][0] for t in k.split("@"))}))
    print(f"nhl live: {len(m._predictors)} trees, {(out / 'model.json').stat().st_size // 1024} KB, last {LAST} games for {len(list((out / 'teams').glob('*.json')))} teams")


if __name__ == "__main__":
    main()
