"""nfl/playoff_paths.py on a season with two weeks left: every must, IN and OUT holds on finishes it never saw."""
import datetime, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nfl"))
FIX = ROOT / "tests/fixtures/nfl_2026_through_wk13.csv"
TEAMS = ["BUF", "MIA", "PIT", "GB", "PHI", "SEA"]


class Inline:   # a stand-in for the process pool
    map = staticmethod(lambda f, args: [f(a) for a in args])


def test_pictures_hold_on_unseen_finishes(monkeypatch):
    np = pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    import playoff_paths as P
    monkeypatch.setattr(P, "MIN_SEEN", 40)   # this test plays out far fewer finishes than the real run
    full = P.Season(FIX)
    season = P.Season(FIX, results=[(x.game_id, x.home_team) for x in full.games if x.week <= 15])
    assert {x.week for x in season.games} == {16, 17} or len({x.week for x in season.games}) <= 3
    kinds = set()
    for team in TEAMS:
        t = P.S.IX[team]
        X, m = P.sample(Inline, season, t, {}, 4000, 1)
        M, mm = P.sample(Inline, season, t, {}, 2000, 2)   # coin flips stand in for the model here
        d = P.analyze(season, team, X, m, M, mm)
        kinds.add(d["kind"])
        Y, y = P.sample(Inline, season, t, {}, 3000, 3)
        if d["kind"] == "timeline":
            for s in d["steps"]:
                if s["kind"] == "must":   # losing a must game means missing, every time
                    assert not y[~P._won(season, Y, s["game"], s["winner"])].any()
        elif d["kind"] == "grid":
            a, b = d["conditions"]
            F = P._conditions(season, Y, team)
            row = sum((P._won(season, Y, i, team).astype(int) << (len(d["own"]) - 1 - k)) for k, i in enumerate(d["own"]))
            for r in d["rows"]:
                code = int("".join("1" if w else "0" for w in r["results"]) or "0", 2)
                for (verdict, _), col in zip(r["cells"], d["columns"]):
                    cell = (row == code) & np.logical_or.reduce([(F[a] == va) & (F[b] == vb) for va, vb in col])
                    if verdict in ("IN", "OUT") and cell.any():
                        assert abs(y[cell].mean() - (verdict == "IN")) <= 0.02
                for marks, col in zip(r["flags"], d["columns"]):   # a flag holds on finishes it was not found in
                    cell = (row == code) & np.logical_or.reduce([(F[a] == va) & (F[b] == vb) for va, vb in col])
                    for f in (d["flags"][i] for i in marks):
                        for verdict, other, side, k in f["rule"]:
                            w = P._team_wins(season, Y, other)
                            hit = cell & (w <= k if side == "most" else w >= k)
                            if hit.sum() >= 20:
                                assert abs(y[hit].mean() - (verdict == "IN")) <= 0.05
        html = P.page(d, season, datetime.date(2026, 12, 25))
        assert P.NICK[team] in html and "—" not in html and "–" not in html
    assert kinds & {"timeline", "grid"}


def test_far_out_shows_odds_by_record():
    pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    import playoff_paths as P
    season = P.Season(FIX)
    t = P.S.IX["PIT"]
    X, m = P.sample(Inline, season, t, {}, 1600, 1)
    d = P.analyze(season, "PIT", X, m, X, m)
    assert d["kind"] == "records" and d["rows"]
    assert "final record" in P.page(d, season, datetime.date(2026, 12, 7))
