"""NFL clinch scenarios must match the league's official Week 14 2026 release (Dec 9 2026).

    BUF clinches a playoff berth with: BUF win + CIN loss + CLE loss
    SF clinches the NFC West with: SF win, OR SF tie + SEA loss or tie
    SF clinches a playoff berth with: GB loss, OR SF tie + GB tie, OR SF tie + CHI loss + MIN loss + DET loss or tie
"""
import pathlib, sys
import os
import pytest

# exhaustive search: about 9 minutes, so it runs only when asked (RUN_SLOW=1 pytest tests/test_clinch.py)
pytestmark = pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1", reason="slow: set RUN_SLOW=1")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nfl"))
FIX = ROOT / "tests/fixtures/nfl_2026_through_wk13.csv"


@pytest.fixture(scope="module")
def ctx():
    np = pytest.importorskip("numpy")  # noqa: F841
    import clinch as C
    s = C.Season(FIX)
    return C, s, C.Oracle(s)


def norm(scs):
    return sorted(sorted(sc) for sc in scs)


def test_week(ctx):
    C, s, o = ctx
    assert s.week == 14


def test_buf_berth(ctx):
    C, s, o = ctx
    assert norm(C.scenarios(s, o, C.IX["BUF"], "berth")) == norm([[("BUF", "win"), ("CIN", "loss"), ("CLE", "loss")]])
    assert C.scenarios(s, o, C.IX["BUF"], "division") == []


def test_sf_division(ctx):
    C, s, o = ctx
    assert norm(C.scenarios(s, o, C.IX["SF"], "division")) == norm([[("SF", "win")], [("SF", "tie"), ("SEA", "loss or tie")]])


def test_sf_berth(ctx):
    C, s, o = ctx
    assert norm(C.scenarios(s, o, C.IX["SF"], "berth")) == norm([
        [("GB", "loss")], [("SF", "tie"), ("GB", "tie")],
        [("SF", "tie"), ("CHI", "loss"), ("MIN", "loss"), ("DET", "loss or tie")]])
