"""The pick the website grades is the one we posted before the game (Jan 1 2027: a rebuilt preview had flipped Jets to Flames)."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "site/scripts/export"))
from posted_picks import posted, posted_home  # noqa: E402


def test_posted_pick_keeps_its_side():
    b = posted()
    assert posted_home(b, "2026-12-31", "WPG", "CGY", "2027-01-01T01:00:00Z") == 0.4976
    assert posted_home(b, "2026-12-31", "CGY", "WPG", "2027-01-01T01:00:00Z") is None


def test_a_number_logged_after_the_start_is_not_a_pick():
    b = {("2026-12-31", "WPG@CGY"): (0.6, "2027-01-01T01:30:00Z")}
    assert posted_home(b, "2026-12-31", "WPG", "CGY", "2027-01-01T01:00:00Z") is None
