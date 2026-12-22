"""Graphics that show a betting line carry the responsible gambling line (Eric, Dec 22 2026)."""
import pathlib
import pytest
ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("f", ["nfl/game_preview.py", "nfl/weekly.py", "nfl/scorecard.py", "nfl/recap.py", "nba/tonight.py"])
def test_note_is_in_the_footer(f):
    assert "Gamble responsibly. 21+." in (ROOT / f).read_text()
