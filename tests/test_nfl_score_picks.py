"""NFL score picks and expected totals (Dec 28 2026: Eric found the picks too alike)."""
import pathlib, sys
import numpy as np, pandas as pd, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nfl")]
import sim as S  # noqa: E402

COLS = ["season", "game_type", "week", "home_team", "away_team", "home_score", "away_score", "location", "roof", "home_qb_id", "away_qb_id"]


@pytest.fixture(scope="module")
def W():
    return pytest.importorskip("weekly")


@pytest.fixture(scope="module")
def csv(tmp_path_factory):
    rng = np.random.default_rng(0); finals = [(23, 20), (27, 24), (27, 20), (24, 17), (20, 17), (31, 24), (30, 20), (16, 13), (34, 31), (28, 14)]
    p = tmp_path_factory.mktemp("g") / "games.csv"
    pd.DataFrame([(2020, *finals[i]) for i in rng.integers(0, 10, 400)], columns=["season", "home_score", "away_score"]).to_csv(p, index=False)
    return p


def test_score_never_contradicts_the_printed_line(W, csv):
    for m in np.arange(-20, 20.01, 0.1):
        w, l = W.score_pick({"margin_med": m, "total_med": 44.0}, csv)
        line = max(round(abs(m) * 2) / 2, 0.5)
        assert w > l and abs((w - l) - line) <= 0.5


def test_total_moves_the_score(W, csv):
    sums = [sum(W.score_pick({"margin_med": 3.0, "total_med": t}, csv)) for t in (36, 42, 48, 54)]
    assert sums == sorted(sums) and all(abs(s - t) <= 4 for s, t in zip(sums, (36, 42, 48, 54)))


def game(**k):
    return dict(dict(season=2026, game_type="REG", week=1, home_team="KC", away_team="BUF", home_score=24.0, away_score=20.0,
                     location="Home", roof="outdoors", home_qb_id="a", away_qb_id="b"), **k)


def test_roof_blank_only_counts_for_retractable_homes():
    r = lambda **k: S.roofed(next(pd.DataFrame([game(**k)], columns=COLS).itertuples()))
    assert r(roof="dome") == r(roof="open") == r(roof="closed") == 1 and r() == 0
    assert r(roof=np.nan, home_team="DAL") == 1 and r(roof=np.nan) == 0 and r(roof=np.nan, home_team="DAL", location="Neutral") == 0
    assert S.roofed(next(pd.DataFrame([game()]).drop(columns="roof").itertuples())) == 0   # no roof column at all


def test_expected_total_inputs():
    last = [game(season=2025, week=w) for w in range(1, 5)]
    done = [game(week=w) for w in range(1, 5)]
    left = [game(week=5, home_score=np.nan, away_score=np.nan), game(week=5, home_score=np.nan, away_score=np.nan, roof="dome"),
            game(week=5, home_score=np.nan, away_score=np.nan, home_qb_id="backup")]
    A = pd.DataFrame(last + done + left, columns=COLS); s = A[A.season == 2026]
    d, u = s[s.home_score.notna()], s[s.home_score.isna()]
    base, dome, backup = S.expected_totals(A, 2026, d, u)
    assert dome - base == pytest.approx(S.TOT_ROOF) and backup - base == pytest.approx(S.TOT_QB)
    first = S.expected_totals(A, 2026, d.iloc[:0], u)   # Week 1: last season only
    assert np.isfinite(first).all()
    hot = A.copy(); hot.loc[u.index, ["home_score", "away_score"]] = 70.0   # a game's own result never enters its total
    assert S.expected_totals(hot, 2026, d, u) == pytest.approx([base, dome, backup])


def test_the_copy_editor_is_told_how_a_pick_equal_to_the_line_is_graded():
    """It held the Week 16 Scorecard for a 4-8 it wanted to read 4-8-4 (Dec 29 2026). Entries over 400 characters never reach it."""
    import json, pathlib, sys
    root = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(root / "nfl"), str(root / "social")]
    import copyedit, scorecard_post as S
    f = {"no_side": {"model": 4, "eric": 0}}; f["spread_rule"] = S.spread_rule(f)
    assert "model 4, Eric 0" in copyedit.compact(f)["spread_rule"]
