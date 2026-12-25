"""nfl/playoff_paths.py on a finished-but-for-the-last-week season: every verdict must hold on finishes it never saw."""
import pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nfl"))
FIX = ROOT / "tests/fixtures/nfl_2026_through_wk13.csv"


class Inline:   # a stand-in for the process pool
    map = staticmethod(lambda f, args: [f(a) for a in args])


def test_tree_verdicts_hold_on_unseen_finishes():
    np = pytest.importorskip("numpy")
    pd = pytest.importorskip("pandas")
    import playoff_paths as P
    season = P.Season(FIX)
    # keep the test short: settle everything after week 15 by hand, leaving two weeks of games open
    g = pd.read_csv(FIX, low_memory=False)
    open_ = [x for x in season.games if x.week > 15]
    done = [(x.game_id, x.home_team) for x in season.games if x.week <= 15]
    season = P.Season(FIX, results=done)
    assert {x.game_id for x in season.games} == {x.game_id for x in open_} and len(g)
    t = P.S.IX["BUF"]
    F = P.features(season, t)
    X, m = P.sample(Inline, season, t, {}, 4000, 1)
    tree = P.grow(F, X, m, max_leaves=12)
    X2, m2 = P.sample(Inline, season, t, {}, 4000, 2)
    P.recheck(tree, F, X2, m2, np.arange(len(m2)))
    tree = P.prune(tree, F)
    X3, m3 = P.sample(Inline, season, t, {}, 4000, 3)
    v = P.value(tree, X3)
    if (v == 1).any():
        assert m3[v == 1].mean() >= 0.99
    if (v == 0).any():
        assert m3[v == 0].mean() <= 0.01
    assert abs(v.mean() - m3.mean()) < 0.03
