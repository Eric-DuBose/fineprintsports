"""Traded players on their new team (rosters.py), replayed on this season's games before it went live (Eric's past-game rule).

For every game from the first saved injury report on: the win chance as it was, and with rosters.py switched on for that day.
  reports   only what the saved injury reports said that morning
  debut     also a roster list naming every traded player's new team on the morning of his first box score there (ESPN's
            rosters were not saved then; this is the latest a roster list could have shown him)
Every game without a traded player on either team should barely move; a finished game's number never moves live (rosters.FROM).

  python nba/review/traded_players_check.py [--show]
"""
import json, pathlib, shutil, sys, tempfile
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import availability as AV, models as M, predict as P, rosters as RO  # noqa: E402


def box():
    d = dict(zip(M.GAMES.game_id.astype(str), M.GAMES.date_et))
    return M.PB.assign(date=M.PB.game_id.astype(str).map(d)).dropna(subset=["date"]).sort_values("date", kind="stable")


def movers():
    """[(name, id, old, new, last day old, first day new)] from the box scores."""
    out = []
    for p, x in box().groupby("player_id"):
        x = x.drop_duplicates("date")
        for a, b in zip(x.itertuples(), x.iloc[1:].itertuples()):
            if a.team != b.team: out.append((b.name, p, a.team, b.team, a.date, b.date))
    return out


def reset():
    for c in (AV._MOVES, AV._STINTS, AV._PAST, AV._DATED, M._RATING, P._PROF): c.clear()


def run(days, start, data):
    RO.FROM = start; RO_lists = RO.lists; reset()
    RO.lists = lambda asof, d=None: RO_lists(asof, data)
    G = M.GAMES[M.GAMES.date_et.isin(days)].sort_values(["date_et", "game_id"]); out = {}
    for g in G.itertuples():
        r = P.pregame(g.home, g.away, g.date_et)
        out[g.game_id] = (g.date_et, g.away, g.home, int(g.home_score > g.away_score), r["p_home"], AV.moves(g.date_et))
    RO.lists = RO_lists
    return out


def main(show):
    first = min(f.stem.split("_")[1] for f in (ROOT / "data").glob("injuries_20*.json"))
    days = sorted(d for d in M.GAMES.date_et.unique() if d >= first); mv = movers()
    print(f"{len(mv)} team changes this season, {len(days)} days from {first}")
    base = run(days, "9999", ROOT / "data")
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        for f in (ROOT / "data").glob("injuries_20*.json"): shutil.copy(f, t)
        for mode in ("reports", "debut"):
            if mode == "debut":
                for d in {m[5] for m in mv}: (t / f"rosters_{d}.json").write_text(json.dumps({m[1]: [m[3], m[0]] for m in mv if m[5] == d}))
            new = run(days, first, t); rows = []; right = wrong = 0
            for g, (d, a, h, y, p0, _) in base.items():
                p1, m = new[g][4], new[g][5]
                here = sorted({AV.names().get(p, p) for p, (team, _) in m.items() if team in (a, h) or dict((x[1], x[2]) for x in mv).get(p) in (a, h)})
                rows.append((d, a, h, y, p0, p1, ", ".join(here)))
            for d in days:
                for p, (team, _) in AV.moves(d).items():
                    nxt = [m for m in mv if m[1] == p and m[5] >= d]
                    if nxt: right += nxt[0][3] == team; wrong += nxt[0][3] != team
            R = pd.DataFrame(rows, columns="date away home won old new who".split()); T = R[R.who != ""]; O = R[R.who == ""]
            ll = lambda x, c: float(-np.mean(np.log(np.where(x.won == 1, x[c], 1 - x[c])))) if len(x) else float("nan")
            print(f"\n{mode}: {len(R)} games, {len(T)} with a traded player on a team that night; player-days moved to the team he next played for: {right} right, {wrong} wrong")
            print(f"  those games: log loss {ll(T, 'old'):.4f} before, {ll(T, 'new'):.4f} after; largest change {100 * (T.new - T.old).abs().max():.1f} points of win chance")
            x = np.log(np.where(T.won == 1, T.new / T.old, (1 - T.new) / (1 - T.old))); se = x.std(ddof=1) / np.sqrt(len(x))
            print(f"  gain per game {x.mean():+.4f} [{x.mean() - 1.96 * se:+.4f}, {x.mean() + 1.96 * se:+.4f}] (positive is better)")
            print(f"  all other games: largest change {100 * (O.new - O.old).abs().max():.2f} points; log loss {ll(O, 'old'):.4f} before, {ll(O, 'new'):.4f} after")
            if show:
                for r in T.itertuples(): print(f"  {r.date} {r.away} at {r.home}: home {100 * r.old:.0f}% -> {100 * r.new:.0f}% ({'won' if r.won else 'lost'})  {r.who}")


if __name__ == "__main__":
    main("--show" in sys.argv)
