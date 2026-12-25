"""Graphics that show a betting line carry the responsible gambling line (Eric, Dec 22 2026)."""
import pathlib
import pytest
ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("f", ["nfl/game_preview.py", "nfl/weekly.py", "nfl/scorecard.py", "nfl/recap.py"])
def test_note_is_in_the_footer(f):
    assert "Gamble responsibly. 21+." in (ROOT / f).read_text()


def test_nba_tonight_prints_no_betting_line():
    """The page dropped ESPN's line on Dec 22 2026. If a line comes back, so must the note."""
    s = (ROOT / "nba/tonight.py").read_text()
    assert 'g["line"]' not in s and "g['line']" not in s


@pytest.mark.parametrize("f", ["visual/phone/nfl_week.py", "visual/phone/nfl_game_cards.py"])
def test_phone_cards_carry_the_short_note(f):
    """Eric picked the one-line footer on Dec 25 2026; its betting note is the short one."""
    assert '"21+. Not a betting service."' in (ROOT / f).read_text()
