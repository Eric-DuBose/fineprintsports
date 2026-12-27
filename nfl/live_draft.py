"""The race for the No. 1 pick if every score on the board right now were final (Eric, Dec 27 2026).

    python nfl/live_draft.py [--games ...] [--scores board.json] [--window 13:00] [--out draft.json]

Order among teams outside the playoffs: worst win percentage first, then the easier schedule (lowest combined win percentage of all 17
opponents, every game counted), as the league does it. Ties that survive that go to division or conference tiebreakers in the league's
rule; here they split the pick evenly. Odds use the same game model as nfl/sim.py: ratings, home edge, rest and season-long rating doubt.
"""
import argparse, json, pathlib, sys, urllib.request, datetime as dt
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sim as S, live_picture as L   # noqa: E402


def split(allg, season):
    g = allg[(allg.season == season) & (allg.game_type == "REG")]
    done = g.home_score.notna() & g.away_score.notna()
    return g[done], g[~done].sort_values(["week", "gameday", "gametime"]).reset_index(drop=True), g


def first_pick(pct, G):
    """Share of the No. 1 pick per team, one row per season. pct: (n, 32) win percentages; G: (32, 32) full-season games between teams.
    The strength-of-schedule sum uses each opponent's win percentage, weighted by games against it."""
    sos = pct @ G.T / G.sum(1)
    low = pct <= pct.min(1, keepdims=True) + 1e-9
    s = np.where(low, sos, np.inf); top = s <= s.min(1, keepdims=True) + 1e-9
    return top / top.sum(1, keepdims=True), low


def odds(allg, season, n=200_000, seed=11):
    done, left, g = split(allg, season)
    base = S.Standings.from_games(done.home_team.map(S.IX), done.away_team.map(S.IX), done.home_score, done.away_score)
    h, a = left.home_team.map(S.IX).to_numpy(int), left.away_team.map(S.IX).to_numpy(int)
    G = np.zeros((32, 32)); np.add.at(G, (g.home_team.map(S.IX), g.away_team.map(S.IX)), 1); G = G + G.T
    m = S.expected_margins(allg, season, done, left, None)["m"]
    rng = np.random.default_rng(seed); shock = rng.normal(0, S.RATING_SD, (n, 32))
    wu = np.tile(base.wu, (n, 1))
    for k in range(len(left)):
        w = rng.normal(m[k] + shock[:, h[k]] - shock[:, a[k]], S.SD_MARGIN) > 0
        wu[:, h[k]] += w; wu[:, a[k]] += ~w
    p, _ = first_pick(wu / G.sum(1), G)
    sos = (base.G @ base.wu) / (base.G @ base.gp)   # today's order: opponents faced so far, which matches NFL.com's published numbers
    return p.mean(0), base, sos


def table(allg, season):
    p, st, sos = odds(allg, season)
    playoff = set(S.seeds(st))
    order = sorted((i for i in range(32) if i not in playoff), key=lambda i: (st.pct[i], sos[i]))
    rec = lambda i: f"{int(st.wins[i])}-{int(st.gp[i] - st.wins[i] - st.ties[i])}" + (f"-{int(st.ties[i])}" if st.ties[i] else "")
    return {S.TEAMS[i]: {"pick": k, "rec": rec(i), "sos": float(sos[i]), "first": float(p[i])} for k, i in enumerate(order, 1)}


def compute(allg, season, games, start=None):
    win = L.window_of(games, start); first = win[0]["kick"]
    before = L.without_scores(L.with_scores(allg, season, [g for g in games if g["state"] == "post" and g["kick"] < first]), season, [g for g in games if g["kick"] >= first])
    now = L.with_scores(before, season, win); T0, T1 = table(before, season), table(now, season)
    left = split(now, season)[1]
    sched = {t: [("vs" if x.home_team == t else "at") + " " + (x.away_team if x.home_team == t else x.home_team) for x in left.itertuples() if t in (x.home_team, x.away_team)] for t in S.TEAMS}
    flips = {}
    for g in win:
        for f in L.flipped(g):
            F = table(L.with_scores(now, season, [f]), season)
            flips[f"{f['away']}@{f['home']}"] = {t: {"pick": v["pick"], "rec": v["rec"], "first": v["first"]} for t, v in F.items() if v["pick"] <= 5}
    return {"at": dt.datetime.now(L.ET).isoformat(timespec="minutes"), "week": int(split(allg, season)[2].merge(pd.DataFrame([{"away_team": win[0]["away"], "home_team": win[0]["home"]}])).week.iloc[0]),
            "games": win, "now": T1, "before": T0, "left": {t: sched[t] for t in T1}, "flips": flips}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--games", default=str(ROOT / "raw/games.csv")); ap.add_argument("--scores"); ap.add_argument("--window"); ap.add_argument("--season", type=int, default=2026); ap.add_argument("--out")
    a = ap.parse_args()
    js = json.loads(pathlib.Path(a.scores).read_text()) if a.scores else json.load(urllib.request.urlopen(L.ESPN, timeout=30))
    start = dt.datetime.combine(dt.datetime.now(L.ET).date(), dt.time.fromisoformat(a.window), L.ET) if a.window else None
    r = compute(pd.read_csv(a.games, low_memory=False), a.season, L.board(js), start)
    for t, v in list(r["now"].items())[:10]:
        b = r["before"].get(t, {}); print(v["pick"], f"({b.get('pick')})", t, v["rec"], f"SOS {v['sos']:.3f} (before {b.get('sos', 0):.3f})  No.1 {v['first']:.1%} (before {b.get('first', 0):.1%})", r["left"][t])
    for k, F in r["flips"].items(): print("flip", k, {t: (v["pick"], v["rec"], round(v["first"], 3)) for t, v in F.items() if v["pick"] <= 3})
    if a.out: pathlib.Path(a.out).write_text(json.dumps(r, indent=1, default=str))


if __name__ == "__main__": main()
