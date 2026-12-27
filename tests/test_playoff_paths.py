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
        elif d["kind"] == "counts":
            own = P._team_wins(season, Y, team)
            theirs = P._team_wins(season, Y, d["rival"]) if d["rival"] else 0 * own
            for (i, j), (verdict, _) in d["cells"].items():
                cell = (own == i) & (theirs == j)
                if cell.any():
                    assert abs(y[cell].mean() - (verdict == "IN")) <= 0.02
        html = P.page(d, season, datetime.date(2026, 12, 25))
        assert P.NICK[team] in html and "—" not in html and "–" not in html
    assert kinds & {"story", "timeline", "grid", "counts"}


def test_whole_story_puts_every_finish_on_one_line(monkeypatch):
    np = pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    import playoff_paths as P
    monkeypatch.setattr(P, "MIN_SEEN", 40)
    full = P.Season(FIX)
    season = P.Season(FIX, results=[(x.game_id, x.home_team) for x in full.games if x.week <= 16])
    told = 0
    for team in TEAMS:
        t = P.S.IX[team]
        X, m = P.sample(Inline, season, t, {}, 6000, 1)
        d = P.analyze(season, team, X, m, X, m)
        if d["kind"] != "story":
            continue
        told += 1
        own = P._team_wins(season, X, team)
        for b in d["blocks"]:
            share = (own == b["n"]).mean()
            assert abs(sum(b["mass"]) + b["rest"] - share) < 1e-9   # nothing counted twice or left off
            if b["all"]:
                assert (m[own == b["n"]] == b["want"]).all()
        html = P.page(d, season, datetime.date(2026, 12, 25))
        assert "the whole story" in html and "—" not in html and "–" not in html
    assert told


def test_simple_card_rules_in_words():
    pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    import playoff_paths as P

    def said(ins, k=3):
        return P._rule({(0, j): ("IN" if j in ins else "OUT", 0.1) for j in range(k + 1)}, 0, k, "WAS")

    assert said({0, 1, 2, 3}) == "in, no matter what" and said(set()) == "out"
    assert "unless" in said({0, 1, 2}) and "win all 3" in said({0, 1, 2})
    assert "1 or none" in said({0, 1}) and "lose out" in said({0})
    assert "at least 2" in said({2, 3}) and "unless" in said({1, 2, 3})
    assert said({0, 2}) is None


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
